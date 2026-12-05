//! Dense statevector simulator for large circuits (up to ~30 qubits).
//!
//! Uses a contiguous `Vec<Complex>` array for amplitudes — the standard
//! approach used by Qiskit Aer and other production simulators.
//!
//! For 28 qubits: 2^28 × 16 bytes = 4.0 GB.

use pyo3::prelude::*;
use pyo3::types::PyDict;
use regex::Regex;

use crate::complex::Complex;

/// Dense quantum state: amplitudes stored contiguously in a Vec.
pub struct DenseState {
    pub num_qubits: usize,
    pub amplitudes: Vec<Complex>,
}

impl DenseState {
    /// Create a new state in |0...0>.
    pub fn new(num_qubits: usize) -> Self {
        let size = 1usize << num_qubits;
        let mut amplitudes = Vec::with_capacity(size);
        amplitudes.push(Complex::new(1.0, 0.0));
        amplitudes.resize(size, Complex::zero());
        DenseState { num_qubits, amplitudes }
    }

    /// Apply a Pauli-X gate: swap |0> and |1> amplitude pairs.
    #[inline]
    pub fn apply_x(&mut self, qubit: usize) {
        let stride = 1usize << qubit;
        let block = stride << 1;
        for base in (0..self.amplitudes.len()).step_by(block) {
            for i in 0..stride {
                let a_idx = base + i;
                let b_idx = a_idx + stride;
                self.amplitudes.swap(a_idx, b_idx);
            }
        }
    }

    /// Apply a Hadamard gate: (|0> + |1>)/√2, (|0> - |1>)/√2.
    #[inline]
    pub fn apply_h(&mut self, qubit: usize) {
        let stride = 1usize << qubit;
        let block = stride << 1;
        let inv_sqrt2 = 1.0 / 2.0f64.sqrt();
        for base in (0..self.amplitudes.len()).step_by(block) {
            for i in 0..stride {
                let a_idx = base + i;
                let b_idx = a_idx + stride;
                let a = self.amplitudes[a_idx];
                let b = self.amplitudes[b_idx];
                // |0> -> (|0> + |1>)/√2 ; |1> -> (|0> - |1>)/√2
                self.amplitudes[a_idx] = Complex::new(
                    (a.re + b.re) * inv_sqrt2,
                    (a.im + b.im) * inv_sqrt2,
                );
                self.amplitudes[b_idx] = Complex::new(
                    (a.re - b.re) * inv_sqrt2,
                    (a.im - b.im) * inv_sqrt2,
                );
            }
        }
    }

    /// Apply an SX gate: sqrt(X) = (1/2)[[1+i, 1-i], [1-i, 1+i]].
    #[inline]
    pub fn apply_sx(&mut self, qubit: usize) {
        let stride = 1usize << qubit;
        let block = stride << 1;
        let half = 0.5;
        // sx matrix elements:
        // m00 = (1+i)/2, m01 = (1-i)/2
        // m10 = (1-i)/2, m11 = (1+i)/2
        for base in (0..self.amplitudes.len()).step_by(block) {
            for i in 0..stride {
                let a_idx = base + i;
                let b_idx = a_idx + stride;
                let a = self.amplitudes[a_idx];
                let b = self.amplitudes[b_idx];
                // out0 = m00*a + m01*b = ((1+i)a + (1-i)b)/2
                // out1 = m10*a + m11*b = ((1-i)a + (1+i)b)/2
                let ar = a.re;
                let ai = a.im;
                let br = b.re;
                let bi = b.im;
                // (1+i)a = (ar - ai) + (ar + ai)i
                let t1_re = ar - ai;
                let t1_im = ar + ai;
                // (1-i)b = (br + bi) + (bi - br)i
                let t2_re = br + bi;
                let t2_im = bi - br;
                self.amplitudes[a_idx] = Complex::new(
                    (t1_re + t2_re) * half,
                    (t1_im + t2_im) * half,
                );
                // (1-i)a = (ar + ai) + (ai - ar)i
                let t3_re = ar + ai;
                let t3_im = ai - ar;
                // (1+i)b = (br - bi) + (br + bi)i
                let t4_re = br - bi;
                let t4_im = br + bi;
                self.amplitudes[b_idx] = Complex::new(
                    (t3_re + t4_re) * half,
                    (t3_im + t4_im) * half,
                );
            }
        }
    }

    /// Apply an RZ gate: phase e^{-iθ/2} on |0>, e^{iθ/2} on |1>.
    #[inline]
    pub fn apply_rz(&mut self, qubit: usize, angle: f64) {
        let half_angle = angle / 2.0;
        let phase0 = Complex::from_polar(1.0, -half_angle);
        let phase1 = Complex::from_polar(1.0, half_angle);
        let stride = 1usize << qubit;
        let block = stride << 1;
        for base in (0..self.amplitudes.len()).step_by(block) {
            for i in 0..stride {
                let a_idx = base + i;
                let b_idx = a_idx + stride;
                self.amplitudes[a_idx] *= phase0;
                self.amplitudes[b_idx] *= phase1;
            }
        }
    }

    /// Apply an RY gate: rotation around Y axis.
    #[inline]
    pub fn apply_ry(&mut self, qubit: usize, angle: f64) {
        let c = (angle / 2.0).cos();
        let s = (angle / 2.0).sin();
        let stride = 1usize << qubit;
        let block = stride << 1;
        for base in (0..self.amplitudes.len()).step_by(block) {
            for i in 0..stride {
                let a_idx = base + i;
                let b_idx = a_idx + stride;
                let a = self.amplitudes[a_idx];
                let b = self.amplitudes[b_idx];
                // |0> -> c|0> + s|1>, |1> -> -s|0> + c|1>
                self.amplitudes[a_idx] = Complex::new(a.re * c - b.re * s, a.im * c - b.im * s);
                self.amplitudes[b_idx] = Complex::new(a.re * s + b.re * c, a.im * s + b.im * c);
            }
        }
    }

    /// Apply an RX gate: rotation around X axis.
    #[inline]
    pub fn apply_rx(&mut self, qubit: usize, angle: f64) {
        let c = (angle / 2.0).cos();
        let s = (angle / 2.0).sin();
        let stride = 1usize << qubit;
        let block = stride << 1;
        for base in (0..self.amplitudes.len()).step_by(block) {
            for i in 0..stride {
                let a_idx = base + i;
                let b_idx = a_idx + stride;
                let a = self.amplitudes[a_idx];
                let b = self.amplitudes[b_idx];
                // |0> -> c|0> - i*s|1>, |1> -> -i*s|0> + c|1>
                self.amplitudes[a_idx] = Complex::new(a.re * c + b.im * s, a.im * c - b.re * s);
                self.amplitudes[b_idx] = Complex::new(b.re * c + a.im * s, b.im * c - a.re * s);
            }
        }
    }

    /// Apply a general U3(θ, φ, λ) gate.
    #[inline]
    pub fn apply_u3(&mut self, qubit: usize, theta: f64, phi: f64, lambda: f64) {
        let c = (theta / 2.0).cos();
        let s = (theta / 2.0).sin();
        let e_i_phi = Complex::from_polar(1.0, phi);
        let e_i_lambda = Complex::from_polar(1.0, lambda);
        let e_i_phi_plus_lambda = Complex::from_polar(1.0, phi + lambda);

        let m00 = Complex::new(c, 0.0);
        let m01 = -e_i_lambda * s;
        let m10 = e_i_phi * s;
        let m11 = e_i_phi_plus_lambda * c;

        let stride = 1usize << qubit;
        let block = stride << 1;
        for base in (0..self.amplitudes.len()).step_by(block) {
            for i in 0..stride {
                let a_idx = base + i;
                let b_idx = a_idx + stride;
                let a = self.amplitudes[a_idx];
                let b = self.amplitudes[b_idx];
                self.amplitudes[a_idx] = a * m00 + b * m01;
                self.amplitudes[b_idx] = a * m10 + b * m11;
            }
        }
    }

    /// Apply a CZ gate: flip phase where both control and target are |1>.
    #[inline]
    pub fn apply_cz(&mut self, control: usize, target: usize) {
        let mask = (1usize << control) | (1usize << target);
        for state in 0..self.amplitudes.len() {
            if (state & mask) == mask {
                self.amplitudes[state] = -self.amplitudes[state];
            }
        }
    }

    /// Apply a CNOT gate.
    #[inline]
    pub fn apply_cnot(&mut self, control: usize, target: usize) {
        let c_stride = 1usize << control;
        let t_stride = 1usize << target;
        let block_size = 1usize << (control.max(target) + 1);
        let inner_block = if control < target { t_stride } else { c_stride };

        for base in (0..self.amplitudes.len()).step_by(block_size) {
            for i in (0..block_size).step_by(inner_block * 2) {
                for j in 0..inner_block {
                    // indices with control bit set
                    let idx_with_c = base + i + j + c_stride;
                    let idx_target = idx_with_c ^ t_stride;
                    if idx_with_c != idx_target {
                        self.amplitudes.swap(idx_with_c, idx_target);
                    }
                }
            }
        }
    }

    /// Apply a SWAP gate (3 CNOTs or direct swap).
    #[inline]
    pub fn apply_swap(&mut self, q1: usize, q2: usize) {
        let s1 = 1usize << q1;
        let s2 = 1usize << q2;
        for state in 0..self.amplitudes.len() {
            let b1 = (state & s1) != 0;
            let b2 = (state & s2) != 0;
            if b1 != b2 {
                let swapped = state ^ s1 ^ s2;
                self.amplitudes.swap(state, swapped);
            }
        }
    }

    /// Get probability of a specific bitstring.
    pub fn probability(&self, bitstring: u64) -> f64 {
        self.amplitudes[bitstring as usize].magnitude_squared()
    }

    /// Get the top N states by probability.
    pub fn top_states(&self, n: usize) -> Vec<(u64, f64)> {
        let mut indexed: Vec<(u64, f64)> = self.amplitudes
            .iter()
            .enumerate()
            .map(|(idx, amp)| (idx as u64, amp.magnitude_squared()))
            .collect();
        indexed.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
        indexed.truncate(n);
        indexed
    }
}

/// Compute the exact per-qubit <Z_k> expectations from a dense-simulated state.
/// <Z_k> = P(measure qubit k = 1) - P(measure qubit k = 0), summed over all 2^n
/// basis states. This is O(2^n) and is the correct validation target for PPS.
pub fn compute_dense_zk(py: Python, qasm_code: String) -> PyResult<PyObject> {
    let (num_qubits, ops) = parse_dense_qasm(&qasm_code)?;
    if num_qubits > 30 {
        return Err(pyo3::exceptions::PyValueError::new_err(
            format!("Dense simulation limited to 30 qubits (requested {}). 2^30 * 16B = 16GB", num_qubits)
        ));
    }

    let mut state = DenseState::new(num_qubits);
    for op in &ops {
        state.apply_gate(op);
    }

    // Accumulate <Z_k> = sum_s |<s|psi>|^2 * (-1)^{bit_k(s)}
    // = sum over states where bit_k=1 of |amp|^2 minus where bit_k=0 of |amp|^2
    let mut zk = vec![0.0f64; num_qubits];
    for (idx, amp) in state.amplitudes.iter().enumerate() {
        let prob = amp.magnitude_squared();
        let mut s = idx;
        for k in 0..num_qubits {
            if (s & 1) == 1 {
                zk[k] += prob;  // bit_k = 1 contributes +
            } else {
                zk[k] -= prob;  // bit_k = 0 contributes -
            }
            s >>= 1;
        }
    }

    let results = PyDict::new_bound(py);
    let zk_list = zk.into_iter().map(|v| v.to_object(py)).collect::<Vec<_>>();
    let py_list = pyo3::types::PyList::new_bound(py, zk_list);
    results.set_item("num_qubits", num_qubits)?;
    results.set_item("zk", py_list)?;
    Ok(results.into())
}

/// Run a dense simulation of a QASM circuit.
/// Returns a dict with state_info, max_probability, and states list.
pub fn run_dense_simulation(py: Python, qasm_code: String, max_results: Option<usize>) -> PyResult<PyObject> {
    let (num_qubits, ops) = parse_dense_qasm(&qasm_code)?;

    // Reject if too large (> 2^30 states = 16 GB)
    if num_qubits > 30 {
        return Err(pyo3::exceptions::PyValueError::new_err(
            format!("Dense simulation limited to 30 qubits (requested {}). 2^30 * 16B = 16GB", num_qubits)
        ));
    }

    let mut state = DenseState::new(num_qubits);

    for op in &ops {
        state.apply_gate(op);
    }

    let n_top = max_results.unwrap_or(10);
    let top = state.top_states(n_top);

    let results = PyDict::new_bound(py);
    let state_info = PyDict::new_bound(py);
    state_info.set_item("num_qubits", num_qubits)?;
    state_info.set_item("num_states", 1usize << num_qubits)?;
    results.set_item("state_info", state_info)?;
    results.set_item("max_probability", top.first().map(|(_, p)| *p).unwrap_or(0.0))?;

    let states_list = top.into_iter().map(|(idx, prob)| (idx, prob).to_object(py)).collect::<Vec<_>>();
    let py_list = pyo3::types::PyList::new_bound(py, states_list);
    results.set_item("states", py_list)?;

    Ok(results.into())
}

/// Gate operation for dense simulation.
#[derive(Debug, Clone)]
pub enum DenseOp {
    X { qubit: usize },
    H { qubit: usize },
    SX { qubit: usize },
    RZ { qubit: usize, angle: f64 },
    RY { qubit: usize, angle: f64 },
    RX { qubit: usize, angle: f64 },
    U3 { qubit: usize, theta: f64, phi: f64, lambda: f64 },
    CZ { control: usize, target: usize },
    CNOT { control: usize, target: usize },
    SWAP { q1: usize, q2: usize },
}

impl DenseState {
    pub fn apply_gate(&mut self, op: &DenseOp) {
        match op {
            DenseOp::X { qubit } => self.apply_x(*qubit),
            DenseOp::H { qubit } => self.apply_h(*qubit),
            DenseOp::SX { qubit } => self.apply_sx(*qubit),
            DenseOp::RZ { qubit, angle } => self.apply_rz(*qubit, *angle),
            DenseOp::RY { qubit, angle } => self.apply_ry(*qubit, *angle),
            DenseOp::RX { qubit, angle } => self.apply_rx(*qubit, *angle),
            DenseOp::U3 { qubit, theta, phi, lambda } => self.apply_u3(*qubit, *theta, *phi, *lambda),
            DenseOp::CZ { control, target } => self.apply_cz(*control, *target),
            DenseOp::CNOT { control, target } => self.apply_cnot(*control, *target),
            DenseOp::SWAP { q1, q2 } => self.apply_swap(*q1, *q2),
        }
    }
}

/// Parse QASM gates for dense simulation.
fn parse_dense_qasm(qasm_content: &str) -> PyResult<(usize, Vec<DenseOp>)> {
    let mut n_qubits: usize = 0;
    let mut max_qubit_found: i32 = -1;
    let mut ops = Vec::new();

    let qreg_re = Regex::new(r"qreg\s+q\[(\d+)\];").unwrap();
    let gate1_re = Regex::new(r"^(?P<name>[a-z]+)(?:\((?P<params>[^)]+)\))?\s+q\[(?P<q1>\d+)\];").unwrap();
    let gate2_re = Regex::new(r"^(?P<name>[a-z]+)\s+q\[(?P<q1>\d+)\],q\[(?P<q2>\d+)\];").unwrap();
    let gate2_param_re = Regex::new(r"^(?P<name>[a-z]+)\((?P<params>[^)]+)\)\s+q\[(?P<q1>\d+)\],q\[(?P<q2>\d+)\];").unwrap();
    let u3_re = Regex::new(r"^u\((?P<p1>[^,]+),(?P<p2>[^,]+),(?P<p3>[^)]+)\)\s+q\[(?P<q1>\d+)\];").unwrap();

    let parse_angle = |s: &str| -> Result<f64, String> {
        let expr = s.trim().to_lowercase().replace("pi", &std::f64::consts::PI.to_string());
        meval::eval_str(&expr).map_err(|e| format!("Invalid angle: '{}', error: {}", s, e))
    };

    for line in qasm_content.lines() {
        let trimmed = line.trim().to_lowercase();
        if trimmed.is_empty() || trimmed.starts_with("openqasm") || trimmed.starts_with("include") {
            continue;
        }

        if let Some(caps) = qreg_re.captures(&trimmed) {
            n_qubits = caps[1].parse().unwrap_or(0);
            continue;
        }

        // u3 gate
        if let Some(caps) = u3_re.captures(&trimmed) {
            let theta = parse_angle(&caps["p1"]).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
            let phi = parse_angle(&caps["p2"]).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
            let lambda = parse_angle(&caps["p3"]).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
            let q1 = caps["q1"].parse::<usize>().map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
            max_qubit_found = max_qubit_found.max(q1 as i32);
            ops.push(DenseOp::U3 { qubit: q1, theta, phi, lambda });
            continue;
        }

        // 2-qubit param gates (rzz etc - treat as CZ for now, or apply as RZZ)
        if let Some(caps) = gate2_param_re.captures(&trimmed) {
            let name = &caps["name"];
            let q1 = caps["q1"].parse::<usize>().map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
            let q2 = caps["q2"].parse::<usize>().map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
            max_qubit_found = max_qubit_found.max(q1 as i32).max(q2 as i32);
            if name == "rzz" {
                let angle = parse_angle(&caps["params"]).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
                // RZZ = exp(-i*θ/2 * Z⊗Z) = diag(e^{-iθ/2}, e^{iθ/2}, e^{iθ/2}, e^{-iθ/2})
                ops.push(DenseOp::U3 { qubit: q1, theta: 0.0, phi: 0.0, lambda: -angle / 2.0 });
                ops.push(DenseOp::CNOT { control: q1, target: q2 });
                ops.push(DenseOp::U3 { qubit: q2, theta: 0.0, phi: 0.0, lambda: angle });
                ops.push(DenseOp::CNOT { control: q1, target: q2 });
                ops.push(DenseOp::U3 { qubit: q1, theta: 0.0, phi: 0.0, lambda: -angle / 2.0 });
            }
            continue;
        }

        // 2-qubit gates without params: cx, cz, swap
        if let Some(caps) = gate2_re.captures(&trimmed) {
            let name = &caps["name"];
            let q1 = caps["q1"].parse::<usize>().map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
            let q2 = caps["q2"].parse::<usize>().map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
            max_qubit_found = max_qubit_found.max(q1 as i32).max(q2 as i32);
            match name {
                "cx" | "cnot" => ops.push(DenseOp::CNOT { control: q1, target: q2 }),
                "cz" => ops.push(DenseOp::CZ { control: q1, target: q2 }),
                "swap" => ops.push(DenseOp::SWAP { q1, q2 }),
                _ => return Err(pyo3::exceptions::PyValueError::new_err(format!("Unsupported 2-qubit gate: {}", name))),
            }
            continue;
        }

        // 1-qubit gates
        if let Some(caps) = gate1_re.captures(&trimmed) {
            let name = &caps["name"];
            let q1 = caps["q1"].parse::<usize>().map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
            max_qubit_found = max_qubit_found.max(q1 as i32);

            match name {
                "x" => ops.push(DenseOp::X { qubit: q1 }),
                "h" => ops.push(DenseOp::H { qubit: q1 }),
                "sx" => ops.push(DenseOp::SX { qubit: q1 }),
                "s" => ops.push(DenseOp::U3 { qubit: q1, theta: 0.0, phi: 0.0, lambda: std::f64::consts::FRAC_PI_2 }),
                "sdg" => ops.push(DenseOp::U3 { qubit: q1, theta: 0.0, phi: 0.0, lambda: -std::f64::consts::FRAC_PI_2 }),
                "t" => ops.push(DenseOp::U3 { qubit: q1, theta: 0.0, phi: 0.0, lambda: std::f64::consts::FRAC_PI_4 }),
                "tdg" => ops.push(DenseOp::U3 { qubit: q1, theta: 0.0, phi: 0.0, lambda: -std::f64::consts::FRAC_PI_4 }),
                "z" => ops.push(DenseOp::U3 { qubit: q1, theta: 0.0, phi: 0.0, lambda: std::f64::consts::PI }),
                "rz" | "ry" | "rx" => {
                    if let Some(params_match) = caps.name("params") {
                        let angle = parse_angle(params_match.as_str()).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
                        match name {
                            "rz" => ops.push(DenseOp::RZ { qubit: q1, angle }),
                            "ry" => ops.push(DenseOp::RY { qubit: q1, angle }),
                            "rx" => ops.push(DenseOp::RX { qubit: q1, angle }),
                            _ => unreachable!(),
                        }
                    } else {
                        return Err(pyo3::exceptions::PyValueError::new_err(format!("Missing params for {} gate", name)));
                    }
                },
                _ => return Err(pyo3::exceptions::PyValueError::new_err(format!("Unsupported 1-qubit gate: {}", name))),
            }
            continue;
        }

        // ignore qreg lines already handled, but allow other skipped lines
        if trimmed.starts_with("qreg") {
            continue;
        }

        return Err(pyo3::exceptions::PyValueError::new_err(format!("Unknown gate format: {}", trimmed)));
    }

    if n_qubits == 0 && max_qubit_found >= 0 {
        n_qubits = (max_qubit_found + 1) as usize;
    }

    if n_qubits == 0 {
        return Err(pyo3::exceptions::PyValueError::new_err("No qreg declaration found in QASM"));
    }

    Ok((n_qubits, ops))
}