# qured-opt

Fast, tested QUBO solvers in pure Rust (zero dependencies):

| Solver | Function | Notes |
|---|---|---|
| Simulated annealing | `solve_sa` | incremental local fields, geometric schedule, random sweep order, multi-start, greedy polish |
| Tabu search | `solve_tabu` | 1-flip, random tenure, aspiration |
| Exact | `solve_exact` | Gray-code enumeration, n <= 30, certificate `Exact` |

Roadmap tasks covered: **P3-1** (model), **P3-2** (annealer), **P3-3** (tabu; parallel tempering still open),
**P3-5** (exact reference for small n), and the start of **P3-6** (`bench/`).

## Conventions
* Energy: `E(x) = offset + sum over triplets (i, j, v) of v * x_i * x_j`, `x in {0,1}`. This is `x^T Q x` for COO input:
  `(i, j, v)` and `(j, i, v)` add up; diagonal entries are linear terms; duplicates are summed.
* Deterministic: same seed => same answer, whatever the thread count (each restart has its own derived seed).
* `Solution.energy` is recomputed exactly from `x`. `restarts_hitting_best` tells you how many independent
  restarts reached the best energy (a confidence signal). Heuristic results are labelled `Certificate::Heuristic`.
* Automatic temperatures are computed in the equivalent Ising form so they match D-Wave `neal`'s defaults.

## Rust usage
```rust
use qured_opt::*;
let model = Qubo::max_cut(5, &[(0,1,1.0),(1,2,1.0),(2,3,1.0),(3,4,1.0),(4,0,1.0)])?;
let s = solve_sa(&model, &SaParams { sweeps: 1000, restarts: 16, seed: 1, ..Default::default() })?;
println!("{} {:?} ({}/{} restarts agree)", s.energy, s.certificate, s.restarts_hitting_best, s.restarts);
```

## Drop-in for `sft_core` (your repo)
1. Copy this folder to the repo root as `qured-opt/`.
2. `patch -p1 < qubo_dropin.patch` (or `git apply qubo_dropin.patch`). It replaces the empty `QuboResult {}` and the
   "not yet implemented" stub in `src/engine.rs`, and adds the path dependency to `Cargo.toml`.
3. Back up your current compiled `sft_core*.pyd`, then rebuild (`build_rust.bat` / `maturin develop --release`).
4. `python verify_dropin.py` (brute-force check against the compiled module).

Legacy mapping: `max_iterations` = sweeps, `initial_temp` = starting temperature, `cooling_rate` is accepted but unused
(geometric schedule to an automatic final temperature). The wrapper runs SA and tabu and returns the better result.

## Tests and benchmark
```
cargo test --release            # 13 tests: exhaustive energy checks, exact vs brute force, known max-cut optima
                                # (K10, K11, C20, Petersen), SA/tabu vs exact on 20 random instances, determinism
pip install dwave-neal ortools numpy
python3 bench/run_bench.py      # see BENCHMARK.md for the results of the run below
```

## Known limitations
* Tabu scans all variables each move (O(n)); it is not competitive on very large sparse problems.
* Not yet bit-packed; threads are tested for determinism, but multi-core scaling is not benchmarked yet.
* No parallel tempering, no Adam relaxation, no constraint handling (these are P3-3/P3-4 in ROADMAP.md).
* At small budgets (about 100 sweeps) on large sparse max-cut, `neal` is currently better; see BENCHMARK.md.
