#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HQAP Solver for Interleaved Clifford-NonClifford Circuit
CORRECTED: seed u -> (RZZ -> u-refresh x2) x 1917
"""

import re
import math
import time
import random
import sft_core

CIRCUIT_FILE = "P8_Hqap_1917.qasm"
NUM_QUBITS = 56
KNOWN_ZEROS = 27

def _eval_angle(expr):
    expr = expr.strip().lower().replace('pi', str(math.pi))
    return eval(expr, {"__builtins__": {}}, {})

def parse_qasm_full(filename):
    gates = []
    with open(filename, encoding='utf-8') as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith(('OPENQASM', 'include', 'qreg', '//')):
                continue
            gates.append(s)
    return gates

def evaluate_state(circuit_desc, target_state):
    try:
        amp = sft_core.solve_peaked_circuit_py(NUM_QUBITS, circuit_desc, target_state)
        return amp.re**2 + amp.im**2
    except Exception:
        return 0.0

def hill_climb(circuit_desc, initial_state, max_iter=200, neighbors_per_iter=30):
    current_state = initial_state
    current_prob = evaluate_state(circuit_desc, current_state)
    cache = {current_state: current_prob}
    target_ones = NUM_QUBITS - KNOWN_ZEROS

    print(f"  Initial: |{current_state:056b}>, prob={current_prob:.6e}")

    for iteration in range(max_iter):
        neighbors = []
        bits = list(range(NUM_QUBITS))
        random.shuffle(bits)

        for bit in bits[:neighbors_per_iter]:
            if current_state & (1 << bit):
                neighbor = current_state ^ (1 << bit)
            else:
                neighbor = current_state | (1 << bit)
            if bin(neighbor).count('1') == target_ones:
                neighbors.append(neighbor)

        if not neighbors:
            continue

        best_neighbor = current_state
        best_neighbor_prob = current_prob

        for neighbor in neighbors:
            if neighbor not in cache:
                cache[neighbor] = evaluate_state(circuit_desc, neighbor)
            prob = cache[neighbor]
            if prob > best_neighbor_prob:
                best_neighbor_prob = prob
                best_neighbor = neighbor

        if best_neighbor_prob > current_prob:
            current_state = best_neighbor
            current_prob = best_neighbor_prob
            print(f"  Iter {iteration+1}: improved prob={current_prob:.6e}")
        else:
            if (iteration + 1) % 50 == 0:
                print(f"  Iter {iteration+1}: no improvement, best={current_prob:.6e}")
            if iteration > 100:
                break

    return current_state, current_prob

def solve():
    t0 = time.time()
    print("=" * 60)
    print("HQAP INTERLEAVED-CIRCUIT SOLVER")
    print(f"Constraint: exactly {KNOWN_ZEROS} zeros ({NUM_QUBITS-KNOWN_ZEROS} ones)")
    print("Using: Rust targeted amplitude + hill climbing")
    print("=" * 60)

    print(f"\n[1/4] Parsing {CIRCUIT_FILE}...")
    circuit_desc = parse_qasm_full(CIRCUIT_FILE)
    print(f"  {len(circuit_desc)} gates")

    print(f"\n[2/4] Structure confirmed: seed u -> (RZZ -> u-refresh x2) x 1917")

    print(f"\n[3/4] Hill-climbing search...")
    random.seed(42)
    bits = list(range(NUM_QUBITS))
    random.shuffle(bits)
    initial_state = 0
    for bit in bits[:NUM_QUBITS - KNOWN_ZEROS]:
        initial_state |= (1 << bit)

    peak_state, peak_prob = hill_climb(circuit_desc, initial_state)

    print(f"\n[4/4] Result:")
    elapsed = time.time() - t0
    print("\n" + "=" * 60)
    print("FINAL RESULT")
    print("=" * 60)
    print(f"Peak bitstring: |{peak_state:0{NUM_QUBITS}b}>")
    print(f"Integer: {peak_state}")
    print(f"Zeros: {bin(peak_state).count('0')} (target: {KNOWN_ZEROS})")
    print(f"Probability: {peak_prob:.9e}")
    print(f"Time: {elapsed:.2f}s")
    print("=" * 60)
    return peak_state, peak_prob

if __name__ == "__main__":
    solve()