import numpy as np
import pandas as pd
import random
import traceback # Added for better error reporting

class SFT_Action_Solver:
    """
    Finds the hidden bitstring by minimizing the "Structural Action," a path-integral
    inspired metric that scores a candidate against the circuit's full evolution.
    """
    def __init__(self, prob_evolution_file="probability_evolution.csv"):
        self.n_qubits = 56
        self.target_zeros = 27
        try:
            print(f"Loading probability evolution from '{prob_evolution_file}'...")
            df = pd.read_csv(prob_evolution_file)
            # Extract only the P(1) columns and convert to a NumPy array for performance
            p1_cols = [f"Q{i}_P1" for i in range(self.n_qubits)]
            self.p1_history = df[p1_cols].values
            print(f"✓ Successfully loaded {self.p1_history.shape[0]} gate steps.")
        except FileNotFoundError:
            print(f"✗ ERROR: The file '{prob_evolution_file}' was not found.")
            print("Please run 'plot_hqap.py' first to generate the data.")
            exit()
        except Exception as e:
            print(f"An error occurred during file loading: {e}")
            traceback.print_exc()
            exit()

    def calculate_action(self, bitstring_array: np.ndarray) -> float:
        """
        Calculates the total "Structural Action" for a given bitstring.
        Action is the sum of disagreements between the bitstring and the
        time-evolving probabilities. Lower action is better.
        """
        # p1_history has shape (num_steps, num_qubits)
        # bitstring_array has shape (num_qubits,)
        
        # Calculate the disagreement at each step for each qubit.
        # If bit is 0, disagreement is P(1).
        # If bit is 1, disagreement is P(0) = 1 - P(1).
        # This can be vectorized: disagreement = |bit_array - P1_history|
        disagreement_matrix = np.abs(bitstring_array - self.p1_history)
        
        # The total action is the sum over all qubits and all time steps.
        total_action = np.sum(disagreement_matrix)
        return total_action

    def solve(self, iterations=100000, temp_start=100.0, temp_end=0.1):
        """
        Uses Simulated Annealing to find the bitstring with the minimum action,
        while respecting the 27-zero constraint.
        """
        print("\n--- Minimizing Structural Action via Simulated Annealing ---")
        
        # Start with a random bitstring that has exactly 27 zeros
        initial_state = np.array([0] * self.target_zeros + [1] * (self.n_qubits - self.target_zeros))
        np.random.shuffle(initial_state)
        
        current_state = initial_state
        current_action = self.calculate_action(current_state)
        
        best_state = np.copy(current_state)
        best_action = current_action

        for i in range(iterations):
            temp = temp_start * (temp_end / temp_start) ** (i / iterations)
            
            # Propose a move that preserves the zero count: a swap
            zero_indices = np.where(current_state == 0)[0]
            one_indices = np.where(current_state == 1)[0]
            
            idx_to_flip_to_one = random.choice(zero_indices)
            idx_to_flip_to_zero = random.choice(one_indices)
            
            # Create the new state
            new_state = np.copy(current_state)
            new_state[idx_to_flip_to_one] = 1
            new_state[idx_to_flip_to_zero] = 0
            
            new_action = self.calculate_action(new_state)
            
            # Metropolis acceptance criterion
            if new_action < current_action or random.random() < np.exp((current_action - new_action) / temp):
                current_state = new_state
                current_action = new_action
                if current_action < best_action:
                    best_action = current_action
                    best_state = np.copy(current_state)
            
            if i % 10000 == 0:
                print(f"Iteration {i}... Temp: {temp:.2f}, Best Action: {best_action:.2f}")

        return "".join(map(str, best_state))

if __name__ == "__main__":
    solver = SFT_Action_Solver()
    final_bitstring = solver.solve()

    print("\n" + "="*70)
    print("FINAL ACQM+SCS SOLUTION (VIA ACTION MINIMIZATION)")
    print("="*70)
    print(f"Bitstring: {final_bitstring}")
    print(f"Zeros: {final_bitstring.count('0')}/56")
    print(f"Ones:  {final_bitstring.count('1')}/56")