import numpy as np
import re
from math import cos, sin, pi
from collections import defaultdict
import random
import pandas as pd
import traceback

class SFT_Constraint_Solver:
    """
    Solves for the hidden bitstring by treating the quantum circuit as a
    constraint satisfaction problem, as described by the ACQM+SCS framework.
    This models the problem as finding the ground state of a classical Ising model.
    """
    def __init__(self, qasm_file: str):
        self.qasm_file = qasm_file
        self.n_qubits = 56
        self.rzz_connections = []
        self.rzz_weights = defaultdict(int) # To store weighted connections
        self.neighbors = defaultdict(list)
        self.local_biases = np.zeros(self.n_qubits)

    def _parse_qasm(self):
        """Parses the QASM file to extract U-gate parameters and RZZ connections."""
        # No need to parse U-gates, as we get biases from the probability file.
        # This simplifies the model and makes it purely data-driven.
        rzz_pattern = re.compile(r'rzz\(([^)]+)\)\s*q\[(\d+)\],\s*q\[(\d+)\]')

        with open(self.qasm_file, 'r') as f:
            for line in f:
                line = line.strip()
                rzz_match = rzz_pattern.match(line)
                if rzz_match:
                    q1, q2 = int(rzz_match.groups()[1]), int(rzz_match.groups()[2])
                    pair = tuple(sorted((q1, q2)))
                    if pair not in self.rzz_connections:
                        self.rzz_connections.append(pair)
                    self.rzz_weights[pair] += 1 # Increment weight for this pair
        
        # Build neighbor graph for efficient lookup
        for q1, q2 in self.rzz_connections:
            self.neighbors[q1].append(q2)
            self.neighbors[q2].append(q1)

        print(f"Parsed {sum(self.rzz_weights.values())} total RZZ gates across {len(self.rzz_connections)} unique pairs.")

    def _load_biases_from_data(self, prob_file="probability_evolution.csv"):
        """
        Calculates the local bias h_i for each qubit from the final probabilities
        in the provided CSV data file. This is a more accurate physical model.
        """
        try:
            df = pd.read_csv(prob_file)
            # Get the last row which contains the final probabilities
            last_step = df.iloc[-1]
            p1_cols = [f"Q{i}_P1" for i in range(self.n_qubits)]
            final_p1s = last_step[p1_cols].values.astype(float)
            
            # The bias h_i is related to the expectation value of Z, <Z> = P(0) - P(1)
            # <Z> = (1 - P(1)) - P(1) = 1 - 2*P(1). This is our local field.
            self.local_biases = 1 - 2 * final_p1s
            print(f"✓ Successfully loaded local biases from '{prob_file}'.")
        except FileNotFoundError:
            raise
        except (KeyError, IndexError):
            raise ValueError(f"The file '{prob_file}' does not have the expected format.")

    def _calculate_energy(self, spins: np.ndarray, coupling_strength: float) -> float:
        """
        Calculates the total energy of the spin configuration for the Ising model.
        Energy = -sum(h_i * s_i) - sum(J_ij * s_i * s_j)
        """
        # Energy from local biases (U-gates)
        local_energy = -np.sum(self.local_biases * spins)
        # Energy from pairwise constraints (RZZ-gates), J_ij = -1 for anti-ferromagnetic
        # Now includes the weights from multiple RZZ gates on the same pair.
        coupling_energy = -coupling_strength * sum(self.rzz_weights[pair] * spins[pair[0]] * spins[pair[1]] for pair in self.rzz_connections)
        return local_energy + coupling_energy

    def solve(self, max_iterations=50000, target_zeros=27, coupling_strengths=np.linspace(0.5, 2.5, 9)):
        """
        Finds the optimal bitstring using Simulated Annealing (SA) with a
        constraint-preserving search over different coupling strengths.
        """
        # --- FIX: Set a random seed for reproducibility ---
        # This ensures that the "random" parts of the algorithm (initial shuffle,
        # move selection, and acceptance criteria) are the same every time.
        random.seed(42)
        np.random.seed(42)

        self._parse_qasm()
        self._load_biases_from_data()

        best_overall_candidate = None
        lowest_energy = float('inf')
        print("\n--- Searching for Optimal Coupling Strength (J) ---")
        for J in coupling_strengths:
            print(f"\nTesting Coupling Strength J = {J:.2f}...")
            # Initial state: A random bitstring that satisfies the 27-zero constraint
            initial_bits = np.array([0] * target_zeros + [1] * (self.n_qubits - target_zeros))
            np.random.shuffle(initial_bits)
            current_spins = 1 - 2 * initial_bits # Convert bits to spins (0->+1, 1->-1)

            current_energy = self._calculate_energy(current_spins, J)
            best_spins_for_J = np.copy(current_spins)
            best_energy_for_J = current_energy
            
            temp = 1.0
            cooling_rate = 0.999

            for iteration in range(max_iterations):
                # Propose a move that preserves the zero count: a swap of a 0 and a 1
                zero_indices = np.where(current_spins == 1)[0]
                one_indices = np.where(current_spins == -1)[0]
                
                idx_to_flip_to_one = random.choice(zero_indices)
                idx_to_flip_to_zero = random.choice(one_indices)

                # Calculate energy change of this swap efficiently
                s_i, s_j = current_spins[idx_to_flip_to_one], current_spins[idx_to_flip_to_zero]
                h_i, h_j = self.local_biases[idx_to_flip_to_one], self.local_biases[idx_to_flip_to_zero]
                
                sum_neighbors_i = sum(current_spins[n] for n in self.neighbors[idx_to_flip_to_one])
                sum_neighbors_j = sum(current_spins[n] for n in self.neighbors[idx_to_flip_to_zero])

                delta_energy = (s_j - s_i) * (h_i - h_j) + J * (s_j - s_i) * (sum_neighbors_i - sum_neighbors_j)

                if delta_energy < 0 or random.random() < np.exp(-delta_energy / temp):
                    current_spins[idx_to_flip_to_one], current_spins[idx_to_flip_to_zero] = s_j, s_i
                    current_energy += delta_energy
                    if current_energy < best_energy_for_J:
                        best_energy_for_J = current_energy
                        best_spins_for_J = np.copy(current_spins)
                
                temp *= cooling_rate

            print(f"  -> Final energy for J={J:.2f}: {best_energy_for_J:.2f}")
            if best_energy_for_J < lowest_energy:
                lowest_energy = best_energy_for_J
                best_overall_candidate = best_spins_for_J

        bits = [0 if s == 1 else 1 for s in best_overall_candidate]
        return "".join(map(str, bits))


if __name__ == "__main__":
    QASM_FILE = "P8_Hqap_1917.qasm"
    
    try:
        solver = SFT_Constraint_Solver(QASM_FILE)
        final_bitstring = solver.solve()

        print("\n" + "="*70)
        print("FINAL ACQM+SCS SOLUTION (VIA SIMULATED ANNEALING)")
        print("="*70)
        print(f"Bitstring: {final_bitstring}")
        print(f"Zeros: {final_bitstring.count('0')}/56")
        print(f"Ones:  {final_bitstring.count('1')}/56")
        
        # Compare with your best known result
        Z_38 = "01110110011110100010100001111000111100101111011101101110"
        overlap = sum(1 for i in range(56) if final_bitstring[i] == Z_38[i])
        print(f"\nOverlap with 38/56 string: {overlap}/56")

    except FileNotFoundError:
        print(f"\nERROR: The file '{QASM_FILE}' was not found.")
    except ValueError as e:
        print(f"\nERROR: {e}")
    except Exception as e:
        print(f"\nAn unexpected error occurred: {e}")
        traceback.print_exc()