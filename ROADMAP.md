# Qured Engine Roadmap

> Living document. Update the checkboxes, the status table, the weekly log and the claims register in the same PR as the work.
> Created: 2026-12-05. Branch: `master`.

## 0. Purpose and positioning

Qured is a **structure-aware classical compute platform**. For each problem it:

1. analyzes structure (entanglement, Clifford content, sparsity, low rank, graph treewidth),
2. routes to the cheapest backend that can solve it,
3. returns a **verified result with an error bar, gap or certificate**.

Target domains: quantum circuit simulation, peaked circuits, QUBO, portfolio optimization, compression, defensive crypto tooling, and new problems through a plugin interface.

### Claims policy (applies to README, papers, UI)

- No "quantum-class", "quantum advantage", "exponential speedup" or "breaks X" wording without a reproducible benchmark in `results/` against a named baseline.
- IVQ, ACQM/SCS and Collatz material are **research notes, not engine foundations**. The engine's correctness criterion is agreement with standard quantum mechanics / exact references.
- "SFT" is retired as a technical term (it currently has 4 unrelated meanings across the papers). Use plain names: *state descriptor*, *constraint inference*, *router*.
- Every solver returns `(value, certificate)`; certificate = error bound, optimality gap, or "heuristic, unverified".

## 1. Baseline findings (as of 2026-12-05)

Verified by reading the code and testing numerically.

| # | Finding | Where | Evidence |
|---|---------|-------|----------|
| F1 | Root `hybrid_engine.rs` is a skeleton (`unimplemented!()`); the real engine is `src/hybrid_engine.rs` (Pauli propagation) | repo root, `src/` | read |
| F2 | RZZ conjugation has wrong signs for 4 of 8 branches: (X,I), (I,X), (Y,I), (I,Y). The other 4 are correct | `src/hybrid_engine.rs` | numpy check vs `U†PU`, U=exp(-iθ/2 ZZ) |
| F3 | `PauliX` gate is classified Clifford but treated as identity; real X maps Z→-Z, Y→-Y | `src/hybrid_engine.rs` | `X†ZX=-Z` |
| F4 | `FIND_BITSTRING` negates the expectation "empirically" to match the dense engine's non-standard convention (⟨Z⟩=P(1)-P(0)); bit rule may be inverted | `src/hybrid_engine.rs` | read, unconfirmed |
| F5 | Truncation uses hardcoded 1e-4 relative threshold; `coeff_threshold` and `max_pauli_weight` are ignored; no error bound reported | `src/hybrid_engine.rs` | read |
| F6 | `calculate_teacherless_fidelity` and `solve_qubo_simulated_annealing_sparse` are stubs returning `Err("... not yet implemented")` | `src/engine.rs` ~L505 | read |
| F7 | `ai_solver.py` (neural wavefunction + Adam): teacherless mode cannot train (Rust returns a float, no gradient; Rust fn is a stub); teacher mode needs the exact state; uniform sampling never sees a peak | `ai_solver.py` | read |
| F8 | `reverse_hqap.py` / `_02.py`: same input vector for every sample, 9 hand-listed labels, "match X/56" prints `mask.sum()` not accuracy; cannot generalize | repo root | read |
| F9 | HQAP paper: the 46 qubits that are 0 in both heuristic results contain 14 ones of the paper's final 56-bit answer (21 ones total). The described reconstruction cannot produce it. `solve_peaked_circuit_py` "O(1) amplitude" is not a real O(1) operation | `hqap_solution_paper.tex` | python check |
| F10 | QUBO benchmark paper: solver uses T0=200, cooling 0.99, 50k iters (simulated annealing) yet is called "deterministic, no stochastic sampling". r=0.986 between risk and return values is not a quality metric. No optimality gap, no seeds, baseline is NumPy SA. Budget penalty omits the -2·1ᵀw linear term | `benchmark_Qubo.pdf` | read |
| F11 | Collatz preprint (`SF_Gemini.pdf`): Lemma "S3,1(x) < S3,3(x)" false for 50% of odd x (x=7: 11 vs 3); cycle step "3^k = 2^m" invalid; expected-drift closed form printed as +0.752 but true value is -0.144 | `SF_Gemini.pdf` | python check |
| F12 | `ivq_simulation_Deepseek.tex`, `Deepseek_IVQ.tex` are saved chat transcripts, not papers | repo root | read |
| F13 | Repo is ~676 MB with tracked logs, `target/`, `__pycache__`, `*.egg-info`, `output.json`, a file named `1.21.0` | repo | download |

## 2. Target architecture

Rust workspace + PyO3 bindings. Existing Flask app stays as the front end.

```
crates/
  core-circuit/   backends + router
  core-opt/       QUBO/Ising models and solvers
  core-fin/       portfolio models, constraints, backtest
  core-codec/     tensor / low-rank compression
  core-crypto/    toy-curve DLP, resource estimators, PQC wrappers
  py/             PyO3 bindings (replaces current lib.rs glue)
verify/           differential tests, planted-answer generators, property tests
bench/            baseline runners (one script per domain)
results/          JSON run manifests + CSV (small) ; large files via Git LFS
docs/             specs, ADRs, papers (rewritten)
```

### Core interfaces (sketch)

```rust
pub struct Estimate { pub value: f64, pub err_bound: f64, pub method: &'static str }

pub trait CircuitBackend {
    fn name(&self) -> &'static str;
    fn cost(&self, c: &Circuit) -> Cost;                 // predicted time/memory before running
    fn expect_z(&self, c: &Circuit, qubits: &[u32]) -> Result<Estimate>;   // <Z_S>
    fn probs(&self, c: &Circuit, qubits: &[u32]) -> Result<Marginal>;      // up to 2^k outcomes
}

pub trait Solver<P> { fn solve(&self, p: &P, budget: Budget, seed: u64) -> Solution; }
pub struct Solution { pub x: Vec<u8>, pub objective: f64, pub cert: Certificate }
pub enum Certificate { Exact, Gap(f64), ErrBound(f64), Heuristic }
```

Run manifest (every benchmark/solve writes one): git SHA, crate versions, seed, CPU/RAM, wall time, input hash, solver params, result, certificate.

## 3. Phases

Status legend: ⬜ todo · 🟨 in progress · ✅ done · ⛔ blocked.

### Phase 0: Hygiene (target: 1 week)

- [ ] **P0-1** Delete or implement every stub (`engine.rs` ~L505 two functions; root `hybrid_engine.rs` skeleton). No function may return "not yet implemented".
- [ ] **P0-2** `.gitignore`: `target/`, `__pycache__/`, `*.egg-info/`, `*.log`, `instance/`, `output.json`, `*.pyc`, large `*.txt` outputs; remove the file `1.21.0`.
- [ ] **P0-3** Secret scan (use GitHub secret scanning / `gitleaks`) on repo and history; check `instance/` and `output.json`; rotate anything found.
- [ ] **P0-4** Move large artifacts to Git LFS; optionally purge history with `git filter-repo` (**needs owner approval, rewrites history**).
- [ ] **P0-5** CI (GitHub Actions): `cargo fmt --check`, `cargo clippy -D warnings`, `cargo test`, `pytest`.
- [ ] **P0-6** Rewrite `README.md` to match reality (what works, what is research). Apply claims policy.
- [ ] **P0-7** Workspace restructure per section 2 (can be incremental).

*Exit:* clean clone < 50 MB, CI green, no stub errors reachable from the API.

### Phase 1: Trustworthy circuit core (target: 3-4 weeks)

**Gate conjugation** (Heisenberg picture, `O' = U† O U`).

- [ ] **P1-1** Add `verify/test_gate_conjugation.py`: for every gate (H, S, Sdg, X, Y, Z, SX, RX, RY, RZ, U, CX, CZ, RZZ) and every Pauli input, compare the Rust table against exact matrices (tolerance 1e-12). Run from CI.
- [ ] **P1-2** Fix RZZ. Correct rules with `c=cosθ, s=sinθ`, U=exp(-iθ/2 Z⊗Z) (confirm with P1-1):
  - X⊗I → c·X⊗I − s·Y⊗Z
  - Y⊗I → c·Y⊗I + s·X⊗Z
  - I⊗X → c·I⊗X − s·Z⊗Y
  - I⊗Y → c·I⊗Y + s·Z⊗X
  - X⊗Z → c·X⊗Z − s·Y⊗I, Y⊗Z → c·Y⊗Z + s·X⊗I, Z⊗X → c·Z⊗X − s·I⊗Y, Z⊗Y → c·Z⊗Y + s·I⊗X
- [ ] **P1-3** Fix Pauli gates: X flips sign of Z,Y terms; Y flips X,Z; Z flips X,Y.
- [ ] **P1-4** Remove the sign hack: use the standard ⟨Z⟩ = P(0) − P(1) everywhere (dense engine too); bit = 1 iff ⟨Z⟩ < 0. Add a test on a 6-qubit circuit with known output.
- [ ] **P1-5** Honor `coeff_threshold`, `max_pauli_weight`, `max_paths` from config; report truncation statistics.

**Backends.**

- [ ] **P1-6** Dense state-vector (reference), f64, up to ~28 qubits. Differential tests vs Qiskit Aer / Qulacs on 10k random circuits (n ≤ 12), tolerance 1e-9.
- [ ] **P1-7** Factorized simulator: union-find over 2-qubit gates, one state vector per component, separability test (Schmidt rank via SVD) to split. Note: the HQAP-1917 circuit is a single 56-qubit component, so this helps other circuits, not that one.
- [ ] **P1-8** Stabilizer tableau (Aaronson-Gottesman) for Clifford circuits; supports Basis, Uniform, GHZ states as special cases. Dense fallback for non-Clifford.
- [ ] **P1-9** MPS backend (bond-dimension cap, truncation error tracked). Cross-check vs dense for n ≤ 20.
- [ ] **P1-10** Certified Pauli propagation. Rigorous bound: `|⟨Z⟩_true − ⟨Z⟩_est| ≤ Σ_dropped |c| · G_rest`, where `G_rest = Π (|cosθ|+|sinθ|)` over the remaining non-Clifford rotations (conjugation can grow the L1 norm by up to √2 per rotation). Loose but rigorous; report it in `Estimate.err_bound`.
- [ ] **P1-11** Router: features = n, depth, gate histogram, non-Clifford count, interaction-graph components, treewidth upper bound (min-fill), light-cone sizes. Decision order: Clifford → stabilizer; max component ≤ 28 → factorized dense; low treewidth → MPS; few observables → certified PPS; else refuse with predicted cost.
- [ ] **P1-12** Benchmarks vs Aer, Qulacs, quimb (n = 10..30): time, peak RAM, max abs error. Output to `results/circuit/`.

*Exit:* P1-1 passes, differential agreement ≤ 1e-9, router never silently returns an uncertified answer.

### Phase 2: Peaked circuits (target: 2-3 weeks)

- [ ] **P2-1** Planted peaked-circuit generator (known hidden bitstring), sizes 8..56 qubits, depths matching the public P1/P2/P8/P9 circuits.
- [ ] **P2-2** Single-qubit marginals ⟨Z_k⟩ with certified bounds; **frozen** only if `|⟨Z_k⟩| ≥ 1 − ε` after adding the bound.
- [ ] **P2-3** Marginal solver over the variable set `Q_v` (|Q_v| = k ≤ ~14): `P(b) = 2^-k Σ_{T⊆Q_v} (−1)^{b·T} ⟨Z_T⟩` (Walsh-Hadamard over 2^k multi-Z expectations, each from certified PPS). Output top-m candidates with error bars.
- [ ] **P2-4** Scoring: exact for n ≤ 28 via dense; for larger n use MPS/PPS estimate with bound. Never score against the known answer.
- [ ] **P2-5** Blind validation on public circuits (P1, P2, P8, P9): run without looking at any known answer; submit through the challenge's official verification route; log failures too.
- [ ] **P2-6** Corrected write-up replacing `hqap_solution_paper.tex` (see F9).

*Exit:* 100% of certified-frozen bits correct on planted instances; top-1 candidate recovery rate reported per (n, depth).

### Phase 3: QUBO and portfolio (target: 3-4 weeks)

**QUBO core.**

- [ ] **P3-1** Model: COO sparse Q, offset, `.qubo`/JSON I/O; energy `E = xᵀQx`; Ising conversion.
- [ ] **P3-2** Compiled simulated annealing: incremental ΔE with local-field vector, geometric schedule, rayon multi-start, bit-packed state.
- [ ] **P3-3** Parallel tempering and tabu search (1-flip, aspiration).
- [ ] **P3-4** Adam relaxation: `x = σ(z/τ)`, minimize `xᵀQx + μ·Σx(1−x)`, anneal τ and μ, Adam lr ~0.05, then round + 1-opt local search (simulated-bifurcation style). Remove the dead PyTorch teacherless path (F7) or reimplement correctly.
- [ ] **P3-5** Exact references: OR-Tools CP-SAT / Gurobi / SCIP for n ≤ ~200 sparse.
- [ ] **P3-6** Benchmark sets: Gset (G1-G81), MQLib, Biq Mac. Metrics: gap = (E − E_best)/|E_best|, time-to-target (99%), success rate over 100 seeds, hardware logged. Baselines: `dwave-neal`, tabu, OR-Tools.

**Portfolio.**

- [ ] **P3-7** Correct formulation: `A(Σw − 1)² = A(wᵀ11ᵀw − 2·1ᵀw + 1)`; lot-size integers; cardinality via binary selectors with penalty; optional transaction costs.
- [ ] **P3-8** Data: OR-Library `port1..port5` (cardinality-constrained efficient frontier) + a public equity dataset with documented license.
- [ ] **P3-9** Baselines: continuous Markowitz via OSQP/cvxpy (convex QP; this is the reference, QUBO does **not** beat it without discrete constraints); cardinality-constrained via MIQP (Gurobi/SCIP).
- [ ] **P3-10** Metrics: frontier error vs best-known, hypervolume, backtest Sharpe/turnover, runtime.
- [ ] **P3-11** Rewrite `benchmark_paper.tex` / `benchmark_Qubo.pdf` honestly (fixes F10).

*Exit:* within 1% of best-known on benchmark sets, or an honest write-up of where it loses.

### Phase 4: Compression (target: 3 weeks)

- [ ] **P4-1** TT-SVD / HOSVD / randomized SVD with rank selection by error tolerance.
- [ ] **P4-2** Quantization + rANS entropy coder for cores/factors.
- [ ] **P4-3** Optional learned codec (conv autoencoder + hyperprior, trained with Adam, Ballé-style).
- [ ] **P4-4** Datasets: Kodak (24), CLIC; scientific arrays from SDRBench (Hurricane ISABEL, CESM, NYX).
- [ ] **P4-5** Baselines: JPEG, WebP, AVIF (libavif) for images; ZFP, SZ3, TTHRESH for arrays. Metrics: bpp vs PSNR/SSIM/MS-SSIM, BD-rate, compression ratio at fixed max error, MB/s.
- [ ] **P4-6** Decision gate: if it neither wins nor ties on any data class, drop the claim.

*Exit:* wins or ties on at least one data class (expected: scientific arrays, not photos).

### Phase 5: Crypto tooling (target: 2-3 weeks)

Scope is **defensive and educational**. No tooling aimed at real keys.

- [ ] **P5-1** Baby-step giant-step and Pollard rho (distinguished points) on toy curves, group order 2^20..2^50; verify `kG == Q`; plot ops vs bits (expect slope 0.5).
- [ ] **P5-2** Resource estimator: logical qubits / T-count / runtime for Shor (RSA, ECDLP) and Grover (symmetric keys) from published formulas (Roetteler et al. 2017; Gidney & Ekerå 2019 and successors). **Cite and re-verify every constant against the papers before use.**
- [ ] **P5-3** PQC readiness: inventory + benchmarks for ML-KEM (FIPS 203) and ML-DSA (FIPS 204) via `liboqs`/vetted crates.
- [ ] **P5-4** Optional encryption product: hybrid X25519 + ML-KEM key exchange on vetted libraries. **Never implement custom primitives.**

*Exit:* P5-1 slope within 0.45-0.55; estimator reproduces published numbers.

### Phase 6: New problems / plugin interface (ongoing)

- [ ] **P6-1** Plugin protocol: `Problem` → `analyze()` (structure features) → `Solver` → `Verifier` → `Certificate`.
- [ ] **P6-2** Candidate domains, in priority order: Ising/spin glass and max-cut (reuses P3), scheduling/assignment via QUBO, tensor-network contraction for combinatorial counting, small-molecule neural quantum states (Adam) with a correct differentiable local-energy estimator.
- [ ] **P6-3** Each new domain needs: baseline list, benchmark set, exit criterion, decision gate (as above) before any code is merged to `main`.

### Phase 7: Productization (target: 3 weeks)

- [ ] **P7-1** Versioned REST API (`/api/v1/jobs`), job queue, per-job run manifest.
- [ ] **P7-2** Auth review of `auth.py`, `admin.py`, `google_auth.py` (rate limiting, secrets via env, no secrets in repo).
- [ ] **P7-3** Public benchmark dashboard generated from `results/*.json`.
- [ ] **P7-4** Papers rewritten around real results: "Certified Pauli-path solving of peaked circuits"; "An open QUBO benchmark".
- [ ] **P7-5** Reconcile or remove unrelated modules (`bitcoin_miner.py`, `backend_mining_service.py`, F2Pool/ViaBTC connectors) from the engine repo.

## 4. Status table

| Phase | Tasks | Done | Status | Owner | Target | Last update |
|-------|-------|------|--------|-------|--------|-------------|
| P0 Hygiene | 7 | 0 | ⬜ | | | 2026-12-05 |
| P1 Circuit core | 12 | 0 | ⬜ | | | 2026-12-05 |
| P2 Peaked circuits | 6 | 0 | ⬜ | | | 2026-12-05 |
| P3 QUBO + portfolio | 11 | 0 | ⬜ | | | 2026-12-05 |
| P4 Compression | 6 | 0 | ⬜ | | | 2026-12-05 |
| P5 Crypto tooling | 4 | 0 | ⬜ | | | 2026-12-05 |
| P6 New problems | 3 | 0 | ⬜ | | | 2026-12-05 |
| P7 Productization | 5 | 0 | ⬜ | | | 2026-12-05 |

Suggested order by value over effort: P0 → P1 → P3 → P2 → P4 → P5 → P6/P7 (about 5-6 months solo).

## 5. Claims register

| Claim | Status | Evidence required | Evidence link |
|-------|--------|-------------------|---------------|
| Engine matches standard QM to 1e-9 on random circuits | ⬜ unproven | P1-6 differential test | |
| Certified-frozen bits are always correct (planted peaked circuits) | ⬜ unproven | P2-2 results | |
| Annealer within 1% of best-known on Gset | ⬜ unproven | P3-6 results | |
| Portfolio QUBO beats MIQP on cardinality-constrained instances | ⬜ unproven (may be false) | P3-9/P3-10 | |
| Tensor compression beats ZFP/TTHRESH on ≥1 dataset | ⬜ unproven | P4-5 | |
| Toy-curve DLP scales as √n | ⬜ unproven | P5-1 | |
| ~~HQAP-1917 solved~~ | ⛔ withdrawn pending blind validation (see F9) | P2-5 | |
| ~~Collatz conjecture proved~~ | ⛔ withdrawn (see F11) | | |
| ~~"Quantum-class" QUBO performance~~ | ⛔ withdrawn (see F10) | P3-6 | |

## 6. Risk register

| Risk | Likelihood | Mitigation |
|------|-----------|------------|
| Certified PPS bound too loose to be useful on deep circuits | high | report empirical error vs MPS/dense on small n; use bound only for frozen-bit decisions |
| 56-qubit peaked circuit stays intractable | medium | publish success rate vs (n, depth); stop at the honest limit |
| QUBO annealer does not beat Gurobi/tabu on small instances | high | position as fast heuristic for large sparse instances; show crossover size |
| Compression loses to AVIF on photos | high | focus on scientific arrays; decision gate P4-6 |
| History rewrite loses work | low | backup branch + owner approval before P0-4 |

## 7. Decision log

| Date | Decision | Reason |
|------|----------|--------|
| 2026-12-05 | Retire "SFT" as a technical term | 4 unrelated meanings across papers |
| 2026-12-05 | IVQ/ACQM/Collatz material excluded from engine claims | no derivation of any computational method; see F11, F12 |
| 2026-12-05 | Standard ⟨Z⟩ = P(0) − P(1) convention everywhere | removes the sign hack (F4) |

## 8. Weekly log

| Week of | What changed | PRs | Blockers |
|---------|--------------|-----|----------|
| 2026-12-05 | Roadmap created from code review | | |

## 9. How to use this file

1. Pick the next unchecked task in the lowest unfinished phase.
2. Open a branch named `p<phase>-<n>-short-name` and one PR per task or small group.
3. In the PR: tick the box, update the status table counts, add a weekly-log row, and link benchmark output in `results/`.
4. A claim moves to ✅ only when its evidence link points to a committed run manifest.
