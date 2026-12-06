use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};
use std::collections::HashMap;
use regex::Regex;

use crate::complex::Complex;
use crate::state_descriptor::StateDescriptor;
use crate::parse_angle;

#[derive(Debug, Clone)]
pub enum QuantumOperation {
    Hadamard { qubit: usize },
    PauliX { qubit: usize },
    CNOT { control: usize, target: usize },
    CZ { control: usize, target: usize },
    U { qubit: usize, theta: f64, phi: f64, lambda: f64 },
    RZZ { qubit1: usize, qubit2: usize, angle: f64 },
}

#[pyclass]
#[derive(Debug, Clone)]
pub struct StateInfo {
    #[pyo3(get)]
    pub num_qubits: usize,
    #[pyo3(get)]
    pub num_gates: usize,
}

#[pyclass]
#[derive(Debug, Clone)]
pub struct TopResult {
    #[pyo3(get)]
    pub bitstring: String,
    #[pyo3(get)]
    pub probability: f64,
}

/// A memory-efficient, sparse representation of a quantum state.
#[derive(Debug, Clone)]
pub struct SparseState {
    pub num_qubits: usize,
    pub amplitudes: HashMap<u64, Complex>,
}

impl SparseState {
    pub fn new(num_qubits: usize) -> Self {
        let mut amplitudes = HashMap::new();
        amplitudes.insert(0, Complex::new(1.0, 0.0));
        SparseState { num_qubits, amplitudes }
    }

    pub fn apply_gate(&mut self, op: &QuantumOperation) {
        let mut next_amplitudes = HashMap::with_capacity(self.amplitudes.len());

        match op {
            QuantumOperation::PauliX { qubit } => {
                let mask = 1 << qubit;
                for (state, amp) in self.amplitudes.drain() {
                    next_amplitudes.insert(state ^ mask, amp);
                }
            },
            QuantumOperation::CNOT { control, target } => {
                let control_mask = 1 << control;
                let target_mask = 1 << target;
                for (state, amp) in self.amplitudes.drain() {
                    if (state & control_mask) != 0 {
                        next_amplitudes.insert(state ^ target_mask, amp);
                    } else {
                        next_amplitudes.insert(state, amp);
                    }
                }
            },
            QuantumOperation::Hadamard { qubit } => {
                let mask = 1 << qubit;
                let factor = Complex::new(1.0 / 2.0f64.sqrt(), 0.0);
                for (state, amp) in self.amplitudes.iter() {
                    let new_amp = *amp * factor;
                    *next_amplitudes.entry(*state).or_insert(Complex::new(0.0, 0.0)) += new_amp;
                    if (state & mask) != 0 {
                        *next_amplitudes.entry(*state ^ mask).or_insert(Complex::new(0.0, 0.0)) -= new_amp;
                    } else {
                        *next_amplitudes.entry(*state ^ mask).or_insert(Complex::new(0.0, 0.0)) += new_amp;
                    }
                }
            },
            QuantumOperation::CZ { control, target } => {
                let control_mask = 1 << control;
                let target_mask = 1 << target;
                for (state, amp) in self.amplitudes.iter_mut() {
                    if (state & control_mask) != 0 && (state & target_mask) != 0 {
                        *amp = -*amp;
                    }
                }
                return;
            },
            QuantumOperation::U { qubit, theta, phi, lambda } => {
                let mask = 1 << qubit;
                let u00 = Complex::new((theta / 2.0).cos(), 0.0);
                let u01 = -Complex::from_polar((theta / 2.0).sin(), *lambda);
                let u10 = Complex::from_polar((theta / 2.0).sin(), *phi);
                let u11 = Complex::from_polar((theta / 2.0).cos(), phi + lambda);

                let old_amplitudes = std::mem::replace(&mut self.amplitudes, next_amplitudes);

                for (state, amp) in old_amplitudes.into_iter() {
                    if (state & mask) == 0 {
                        *self.amplitudes.entry(state).or_insert_with(Complex::zero) += amp * u00;
                        *self.amplitudes.entry(state | mask).or_insert_with(Complex::zero) += amp * u10;
                    } else {
                        *self.amplitudes.entry(state & !mask).or_insert_with(Complex::zero) += amp * u01;
                        *self.amplitudes.entry(state).or_insert_with(Complex::zero) += amp * u11;
                    }
                }
                return;
            },
            QuantumOperation::RZZ { qubit1, qubit2, angle } => {
                // RZZ(θ) = exp(-i·θ/2 · Z⊗Z) = diag(e^{-iθ/2}, e^{iθ/2}, e^{iθ/2}, e^{-iθ/2})
                let phase_same = Complex::from_polar(1.0, -angle / 2.0);
                let phase_diff = Complex::from_polar(1.0, angle / 2.0);
                for (state, amp) in self.amplitudes.iter_mut() {
                    let bit1 = (state >> qubit1) & 1;
                    let bit2 = (state >> qubit2) & 1;
                    let phase = if bit1 == bit2 { phase_same } else { phase_diff };
                    *amp = *amp * phase;
                }
                return;
            },
        }
        self.amplitudes = next_amplitudes;
    }
}

pub fn run_fsv_simulation(py: Python, qasm_code: String, _max_results: Option<usize>) -> PyResult<PyObject> {
    let (num_qubits, ops) = parse_qasm_for_sparse_sim(&qasm_code)?;
    let mut sparse_state = SparseState::new(num_qubits);

    for op in &ops {
        sparse_state.apply_gate(op);
    }

    let mut p_max: f64 = 0.0;
    for amp in sparse_state.amplitudes.values() {
        p_max = p_max.max(amp.magnitude_squared());
    }

    let threshold = p_max * 1e-9;
    let significant_states: Vec<_> = sparse_state
        .amplitudes
        .iter()
        .map(|(state_idx, amp)| (*state_idx, amp.magnitude_squared()))
        .filter(|&(_, prob)| prob > threshold)
        .collect();

    let results = PyDict::new_bound(py);
    let state_info = PyDict::new_bound(py);
    state_info.set_item("num_qubits", num_qubits)?;
    state_info.set_item("non_zero_amplitudes", sparse_state.amplitudes.len())?;
    results.set_item("state_info", state_info)?;
    results.set_item("max_probability", p_max)?;

    let states_iterator = significant_states.into_iter().map(|(idx, prob)| (idx, prob).to_object(py));
    let states_list = PyList::new_bound(py, states_iterator);
    results.set_item("states", states_list)?;
    
    Ok(results.into())
}

fn parse_qasm_for_sparse_sim(qasm_content: &str) -> PyResult<(usize, Vec<QuantumOperation>)> {
    let mut n_qubits: usize = 0;
    let mut max_qubit_found: i32 = -1;
    let mut ops = Vec::new();

    let qreg_re = Regex::new(r"qreg\s+q\[(\d+)\];").unwrap();
    let gate1_re = Regex::new(r"^(?P<name>[a-z]+)(?:\((?P<params>[^)]+)\))?\s+q\[(?P<q1>\d+)\];").unwrap();
    let gate2_re = Regex::new(r"^(?P<name>[a-z]+)\s+q\[(?P<q1>\d+)\],q\[(?P<q2>\d+)\];").unwrap();

    for line in qasm_content.lines() {
        let trimmed = line.trim().to_lowercase();
        if trimmed.is_empty() || trimmed.starts_with("OPENQASM") || trimmed.starts_with("include") {
            continue;
        }

        if let Some(caps) = qreg_re.captures(&trimmed) {
            n_qubits = caps[1].parse().unwrap_or(0);
        } else if let Some(caps) = gate2_re.captures(&trimmed) {
            let q1 = caps["q1"].parse::<usize>().unwrap();
            let q2 = caps["q2"].parse::<usize>().unwrap();
            max_qubit_found = max_qubit_found.max(q1 as i32).max(q2 as i32);
            if &caps["name"] == "cz" {
                ops.push(QuantumOperation::CZ { control: q1, target: q2 });
            }
        } else if let Some(caps) = gate1_re.captures(&trimmed) {
            let qubit = caps["q1"].parse::<usize>().unwrap();
            max_qubit_found = max_qubit_found.max(qubit as i32);
            let name = &caps["name"];
            if name == "sx" {
                ops.push(QuantumOperation::U { qubit, theta: std::f64::consts::FRAC_PI_2, phi: -std::f64::consts::FRAC_PI_2, lambda: std::f64::consts::FRAC_PI_2 });
            } else if name == "rz" || name == "ry" {
                if let Some(params_match) = caps.name("params") {
                    let angle = parse_angle(params_match.as_str()).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
                    if name == "rz" {
                        ops.push(QuantumOperation::U { qubit, theta: 0.0, phi: 0.0, lambda: angle });
                    } else {
                        ops.push(QuantumOperation::U { qubit, theta: angle, phi: 0.0, lambda: 0.0 });
                    }
                }
            } else if name == "x" {
                 ops.push(QuantumOperation::PauliX { qubit });
            }
        }
    }

    if n_qubits == 0 && max_qubit_found >= 0 {
        n_qubits = (max_qubit_found + 1) as usize;
    }

    Ok((n_qubits, ops))
}

// ==========================================================================================
// SFTEngine implementation using SparseState
// ==========================================================================================

pub struct SFTEngine {
    pub current_state: StateDescriptor,
    sparse: SparseState,
    gate_count: usize,
}

impl SFTEngine {
    pub fn new(num_qubits: usize) -> Self {
        SFTEngine {
            current_state: StateDescriptor::Basis(
                crate::state_descriptor::BasisState { n_qubits: num_qubits as u32, index: 0 }
            ),
            sparse: SparseState::new(num_qubits),
            gate_count: 0,
        }
    }

    pub fn with_initial_state(state: StateDescriptor) -> Self {
        let nq = state.num_qubits() as usize;
        SFTEngine {
            current_state: state,
            sparse: SparseState::new(nq),
            gate_count: 0,
        }
    }

    pub fn apply_gate_from_str(&mut self, gate_str: &str) -> Result<(), String> {
        let trimmed = gate_str.trim().to_lowercase();
        if trimmed.is_empty() || trimmed.starts_with("//") {
            return Ok(());
        }
        
        // u(theta,phi,lambda) q[qubit];
        let re_u3 = regex::Regex::new(r"^u\(([^,]+),([^,]+),([^)]+)\)\s+q\[(\d+)\];").unwrap();
        if let Some(caps) = re_u3.captures(&trimmed) {
            let theta = parse_angle_simple(&caps[1])?;
            let phi = parse_angle_simple(&caps[2])?;
            let lambda = parse_angle_simple(&caps[3])?;
            let qubit = caps[4].parse::<usize>().map_err(|_| "Invalid qubit index".to_string())?;
            self.sparse.apply_gate(&QuantumOperation::U { qubit, theta, phi, lambda });
            self.gate_count += 1;
            return Ok(());
        }
        
        // rzz(angle) q[qubit1],q[qubit2];
        let re_rzz = regex::Regex::new(r"^rzz\(([^)]+)\)\s+q\[(\d+)\],q\[(\d+)\];").unwrap();
        if let Some(caps) = re_rzz.captures(&trimmed) {
            let angle = parse_angle_simple(&caps[1])?;
            let q1 = caps[2].parse::<usize>().map_err(|_| "Invalid qubit index".to_string())?;
            let q2 = caps[3].parse::<usize>().map_err(|_| "Invalid qubit index".to_string())?;
            self.sparse.apply_gate(&QuantumOperation::RZZ { qubit1: q1, qubit2: q2, angle });
            self.gate_count += 1;
            return Ok(());
        }
        
        // Parameterized 1-qubit gates: rz(angle) q[...]; ry(angle) q[...];
        let re_param1q = regex::Regex::new(r"^(rz|ry)\(([^)]+)\)\s+q\[(\d+)\];").unwrap();
        if let Some(caps) = re_param1q.captures(&trimmed) {
            let name = &caps[1];
            let angle = parse_angle_simple(&caps[2])?;
            let qubit = caps[3].parse::<usize>().map_err(|_| "Invalid qubit index".to_string())?;
            if name == "rz" {
                self.sparse.apply_gate(&QuantumOperation::U { qubit, theta: 0.0, phi: 0.0, lambda: angle });
            } else {
                self.sparse.apply_gate(&QuantumOperation::U { qubit, theta: angle, phi: 0.0, lambda: 0.0 });
            }
            self.gate_count += 1;
            return Ok(());
        }
        
        // Simple 1-qubit gates (no params)
        let re_simple = regex::Regex::new(r"^([a-z]+)\s+q\[(\d+)\];").unwrap();
        if let Some(caps) = re_simple.captures(&trimmed) {
            let name = &caps[1];
            let qubit = caps[2].parse::<usize>().map_err(|_| "Invalid qubit index".to_string())?;
            match name {
                "h" => self.sparse.apply_gate(&QuantumOperation::Hadamard { qubit }),
                "x" => self.sparse.apply_gate(&QuantumOperation::PauliX { qubit }),
                "y" => self.sparse.apply_gate(&QuantumOperation::U { qubit, theta: std::f64::consts::PI, phi: std::f64::consts::FRAC_PI_2, lambda: std::f64::consts::FRAC_PI_2 }),
                "z" => self.sparse.apply_gate(&QuantumOperation::U { qubit, theta: 0.0, phi: 0.0, lambda: std::f64::consts::PI }),
                "s" => self.sparse.apply_gate(&QuantumOperation::U { qubit, theta: 0.0, phi: 0.0, lambda: std::f64::consts::FRAC_PI_2 }),
                "sdg" => self.sparse.apply_gate(&QuantumOperation::U { qubit, theta: 0.0, phi: 0.0, lambda: -std::f64::consts::FRAC_PI_2 }),
                "t" => self.sparse.apply_gate(&QuantumOperation::U { qubit, theta: 0.0, phi: 0.0, lambda: std::f64::consts::FRAC_PI_4 }),
                "tdg" => self.sparse.apply_gate(&QuantumOperation::U { qubit, theta: 0.0, phi: 0.0, lambda: -std::f64::consts::FRAC_PI_4 }),
                "sx" => self.sparse.apply_gate(&QuantumOperation::U { qubit, theta: std::f64::consts::FRAC_PI_2, phi: -std::f64::consts::FRAC_PI_2, lambda: std::f64::consts::FRAC_PI_2 }),
                _ => return Err(format!("Unsupported gate: {}", name)),
            }
            self.gate_count += 1;
            return Ok(());
        }
        
        // 2-qubit gates: cx, cz, swap
        let re_2q = regex::Regex::new(r"^([a-z]+)\s+q\[(\d+)\],q\[(\d+)\];").unwrap();
        if let Some(caps) = re_2q.captures(&trimmed) {
            let name = &caps[1];
            let q1 = caps[2].parse::<usize>().map_err(|_| "Invalid qubit index".to_string())?;
            let q2 = caps[3].parse::<usize>().map_err(|_| "Invalid qubit index".to_string())?;
            match name {
                "cx" | "cnot" => self.sparse.apply_gate(&QuantumOperation::CNOT { control: q1, target: q2 }),
                "cz" => self.sparse.apply_gate(&QuantumOperation::CZ { control: q1, target: q2 }),
                "swap" => {
                    self.sparse.apply_gate(&QuantumOperation::CNOT { control: q1, target: q2 });
                    self.sparse.apply_gate(&QuantumOperation::CNOT { control: q2, target: q1 });
                    self.sparse.apply_gate(&QuantumOperation::CNOT { control: q1, target: q2 });
                },
                _ => return Err(format!("Unsupported 2-qubit gate: {}", name)),
            }
            self.gate_count += 1;
            return Ok(());
        }
        
        Err(format!("Could not parse gate: {}", gate_str))
    }

    pub fn get_state_info(&self) -> StateInfo {
        StateInfo {
            num_qubits: self.sparse.num_qubits,
            num_gates: self.gate_count,
        }
    }

    pub fn calculate_probabilities(&self) -> Result<Vec<f64>, String> {
        let n = self.sparse.num_qubits;
        let size = 1 << n;
        if size > 1_000_000 {
            return Err(format!("State space too large for dense probability vector: 2^{} = {}", n, size));
        }
        let mut probs = vec![0.0_f64; size];
        for (state, amp) in self.sparse.amplitudes.iter() {
            probs[*state as usize] = amp.magnitude_squared();
        }
        Ok(probs)
    }

    pub fn apply_hadamard(&mut self, qubit: usize) -> Result<(), String> {
        if qubit >= self.sparse.num_qubits {
            return Err(format!("Qubit {} out of range (num_qubits={})", qubit, self.sparse.num_qubits));
        }
        self.sparse.apply_gate(&QuantumOperation::Hadamard { qubit });
        self.gate_count += 1;
        Ok(())
    }

    pub fn apply_cnot(&mut self, control: usize, target: usize) -> Result<(), String> {
        if control >= self.sparse.num_qubits || target >= self.sparse.num_qubits {
            return Err("Qubit out of range".to_string());
        }
        if control == target {
            return Err("Qubits must be different for CNOT".to_string());
        }
        self.sparse.apply_gate(&QuantumOperation::CNOT { control, target });
        self.gate_count += 1;
        Ok(())
    }

    pub fn apply_pauli_x(&mut self, qubit: usize) -> Result<(), String> {
        if qubit >= self.sparse.num_qubits {
            return Err("Qubit out of range".to_string());
        }
        self.sparse.apply_gate(&QuantumOperation::PauliX { qubit });
        self.gate_count += 1;
        Ok(())
    }

    pub fn apply_pauli_y(&mut self, qubit: usize) -> Result<(), String> {
        if qubit >= self.sparse.num_qubits {
            return Err("Qubit out of range".to_string());
        }
        self.sparse.apply_gate(&QuantumOperation::U { qubit, theta: std::f64::consts::PI, phi: std::f64::consts::FRAC_PI_2, lambda: std::f64::consts::FRAC_PI_2 });
        self.gate_count += 1;
        Ok(())
    }

    pub fn apply_pauli_z(&mut self, qubit: usize) -> Result<(), String> {
        if qubit >= self.sparse.num_qubits {
            return Err("Qubit out of range".to_string());
        }
        self.sparse.apply_gate(&QuantumOperation::U { qubit, theta: 0.0, phi: 0.0, lambda: std::f64::consts::PI });
        self.gate_count += 1;
        Ok(())
    }

    pub fn apply_cz(&mut self, control: usize, target: usize) -> Result<(), String> {
        if control >= self.sparse.num_qubits || target >= self.sparse.num_qubits {
            return Err("Qubit out of range".to_string());
        }
        self.sparse.apply_gate(&QuantumOperation::CZ { control, target });
        self.gate_count += 1;
        Ok(())
    }

    pub fn apply_swap(&mut self, qubit1: usize, qubit2: usize) -> Result<(), String> {
        if qubit1 >= self.sparse.num_qubits || qubit2 >= self.sparse.num_qubits {
            return Err("Qubit out of range".to_string());
        }
        self.sparse.apply_gate(&QuantumOperation::CNOT { control: qubit1, target: qubit2 });
        self.sparse.apply_gate(&QuantumOperation::CNOT { control: qubit2, target: qubit1 });
        self.sparse.apply_gate(&QuantumOperation::CNOT { control: qubit1, target: qubit2 });
        self.gate_count += 3;
        Ok(())
    }

    pub fn apply_toffoli(&mut self, control1: usize, control2: usize, target: usize) -> Result<(), String> {
        if control1 >= self.sparse.num_qubits || control2 >= self.sparse.num_qubits || target >= self.sparse.num_qubits {
            return Err("Qubit out of range".to_string());
        }
        // Standard Toffoli decomposition (Nielsen & Chuang)
        let t_angle = std::f64::consts::FRAC_PI_4;
        
        self.apply_hadamard(target)?;
        self.sparse.apply_gate(&QuantumOperation::CNOT { control: control2, target });
        self.sparse.apply_gate(&QuantumOperation::U { qubit: target, theta: 0.0, phi: 0.0, lambda: -t_angle }); // T†
        self.sparse.apply_gate(&QuantumOperation::CNOT { control: control1, target });
        self.sparse.apply_gate(&QuantumOperation::U { qubit: target, theta: 0.0, phi: 0.0, lambda: t_angle }); // T
        self.sparse.apply_gate(&QuantumOperation::CNOT { control: control2, target });
        self.sparse.apply_gate(&QuantumOperation::U { qubit: target, theta: 0.0, phi: 0.0, lambda: -t_angle }); // T†
        self.sparse.apply_gate(&QuantumOperation::CNOT { control: control1, target });
        self.sparse.apply_gate(&QuantumOperation::U { qubit: target, theta: 0.0, phi: 0.0, lambda: t_angle }); // T
        self.apply_hadamard(target)?;
        self.gate_count += 10;
        Ok(())
    }

    pub fn apply_ccz(&mut self, control1: usize, control2: usize, target: usize) -> Result<(), String> {
        self.apply_hadamard(target)?;
        self.apply_toffoli(control1, control2, target)?;
        self.apply_hadamard(target)?;
        Ok(())
    }
}

/// Helper to parse angle expressions like "pi/2", "-pi/4", "1.23"
fn parse_angle_simple(s: &str) -> Result<f64, String> {
    let expr = s.trim().to_lowercase().replace("pi", &std::f64::consts::PI.to_string());
    meval::eval_str(&expr).map_err(|e| format!("Invalid angle expression: '{}', error: {}", s, e))
}

// ==========================================================================================
// Analytical solver stubs
// ==========================================================================================

#[pyclass]
#[derive(Debug)]
pub struct AnalyticalResult {
    #[pyo3(get)] pub n_qubits: u32,
    #[pyo3(get)] pub optimal_iterations: u64,
    #[pyo3(get)] pub success_probability: f64,
}

#[pyclass]
#[derive(Debug, Clone)]
pub struct QuboResult {
    #[pyo3(get)]
    pub solution: Vec<u8>,
    #[pyo3(get)]
    pub energy: f64,
    #[pyo3(get)]
    pub iterations: u64,
}

pub fn solve_grover_analytically(_n_qubits: u32) -> AnalyticalResult {
    AnalyticalResult {
        n_qubits: _n_qubits,
        optimal_iterations: (std::f64::consts::FRAC_PI_4 * (1u64 << _n_qubits) as f64).sqrt() as u64,
        success_probability: 1.0 - (1.0 / (1u64 << _n_qubits) as f64),
    }
}

pub fn solve_qft_symbolically(_n_qubits: u32, _input_state: &str) -> Result<Vec<f64>, String> {
    Err("QFT solver not yet implemented".to_string())
}

pub fn solve_deutsch_jozsa_symbolically(_n_qubits: u32, _oracle_type: &str) -> Result<Vec<f64>, String> {
    Err("Deutsch-Jozsa solver not yet implemented".to_string())
}

pub fn solve_bernstein_vazirani_symbolically(_n_qubits: u32, _secret_string: &str) -> Result<Vec<f64>, String> {
    Err("Bernstein-Vazirani solver not yet implemented".to_string())
}

pub fn solve_simon_symbolically(_n_qubits: u32, _secret_period: &str) -> Result<Vec<f64>, String> {
    Err("Simon's solver not yet implemented".to_string())
}

pub fn solve_hqap_analytically(n_qubits: u32, circuit_ops: &[QuantumOperation], target_bitstring: u64) -> Result<Complex, String> {
    // Use the sparse state engine to compute the amplitude for a target bitstring
    solve_targeted_amplitude(n_qubits, circuit_ops, target_bitstring)
}

/// QUBO solver backed by the `qured-opt` crate (simulated annealing + tabu search, best of both).
/// Energy convention: E(x) = sum over triplets (i, j, v) of v * x_i * x_j, x in {0,1}.
/// `max_iterations` is interpreted as sweeps (one sweep = one flip proposal per variable);
/// `cooling_rate` is accepted for compatibility but the schedule is geometric from
/// `initial_temp` to an automatic final temperature. Deterministic (fixed seed).
pub fn solve_qubo_simulated_annealing_sparse(
    num_vars: usize,
    qubo_sparse: Vec<(usize, usize, f64)>,
    max_iterations: u32,
    initial_temp: f64,
    cooling_rate: f64,
) -> Result<QuboResult, String> {
    let model = qured_opt::Qubo::from_triplets(num_vars, &qubo_sparse)?;
    let sa = qured_opt::solve_sa(
        &model,
        &qured_opt::SaParams::from_legacy(max_iterations, initial_temp, cooling_rate, 0x5EED),
    )?;
    let tabu = qured_opt::solve_tabu(
        &model,
        &qured_opt::TabuParams { iterations: (max_iterations as u64).max(1), restarts: 8, seed: 0x5EED, ..Default::default() },
    )?;
    let best = if tabu.energy < sa.energy { &tabu } else { &sa };
    Ok(QuboResult { solution: best.x.clone(), energy: best.energy, iterations: sa.proposals + tabu.proposals })
}

pub fn calculate_teacherless_fidelity(_n_qubits: u32, _circuit_ops: &[QuantumOperation], _psi_ai_sparse_vector: Vec<(u64, Complex)>) -> Result<f64, String> {
    Err("Teacherless fidelity not yet implemented".to_string())
}

/// Compute the amplitude of a target bitstring after applying the circuit to |0...0>
pub fn solve_targeted_amplitude(n_qubits: u32, circuit_ops: &[QuantumOperation], target_bitstring: u64) -> Result<Complex, String> {
    let mut state = SparseState::new(n_qubits as usize);
    for op in circuit_ops {
        state.apply_gate(op);
    }
    let amplitude = state.amplitudes.get(&target_bitstring)
        .copied().unwrap_or(Complex::zero());
    Ok(amplitude)
}