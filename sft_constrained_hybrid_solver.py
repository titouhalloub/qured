import numpy as np
import pandas as pd
import itertools
import traceback
from math import comb # To calculate search space size


class SFT_Constrained_Hybrid_Solver:
    """
    A highly specialized solver that finds the optimal bitstring under two hard constraints:
    1. The solution must have an overlap of EXACTLY 38 bits with the baseline 38/56 string.
    2. The solution must contain EXACTLY 27 zeros.

    This is achieved by flipping exactly 7 of the baseline's zeros and 11 of its ones.
    """
    def __init__(self, prob_evolution_file="probability_evolution.csv"):
        self.n_qubits = 56
        self.target_zeros = 27
        self.baseline_str = "01110110011110100010100001111000111100101111011101101110" # 38/56 string
        self.baseline = np.array([int(b) for b in self.baseline_str])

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

    def calculate_action(self, bitstring_array: np.ndarray) -> float:
        """
        Calculates the total "Structural Action" for a given bitstring.
        This is our most reliable cost function.
        """
        disagreement_matrix = np.abs(bitstring_array - self.p1_history)
        return np.sum(disagreement_matrix)

    def solve(self):
        """
        Performs a constrained search using Simulated Annealing to find the
        optimal bitstring that satisfies the overlap and zero-count constraints.
        """
        print("\n--- Starting Constrained Hybrid Search ---")
        # Identify the indices of zeros and ones in the baseline 38/56 string
        baseline_zero_indices = np.where(self.baseline == 0)[0]
        baseline_one_indices = np.where(self.baseline == 1)[0]

        # From our mathematical analysis, we must flip 7 zeros and 11 ones.
        k_flips = 7  # Number of 0s to flip to 1s
        l_flips = 11 # Number of 1s to flip to 0s

        print(f"Baseline has {len(baseline_zero_indices)} zeros and {len(baseline_one_indices)} ones.")
        print(f"To satisfy constraints, we must flip {k_flips} zeros and {l_flips} ones.")

        # --- Heuristic Seeding: Start with the most probable set of flips ---
        final_p1s = self.p1_history[-1]
        
        # Find best 7 zeros to flip to 1 (those with highest P(1))
        zeros_with_p1 = sorted([(i, final_p1s[i]) for i in baseline_zero_indices], key=lambda x: x[1], reverse=True)
        initial_zeros_to_flip = {i for i, p1 in zeros_with_p1[:k_flips]}
        
        # Find best 11 ones to flip to 0 (those with lowest P(1))
        ones_with_p1 = sorted([(i, final_p1s[i]) for i in baseline_one_indices], key=lambda x: x[1])
        initial_ones_to_flip = {i for i, p1 in ones_with_p1[:l_flips]}

        print("\nInitializing with a high-quality heuristic seed.")

        # --- Simulated Annealing to explore variations ---
        iterations = 50000
        temp_start = 100.0
        temp_end = 0.1

        current_zeros_flipped = initial_zeros_to_flip
        current_ones_flipped = initial_ones_to_flip

        def build_candidate(zeros_flipped, ones_flipped):
            candidate = np.copy(self.baseline)
            for i in zeros_flipped: candidate[i] = 1
            for i in ones_flipped: candidate[i] = 0
            return candidate

        current_state = build_candidate(current_zeros_flipped, current_ones_flipped)
        current_action = self.calculate_action(current_state)
        
        best_state = np.copy(current_state)
        best_action = current_action

        print("\nRunning Simulated Annealing to find optimal flip combination...")
        for i in range(iterations):
            temp = temp_start * (temp_end / temp_start) ** (i / iterations)

            # Propose a complex swap move that preserves constraints
            # Swap a flipped zero with an unflipped zero
            z_to_unflip = random.choice(list(current_zeros_flipped))
            z_to_flip = random.choice(list(set(baseline_zero_indices) - current_zeros_flipped))
            new_zeros_flipped = (current_zeros_flipped - {z_to_unflip}) | {z_to_flip}

            # Swap a flipped one with an unflipped one
            o_to_unflip = random.choice(list(current_ones_flipped))
            o_to_flip = random.choice(list(set(baseline_one_indices) - current_ones_flipped))
            new_ones_flipped = (current_ones_flipped - {o_to_unflip}) | {o_to_flip}

            new_state = build_candidate(new_zeros_flipped, new_ones_flipped)
            new_action = self.calculate_action(new_state)

            if new_action < current_action or random.random() < np.exp((current_action - new_action) / temp):
                current_zeros_flipped, current_ones_flipped = new_zeros_flipped, new_ones_flipped
                current_action = new_action
                if current_action < best_action:
                    best_action = current_action
                    best_state = np.copy(new_state)
            
            if i % 5000 == 0:
                print(f"Iteration {i}... Temp: {temp:.2f}, Best Action: {best_action:.2f}")

        return "".join(map(str, best_state))

if __name__ == "__main__":
    try:
        solver = SFT_Constrained_Hybrid_Solver()
        final_bitstring = solver.solve()

        print("\n" + "="*70)
        print("FINAL SFT CONSTRAINED HYBRID SOLVER SOLUTION")
        print("="*70)
        print(f"Bitstring: {final_bitstring}")
        print(f"Zeros: {final_bitstring.count('0')}/56")
        print(f"Ones:  {final_bitstring.count('1')}/56")

    except Exception as e:
        print(f"\nAn unexpected error occurred: {e}")
        traceback.print_exc()