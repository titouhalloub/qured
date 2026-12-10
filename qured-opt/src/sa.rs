use crate::rng::{derive_seed, Rng};
use crate::{descend, finish, par_map, Qubo, RunOut, Solution};
use std::time::Instant;

#[derive(Clone, Debug)]
pub struct SaParams {
    /// Sweeps per restart (one sweep = one proposal per variable).
    pub sweeps: u32,
    pub restarts: u32,
    /// Starting temperature; `None` = automatic from the model.
    pub t_start: Option<f64>,
    /// Final temperature; `None` = automatic from the model.
    pub t_end: Option<f64>,
    pub seed: u64,
    /// Worker threads; 0 = all available cores.
    pub threads: usize,
}

impl Default for SaParams {
    fn default() -> Self {
        SaParams { sweeps: 1000, restarts: 16, t_start: None, t_end: None, seed: 0, threads: 0 }
    }
}

impl SaParams {
    /// Map the legacy `(max_iterations, initial_temp, cooling_rate)` interface onto this solver.
    /// `max_iterations` is interpreted as sweeps. A geometric schedule runs from `initial_temp`
    /// to an automatic final temperature, so `cooling_rate` is accepted but not used.
    pub fn from_legacy(max_iterations: u32, initial_temp: f64, _cooling_rate: f64, seed: u64) -> Self {
        SaParams {
            sweeps: max_iterations.max(1),
            restarts: 8,
            t_start: if initial_temp.is_finite() && initial_temp > 0.0 { Some(initial_temp) } else { None },
            t_end: None,
            seed,
            threads: 0,
        }
    }
}

fn sa_run(model: &Qubo, sweeps: u32, t0: f64, t1: f64, rng: &mut Rng) -> RunOut {
    let n = model.n();
    let mut x: Vec<u8> = (0..n).map(|_| rng.next_bit()).collect();
    let mut field = model.local_fields(&x);
    let mut e = model.energy(&x);
    let steps = sweeps.max(2) as f64 - 1.0;
    let ratio = (t1 / t0).powf(1.0 / steps);
    let mut t = t0;
    let mut best_x = x.clone();
    let mut best_e = e;
    let mut proposals = 0u64;
    // Random visiting order each sweep. A fixed sequential order lets zero-cost "defects"
    // (e.g. domain walls on a ring) march in lockstep and never annihilate.
    let mut order: Vec<u32> = (0..n as u32).collect();
    for _ in 0..sweeps {
        for k in (1..n).rev() {
            let j = rng.below(k as u64 + 1) as usize;
            order.swap(k, j);
        }
        for &iu in &order {
            let i = iu as usize;
            let delta = if x[i] == 0 { field[i] } else { -field[i] };
            let accept = delta <= 0.0 || (delta < 40.0 * t && rng.next_f64() < (-delta / t).exp());
            if accept {
                let d = if x[i] == 0 { 1.0 } else { -1.0 };
                x[i] ^= 1;
                e += delta;
                let (nb, ws) = model.neighbors(i);
                for (&j, &wv) in nb.iter().zip(ws) {
                    field[j as usize] += d * wv;
                }
            }
        }
        proposals += n as u64;
        if e < best_e - 1e-12 {
            best_e = e;
            best_x.copy_from_slice(&x);
        }
        t *= ratio;
    }
    proposals += descend(model, &mut best_x);
    RunOut { x: best_x, proposals }
}

pub fn solve_sa(model: &Qubo, p: &SaParams) -> Result<Solution, String> {
    if p.sweeps == 0 || p.restarts == 0 {
        return Err("sweeps and restarts must be >= 1".into());
    }
    let (auto_hot, auto_cold) = model.temperature_range();
    let t0 = p.t_start.unwrap_or(auto_hot);
    let t1 = p.t_end.unwrap_or(auto_cold).min(t0);
    if !(t0 > 0.0 && t1 > 0.0 && t0.is_finite() && t1.is_finite()) {
        return Err("temperatures must be positive and finite".into());
    }
    let start = Instant::now();
    let runs = par_map(p.restarts as usize, p.threads, |r| {
        let mut rng = Rng::new(derive_seed(p.seed, r as u64));
        sa_run(model, p.sweeps, t0, t1, &mut rng)
    });
    Ok(finish(model, runs, "simulated_annealing", start.elapsed().as_secs_f64()))
}
