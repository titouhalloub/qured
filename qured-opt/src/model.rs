//! QUBO model: minimize E(x) = offset + sum_i h_i x_i + sum_{i<j} J_ij x_i x_j, x in {0,1}^n.
//!
//! Input triplets follow the x^T Q x convention: every `(i, j, v)` contributes `v * x_i * x_j`,
//! so `(i, j, v)` and `(j, i, v)` together give a coupling of `2v`. Diagonal terms are linear
//! (x_i^2 = x_i). Duplicate triplets are summed.

#[derive(Clone, Debug)]
pub struct Qubo {
    n: usize,
    h: Vec<f64>,
    start: Vec<usize>,
    nbr: Vec<u32>,
    w: Vec<f64>,
    offset: f64,
}

impl Qubo {
    pub fn from_triplets(n: usize, triplets: &[(usize, usize, f64)]) -> Result<Self, String> {
        if n == 0 {
            return Err("QUBO must have at least one variable".into());
        }
        if n > u32::MAX as usize {
            return Err("too many variables".into());
        }
        let mut h = vec![0.0f64; n];
        let mut pairs: Vec<(u32, u32, f64)> = Vec::with_capacity(triplets.len());
        for &(i, j, v) in triplets {
            if i >= n || j >= n {
                return Err(format!("index ({}, {}) out of range for n = {}", i, j, n));
            }
            if !v.is_finite() {
                return Err(format!("non-finite coefficient at ({}, {})", i, j));
            }
            if i == j {
                h[i] += v;
            } else {
                let (a, b) = if i < j { (i, j) } else { (j, i) };
                pairs.push((a as u32, b as u32, v));
            }
        }
        pairs.sort_by(|p, q| (p.0, p.1).cmp(&(q.0, q.1)));
        let mut merged: Vec<(u32, u32, f64)> = Vec::with_capacity(pairs.len());
        for (a, b, v) in pairs {
            match merged.last_mut() {
                Some(last) if last.0 == a && last.1 == b => last.2 += v,
                _ => merged.push((a, b, v)),
            }
        }
        merged.retain(|p| p.2 != 0.0);

        let mut deg = vec![0usize; n];
        for &(a, b, _) in &merged {
            deg[a as usize] += 1;
            deg[b as usize] += 1;
        }
        let mut start = vec![0usize; n + 1];
        for i in 0..n {
            start[i + 1] = start[i] + deg[i];
        }
        let mut fill = start.clone();
        let mut nbr = vec![0u32; start[n]];
        let mut w = vec![0.0f64; start[n]];
        for &(a, b, v) in &merged {
            let (a, b) = (a as usize, b as usize);
            nbr[fill[a]] = b as u32;
            w[fill[a]] = v;
            fill[a] += 1;
            nbr[fill[b]] = a as u32;
            w[fill[b]] = v;
            fill[b] += 1;
        }
        Ok(Qubo { n, h, start, nbr, w, offset: 0.0 })
    }

    pub fn from_dense(q: &[Vec<f64>]) -> Result<Self, String> {
        let n = q.len();
        let mut t = Vec::new();
        for (i, row) in q.iter().enumerate() {
            if row.len() != n {
                return Err("dense matrix must be square".into());
            }
            for (j, &v) in row.iter().enumerate() {
                if v != 0.0 {
                    t.push((i, j, v));
                }
            }
        }
        Qubo::from_triplets(n, &t)
    }

    /// Max-Cut as a QUBO: minimizing E maximizes the cut weight (E = -cut).
    pub fn max_cut(n: usize, edges: &[(usize, usize, f64)]) -> Result<Self, String> {
        let mut t = Vec::with_capacity(edges.len() * 3);
        for &(i, j, wgt) in edges {
            if i == j {
                return Err("self-loops are not allowed in max-cut".into());
            }
            t.push((i, i, -wgt));
            t.push((j, j, -wgt));
            t.push((i, j, 2.0 * wgt));
        }
        Qubo::from_triplets(n, &t)
    }

    pub fn set_offset(&mut self, offset: f64) {
        self.offset = offset;
    }
    pub fn offset(&self) -> f64 {
        self.offset
    }
    pub fn n(&self) -> usize {
        self.n
    }
    /// Number of undirected couplings (i < j) with non-zero weight.
    pub fn num_couplings(&self) -> usize {
        self.nbr.len() / 2
    }
    pub fn linear(&self) -> &[f64] {
        &self.h
    }
    #[inline]
    pub fn neighbors(&self, i: usize) -> (&[u32], &[f64]) {
        let (s, e) = (self.start[i], self.start[i + 1]);
        (&self.nbr[s..e], &self.w[s..e])
    }

    pub fn energy(&self, x: &[u8]) -> f64 {
        assert_eq!(x.len(), self.n, "state length mismatch");
        let mut e = self.offset;
        for i in 0..self.n {
            if x[i] != 0 {
                e += self.h[i];
                let (nb, ws) = self.neighbors(i);
                for (&j, &wv) in nb.iter().zip(ws) {
                    if (j as usize) > i && x[j as usize] != 0 {
                        e += wv;
                    }
                }
            }
        }
        e
    }

    /// field_i = h_i + sum_j J_ij x_j ; flipping i changes E by (1 - 2 x_i) * field_i.
    pub fn local_fields(&self, x: &[u8]) -> Vec<f64> {
        let mut f = self.h.clone();
        for i in 0..self.n {
            if x[i] != 0 {
                let (nb, ws) = self.neighbors(i);
                for (&j, &wv) in nb.iter().zip(ws) {
                    f[j as usize] += wv;
                }
            }
        }
        f
    }

    /// Automatic (hot, cold) annealing temperatures, computed in the equivalent Ising form
    /// (s = 2x - 1) so that they are comparable with D-Wave's `neal` defaults.
    /// hot accepts the largest possible uphill move with p = 0.5; cold accepts the smallest
    /// coefficient-sized move with p = 0.01 (never colder than 1e-9 * hot).
    pub fn temperature_range(&self) -> (f64, f64) {
        let mut max_delta = 0.0f64;
        let mut coeffs: Vec<f64> = Vec::new();
        let mut scale = 0.0f64;
        for i in 0..self.n {
            let (_, ws) = self.neighbors(i);
            let mut hp = self.h[i] / 2.0;
            let mut sum_j = 0.0;
            for &wv in ws {
                hp += wv / 4.0;
                sum_j += wv.abs() / 4.0;
                coeffs.push(wv.abs() / 4.0);
                scale = scale.max(wv.abs());
            }
            scale = scale.max(self.h[i].abs());
            coeffs.push(hp.abs());
            max_delta = max_delta.max(2.0 * (hp.abs() + sum_j));
        }
        // ignore floating-point noise left by exact cancellations (e.g. max-cut linear terms)
        let floor = 1e-12 * scale.max(1.0);
        let min_scale = coeffs.into_iter().filter(|&c| c > floor).fold(f64::INFINITY, f64::min);
        if max_delta == 0.0 || !min_scale.is_finite() {
            return (1.0, 0.01);
        }
        let hot = max_delta / std::f64::consts::LN_2;
        let cold = (2.0 * min_scale / 100f64.ln()).max(hot * 1e-9);
        (hot, cold.min(hot))
    }
}
