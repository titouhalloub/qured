"""Test PPS engine on a small circuit to verify correctness."""
import sft_core as sft
import time

# Simple 2-qubit circuit: H on q0, then CNOT(q0,q1)
# This creates a Bell state |00> + |11> / sqrt(2)
# <Z_0> = 0, <Z_1> = 0
small_qasm = """
OPENQASM 2.0;
include "qelib1.inc";
qreg q[2];
h q[0];
cx q[0],q[1];
"""

print('=== Small PPS Test (2 qubits, Bell state) ===')
print('Expected: <Z_0> = 0, <Z_1> = 0')
start = time.time()
result = sft.run_hybrid_simulation(small_qasm, 'FIND_BITSTRING')
elapsed = time.time() - start
print(f'\nElapsed: {elapsed:.1f}s')
print(f'Recovered bitstring: {result}')
print(f'Length: {len(result)} bits')