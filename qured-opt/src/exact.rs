use crate::{Certificate, Qubo, Solution};
use std::time::Instant;

/// Exhaustive Gray-code enumeration. Proven optimum; limited to n <= 30.
pub fn solve_exact(model: &Qubo) -> Result<Solution, String> {
    let n = model.n();
    if n > 30 {
        return Err(format!("exact solver supports n <= 30 (got {})", n));
    }
    let start = Instant::now();
    let mut x = vec![0u8; n];
    let mut field = model.local_fields(&x);
    let mut e = model.offset();
    let mut best_e = e;
    let mut best_x = x.clone();
    let total: u64 = 1u64 << n;
    for g in 1..total {
        let k = g.trailing_zeros() as usize;
        let delta = if x[k] == 0 { field[k] } else { -field[k] };
        let d = if x[k] == 0 { 1.0 } else { -1.0 };
        x[k] ^= 1;
        e += delta;
        let (nb, ws) = model.neighbors(k);
        for (&j, &wv) in nb.iter().zip(ws) {
            field[j as usize] += d * wv;
        }
        if e < best_e - 1e-12 {
            best_e = e;
            best_x.copy_from_slice(&x);
        }
    }
    let energy = model.energy(&best_x);
    Ok(Solution {
        x: best_x,
        energy,
        certificate: Certificate::Exact,
        method: "exact_gray_code",
        restarts: 1,
        restarts_hitting_best: 1,
        restart_energies: vec![energy],
        proposals: total,
        seconds: start.elapsed().as_secs_f64(),
    })
}
