"""
SFT Platform AI Circuit Solver

This module implements a Variational Quantum Eigensolver (VQE) using a
neural network ansatz to find the final state of a quantum circuit.
It is designed to solve SFT-hard circuits that are intractable for
symbolic methods due to memory constraints.

This implementation carefully follows the principles laid out in the SFT whitepaper,
using an AI discovery engine to find a compact, approximate description of a
complex quantum state.
"""

import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
import time

# We will use our high-performance Rust core to get the true solution for comparison
import sft_core

class NeuralWavefunctionDiscrete(nn.Module):
    """
    A neural network that learns a wavefunction over a discrete basis.
    It takes integer basis state indices as input and outputs their amplitudes.
    """
    def __init__(self, num_qubits: int, hidden_dims: list = [64, 64]):
        super().__init__()
        self.num_qubits = num_qubits
        self.num_states = 2**num_qubits
        
        # For large systems, an embedding layer is not feasible.
        # We use the binary representation of the state index as input.
        input_dim = self.num_qubits
        
        layers = []
        for hidden_dim in hidden_dims:
            layers.extend([nn.Linear(input_dim, hidden_dim), nn.Tanh()])
            input_dim = hidden_dim
        
        # Two outputs: one for the real part, one for the imaginary part
        layers.append(nn.Linear(input_dim, 2))
        self.network = nn.Sequential(*layers)

    def forward(self, state_indices: torch.Tensor) -> torch.Tensor:
        """
        Input: A tensor of state indices, e.g., torch.tensor([0, 1, 2, ...])
        Output: A tensor of complex amplitudes of shape (num_indices, 2)
        """
        # Convert integer indices to their binary representations.
        # This is the key to avoiding the memory overflow.
        binary_vectors = ((state_indices.unsqueeze(-1) >> torch.arange(self.num_qubits)) & 1).float()
        return self.network(binary_vectors)

class CircuitVQE:
    """
    A VQE solver that finds the final state of a quantum circuit U|0>.
    It minimizes the energy of the Hamiltonian H = I - |ψ_final><ψ_final|,
    which is equivalent to maximizing the fidelity with the true final state.
    For large problems, it can use a "teacherless" mode where the energy is
    calculated by evolving the AI state backward and checking its overlap with |0>.
    """
    def __init__(self, num_qubits: int, circuit_qasm: list, true_final_state: np.ndarray = None, learning_rate: float = 0.001, batch_size: int = 8192):
        self.num_qubits = num_qubits
        self.num_states = 2**num_qubits
        self.circuit_qasm = circuit_qasm
        
        # The true final state (if provided for small demo problems)
        self.true_psi_final = torch.tensor(true_final_state, dtype=torch.cfloat) if true_final_state is not None else None
        
        self.neural_wf = NeuralWavefunctionDiscrete(num_qubits)
        self.optimizer = optim.Adam(self.neural_wf.parameters(), lr=learning_rate)
        self.energy_history = []
        self.batch_size = batch_size

    def compute_energy(self) -> torch.Tensor:
        """
        Computes the energy E = 1 - |<ψ_final|ψ_ai>|^2 using Monte Carlo sampling.
        This avoids materializing the full 2^N state vector.
        """
        # 1. Sample basis states. For large systems, this is a random sample.
        # For small systems, we can use all states.
        if self.num_qubits > 14: # Use sampling for systems larger than 16384 states
            sample_indices = torch.randint(0, self.num_states, (self.batch_size,))
        else:
            sample_indices = torch.arange(self.num_states, dtype=torch.long)

        # 2. Get the AI's (unnormalized) amplitudes for these samples
        amp_ai_raw = self.neural_wf(sample_indices)
        psi_ai_sample = torch.complex(amp_ai_raw[:, 0], amp_ai_raw[:, 1])

        # 3. Get the true final state's amplitudes for these samples
        if self.true_psi_final is not None: # "Teacher" mode for demo
            psi_final_sample = self.true_psi_final[sample_indices]
            inner_product_sum = torch.sum(torch.conj(psi_final_sample) * psi_ai_sample)
            norm_sq_sum = torch.sum(torch.abs(psi_ai_sample)**2)
            fidelity_sq = (torch.abs(inner_product_sum)**2) / (norm_sq_sum + 1e-12)
        else: # "Teacherless" attack mode
            # Convert the sampled AI state to the format Rust expects: [(index, Complex), ...]
            psi_ai_sparse = list(zip(sample_indices.tolist(), [{"re": c.real.item(), "im": c.imag.item()} for c in psi_ai_sample]))
            # Call the new, efficient Rust function
            fidelity_sq = sft_core.calculate_teacherless_fidelity_py(self.num_qubits, self.circuit_qasm, psi_ai_sparse)

        # The energy is 1 minus the fidelity squared. Minimizing this energy
        # is the same as maximizing the fidelity.
        energy = 1.0 - fidelity_sq
        return energy

    def train(self, epochs: int = 200, patience: int = 20):
        print(f"--- Starting AI Circuit Solver Training for {self.num_qubits} qubits ---")
        start_time = time.time()
        best_energy = float('inf')
        patience_counter = 0

        for epoch in range(epochs):
            self.optimizer.zero_grad()
            energy = self.compute_energy()
            energy.backward()
            self.optimizer.step()
            
            energy_val = energy.item()
            self.energy_history.append(energy_val)

            if energy_val < best_energy - 1e-7:
                best_energy = energy_val
                patience_counter = 0
            else:
                patience_counter += 1

            if epoch % 20 == 0:
                print(f"Epoch {epoch:4d}: Energy (1 - Fidelity^2) = {energy_val:.6f}")

            if patience_counter >= patience:
                print(f"Early stopping at epoch {epoch}. Fidelity has converged.")
                break
        
        print(f"--- Training Finished in {time.time() - start_time:.2f}s ---")
        final_fidelity = np.sqrt(1.0 - best_energy) if best_energy <= 1.0 else 0.0
        print(f"✅ Final Fidelity with True State: {final_fidelity:.4f}")

    def get_final_full_state(self):
        """
        Returns the full, normalized wavefunction vector.
        WARNING: Only call this for small qubit counts after training.
        """
        if self.num_qubits > 16:
            raise MemoryError("Cannot generate full state vector for more than 16 qubits.")
        all_indices = torch.arange(self.num_states, dtype=torch.long)
        amplitudes = self.neural_wf(all_indices)
        psi_unnormalized = torch.complex(amplitudes[:, 0], amplitudes[:, 1])
        norm = torch.sqrt(torch.sum(torch.abs(psi_unnormalized)**2))
        return (psi_unnormalized / (norm + 1e-9)).detach().numpy()


def get_true_final_state(num_qubits: int, circuit_desc: list) -> np.ndarray:
    """
    Uses the Rust symbolic engine to get the exact final state vector.
    This is only feasible for small qubit counts and serves as our ground truth.
    """
    print("\nCalculating ground truth with Rust symbolic engine...")
    # A temporary workaround: get the amplitude of every basis state one by one.
    # This is slow but works for small N to get the ground truth.
    final_state_vector = np.zeros(2**num_qubits, dtype=np.complex128)
    for i in range(2**num_qubits):
        amplitude = sft_core.solve_peaked_circuit_py(num_qubits, circuit_desc, i)
        final_state_vector[i] = complex(amplitude.re, amplitude.im)
        
    print("Ground truth calculation complete.")
    return final_state_vector


if __name__ == "__main__":
    print("AI Circuit Solver module. This script is now intended to be used as a library.")
    print("The main execution logic has been moved to the Flask web application.")