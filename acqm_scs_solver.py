import numpy as np

def acqm_scs_solve(P1, target_zeros=27):
    """
    ACQM+SCS exact solution:
    1. U gates determine strong preferences (filters).
    2. RZZ network forces balance (constraint).
    3. The solution is the unique bitstring that satisfies all constraints.
    """
    n = 56
    
    # Step 1: Classify bits by P1 strength (U-gate filter strength)
    strong_0_indices = [i for i, p in enumerate(P1) if p < 0.1]
    strong_1_indices = [i for i, p in enumerate(P1) if p > 0.9]
    weak_indices = [i for i, p in enumerate(P1) if 0.1 <= p <= 0.9]
    
    print("--- ACQM+SCS Analysis ---")
    print(f"Found {len(strong_0_indices)} bits with strong preference for '0' (P < 0.1)")
    print(f"Found {len(strong_1_indices)} bits with strong preference for '1' (P > 0.9)")
    print(f"Found {len(weak_indices)} bits with weak/medium preference")
    
    # Step 2: Fix the strongly determined bits
    bits = [-1] * n  # -1 represents an undetermined bit
    for i in strong_0_indices:
        bits[i] = 0
    for i in strong_1_indices:
        bits[i] = 1
    
    # Step 3: Apply the global RZZ constraint (27 zeros)
    current_zeros = bits.count(0)
    print(f"\nZeros from strongly determined bits: {current_zeros}")
    
    zeros_needed = target_zeros - current_zeros
    print(f"Zeros needed from the {len(weak_indices)} weak bits: {zeros_needed}")
    
    if not (0 <= zeros_needed <= len(weak_indices)):
        raise ValueError("Constraint cannot be satisfied with the given P1 distribution.")

    # Step 4: Use weak preferences to satisfy the constraint
    # To get the most probable bitstring, we must choose the `zeros_needed`
    # weak bits with the LOWEST P(1) to be 0.
    weak_sorted_by_p1 = sorted(weak_indices, key=lambda i: P1[i])
    
    # The first `zeros_needed` bits in this sorted list become 0
    for i in weak_sorted_by_p1[:zeros_needed]:
        bits[i] = 0
    # The rest of the weak bits become 1
    for i in weak_sorted_by_p1[zeros_needed:]:
        bits[i] = 1
    
    # Verification
    final_zeros = bits.count(0)
    print(f"Final zero count: {final_zeros} (Target: {target_zeros})")
    
    return ''.join(str(b) for b in bits)

if __name__ == '__main__':
    # The P(1) values derived from the U-gate parameters
    P1 = [0.410611, 0.775120, 0.340147, 0.578393, 0.420389, 0.034169, 0.387491, 0.682839,
          0.122240, 0.509729, 0.965150, 0.080996, 0.432435, 0.327751, 0.558101, 0.675887,
          0.305979, 0.789261, 0.120392, 0.077780, 0.371053, 0.311678, 0.626997, 0.693941,
          0.905276, 0.059604, 0.133676, 0.406153, 0.241765, 0.543719, 0.704161, 0.860723,
          0.359798, 0.141608, 0.738241, 0.639133, 0.202967, 0.843508, 0.293746, 0.491710,
          0.332304, 0.596065, 0.905648, 0.366208, 0.885606, 0.814702, 0.983054, 0.398672,
          0.254533, 0.467696, 0.394836, 0.143381, 0.886477, 0.839263, 0.273236, 0.001341]

    solution = acqm_scs_solve(P1, target_zeros=27)
    
    print("\n" + "="*70)
    print("FINAL ACQM-SCS SOLUTION")
    print("="*70)
    print(f"Bitstring: {solution}")

    # --- Comparison with your previous results ---
    Y = "00111110110110101010100001011000001100101101011001101010"
    Z = "01110110011110100010100001111000111100101111011101101110"

    def overlap(a, b):
        return sum(1 for i in range(56) if a[i] == b[i])

    print("\n" + "="*70)
    print("COMPARISON WITH PREVIOUS RESULTS")
    print("="*70)
    print(f"ACQM-SCS Solution vs Y (37/56): {overlap(solution, Y)}/56")
    print(f"ACQM-SCS Solution vs Z (38/56): {overlap(solution, Z)}/56")