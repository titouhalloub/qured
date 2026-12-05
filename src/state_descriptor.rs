use pyo3::prelude::*;
use crate::complex::Complex; // Import our Complex struct
use serde::{Serialize, Deserialize};
use std::collections::HashMap;

// By wrapping our Rust enum in a struct, we can expose it to Python
// via PyO3's `pyclass` macro. The enum itself is held internally.
#[pyclass(name = "StateDescriptor")]
#[derive(Clone)]
pub struct PyStateDescriptor {
    pub internal: StateDescriptor,
}

// This is the core SFT data structure. It is internal to the Rust library.
// Each variant represents a different type of quantum state.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub enum StateDescriptor {
    /// Represents a single computational basis state, e.g., |0101>.
    /// Stored compactly as the number of qubits and the integer index.
    Basis(BasisState),

    /// Represents a uniform superposition over all 2^n states.
    /// Requires only the number of qubits to describe.
    Uniform(UniformState),

    /// Represents the state during a standard Grover's search iteration.
    /// This state has only two unique amplitude values, making it highly compressible.
    Grover(GroverState),

    /// Represents a Greenberger-Horne-Zeilinger (GHZ) state.
    /// This maximally entangled state is defined by its two correlated basis states.
    GHZ(GHZState),

    /// Represents a system composed of multiple, independent subsystems.
    /// This is the cornerstone of the new entanglement model, allowing for
    /// compositional state representation.
    TensorProduct(TensorProductState),

    /// A general, sparse representation for an entangled state that is not
    /// a simple GHZ state. It stores only the non-zero correlated amplitudes.
    Entangled(EntangledState),

    /// The fallback for SFT-hard states that lack a simple structure.
    /// This variant holds an explicit, dense vector of complex amplitudes.
    Explicit(ExplicitState),
}

impl StateDescriptor {
    /// Returns the number of qubits this state descriptor represents.
    pub fn num_qubits(&self) -> u32 {
        match self {
            StateDescriptor::Basis(s) => s.n_qubits,
            StateDescriptor::Uniform(s) => s.n_qubits,
            StateDescriptor::Grover(s) => s.n_qubits,
            StateDescriptor::GHZ(s) => s.n_qubits,
            StateDescriptor::TensorProduct(s) => s.n_qubits,
            StateDescriptor::Entangled(s) => s.n_qubits,
            StateDescriptor::Explicit(s) => s.n_qubits,
        }
    }

    /// Provides a compact, human-readable string representation of the state.
    pub fn to_compact_string(&self) -> String {
        match self {
            StateDescriptor::Basis(s) => format!("Basis(|{}>)", s.index),
            StateDescriptor::Uniform(_) => "Uniform".to_string(),
            StateDescriptor::Grover(s) => format!("Grover(marked_index={})", s.marked_index),
            StateDescriptor::GHZ(_) => "GHZ".to_string(),
            StateDescriptor::TensorProduct(s) => format!("TensorProduct({} subsystems)", s.subsystems.len()),
            StateDescriptor::Entangled(s) => format!("Entangled({} terms)", s.correlated_amplitudes.len()),
            StateDescriptor::Explicit(s) => format!("Explicit(non_zero_amps={})", s.vector.iter().filter(|c| c.magnitude_squared() > 1e-12).count()),
        }
    }

    /// A simple heuristic to determine if a state is entangled.
    pub fn is_entangled(&self) -> bool {
        match self {
            StateDescriptor::Basis(_) | StateDescriptor::Uniform(_) => false,
            StateDescriptor::GHZ(_) | StateDescriptor::Grover(_) => true, // These are inherently entangled.
            StateDescriptor::TensorProduct(_) => true, // A tensor product can contain entangled subsystems.
            StateDescriptor::Entangled(_) => true,
            StateDescriptor::Explicit(_) => true, // Assume explicit states are entangled for simplicity.
        }
    }

    /// Returns a measure of the state's complexity (number of non-zero amplitudes).
    pub fn complexity(&self) -> usize {
        match self {
            StateDescriptor::Basis(_) => 1,
            StateDescriptor::Uniform(s) => 2_usize.pow(s.n_qubits),
            StateDescriptor::GHZ(_) => 2,
            StateDescriptor::Grover(s) => 2_usize.pow(s.n_qubits),
            StateDescriptor::TensorProduct(s) => s.subsystems.iter().map(|sub| sub.complexity()).product(),
            StateDescriptor::Entangled(s) => s.correlated_amplitudes.len(),
            StateDescriptor::Explicit(s) => s.vector.iter().filter(|c| c.magnitude_squared() > 1e-12).count(),
        }
    }

    /// Converts any state descriptor into a sparse list of its non-zero components.
    /// This is the missing method required by the "Attack Manual" solver.
    pub fn to_sparse_components(&self) -> Vec<(u64, Complex)> {
        match self {
            StateDescriptor::Basis(s) => {
                vec![(s.index, Complex::one())]
            }
            StateDescriptor::Uniform(s) => {
                let n_states = 1 << s.n_qubits;
                let amp = Complex::real(1.0 / (n_states as f64).sqrt());
                (0..n_states).map(|i| (i as u64, amp)).collect()
            }
            StateDescriptor::GHZ(s) => {
                vec![(s.correlated_indices.0, s.amplitude), (s.correlated_indices.1, s.amplitude)]
            }
            StateDescriptor::Grover(s) => {
                let n_states = 1 << s.n_qubits;
                (0..n_states).map(|i| {
                    let amp = if i as u64 == s.marked_index { s.marked_amplitude } else { s.other_amplitude };
                    (i as u64, amp)
                }).collect()
            }
            StateDescriptor::TensorProduct(_) => {
                // This is complex and would require recursive tensor products.
                // For now, we return an empty vec as a placeholder.
                vec![]
            }
            StateDescriptor::Entangled(s) => s.correlated_amplitudes.iter().map(|(&i, &amp)| (i, amp)).collect(),
            StateDescriptor::Explicit(s) => {
                s.vector.iter().enumerate().map(|(i, &amp)| (i as u64, amp)).filter(|(_, amp)| amp.magnitude_squared() > 1e-12).collect()
            }
        }
    }

    /// Materializes any state descriptor into a dense ExplicitState.
    /// This is a key utility for applying gates to symbolic states.
    pub fn materialize(&self) -> ExplicitState {
        let n_qubits = self.num_qubits();
        let n_states = 1 << n_qubits;
        let mut vector = vec![Complex::zero(); n_states];

        match self {
            StateDescriptor::Basis(s) => {
                vector[s.index as usize] = Complex::one();
            }
            StateDescriptor::Uniform(s) => {
                let amp = Complex::real(1.0 / (n_states as f64).sqrt());
                for i in 0..n_states {
                    vector[i] = amp;
                }
            }
            StateDescriptor::GHZ(s) => {
                vector[s.correlated_indices.0 as usize] = s.amplitude;
                vector[s.correlated_indices.1 as usize] = s.amplitude;
            }
            StateDescriptor::Grover(s) => {
                for i in 0..n_states {
                    vector[i] = if i as u64 == s.marked_index { s.marked_amplitude } else { s.other_amplitude };
                }
            }
            StateDescriptor::Entangled(s) => {
                for (&index, &amplitude) in &s.correlated_amplitudes {
                    vector[index as usize] = amplitude;
                }
            }
            StateDescriptor::Explicit(s) => return s.clone(), // Already explicit
            StateDescriptor::TensorProduct(_) => panic!("Cannot directly materialize a TensorProduct state. Materialize subsystems first."),
        }
        ExplicitState::new(n_qubits, vector)
    }
}

// Each variant of the enum holds a struct containing its specific data.

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct BasisState {
    pub n_qubits: u32,
    pub index: u64,
}

impl BasisState {
    pub fn new(n_qubits: u32, index: u64) -> Self {
        Self { n_qubits, index }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct UniformState {
    pub n_qubits: u32,
}

impl UniformState {
    pub fn new(n_qubits: u32) -> Self {
        Self { n_qubits }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct GroverState {
    pub n_qubits: u32,
    pub marked_index: u64,
    pub marked_amplitude: Complex,
    pub other_amplitude: Complex,
}

impl GroverState {
    pub fn new(n_qubits: u32, marked_index: u64, marked_amplitude: Complex, other_amplitude: Complex) -> Self {
        Self { n_qubits, marked_index, marked_amplitude, other_amplitude }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct GHZState {
    pub n_qubits: u32,
    // e.g., for |0...0> + |1...1>, indices are 0 and 2^n-1
    pub correlated_indices: (u64, u64),
    pub amplitude: Complex,
}

impl GHZState {
    pub fn new(n_qubits: u32, correlated_indices: (u64, u64), amplitude: Complex) -> Self {
        Self { n_qubits, correlated_indices, amplitude }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct TensorProductState {
    pub n_qubits: u32,
    // Each subsystem is itself a StateDescriptor.
    pub subsystems: Vec<StateDescriptor>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct EntangledState {
    pub n_qubits: u32,
    // A sparse map from a basis state index to its complex amplitude.
    // This is memory-efficient if the number of non-zero amplitudes is small.
    pub correlated_amplitudes: HashMap<u64, Complex>,
}


#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct ExplicitState {
    pub n_qubits: u32,
    pub vector: Vec<Complex>,
}

impl ExplicitState {
    pub fn new(n_qubits: u32, vector: Vec<Complex>) -> Self {
        Self { n_qubits, vector }
    }
}

// --- SCS (Structural Correlation Score) Data Structures ---
// These are the core objects for the amplitude-free classical solver.

/// Represents a block of qubits with their associated "selection scores".
/// This is the Ψ_B(x) operator.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SCSBlock {
    pub n_qubits: u32,
    /// Mapping from a local bitstring configuration (x) to its selection score Ψ(x).
    pub scores: HashMap<u64, f64>,
    /// The global indices of the qubits contained within this block.
    pub global_qubit_indices: Vec<usize>,
}

impl SCSBlock {
    /// Creates a new 1-qubit block initialized to the |0> state (score of 1.0 for |0>, 0.0 for |1>).
    pub fn new_single(global_qubit_index: usize) -> Self {
        let mut scores = HashMap::new();
        scores.insert(0, 1.0); // Initial preference for the |0> state.
        Self {
            n_qubits: 1,
            scores,
            global_qubit_indices: vec![global_qubit_index],
        }
    }
}