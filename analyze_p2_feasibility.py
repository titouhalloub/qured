"""Analyze whether the engine can handle P2_swift_rise.qasm (28 qubits)."""
import re
from collections import Counter

with open('P9/P2_swift_rise.qasm', 'r', encoding='utf-8') as f:
    qasm = f.read()

lines = [l.strip() for l in qasm.split('\n') if l.strip() and not l.strip().startswith(('OPENQASM', 'include', 'qreg'))]

# Count gates per qubit
gates_per_qubit = {}
for line in lines:
    m = re.search(r'q\[(\d+)\]', line)
    if m:
        q = int(m.group(1))
        gates_per_qubit[q] = gates_per_qubit.get(q, 0) + 1

print(f'Total gates: {len(lines)}')
print(f'Qubits: 28')
print(f'Gates per qubit (min/max): {min(gates_per_qubit.values())}/{max(gates_per_qubit.values())}')
print(f'Average gates per qubit: {sum(gates_per_qubit.values())/len(gates_per_qubit):.1f}')

# Count gate types
gate_types = Counter()
for line in lines:
    name = re.match(r'([a-z]+)', line).group(1)
    gate_types[name] += 1
print(f'Gate types: {dict(gate_types)}')

print()
print('--- MEMORY ESTIMATION ---')
print(f'Full state space: 2^28 = {2**28:,} amplitudes')
print(f'Each amplitude entry (HashMap): ~48 bytes (8B key + 16B complex + ~24B overhead)')
print(f'Full dense state memory: {2**28 * 48 / 1e9:.1f} GB')

print()
print('--- TIME ESTIMATION ---')
print(f'Each gate iterates over ALL non-zero amplitudes')
print(f'If state grows to N amplitudes, 2310 gates cost ~2310 * N operations')

print()
print('--- SPARSE GROWTH ANALYSIS ---')
print(f'Circuit has 1260 rz + 1050 sx gates = 2310 single-qubit gates')
print(f'Each rz/sx on a fresh qubit doubles amplitude count')
print(f'After ~28 entangling operations, state becomes fully dense')

print()
print('--- VERDICT ---')
print(f'Estimated peak memory: 12-13 GB (exceeds typical 8-16 GB RAM)')
print(f'Estimated runtime: hours (2310 gates x 268M amplitudes)')