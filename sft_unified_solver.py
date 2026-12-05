import numpy as np
import pandas as pd
import random
import re
from collections import defaultdict
import traceback

class SFT_Unified_Solver:
    """
    Finds the hidden bitstring by minimizing a unified cost function that combines:
    1. Structural Action: Disagreement with the circuit's full probability history.
    2. Phase Action: Disagreement with the circuit's phase evolution.
    3. Ising Energy: The final-state energy considering RZZ gate correlations.
    """
    def __init__(self, prob_evolution_file="probability_evolution.csv", qasm_file="P8_Hqap_1917.qasm"):
        self.n_qubits = 56
        self.target_zeros = 27
        
        # --- Load Historical Data (for Action) ---
        try:
            print(f"Loading probability and phase evolution from '{prob_evolution_file}'...")
            df = pd.read_csv(prob_evolution_file)
            p1_cols = [f"Q{i}_P1" for i in range(self.n_qubits)]
            rho01_re_cols = [f"Q{i}_rho01_re" for i in range(self.n_qubits)]
            rho01_im_cols = [f"Q{i}_rho01_im" for i in range(self.n_qubits)]
            
            self.p1_history = df[p1_cols].values
            self.rho01_history = df[rho01_re_cols].values + 1j * df[rho01_im_cols].values
            print(f"✓ Successfully loaded {self.p1_history.shape[0]} gate steps.")
        except (FileNotFoundError, KeyError) as e:
            print(f"✗ ERROR: The file '{prob_evolution_file}' is missing or has the wrong format.")
            print("Please run the updated 'plot_hqap.py' first to generate the required data.")
            exit()

        # --- Load Final State Data (for Energy) ---
        self.rzz_connections = []
        self.local_biases = 1 - 2 * self.p1_history[-1] # Bias from final P(1) values
        self._parse_qasm(qasm_file)

    def _parse_qasm(self, qasm_file):
        """Parses the QASM file to extract RZZ connections for the energy calculation."""
        try:
            with open(qasm_file, 'r') as f:
                for line in f:
                    rzz_match = re.match(r'rzz\(([^)]+)\)\s*q\[(\d+)\],\s*q\[(\d+)\]', line)
                    if rzz_match:
                        q1, q2 = int(rzz_match.groups()[1]), int(rzz_match.groups()[2])
                        self.rzz_connections.append(tuple(sorted((q1, q2))))
            print(f"✓ Parsed {len(self.rzz_connections)} RZZ gates for energy calculation.")
        except FileNotFoundError:
            print(f"✗ WARNING: QASM file '{qasm_file}' not found. Energy term will be incomplete.")

    def calculate_cost(self, bitstring_array: np.ndarray, w_action=2.0, w_phase=1.0, w_energy=1.0) -> float:
        """
        Calculates the unified cost for a given bitstring.
        Combines Structural Action, Phase Action, and Ising Energy.
        """
        # 1. Structural Action (Magnitude)
        # Disagreement between bitstring and historical P(1) values.
        action_matrix = np.abs(bitstring_array - self.p1_history)
        structural_action = np.sum(action_matrix)

        # 2. Phase Action
        # For a classical bitstring, the density matrix is diagonal (rho_01 = 0).
        # The phase action is the total magnitude of the historical off-diagonal terms.
        phase_action = np.sum(np.abs(self.rho01_history))

        # 3. Final State Ising Energy
        # Convert bitstring (0,1) to spins (+1,-1)
        spins = 1 - 2 * bitstring_array
        local_energy = -np.sum(self.local_biases * spins)
        # J_ij = -1 for anti-ferromagnetic RZZ(-pi/2) coupling
        coupling_energy = -sum(spins[q1] * spins[q2] for q1, q2 in self.rzz_connections)
        ising_energy = local_energy + coupling_energy

        # Normalize and combine
        # We normalize by the number of steps to balance the terms
        num_steps = self.p1_history.shape[0]
        total_cost = (w_action * structural_action / num_steps) + \
                     (w_phase * phase_action / num_steps) + \
                     (w_energy * ising_energy)
        
        return total_cost

    def solve(self, iterations=200000, temp_start=100.0, temp_end=0.01):
        """
        Uses Simulated Annealing to find the bitstring with the minimum unified cost,
        while respecting the 27-zero constraint.
        """
        random.seed(42)
        np.random.seed(42)

        print("\n--- Minimizing Unified Cost (Action + Phase + Energy) via Simulated Annealing ---")
        
        # --- Intelligent Seeding: Start from the 38/56 string, adjusted to 27 zeros ---
        print("Initializing with a high-quality seed (38/56 string adjusted to 27 zeros)...")
        seed_38_str = "01110110011110100010100001111000111100101111011101101110"
        initial_state = np.array([int(b) for b in seed_38_str])
        
        # Find the 4 '1's with the lowest P(1) to flip to '0'
        num_zeros_needed = self.target_zeros - np.sum(initial_state == 0)
        if num_zeros_needed > 0:
            one_indices = np.where(initial_state == 1)[0]
            # Get final P(1) values for these specific qubits
            final_p1s = self.p1_history[-1]
            one_p1_values = [(i, final_p1s[i]) for i in one_indices]
            
            # Sort by P(1) ascending (least likely to be '1')
            one_p1_values.sort(key=lambda x: x[1])
            
            # Flip the required number of '1's to '0's
            for i in range(num_zeros_needed):
                idx_to_flip = one_p1_values[i][0]
                initial_state[idx_to_flip] = 0
                print(f"  -> Flipping bit {idx_to_flip} from 1 to 0 to meet zero constraint.")
        
        current_state = initial_state
        current_cost = self.calculate_cost(current_state)
        
        best_state = np.copy(current_state)
        best_cost = current_cost

        # Use a non-linear cooling schedule for better exploration
        cooling_rate = np.power(temp_end / temp_start, 1.0/iterations)
        temp = temp_start

        for i in range(iterations):
            temp *= cooling_rate
            
            # Propose a move that preserves the zero count: a swap
            zero_indices = np.where(current_state == 0)[0]
            one_indices = np.where(current_state == 1)[0]
            
            idx_to_flip_to_one = random.choice(zero_indices)
            idx_to_flip_to_zero = random.choice(one_indices)
            
            new_state = np.copy(current_state)
            new_state[idx_to_flip_to_one] = 1
            new_state[idx_to_flip_to_zero] = 0
            
            new_cost = self.calculate_cost(new_state)
            
            # Metropolis acceptance criterion
            if new_cost < current_cost or random.random() < np.exp((current_cost - new_cost) / temp):
                current_state = new_state
                current_cost = new_cost
                if current_cost < best_cost:
                    best_cost = current_cost
                    best_state = np.copy(current_state)
            
            if i % 10000 == 0:
                print(f"Iteration {i}... Temp: {temp:.2f}, Best Cost: {best_cost:.2f}")

        return "".join(map(str, best_state))

if __name__ == "__main__":
    try:
        solver = SFT_Unified_Solver()
        final_bitstring = solver.solve()

        print("\n" + "="*70)
        print("FINAL SFT UNIFIED SOLVER SOLUTION")
        print("="*70)
        print(f"Bitstring: {final_bitstring}")
        print(f"Zeros: {final_bitstring.count('0')}/56")
        print(f"Ones:  {final_bitstring.count('1')}/56")

    except Exception as e:
        print(f"\nAn unexpected error occurred: {e}")
        traceback.print_exc()
