import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

def analyze_probability_evolution(file_path="probability_evolution.csv"):
    """
    Analyzes the generated probability evolution file to find the point of
    maximum convergence and the final predicted bitstring.
    """
    print("=" * 70)
    print("ANALYZING PROBABILITY EVOLUTION DATA")
    print("=" * 70)

    try:
        # Use pandas for efficient CSV reading
        df = pd.read_csv(file_path)
        print(f"✓ Successfully loaded {len(df)} gate steps from '{file_path}'.")
    except FileNotFoundError:
        print(f"✗ ERROR: The file '{file_path}' was not found.")
        print("Please run 'plot_hqap.py' first to generate the data.")
        return

    # --- 1. Calculate Convergence Over Time ---
    print("\n[1/4] Calculating convergence confidence over time...")
    
    # Extract only the P(1) columns for analysis
    p1_cols = [col for col in df.columns if col.endswith('_P1')]
    p1_df = df[p1_cols]

    # Define convergence thresholds
    high_confidence_threshold = 0.9
    low_confidence_threshold = 0.1

    # Calculate the number of converged qubits at each step
    converged_qubits = ((p1_df > high_confidence_threshold) | (p1_df < low_confidence_threshold)).sum(axis=1)
    df['converged_qubits'] = converged_qubits

    # --- 2. Find Peak Convergence ---
    print("[2/4] Finding the gate step with maximum convergence...")
    max_convergence_step = df['converged_qubits'].idxmax()
    max_converged_count = df['converged_qubits'].max()

    print(f"  -> Peak Convergence: {max_converged_count} out of 56 qubits.")
    print(f"  -> Occurs at Gate Step: {max_convergence_step}")

    # --- 3. Extract Final State Prediction ---
    print("\n[3/4] Extracting final bitstring prediction...")
    final_probs = p1_df.iloc[-1]
    final_bitstring = "".join(['1' if p > 0.5 else '0' for p in final_probs])

    print(f"  -> Final Bitstring (from last gate step):")
    print(f"     {final_bitstring}")

    # --- 4. Identify Uncertain Qubits ---
    print("\n[4/4] Identifying most uncertain qubits at the final step...")
    uncertainty = np.abs(final_probs - 0.5)
    uncertainty_sorted = uncertainty.sort_values()

    print("  -> Qubits with probabilities closest to 0.5 (most uncertain):")
    for qubit_idx, uncert_val in uncertainty_sorted.head(10).items():
        qubit_num = int(qubit_idx.replace('Q', '').replace('_P1', ''))
        print(f"     Qubit {qubit_num:2d}: P(1) = {final_probs[qubit_idx]:.4f} (Uncertainty: {uncert_val:.4f})")

    # --- 5. Generate Convergence Plot ---
    print("\nGenerating convergence plot...")
    plt.figure(figsize=(12, 6))
    plt.plot(df['Gate'], df['converged_qubits'], label='Number of Converged Qubits')
    plt.axvline(x=max_convergence_step, color='r', linestyle='--', label=f'Peak Convergence at Gate {max_convergence_step}')
    plt.title('Qubit Probability Convergence Over Circuit Execution (ACQM+SCS)')
    plt.xlabel('Gate Application Step')
    plt.ylabel('Number of Qubits with P > 0.9 or P < 0.1')
    plt.grid(True)
    plt.legend()
    plt.tight_layout()
    
    plot_filename = "convergence_plot.png"
    plt.savefig(plot_filename)
    print(f"✓ Convergence plot saved to '{plot_filename}'")
    
    print("\n" + "=" * 70)
    print("ANALYSIS COMPLETE")
    print("=" * 70)

if __name__ == "__main__":
    analyze_probability_evolution()
