use crate::rng::{derive_seed, Rng};
use crate::{finish, par_map, Qubo, RunOut, Solution};
use std::time::Instant;

#[derive(Clone, Debug)]
pub struct TabuParams {
    /// Moves per restart.
    pub iterations: u64,
    pub restarts: u32,
    /// Minimum tabu tenure; `None` = 5 + n/100.
    pub tenure_min: Option<u32>,
    /// Random extra tenure in [0, span]; `None` = 10 + n/50.
    pub tenure_span: Option<u32>,
    pub seed: u64,
    pub threads: usize,
}

impl Default for TabuParams {
    fn default() -> Self {
        TabuParams { iterations: 20_000, restarts: 16, tenure_min: None, tenure_span: None, seed: 0, threads: 0 }
    }
}

fn tabu_run(model: &Qubo, iters: u64, tmin: u64, tspan: u64, rng: &mut Rng) -> RunOut {
    let n = model.n();
    let mut x: Vec<u8> = (0..n).map(|_| rng.next_bit()).collect();
    let field = model.local_fields(&x);
    let mut delta: Vec<f64> = (0..n).map(|i| if x[i] == 0 { field[i] } else { -field[i] }).collect();
    let mut e = model.energy(&x);
    let mut tabu_until = vec![0u64; n];
    let mut best_x = x.clone();
    let mut best_e = e;
    let mut moves = 0u64;
    for it in 1..=iters {
        let mut pick = usize::MAX;
        let mut pick_d = f64::INFINITY;
        let mut ties = 0u64;
        for i in 0..n {
            let allowed = tabu_until[i] < it || e + delta[i] < best_e - 1e-12;
            if !allowed {
                continue;
            }
            if delta[i] < pick_d - 1e-12 {
                pick = i;
                pick_d = delta[i];
                ties = 1;
            } else if (delta[i] - pick_d).abs() <= 1e-12 {
                ties += 1;
                if rng.below(ties) == 0 {
                    pick = i;
                }
            }
        }
        if pick == usize::MAX {
            pick = rng.below(n as u64) as usize;
        }
        let dk = delta[pick];
        let d = if x[pick] == 0 { 1.0 } else { -1.0 };
        x[pick] ^= 1;
        e += dk;
        delta[pick] = -dk;
        let (nb, ws) = model.neighbors(pick);
        for (&j, &wv) in nb.iter().zip(ws) {
            let j = j as usize;
            delta[j] += (1.0 - 2.0 * x[j] as f64) * d * wv;
        }
        tabu_until[pick] = it + tmin + rng.below(tspan + 1);
        moves += 1;
        if e < best_e - 1e-12 {
            best_e = e;
            best_x.copy_from_slice(&x);
        }
    }
    RunOut { x: best_x, proposals: moves }
}

pub fn solve_tabu(model: &Qubo, p: &TabuParams) -> Result<Solution, String> {
    if p.iterations == 0 || p.restarts == 0 {
        return Err("iterations and restarts must be >= 1".into());
    }
    let n = model.n();
    let cap = (n.saturating_sub(1)) as u64;
    let tmin = (p.tenure_min.map(|v| v as u64).unwrap_or(5 + n as u64 / 100)).min(cap);
    let tspan = (p.tenure_span.map(|v| v as u64).unwrap_or(10 + n as u64 / 50)).min(cap.saturating_sub(tmin));
    let start = Instant::now();
    let runs = par_map(p.restarts as usize, p.threads, |r| {
        let mut rng = Rng::new(derive_seed(p.seed, r as u64));
        tabu_run(model, p.iterations, tmin, tspan, &mut rng)
    });
    Ok(finish(model, runs, "tabu_search", start.elapsed().as_secs_f64()))
}
