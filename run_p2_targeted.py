"""Try solve_peaked_circuit_py() on P2_swift_rise.qasm (28 qubits)."""
import sft_core as sft
import time

with open('P9/P2_swift_rise.qasm', 'r', encoding='utf-8') as f:
    qasm = f.read()

lines = qasm.split('\n')
circuit_desc = [l.strip() for l in lines if l.strip() and not l.strip().startswith(('OPENQASM', 'include', 'qreg'))]

print(f'P2: {len(circuit_desc)} gates on 28 qubits')
print('Calling solve_peaked_circuit_py(28, circuit, 0)...')
print('(This computes amplitude for |000...0>)')

start = time.time()
amp = sft.solve_peaked_circuit_py(28, circuit_desc, 0)
elapsed = time.time() - start

prob = amp.magnitude() * amp.magnitude()
print(f'Elapsed: {elapsed:.1f}s')
print(f'Amplitude for |000...0>: {amp.re:+.8f}{amp.im:+.8f}i')
print(f'Probability: {prob:.8f}')