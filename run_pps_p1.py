"""Verify PPS Scout on P1 (4 qubits) - expect recovered bitstring 1001."""
import sft_core as sft
import time

with open('P9/P1_little_peak.qasm', 'r', encoding='utf-8') as f:
    p1_qasm = f.read()

print('Running PPS on P1 (FIND_BITSTRING)...')
start = time.time()
result = sft.run_hybrid_simulation(p1_qasm, 'FIND_BITSTRING')
elapsed = time.time() - start
print(f'Elapsed: {elapsed:.3f}s')
print(f'Recovered bitstring: {result}')
print(f'Expected: 1001')
print(f'Match: {result == "1001"}')