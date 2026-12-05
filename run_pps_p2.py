"""Run PPS Scout on P2 (28 qubits) to find the hidden bitstring."""
import sft_core as sft
import time

with open('P9/P2_swift_rise.qasm', 'r', encoding='utf-8') as f:
    p2_qasm = f.read()

print('=== P2 Pauli Path Simulation (28 qubits, 2310 gates) ===')
print('Running PPS Scout with FIND_BITSTRING...')
start = time.time()
result = sft.run_hybrid_simulation(p2_qasm, 'FIND_BITSTRING')
elapsed = time.time() - start
print(f'\nElapsed: {elapsed:.1f}s')
print(f'Recovered bitstring: {result}')
print(f'Length: {len(result)} bits')