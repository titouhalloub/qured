import numpy as np
import pandas as pd
import random
import itertools
import traceback

class SFT_Hybrid_Solver:
    """
    A specialized solver that uses a high-quality bitstring as a "structural core"
    and performs an optimized search on the remaining "variable" bits.

    This approach is based on the insight that our 38/56 string is mostly correct,
    and the true solution is a small variation of it.
    """
    def __init__(self, prob_evolution_file="probability_evolution.csv"):
        self.n_qubits = 56
        self.target_zeros = 27
        self.core_bitstring_str = "01110110011110100010100001111000111100101111011101101110" # 38/56 string
        self.core_bitstring = np.array([int(b) for b in self.core_bitstring_str])

        # --- Load Historical Data for the cost function (Structural Action) ---
        try:
            print(f"Loading probability evolution from '{prob_evolution_file}'...")
            df = pd.read_csv(prob_evolution_file)
            p1_cols = [f"Q{i}_P1" for i in range(self.n_qubits)]
            self.p1_history = df[p1_cols].values
            print(f"✓ Successfully loaded {self.p1_history.shape[0]} gate steps.")
        except (FileNotFoundError, KeyError):
            print(f"✗ ERROR: The file '{prob_evolution_file}' is missing or has the wrong format.")
            print("Please run 'plot_hqap.py' first to generate the required data.")
            exit()

    def _identify_variable_bits(self, num_variable=18):
        """
        Identifies the `num_variable` bits that are least certain, based on
        the final-state probabilities. These are the bits we will optimize.
        """
        final_p1s = self.p1_history[-1]
        # Confidence is how far the probability is from 0.5 (total uncertainty)
        confidence = np.abs(final_p1s - 0.5)
        
        # The indices of the bits sorted by confidence (ascending)
        sorted_indices = np.argsort(confidence)
        
        # The least confident bits are our variable set
        variable_bits = sorted_indices[:num_variable]
        core_bits = sorted_indices[num_variable:]

        print(f"\nIdentified {len(core_bits)} core bits and {len(variable_bits)} variable bits.")
        print(f"Variable bit indices: {sorted(variable_bits)}")
        return core_bits, variable_bits

    def calculate_action(self, bitstring_array: np.ndarray) -> float:
        """
        Calculates the total "Structural Action" for a given bitstring.
        This is our most reliable cost function.
        """
        disagreement_matrix = np.abs(bitstring_array - self.p1_history)
        return np.sum(disagreement_matrix)

    def solve(self):
        """
        Performs a constrained, exhaustive search over the variable bits to find
        the combination that satisfies the 27-zero constraint and minimizes action.
        """
        core_indices, variable_indices = self._identify_variable_bits()

        # --- Build the core of the solution ---
        # Start with the 38/56 string as the template
        solution_template = np.copy(self.core_bitstring)

        # Calculate how many zeros are in the fixed core part of the template
        zeros_in_core = np.sum(solution_template[core_indices] == 0)
        
        # Calculate how many zeros we need to find in the variable bit combinations
        zeros_needed_in_variable_set = self.target_zeros - zeros_in_core

        print(f"\nThere are {zeros_in_core} zeros in the fixed core.")
        print(f"Searching for combinations of the {len(variable_indices)} variable bits that contain exactly {zeros_needed_in_variable_set} zeros.")

        best_candidate = None
        lowest_action = float('inf')

        # --- Exhaustive Search over the small variable space ---
        # Find all combinations of `zeros_needed_in_variable_set` positions among the variable bits
        variable_zero_placements = itertools.combinations(variable_indices, zeros_needed_in_variable_set)

        search_space_size = 0
        for placement in variable_zero_placements:
            search_space_size += 1
            candidate = np.copy(solution_template)
            
            # Set all variable bits to 1 initially
            candidate[variable_indices] = 1
            # Place the required zeros
            candidate[list(placement)] = 0

            # Now we have a valid candidate with 27 zeros. Calculate its cost.
            action = self.calculate_action(candidate)

            if action < lowest_action:
                lowest_action = action
                best_candidate = candidate

        print(f"\nExhaustively searched {search_space_size} valid combinations.")
        return "".join(map(str, best_candidate)) if best_candidate is not None else "No solution found"

if __name__ == "__main__":
    try:
        solver = SFT_Hybrid_Solver()
        final_bitstring = solver.solve()

        print("\n" + "="*70)
        print("FINAL SFT HYBRID SOLVER SOLUTION")
        print("="*70)
        print(f"Bitstring: {final_bitstring}")
        print(f"Zeros: {final_bitstring.count('0')}/56")
        print(f"Ones:  {final_bitstring.count('1')}/56")

    except Exception as e:
        print(f"\nAn unexpected error occurred: {e}")
        traceback.print_exc()