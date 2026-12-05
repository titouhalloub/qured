import re
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

class ParameterAnalyzer:
    """
    Analyzes the statistical properties of U-gate parameters based on
    a reference bitstring to find distinguishing features.
    """

    def __init__(self, qasm_file, reference_bitstring, ground_truth_bitstring):
        self.qasm_file = qasm_file
        self.reference_bitstring = reference_bitstring
        self.ground_truth_bitstring = ground_truth_bitstring
        self.n_qubits = 56
        self.u_gates = {i: [] for i in range(self.n_qubits)}

    def parse_param(self, param_str):
        """Parse parameter with pi expressions."""
        param_str = param_str.strip()
        if 'pi' in param_str:
            param_str = param_str.replace('pi', str(np.pi))
        # Use eval carefully, assuming QASM parameters are safe.
        return eval(param_str)

    def parse_qasm(self):
        """Parse the QASM file to extract all U-gate parameters."""
        u_pattern = re.compile(r'u\(([^,]+),([^,]+),([^)]+)\)\s*q\[(\d+)\]')
        with open(self.qasm_file, 'r') as f:
            for line in f:
                u_match = u_pattern.match(line.strip())
                if u_match:
                    theta_str, phi_str, lam_str, qubit_str = u_match.groups()
                    qubit = int(qubit_str)
                    try:
                        theta = self.parse_param(theta_str)
                        phi = self.parse_param(phi_str)
                        lam = self.parse_param(lam_str)
                        self.u_gates[qubit].append({'theta': theta, 'phi': phi, 'lambda': lam})
                    except Exception as e:
                        print(f"Could not parse params in line: {line.strip()} -> {e}")
        print(f"Parsed parameters for {sum(len(g) for g in self.u_gates.values())} U-gates.")

    def analyze(self):
        """
        Separates qubits into 'correct' and 'incorrect' groups and
        compares the statistical distributions of their gate parameters.
        """
        self.parse_qasm()

        correct_indices = {i for i, (ref, truth) in enumerate(zip(self.reference_bitstring, self.ground_truth_bitstring)) if ref == truth}
        incorrect_indices = set(range(self.n_qubits)) - correct_indices

        print(f"\nAnalysis based on {len(correct_indices)} correct bits and {len(incorrect_indices)} incorrect bits.")

        param_data = {'group': [], 'theta': [], 'phi': [], 'lambda': []}

        for i in range(self.n_qubits):
            group = 'Correct' if i in correct_indices else 'Incorrect'
            for gate_params in self.u_gates[i]:
                param_data['group'].append(group)
                param_data['theta'].append(gate_params['theta'] % (2 * np.pi))
                param_data['phi'].append(gate_params['phi'] % (2 * np.pi))
                param_data['lambda'].append(gate_params['lambda'] % (2 * np.pi))

        # --- Statistical Comparison ---
        print("\n" + "="*50)
        print("STATISTICAL ANALYSIS OF GATE PARAMETERS")
        print("="*50)

        for param in ['theta', 'phi', 'lambda']:
            print(f"\n--- Analyzing '{param}' ---")
            correct_vals = [p for g, p in zip(param_data['group'], param_data[param]) if g == 'Correct']
            incorrect_vals = [p for g, p in zip(param_data['group'], param_data[param]) if g == 'Incorrect']

            print(f"  Correct Bits Group:   Mean = {np.mean(correct_vals):.3f}, Std Dev = {np.std(correct_vals):.3f}")
            print(f"  Incorrect Bits Group: Mean = {np.mean(incorrect_vals):.3f}, Std Dev = {np.std(incorrect_vals):.3f}")

            # --- Visualization ---
            plt.figure(figsize=(10, 6))
            sns.kdeplot(correct_vals, label='Correct Bits', fill=True)
            sns.kdeplot(incorrect_vals, label='Incorrect Bits', fill=True)
            plt.title(f"Distribution of '{param}' Parameter")
            plt.xlabel("Parameter Value (radians)")
            plt.ylabel("Density")
            plt.legend()
            plt.grid(True)
            # Save the plot to a file
            plot_filename = f"parameter_distribution_{param}.png"
            plt.savefig(plot_filename)
            print(f"  -> Saved distribution plot to '{plot_filename}'")
            plt.close()


if __name__ == "__main__":
    # The known high-scoring bitstring (let's assume this is our reference)
    # This is the bitstring that scored 38/56 against the *true* solution.
    Z_38 = "01110110011110100010100001111000111100101111011101101110"

    # The bitstring from the simplified (non-entangled) analysis.
    # This serves as our "baseline" to see which bits were "flipped" by entanglement.
    NON_ENTANGLED_BASELINE = "01110011001000110101110100010110101101111010011100111101"

    # We assume Z_38 is "more correct". The differences highlight the impact of RZZ gates.
    # The "ground_truth" for this analysis is Z_38 itself. We are checking for patterns
    # within the parameters that produce this specific successful string.
    # The "reference" is the simpler string, to see what changed.
    analyzer = ParameterAnalyzer(
        qasm_file="P8_Hqap_1917.qasm",
        reference_bitstring=NON_ENTANGLED_BASELINE,
        ground_truth_bitstring=Z_38
    )
    analyzer.analyze()


