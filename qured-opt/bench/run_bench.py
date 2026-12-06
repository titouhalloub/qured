#!/usr/bin/env python3
"""Benchmark qured-opt against D-Wave's `neal` (compiled SA) and OR-Tools CP-SAT.
Everything single-threaded, same instances, same seeds. Energies of Rust solutions are
re-verified independently in Python."""
import json, subprocess, sys, time, os
import numpy as np
import dimod, neal

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "..", "target", "release", "examples", "solve_file")
OUT = os.path.join(HERE, "instances"); os.makedirs(OUT, exist_ok=True)

def portfolio(n_assets=40, bits=5, theta=0.5, lam=1.0, seed=1):
    rng = np.random.default_rng(seed)
    F = rng.normal(0, 0.15, (n_assets, 5)); D = np.diag(rng.uniform(0.005, 0.03, n_assets))
    Sigma = F @ F.T + D
    mu = rng.normal(0.08, 0.05, n_assets)
    N = n_assets * bits
    A = np.zeros((n_assets, N))
    for i in range(n_assets):
        for k in range(bits):
            A[i, i * bits + k] = 2.0 ** -(k + 1)
    a = A.T @ np.ones(n_assets)
    Q = theta * A.T @ Sigma @ A + lam * np.outer(a, a)
    lin = np.diag(Q).copy() - (1 - theta) * (A.T @ mu) - 2 * lam * a
    quad = {(i, j): Q[i, j] + Q[j, i] for i in range(N) for j in range(i + 1, N)}
    return N, lin, quad, lam  # offset = lam

def maxcut(n, m, seed):
    rng = np.random.default_rng(seed)
    edges = set()
    while len(edges) < m:
        i, j = rng.integers(0, n, 2)
        if i != j: edges.add((min(i, j), max(i, j)))
    lin = np.zeros(n); quad = {}
    for i, j in edges:
        lin[i] -= 1; lin[j] -= 1; quad[(i, j)] = 2.0
    return n, lin, quad, 0.0

def write_instance(name, n, lin, quad):
    path = os.path.join(OUT, name + ".txt")
    with open(path, "w") as f:
        rows = [(i, i, v) for i, v in enumerate(lin) if v != 0] + [(i, j, v) for (i, j), v in quad.items()]
        f.write(f"{n} {len(rows)}\n")
        for i, j, v in rows: f.write(f"{i} {j} {float(v)!r}\n")
    return path

def py_energy(lin, quad, off, x):
    e = off + float(np.dot(lin, x))
    for (i, j), v in quad.items():
        if x[i] and x[j]: e += v
    return e

def run_rust(path, method, budget, restarts, seed):
    t = time.time()
    out = subprocess.run([BIN, path, method, str(budget), str(restarts), str(seed), "1"],
                         capture_output=True, text=True, check=True).stdout
    r = json.loads(out); r["wall"] = time.time() - t
    return r

def run_neal(bqm, off, sweeps, reads, seed):
    t = time.time()
    ss = neal.SimulatedAnnealingSampler().sample(bqm, num_reads=reads, num_sweeps=sweeps, seed=seed)
    dt = time.time() - t
    e = ss.record.energy  # bqm already carries the offset
    return {"energy": float(e.min()), "mean": float(e.mean()), "seconds": dt}

def cpsat_maxcut(n, quad, limit):
    from ortools.sat.python import cp_model
    m = cp_model.CpModel()
    x = [m.NewBoolVar(f"x{i}") for i in range(n)]
    ys = []
    for (i, j), v in quad.items():
        y = m.NewBoolVar(f"y{i}_{j}")
        m.Add(y <= x[i] + x[j]); m.Add(y <= 2 - x[i] - x[j]); ys.append(y)
    m.Maximize(sum(ys))
    s = cp_model.CpSolver(); s.parameters.max_time_in_seconds = limit; s.parameters.num_workers = 1
    t = time.time(); st = s.Solve(m)
    return {"status": s.StatusName(st), "cut": s.ObjectiveValue(), "bound": s.BestObjectiveBound(), "seconds": time.time() - t}

def main():
    results = []
    insts = []
    N, lin, quad, off = portfolio(); insts.append(("portfolio_40x5_n200", N, lin, quad, off))
    N, lin, quad, off = maxcut(800, 19176, 3); insts.append(("maxcut_n800_m19176 (G1-like)", N, lin, quad, off))
    N, lin, quad, off = maxcut(2000, 19990, 4); insts.append(("maxcut_n2000_m19990 (G22-like)", N, lin, quad, off))
    N, lin, quad, off = maxcut(120, 300, 5); insts.append(("maxcut_n120_m300 (CP-SAT check)", N, lin, quad, off))
    for name, n, lin, quad, off in insts:
        path = write_instance(name.split()[0], n, lin, quad)
        bqm = dimod.BinaryQuadraticModel(dict(enumerate(lin)), quad, off, "BINARY")
        print(f"\n=== {name}: n={n}, couplings={len(quad)}")
        rows = []
        for sweeps in (100, 1000):
            for method in ("rust_sa", "neal"):
                bests, means, secs = [], [], []
                for seed in (1, 2, 3):
                    if method == "rust_sa":
                        r = run_rust(path, "sa", sweeps, 10, seed)
                        x = np.array([int(c) for c in r["x"]])
                        assert abs(py_energy(lin, quad, 0.0, x) - r["energy"]) < 1e-6, "energy mismatch!"
                        r["energy"] += off; r["mean"] += off  # rust model has no offset
                    else:
                        r = run_neal(bqm, off, sweeps, 10, seed)
                    bests.append(r["energy"]); means.append(r["mean"]); secs.append(r["seconds"])
                rows.append((method, sweeps, min(bests), float(np.mean(bests)), float(np.mean(means)), float(np.mean(secs))))
        for method, iters in (("tabu", 2000), ("tabu", 20000)):
            bests, means, secs = [], [], []
            for seed in (1, 2, 3):
                r = run_rust(path, "tabu", iters, 10, seed)
                x = np.array([int(c) for c in r["x"]])
                assert abs(py_energy(lin, quad, 0.0, x) - r["energy"]) < 1e-6, "energy mismatch!"
                bests.append(r["energy"] + off); means.append(r["mean"] + off); secs.append(r["seconds"])
            rows.append(("rust_tabu", iters, min(bests), float(np.mean(bests)), float(np.mean(means)), float(np.mean(secs))))
        print(f"{'solver':10} {'budget':>7} {'best E':>14} {'mean(best)':>14} {'mean(all reads)':>16} {'sec/10 reads':>13}")
        for r in rows: print(f"{r[0]:10} {r[1]:>7} {r[2]:>14.6f} {r[3]:>14.6f} {r[4]:>16.6f} {r[5]:>13.3f}")
        results.append({"instance": name, "n": n, "rows": rows})
        if "CP-SAT" in name:
            c = cpsat_maxcut(n, quad, int(os.environ.get('CPSAT_LIMIT','20')))
            print("CP-SAT (limited, 1 worker):", c, " -> best cut energy", -c["cut"])
            results[-1]["cpsat"] = c
    json.dump(results, open(os.path.join(HERE, "results.json"), "w"), indent=1)

if __name__ == "__main__":
    main()
