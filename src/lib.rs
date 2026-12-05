/// SFT Core Library - Python Bindings
/// This file follows the architecture laid out in the SFT Platform manual.
/// It exposes the core Rust components to the Python SDK.
use pyo3::types::PyDict;

use pyo3::prelude::*;
use regex::Regex; // This was missing

// Import the modules we have created.
pub mod complex;
pub mod state_descriptor;
pub mod engine; // This line was already here
pub mod hybrid_engine; // Add the new module
pub mod dense_engine;

// Bring the key structs and functions into the current scope.
use complex::Complex;
use state_descriptor::{StateDescriptor, PyStateDescriptor, BasisState};
use engine::{SFTEngine, solve_grover_analytically, solve_qft_symbolically,
    solve_deutsch_jozsa_symbolically, solve_bernstein_vazirani_symbolically, solve_simon_symbolically, solve_hqap_analytically,
    run_fsv_simulation as run_fsv_simulation_internal, // Renamed to avoid conflict
    AnalyticalResult, QuboResult, solve_qubo_simulated_annealing_sparse, TopResult,
    calculate_teacherless_fidelity, solve_targeted_amplitude, QuantumOperation, StateInfo};
use hybrid_engine::{HybridSimulator, PPSReport}; // Import new structs
use dense_engine::run_dense_simulation as run_dense_simulation_internal;
use dense_engine::compute_dense_zk as compute_dense_zk_internal;

// ================================================================
// Wrapper Functions for Python
// ================================================================

/// Creates a new symbolic simulation, starting in the |0...0> state.
/// This function creates a `StateDescriptor` and returns it to Python
/// as an opaque `PyStateDescriptor` object. The Python side can hold
/// this object and pass it back to other Rust functions.
#[pyfunction]
fn new_simulation(n_qubits: u32) -> PyStateDescriptor {
    PyStateDescriptor {
        internal: StateDescriptor::Basis(BasisState { n_qubits, index: 0 }),
    }
}

/// This is the new memory-efficient FSV simulator function exposed to Python.
/// It takes QASM and an optional `max_results` parameter.
#[pyfunction]
#[pyo3(signature = (qasm_code, max_results = None))]
fn run_fsv_simulation(py: Python, qasm_code: String, max_results: Option<usize>) -> PyResult<PyObject> {
    // Call the internal Rust logic from the engine module
    let result_dict = run_fsv_simulation_internal(py, qasm_code, max_results)?;
    Ok(result_dict)
}

/// Dense statevector simulator for large circuits (up to 30 qubits).
/// Fast contiguous-array simulation — the standard approach for dense states.
#[pyfunction]
#[pyo3(signature = (qasm_code, max_results = None))]
fn run_dense_simulation(py: Python, qasm_code: String, max_results: Option<usize>) -> PyResult<PyObject> {
    // Call the internal Rust logic from the dense_engine module
    let result_dict = run_dense_simulation_internal(py, qasm_code, max_results)?;
    Ok(result_dict)
}

/// Compute exact per-qubit <Z_k> expectations via dense simulation.
/// This is the correct validation target for PPS (bitstring-folding is ill-posed
/// for non-peaked states).
#[pyfunction]
fn compute_dense_zk(py: Python, qasm_code: String) -> PyResult<PyObject> {
    let result_dict = compute_dense_zk_internal(py, qasm_code)?;
    Ok(result_dict)
}

/// A wrapper for our analytical Grover solver that is exposed to Python.
/// It takes the number of qubits and returns the `AnalyticalResult` class.
#[pyfunction]
fn solve_grover_analytically_py(n_qubits: u32) -> PyResult<AnalyticalResult> {
    // We call our internal Rust function.
    let result = solve_grover_analytically(n_qubits);
    
    // Check for the overflow sentinel value we defined earlier.
    if result.success_probability < 0.0 {
        return Err(pyo3::exceptions::PyValueError::new_err(
            format!("Input of {} qubits is too large for standard f64 precision.", n_qubits)
        ));
    }
    
    Ok(result)
}

/// A wrapper for our symbolic Deutsch-Jozsa solver.
#[pyfunction]
fn solve_deutsch_jozsa_py(n_qubits: u32, oracle_type: &str) -> PyResult<Vec<f64>> {
    // Call the internal Rust function and map the Result to a PyResult
    solve_deutsch_jozsa_symbolically(n_qubits, oracle_type).map_err(|e| {
        pyo3::exceptions::PyValueError::new_err(e)
    })
}

/// A wrapper for our symbolic QFT solver.
#[pyfunction]
fn solve_qft_py(n_qubits: u32, input_state: &str) -> PyResult<Vec<f64>> {
    solve_qft_symbolically(n_qubits, input_state).map_err(|e| {
        pyo3::exceptions::PyValueError::new_err(e)
    })
}

/// A wrapper for our symbolic Bernstein-Vazirani solver.
#[pyfunction]
fn solve_bernstein_vazirani_py(n_qubits: u32, secret_string: &str) -> PyResult<Vec<f64>> {
    solve_bernstein_vazirani_symbolically(n_qubits, secret_string).map_err(|e| {
        pyo3::exceptions::PyValueError::new_err(e)
    })
}

/// A wrapper for our symbolic Simon's algorithm solver.
#[pyfunction]
fn solve_simon_py(n_qubits: u32, secret_period: &str) -> PyResult<Vec<f64>> {
    solve_simon_symbolically(n_qubits, secret_period).map_err(|e| {
        pyo3::exceptions::PyValueError::new_err(e)
    })
}

/// A wrapper for our QUBO solver.
#[pyfunction]
fn solve_qubo_py(
    num_vars: usize,
    qubo_sparse: Vec<(usize, usize, f64)>,
    max_iterations: u32,
    initial_temp: f64,
    cooling_rate: f64,
) -> PyResult<QuboResult> {
    // This was the missing function. It calls the internal Rust function and handles errors.
    solve_qubo_simulated_annealing_sparse(num_vars, qubo_sparse, max_iterations, initial_temp, cooling_rate)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(e))
}

/// A wrapper for our analytical HQAP solver.
#[pyfunction]
fn solve_hqap_analytically_py(
    n_qubits: u32,
    circuit_desc: Vec<String>,
    target_bitstring: u64,
) -> PyResult<Complex> {
    let circuit_ops = parse_qasm(circuit_desc)?;
    solve_hqap_analytically(n_qubits, &circuit_ops, target_bitstring)
        .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e))
}

/// This is the PyO3 wrapper for our main SFTEngine struct.
/// It exposes the engine and its methods to Python.
#[pyclass(name = "SFTEngine")]
struct PySFTEngine {
    internal: SFTEngine,
}

#[pymethods]
impl PySFTEngine {
    #[new]
    fn new(num_qubits: usize) -> Self {
        PySFTEngine { internal: SFTEngine::new(num_qubits) }
    }

    fn apply_gate_from_str(&mut self, gate_str: &str) -> PyResult<()> {
        self.internal.apply_gate_from_str(gate_str).map_err(PyErr::new::<pyo3::exceptions::PyValueError, _>)
    }

    fn get_state_info(&self) -> PyResult<StateInfo> {
        Ok(self.internal.get_state_info())
    }

    fn get_probabilities(&self) -> PyResult<Vec<f64>> {
        self.internal.calculate_probabilities().map_err(PyErr::new::<pyo3::exceptions::PyRuntimeError, _>)
    }
}

/// Helper function to parse QASM angle expressions like "pi/2" or "-pi/4".
pub fn parse_angle(s: &str) -> Result<f64, String> {
    let trimmed_s = s.trim().to_lowercase();
    // A more robust parser for expressions like "0.8*pi", "pi/2", "-pi", etc.
    let _multiplier = 1.0;
    let _has_pi = false;
    let mut numeric_part = String::new();
    
    for ch in trimmed_s.chars() {
        if ch.is_digit(10) || ch == '.' || (ch == '-' && numeric_part.is_empty()) {
            numeric_part.push(ch);
        } else if ch == '*' {
            // Ignore multiplication sign, it's implicit
        } else if ch == 'p' && trimmed_s.contains("pi") {
            // has_pi = true; // This was unused
        }
    }

    // Use a simple expression evaluator like `meval` or `fasteval` for production.
    // For now, a manual approach for `k*pi` and `pi/k`:
    let expr_with_pi = trimmed_s.replace("pi", &std::f64::consts::PI.to_string());
    meval::eval_str(expr_with_pi).map_err(|e| format!("Invalid angle expression: '{}', error: {}", s, e))
}

/// A high-performance wrapper for the teacherless fidelity calculation.
#[pyfunction]
fn calculate_teacherless_fidelity_py(
    n_qubits: u32,
    circuit_desc: Vec<String>,
    psi_ai_sparse_vector: Vec<(u64, Bound<'_, PyDict>)>, // Correctly type the input from Python
) -> PyResult<f64> {
    Python::with_gil(|_py| {
        let mut rust_vec: Vec<(u64, Complex)> = Vec::with_capacity(psi_ai_sparse_vector.len());
        for (index, dict_bound) in psi_ai_sparse_vector.into_iter() {
            let dict = dict_bound; // Already a bound reference, no need to call .bind()
            let re: f64 = dict.get_item("re")?.unwrap().extract()?;
            let im: f64 = dict.get_item("im")?.unwrap().extract()?;
            rust_vec.push((index, Complex::new(re, im))); // `index` is a u64 value, not a reference
        }

        // This function reuses the same QASM parser as solve_peaked_circuit_py
        let circuit_ops = parse_qasm(circuit_desc)?;
        calculate_teacherless_fidelity(n_qubits, &circuit_ops, rust_vec)
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e))
    })
}

/// Applies a Hadamard gate to a specific qubit of a given state.
#[pyfunction]
fn apply_hadamard(state: PyStateDescriptor, qubit: usize) -> PyResult<PyStateDescriptor> {
    let mut engine = SFTEngine::with_initial_state(state.internal);
    engine.apply_hadamard(qubit).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
    Ok(PyStateDescriptor { internal: engine.current_state })
}

/// A high-performance wrapper for running a full circuit evolution.
/// It takes a circuit description and returns the probabilities at each step.
#[pyfunction]
fn solve_circuit_evolution_py(circuit_desc: Vec<String>) -> PyResult<Vec<Vec<f64>>> {
    if circuit_desc.is_empty() {
        return Ok(vec![]);
    }

    // The first element is always the number of qubits.
    let n_qubits: u32 = circuit_desc[0].parse().map_err(|_| pyo3::exceptions::PyValueError::new_err("First element must be number of qubits"))?;

    let mut engine = SFTEngine::new(n_qubits as usize);
    let mut all_probabilities = Vec::with_capacity(circuit_desc.len());

    // Add initial state probabilities
    all_probabilities.push(engine.calculate_probabilities().map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e))?);

    // Iterate over the gate operations.
    for gate_str in circuit_desc.iter().skip(1) {
        // Apply the gate. The engine's internal state is updated.
        engine.apply_gate_from_str(gate_str).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
        
        // Calculate and store the probabilities after this gate.
        let probs = engine.calculate_probabilities().map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e))?;
        all_probabilities.push(probs);
    }

    Ok(all_probabilities)
}

/// A new pyfunction to demonstrate the hybrid solver concept.
#[pyfunction]
fn run_hybrid_simulation(qasm_content: String, query: String) -> PyResult<String> {
    // 1. Initialize the hybrid simulator with the QASM circuit.
    let mut simulator = HybridSimulator::new(&qasm_content);

    // 2. Solve for a specific observable.
    let result = simulator.solve_observable(&query)?;
    Ok(result)
}

/// A wrapper for our "Attack Manual" targeted amplitude solver.
#[pyfunction]
fn solve_peaked_circuit_py(
    n_qubits: u32,
    circuit_desc: Vec<String>,
    target_bitstring: u64,
) -> PyResult<Complex> {
    let circuit_ops = parse_qasm(circuit_desc)?;
    solve_targeted_amplitude(n_qubits, &circuit_ops, target_bitstring)
        .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e))
}

/// Applies a CNOT gate to a given state.
#[pyfunction]
fn apply_cnot(state: PyStateDescriptor, control: usize, target: usize) -> PyResult<PyStateDescriptor> {
    let mut engine = SFTEngine::with_initial_state(state.internal);
    engine.apply_cnot(control, target).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
    Ok(PyStateDescriptor { internal: engine.current_state })
}

/// Applies a Pauli-X gate to a specific qubit of a given state.
#[pyfunction]
fn apply_pauli_x(state: PyStateDescriptor, qubit: usize) -> PyResult<PyStateDescriptor> {
    let mut engine = SFTEngine::with_initial_state(state.internal);
    engine.apply_pauli_x(qubit).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
    Ok(PyStateDescriptor { internal: engine.current_state })
}

/// Applies a Pauli-Y gate to a specific qubit of a given state.
#[pyfunction]
fn apply_pauli_y(state: PyStateDescriptor, qubit: usize) -> PyResult<PyStateDescriptor> {
    let mut engine = SFTEngine::with_initial_state(state.internal);
    engine.apply_pauli_y(qubit).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
    Ok(PyStateDescriptor { internal: engine.current_state })
}

/// Applies a Pauli-Z gate to a specific qubit of a given state.
#[pyfunction]
fn apply_pauli_z(state: PyStateDescriptor, qubit: usize) -> PyResult<PyStateDescriptor> {
    let mut engine = SFTEngine::with_initial_state(state.internal);
    engine.apply_pauli_z(qubit).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
    Ok(PyStateDescriptor { internal: engine.current_state })
}

/// Applies a CZ gate to a given state.
#[pyfunction]
fn apply_cz(state: PyStateDescriptor, control: usize, target: usize) -> PyResult<PyStateDescriptor> {
    let mut engine = SFTEngine::with_initial_state(state.internal);
    engine.apply_cz(control, target).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
    Ok(PyStateDescriptor { internal: engine.current_state })
}

/// Applies a SWAP gate to a given state.
#[pyfunction]
fn apply_swap(state: PyStateDescriptor, qubit1: usize, qubit2: usize) -> PyResult<PyStateDescriptor> {
    let mut engine = SFTEngine::with_initial_state(state.internal);
    engine.apply_swap(qubit1, qubit2).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
    Ok(PyStateDescriptor { internal: engine.current_state })
}

/// Applies a Toffoli (CCX) gate to a given state.
#[pyfunction]
fn apply_toffoli(state: PyStateDescriptor, control1: usize, control2: usize, target: usize) -> PyResult<PyStateDescriptor> {
    let mut engine = SFTEngine::with_initial_state(state.internal);
    engine.apply_toffoli(control1, control2, target).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
    Ok(PyStateDescriptor { internal: engine.current_state })
}

/// Applies a CCZ gate to a given state.
#[pyfunction]
fn apply_ccz(state: PyStateDescriptor, control1: usize, control2: usize, target: usize) -> PyResult<PyStateDescriptor> {
    let mut engine = SFTEngine::with_initial_state(state.internal);
    engine.apply_ccz(control1, control2, target).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
    Ok(PyStateDescriptor { internal: engine.current_state })
}

/// Calculates the measurement probabilities for a given state descriptor.
#[pyfunction]
fn get_probabilities(state: PyStateDescriptor) -> PyResult<Vec<f64>> {
    let engine = SFTEngine::with_initial_state(state.internal);
    engine.calculate_probabilities().map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e))
}

#[pyfunction]
fn run_qasm_simulation(qasm_circuit: String, n_qubits: u32, state_int: u64) -> PyResult<f64> {
    let circuit_desc: Vec<String> = qasm_circuit.lines().map(String::from).collect();
    
    let amplitude = solve_peaked_circuit_py(n_qubits, circuit_desc, state_int)?;
    
    Ok(amplitude.magnitude_squared())
}


// ================================================================
// Python Module Definition
// ================================================================

/// Python module definition
#[pymodule]
fn sft_core(_py: Python, m: &Bound<'_, PyModule>) -> PyResult<()> {
    // Add our Rust structs as Python classes.
    m.add_class::<Complex>()?;
    m.add_class::<PyStateDescriptor>()?;
    m.add_class::<AnalyticalResult>()?;
    m.add_class::<PySFTEngine>()?;
    m.add_class::<QuboResult>()?;
    m.add_class::<StateInfo>()?;
    m.add_class::<TopResult>()?; // Add the TopResult class
    m.add_class::<PPSReport>()?; // Expose the PPS report struct

    // Add our wrapper functions to the Python module.
    m.add_function(wrap_pyfunction!(new_simulation, m)?)?;
    m.add_function(wrap_pyfunction!(solve_grover_analytically_py, m)?)?;
    m.add_function(wrap_pyfunction!(solve_deutsch_jozsa_py, m)?)?;
    m.add_function(wrap_pyfunction!(solve_hqap_analytically_py, m)?)?;
    m.add_function(wrap_pyfunction!(run_fsv_simulation, m)?)?; // Expose the new function
    m.add_function(wrap_pyfunction!(run_dense_simulation, m)?)?; // Expose the dense simulator
    m.add_function(wrap_pyfunction!(compute_dense_zk, m)?)?; // Expose exact <Z_k> computation
    m.add_function(wrap_pyfunction!(solve_qft_py, m)?)?;

    m.add_function(wrap_pyfunction!(solve_bernstein_vazirani_py, m)?)?;
    m.add_function(wrap_pyfunction!(solve_simon_py, m)?)?;
    m.add_function(wrap_pyfunction!(solve_circuit_evolution_py, m)?)?;
    m.add_function(wrap_pyfunction!(apply_hadamard, m)?)?;
    m.add_function(wrap_pyfunction!(apply_cnot, m)?)?;
    m.add_function(wrap_pyfunction!(apply_pauli_x, m)?)?;
    m.add_function(wrap_pyfunction!(apply_pauli_y, m)?)?;
    m.add_function(wrap_pyfunction!(apply_pauli_z, m)?)?;
    m.add_function(wrap_pyfunction!(apply_cz, m)?)?;
    m.add_function(wrap_pyfunction!(apply_swap, m)?)?;
    m.add_function(wrap_pyfunction!(apply_toffoli, m)?)?;
    m.add_function(wrap_pyfunction!(apply_ccz, m)?)?;
    m.add_function(wrap_pyfunction!(get_probabilities, m)?)?;
    m.add_function(wrap_pyfunction!(solve_qubo_py, m)?)?;
    m.add_function(wrap_pyfunction!(solve_peaked_circuit_py, m)?)?;
    m.add_function(wrap_pyfunction!(calculate_teacherless_fidelity_py, m)?)?;
    m.add_function(wrap_pyfunction!(run_hybrid_simulation, m)?)?;
    m.add_function(wrap_pyfunction!(run_qasm_simulation, m)?)?;


    Ok(())
}

/// Helper function to parse QASM circuit description.
/// This logic is duplicated from `solve_peaked_circuit_py` and should be refactored.
fn parse_qasm(circuit_desc: Vec<String>) -> PyResult<Vec<QuantumOperation>> { // Note: This function is now internal and not exposed to Python
    let mut circuit_ops: Vec<QuantumOperation> = Vec::new();
    for gate_str in circuit_desc.iter() {
        let trimmed_gate = gate_str.trim().to_lowercase();
        if trimmed_gate.is_empty() || trimmed_gate.starts_with("//") || trimmed_gate.starts_with("openqasm") || trimmed_gate.starts_with("include") || trimmed_gate.starts_with("qreg") {
            continue;
        }

        let re_simple = Regex::new(r"^(?P<name>[a-z]+)\s+q\[(?P<q1>\d+)\](?:,\s*q\[(?P<q2>\d+)\])?;").unwrap();
        let re_param1 = Regex::new(r"^(?P<name>[a-z]+)\((?P<p1>[^)]+)\)\s+q\[(?P<q1>\d+)\];").unwrap();
        let re_param2 = Regex::new(r"^(?P<name>[a-z]+)\((?P<p1>[^)]+)\)\s+q\[(?P<q1>\d+)\],\s*q\[(?P<q2>\d+)\];").unwrap();
        // Regex for u(theta, phi, lambda) q[qubit]; — the main gate in HQAP circuits
        let re_u3 = Regex::new(r"^u\((?P<p1>[^,]+),(?P<p2>[^,]+),(?P<p3>[^)]+)\)\s+q\[(?P<q1>\d+)\];").unwrap();

        let parse_angle = |s: &str| -> Result<f64, String> {
            let expr = s.replace("pi", &std::f64::consts::PI.to_string());
            meval::eval_str(&expr).map_err(|e| format!("Invalid angle expression: '{}', error: {}", s, e))
        };

        let op = if let Some(caps) = re_u3.captures(&trimmed_gate) {
            // u(theta, phi, lambda) q[qubit]; — the universal 3-parameter gate
            let theta = parse_angle(&caps["p1"]).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
            let phi = parse_angle(&caps["p2"]).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
            let lambda = parse_angle(&caps["p3"]).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
            let q1 = caps["q1"].parse::<usize>().unwrap();
            Ok(QuantumOperation::U { qubit: q1, theta, phi, lambda })
        } else if let Some(caps) = re_param2.captures(&trimmed_gate) {
            let angle = parse_angle(&caps["p1"]).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
            let q1 = caps["q1"].parse::<usize>().unwrap();
            let q2 = caps["q2"].parse::<usize>().unwrap();
            Ok(QuantumOperation::RZZ { qubit1: q1, qubit2: q2, angle }) // Assuming all 2-qubit param gates are RZZ for now
        } else if let Some(caps) = re_param1.captures(&trimmed_gate) {
            let name = &caps["name"];
            let angle = parse_angle(&caps["p1"]).map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;
            let q1 = caps["q1"].parse::<usize>().unwrap();
            match name {
                "rz" => Ok(QuantumOperation::U { qubit: q1, theta: 0.0, phi: 0.0, lambda: angle }),
                "ry" => Ok(QuantumOperation::U { qubit: q1, theta: angle, phi: 0.0, lambda: 0.0 }),
                "rx" => Ok(QuantumOperation::U { qubit: q1, theta: angle, phi: -std::f64::consts::FRAC_PI_2, lambda: std::f64::consts::FRAC_PI_2 }),
                _ => Err(pyo3::exceptions::PyValueError::new_err(format!("Unsupported 1-param gate: {}", name))),
            }
        } else if let Some(caps) = re_simple.captures(&trimmed_gate) {
            let name = &caps["name"];
            let q1 = caps.name("q1").unwrap().as_str().parse::<usize>().unwrap();
            match name {
                "x" => Ok(QuantumOperation::PauliX { qubit: q1 }),
                "h" => Ok(QuantumOperation::Hadamard { qubit: q1 }),
                "sx" => Ok(QuantumOperation::U { qubit: q1, theta: std::f64::consts::FRAC_PI_2, phi: -std::f64::consts::FRAC_PI_2, lambda: std::f64::consts::FRAC_PI_2 }),
                "cz" => { let q2 = caps.name("q2").unwrap().as_str().parse::<usize>().unwrap(); Ok(QuantumOperation::CZ { control: q1, target: q2 }) },
                "z" => Ok(QuantumOperation::U { qubit: q1, theta: 0.0, phi: 0.0, lambda: std::f64::consts::PI }),
                "s" => Ok(QuantumOperation::U { qubit: q1, theta: 0.0, phi: 0.0, lambda: std::f64::consts::FRAC_PI_2 }),
                "t" => Ok(QuantumOperation::U { qubit: q1, theta: 0.0, phi: 0.0, lambda: std::f64::consts::FRAC_PI_4 }),
                _ => Err(pyo3::exceptions::PyValueError::new_err(format!("Unsupported simple gate: {}", name))),
            }
        } else {
            Err(pyo3::exceptions::PyValueError::new_err(format!("Unknown or invalid QASM gate format: {}", gate_str)))
        }?;
        circuit_ops.push(op);
    }
    Ok(circuit_ops)
}