import numpy as np
import re
from collections import defaultdict
import itertools

def parse_rzz_connections(qasm_file):
    """Parses the QASM file to get a list of all RZZ connected pairs."""
    connections = []
    with open(qasm_file, 'r') as f:
        for line in f:
            rzz_match = re.search(r'rzz\([^)]+\)\s*q\[(\d+)\],\s*q\[(\d+)\]', line)
            if rzz_match:
                q1, q2 = int(rzz_match.group(1)), int(rzz_match.group(2))
                connections.append(tuple(sorted((q1, q2))))
    return connections

def calculate_correlation_score(bitstring, rzz_connections):
    """
    Calculates a score based on how well the bitstring satisfies the
    RZZ anti-correlation constraints. Higher score is better.
    """
    score = 0
    for q1, q2 in rzz_connections:
        if bitstring[q1] != bitstring[q2]:
            score += 1  # Reward for anti-alignment
    return score

def find_final_solution():
    """
    Starts with the best 38/56 candidate that has 27 zeros and
    searches for the final corrections by optimizing RZZ satisfaction.
    """
    qasm_file = "P8_Hqap_1917.qasm"
    
    # Define the two best-known bitstrings
    Y_37 = "00111110110110101010100001011000001100101101011001101010"
    Z_38 = "01110110011110100010100001111000111100101111011101101110"
    
    # The best starting point is the 38/56 string, adjusted to have 27 zeros.
    # The 4 bits that differ between Candidate 1 and Z_38 are 26, 32, 33, 47.
    # Let's construct the baseline programmatically.
    baseline_list = list(Z_38)
    for bit_to_flip_to_zero in [26, 32, 33, 47]:
        baseline_list[bit_to_flip_to_zero] = '0'
    baseline = "".join(baseline_list)
    
    # The uncertain bits are where Y and Z disagree.
    uncertain_bits = [i for i in range(len(Y_37)) if Y_37[i] != Z_38[i]]
    
    # Separate the uncertain bits into those that are 0 and 1 in the baseline
    zeros_in_uncertain = [i for i in uncertain_bits if baseline[i] == '0']
    ones_in_uncertain = [i for i in uncertain_bits if baseline[i] == '1']
    
    print("=" * 70)
    print("FINAL OPTIMIZATION: Optimizing RZZ Correlations")
    print("=" * 70)
    print(f"Starting from baseline (Candidate 1, 27 zeros): {baseline}")
    print(f"Uncertain bits to optimize: {uncertain_bits}")
    print(f"  - Zeros to potentially flip to 1: {zeros_in_uncertain}")
    print(f"  - Ones to potentially flip to 0: {ones_in_uncertain}")

    # Parse the RZZ connection graph from the QASM file
    try:
        rzz_connections = parse_rzz_connections(qasm_file)
        print(f"\nParsed {len(rzz_connections)} RZZ gates from '{qasm_file}'.")
    except FileNotFoundError:
        print(f"ERROR: Could not find '{qasm_file}'. Make sure it's in the directory.")
        return

    # --- Search for the best swap ---
    # We will try swapping one '0' and one '1' from the uncertain set.
    # This preserves the 27-zero count.
    
    best_candidate = baseline
    best_score = calculate_correlation_score(baseline, rzz_connections)
    
    print(f"Initial baseline RZZ satisfaction score: {best_score}")
    print("Searching for a 1-to-1 swap in uncertain bits that improves the score...")

    candidate_list = []

    # Iterate through all possible swaps
    for zero_to_flip in zeros_in_uncertain:
        for one_to_flip in ones_in_uncertain:
            
            # Create the new candidate by swapping
            new_candidate_list = list(baseline)
            new_candidate_list[zero_to_flip] = '1'
            new_candidate_list[one_to_flip] = '0'
            new_candidate = "".join(new_candidate_list)
            
            # Score the new candidate
            new_score = calculate_correlation_score(new_candidate, rzz_connections)
            candidate_list.append((new_candidate, new_score, zero_to_flip, one_to_flip))

    # Sort candidates by their correlation score
    candidate_list.sort(key=lambda x: x[1], reverse=True)

    print("\n" + "=" * 70)
    print("TOP CANDIDATES RANKED BY RZZ SATISFACTION")
    print("=" * 70)

    for i in range(min(5, len(candidate_list))):
        bits, score, z_flip, o_flip = candidate_list[i]
        print(f"\nRank {i+1}:")
        print(f"  Score: {score} (Improvement: {score - best_score})")
        print(f"  Flip:  Bit {z_flip} (0→1) and Bit {o_flip} (1→0)")
        print(f"  Bits:  {bits}")

    print("\n" + "=" * 70)
    print("RECOMMENDATION")
    print("=" * 70)
    if candidate_list and candidate_list[0][1] > best_score:
        print("The top-ranked candidate improves the RZZ satisfaction score.")
        print("This is the most likely hidden bitstring.")
        print("\nSUBMIT THIS BITSTRING:")
        print(candidate_list[0][0])
    else:
        print("No single swap improved the RZZ score. The baseline might be the best we can do,")
        print("or a more complex multi-bit flip is required.")

if __name__ == "__main__":
    find_final_solution()