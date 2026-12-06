"""Run after rebuilding sft_core with qubo_dropin.patch: checks the compiled module against brute force."""
import itertools, random, sys
import sft_core

random.seed(1)

def brute(n, trip):
    best = None
    for bits in itertools.product((0, 1), repeat=n):
        e = sum(v * bits[i] * bits[j] for i, j, v in trip)
        if best is None or e < best[0]:
            best = (e, bits)
    return best

ok = 0
for _ in range(15):
    n = 14
    trip = [(i, j, random.uniform(-5, 5)) for i in range(n) for j in range(n) if random.random() < 0.5]
    e, _b = brute(n, trip)
    r = sft_core.solve_qubo_py(n, trip, 2000, 100.0, 0.995)
    e2 = sum(v * r.solution[i] * r.solution[j] for i, j, v in trip)
    assert abs(e2 - r.energy) < 1e-9, "reported energy does not match the returned solution"
    ok += abs(r.energy - e) < 1e-9
print(f"exact optimum reached on {ok}/15 random instances")
for bad in ((3, [(0, 5, 1.0)]), (0, [])):
    try:
        sft_core.solve_qubo_py(bad[0], bad[1], 100, 10.0, 0.99)
        print("ERROR: invalid input was accepted"); sys.exit(1)
    except ValueError as ex:
        print("invalid input rejected:", ex)
sys.exit(0 if ok == 15 else 1)
