//! qured-opt: fast, tested QUBO solvers with no external dependencies.
//!
//! * [`solve_sa`]    - simulated annealing (incremental local fields, geometric schedule, multi-start)
//! * [`solve_tabu`]  - 1-flip tabu search with aspiration
//! * [`solve_exact`] - Gray-code enumeration, n <= 30 (certificate = Exact)
//!
//! Every solve is deterministic for a given seed, independent of the number of threads.
//! Heuristic solutions carry `Certificate::Heuristic`; use `restarts_hitting_best` as a
//! confidence signal (how many independent restarts reached the best energy found).

pub mod exact;
pub mod model;
pub mod rng;
pub mod sa;
pub mod tabu;

pub use exact::solve_exact;
pub use model::Qubo;
pub use sa::{solve_sa, SaParams};
pub use tabu::{solve_tabu, TabuParams};

use std::sync::atomic::{AtomicUsize, Ordering};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Certificate {
    /// Proven global optimum (exhaustive search).
    Exact,
    /// Best found; no optimality proof.
    Heuristic,
}

#[derive(Clone, Debug)]
pub struct Solution {
    pub x: Vec<u8>,
    /// Energy recomputed exactly from `x` (no accumulated floating-point drift).
    pub energy: f64,
    pub certificate: Certificate,
    pub method: &'static str,
    pub restarts: u32,
    pub restarts_hitting_best: u32,
    pub restart_energies: Vec<f64>,
    /// Single-variable flip proposals evaluated (SA) or moves made (tabu).
    pub proposals: u64,
    pub seconds: f64,
}

pub(crate) struct RunOut {
    pub x: Vec<u8>,
    pub proposals: u64,
}

/// Run `f(0..count)` on up to `threads` OS threads (0 = all cores). Output order is by index.
pub(crate) fn par_map<T: Send, F: Fn(usize) -> T + Sync>(count: usize, threads: usize, f: F) -> Vec<T> {
    let avail = std::thread::available_parallelism().map(|v| v.get()).unwrap_or(1);
    let nthreads = if threads == 0 { avail } else { threads }.min(count).max(1);
    let next = AtomicUsize::new(0);
    let parts: Vec<Vec<(usize, T)>> = std::thread::scope(|sc| {
        let handles: Vec<_> = (0..nthreads)
            .map(|_| {
                sc.spawn(|| {
                    let mut v = Vec::new();
                    loop {
                        let i = next.fetch_add(1, Ordering::Relaxed);
                        if i >= count {
                            break;
                        }
                        v.push((i, f(i)));
                    }
                    v
                })
            })
            .collect();
        handles.into_iter().map(|h| h.join().expect("worker thread panicked")).collect()
    });
    let mut flat: Vec<(usize, T)> = parts.into_iter().flatten().collect();
    flat.sort_by_key(|p| p.0);
    flat.into_iter().map(|p| p.1).collect()
}

pub(crate) fn finish(
    model: &Qubo,
    runs: Vec<RunOut>,
    method: &'static str,
    seconds: f64,
) -> Solution {
    let restarts = runs.len() as u32;
    let energies: Vec<f64> = runs.iter().map(|r| model.energy(&r.x)).collect();
    let mut best = 0usize;
    for (i, &e) in energies.iter().enumerate() {
        if e < energies[best] {
            best = i;
        }
    }
    let tol = 1e-9 * energies[best].abs().max(1.0);
    let hits = energies.iter().filter(|&&e| (e - energies[best]).abs() <= tol).count() as u32;
    let proposals = runs.iter().map(|r| r.proposals).sum();
    Solution {
        x: runs[best].x.clone(),
        energy: energies[best],
        certificate: Certificate::Heuristic,
        method,
        restarts,
        restarts_hitting_best: hits,
        restart_energies: energies,
        proposals,
        seconds,
    }
}

/// First-improvement greedy 1-flip descent to a local optimum. Returns number of flips made.
pub(crate) fn descend(model: &Qubo, x: &mut [u8]) -> u64 {
    let n = model.n();
    let mut field = model.local_fields(x);
    let mut flips = 0u64;
    loop {
        let mut improved = false;
        for i in 0..n {
            let delta = if x[i] == 0 { field[i] } else { -field[i] };
            if delta < -1e-12 {
                let d = if x[i] == 0 { 1.0 } else { -1.0 };
                x[i] ^= 1;
                let (nb, ws) = model.neighbors(i);
                for (&j, &wv) in nb.iter().zip(ws) {
                    field[j as usize] += d * wv;
                }
                flips += 1;
                improved = true;
            }
        }
        if !improved {
            return flips;
        }
    }
}
