"""
Quantum computation engines for the SFT platform.
"""
import numpy as np

from .circuit import QuantumCircuit
from .result import SimulationResult, AnalyticalResult

# This is the crucial import. It brings in our compiled Rust library
# as if it were a standard Python module.
import sft_core

class SFT_Symbolic_Engine:
    """
    The engine for running step-by-step symbolic simulations.
    
    This engine holds the state of the simulation as an opaque 
    `StateDescriptor` object from the Rust core and orchestrates the
    application of quantum gates.
    """
    def __init__(self):
        self._state_descriptor = None
    
    def run(self, circuit: QuantumCircuit, shots: int = 1024) -> SimulationResult:
        """
        Executes a quantum circuit.

        This function acts as a "compiler" by iterating through the
        circuit's operations and calling the appropriate optimized
        functions in the `sft_core` Rust library.
        """
        print("[Engine] Initializing simulation...")

        # A dispatcher maps gate names to their corresponding Rust functions
        # and argument unpacking logic. This is much cleaner than an if/elif chain.
        gate_dispatcher = {
            "H":       (sft_core.apply_hadamard, lambda q: (q[0],)),
            "X":       (sft_core.apply_pauli_x,  lambda q: (q[0],)),
            "Y":       (sft_core.apply_pauli_y,  lambda q: (q[0],)),
            "Z":       (sft_core.apply_pauli_z,  lambda q: (q[0],)),
            "CX":      (sft_core.apply_cnot,     lambda q: (q[0], q[1])),
            "CZ":      (sft_core.apply_cz,       lambda q: (q[0], q[1])),
            "SWAP":    (sft_core.apply_swap,     lambda q: (q[0], q[1])),
            "TOFFOLI": (sft_core.apply_toffoli,  lambda q: (q[0], q[1], q[2])),
            "CCZ":     (sft_core.apply_ccz,      lambda q: (q[0], q[1], q[2])),
        }

        # Start a new simulation in the |0...0> state
        self._state_descriptor = sft_core.new_simulation(circuit.n_qubits)

        print(f"[Engine] Applying {len(circuit.operations)} operations...")
        # This loop is the core of the symbolic simulation engine.
        for op in circuit.operations:
            gate_name = op['gate'].name.upper() # Use upper for consistency
            
            if gate_name in gate_dispatcher:
                # Look up the function and argument unpacker
                rust_func, arg_unpacker = gate_dispatcher[gate_name]
                
                # Unpack the qubit arguments
                args = arg_unpacker(op['qubits'])
                
                # Call the Rust function with the current state and unpacked arguments
                self._state_descriptor = rust_func(self._state_descriptor, *args)
            else:
                raise NotImplementedError(f"Gate '{gate_name}' is not yet supported by the symbolic engine.")

        print("[Engine] Calculating final probabilities...")
        # Call the Rust core to get the final probabilities from the symbolic state
        final_probabilities = np.array(sft_core.get_probabilities(self._state_descriptor))

        print("[Engine] Simulation finished.")
        return SimulationResult(
            n_qubits=circuit.n_qubits,
            probabilities=final_probabilities,
            shots=shots
        )


class SFT_Direct_Solver:
    """
    The engine for the analytical solver. It does not simulate, but
    calls the direct analytical functions in the Rust core.
    """
    def solve_grover(self, n_qubits: int) -> AnalyticalResult:
        """
        Analytically solves for the optimal parameters of Grover's algorithm.
        
        This function directly calls the high-performance Rust implementation.
        """
        if not isinstance(n_qubits, int) or n_qubits < 2:
            raise ValueError("Grover's algorithm requires at least 2 qubits.")

        print(f"[Solver] Calling Rust backend to solve for {n_qubits} qubits...")

        try:
            # This is the bridge: call the Rust function from Python
            rust_result = sft_core.solve_grover_analytically_py(n_qubits)
        except ValueError as e:
            print(f"[Solver] Error from Rust core: {e}")
            raise

        print("[Solver] Calculation complete.")
        return AnalyticalResult(
            n_qubits=rust_result.n_qubits,
            optimal_iterations=rust_result.optimal_iterations,
            success_probability=rust_result.success_probability
        )
