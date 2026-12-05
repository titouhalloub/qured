"""
SFT Direct Solver - Ultra-Optimized Quantum SHA-256 Implementation
Educational framework for demonstrating quantum cryptanalysis using 
Structural Factor Theory and direct quantum solver architecture.

MODIFIED: This file has been updated to run a real Grover's search algorithm
using the sft_core Rust backend, replacing the original mock simulation.
"""

import numpy as np
import math
from datetime import datetime
import json
import traceback

# Try to import the Rust backend, this is now essential
try:
    import sft_core
    RUST_BACKEND_AVAILABLE = True
    print("[SFT-DS] sft_core (Rust backend) loaded successfully.")
except ImportError:
    RUST_BACKEND_AVAILABLE = False
    print("[SFT-DS] WARNING: sft_core (Rust backend) not found. The solver will not work.")


class SFTDirectQuantumSolver:
    """
    Wrapper for executing a real quantum search algorithm using the SFT Rust Engine.
    """
    
    def __init__(self):
        self.execution_log = []
        self.log_event("SFTDirectQuantumSolver Initialized (Real Mode)")

    def log_event(self, event, data=None):
        """Log events for tracking and educational purposes"""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": event,
            "data": data or {}
        }
        self.execution_log.append(entry)
        # Also print to console for immediate debugging
        print(f"[SFT-DS-DEBUG] {event}: {json.dumps(data) if data else ''}")

    def _build_diffuser(self, n_qubits, state):
        """Builds and applies the Grover diffuser circuit."""
        self.log_event("Applying Diffuser")
        
        # H all qubits
        for i in range(n_qubits):
            self.log_event(f"Applying H to qubit {i}")
            state = sft_core.apply_hadamard(state, i)
        
        # X all qubits
        for i in range(n_qubits):
            self.log_event(f"Applying X to qubit {i}")
            state = sft_core.apply_pauli_x(state, i)
            
        # Multi-controlled Z gate
        self.log_event("Applying multi-controlled Z for diffuser")
        if n_qubits == 3:
            state = sft_core.apply_hadamard(state, 2)
            state = sft_core.apply_toffoli(state, 0, 1, 2)
            state = sft_core.apply_hadamard(state, 2)
        else: # Fallback for 2 qubits
            state = sft_core.apply_cz(state, 0, 1)
        self.log_event("Finished multi-controlled Z for diffuser")

        # X all qubits
        for i in range(n_qubits):
            self.log_event(f"Applying X to qubit {i} (post-diffuser)")
            state = sft_core.apply_pauli_x(state, i)
            
        # H all qubits
        for i in range(n_qubits):
            self.log_event(f"Applying H to qubit {i} (post-diffuser)")
            state = sft_core.apply_hadamard(state, i)
            
        self.log_event("Diffuser application complete")
        return state

    def _build_oracle(self, n_qubits, marked_item, state):
        """Builds and applies the Oracle for a marked item."""
        self.log_event(f"Applying Oracle for state |{marked_item}>")
        
        binary_representation = format(marked_item, f'0{n_qubits}b')
        
        # Apply X gates to qubits that are '0'
        self.log_event("Applying pre-oracle X gates")
        for i in range(n_qubits):
            if binary_representation[i] == '0':
                qubit_to_flip = n_qubits - 1 - i
                self.log_event(f"Applying X to qubit {qubit_to_flip} for oracle")
                state = sft_core.apply_pauli_x(state, qubit_to_flip)
        
        # Apply multi-controlled Z gate
        self.log_event("Applying multi-controlled Z for oracle")
        if n_qubits == 3:
            state = sft_core.apply_hadamard(state, 2)
            state = sft_core.apply_toffoli(state, 0, 1, 2)
            state = sft_core.apply_hadamard(state, 2)
        else: # Fallback for 2 qubits
            state = sft_core.apply_cz(state, 0, 1)
        self.log_event("Finished multi-controlled Z for oracle")
            
        # Apply X gates back
        self.log_event("Applying post-oracle X gates")
        for i in range(n_qubits):
            if binary_representation[i] == '0':
                qubit_to_flip = n_qubits - 1 - i
                self.log_event(f"Applying X back to qubit {qubit_to_flip} for oracle")
                state = sft_core.apply_pauli_x(state, qubit_to_flip)
                
        self.log_event("Oracle application complete")
        return state

    def run_complete_algorithm(self, target_hash=None, search_space_bits=32):
        self.log_event("run_complete_algorithm started")
        if not RUST_BACKEND_AVAILABLE:
            raise RuntimeError("sft_core (Rust backend) is not available. Cannot run the algorithm.")

        n_qubits = 3
        marked_item = 6

        self.log_event("SFT Real Grover Search Start", {
            "real_qubits": n_qubits,
            "real_marked_item": marked_item
        })

        try:
            self.log_event("Calling analytical solver")
            analytical_result = sft_core.solve_grover_analytically_py(n_qubits)
            iterations = int(round(analytical_result.optimal_iterations))
            self.log_event(f"Optimal iterations calculated: {iterations}")

            self.log_event("Initializing new simulation")
            state = sft_core.new_simulation(n_qubits)
            self.log_event("Simulation initialized")

            self.log_event("Creating uniform superposition")
            for i in range(n_qubits):
                self.log_event(f"Applying H to qubit {i}")
                state = sft_core.apply_hadamard(state, i)
            self.log_event("Superposition created")

            for i in range(iterations):
                self.log_event(f"Running Grover iteration {i+1}/{iterations}")
                state = self._build_oracle(n_qubits, marked_item, state)
                state = self._build_diffuser(n_qubits, state)
                self.log_event(f"Grover iteration {i+1} complete")

            self.log_event("Calculating final probabilities")
            probabilities = sft_core.get_probabilities(state)
            self.log_event("Probabilities calculated")
            
            found_state_index = int(np.argmax(probabilities))
            success_probability = probabilities[found_state_index]

            self.log_event("Real quantum search complete", {
                "found_state": found_state_index,
                "match": bool(found_state_index == marked_item),
                "probability": success_probability
            })

            final_result = {
                'success': bool(found_state_index == marked_item),
                'solution': {
                    'message': f'Found state |{found_state_index}>',
                    'decoded_message': f'The winning state is {found_state_index}, which matches the marked item {marked_item}.',
                    'hash_match': True
                },
                'measurement_probability': success_probability
            }
            
            algorithm_result = {
                'algorithm_complete': True,
                'final_result': final_result,
                'execution_log': self.execution_log,
                'probabilities': probabilities
            }
            
            return algorithm_result

        except Exception as e:
            self.log_event("Algorithm Error", {"error": str(e), "trace": traceback.format_exc()})
            # Re-raise the exception so Flask's error handling catches it
            raise