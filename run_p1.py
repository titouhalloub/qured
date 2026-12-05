"""Run P1_little_peak.qasm using solve_peaked_circuit_py."""
import sft_core as sft

gates = ['x q[1];', 'x q[2];', 'ry(0.8*pi) q[0];', 'ry(0.8*pi) q[1];', 'ry(0.8*pi) q[2];', 'ry(0.8*pi) q[3];']

print('P1_little_peak.qasm (4 qubits) - all amplitudes:')
for state in range(16):
    amp = sft.solve_peaked_circuit_py(4, gates, state)
    prob = amp.magnitude() * amp.magnitude()
    bs = format(state, '04b')
    print(f'  |{bs}>: amp={amp.re:+.6f}{amp.im:+.6f}i  prob={prob:.6f}')

# Find top state
best_state = 0
best_prob = 0
for state in range(16):
    amp = sft.solve_peaked_circuit_py(4, gates, state)
    prob = amp.magnitude() * amp.magnitude()
    if prob > best_prob:
        best_prob = prob
        best_state = state

print(f'\nTop bitstring: {format(best_state, "04b")} with probability {best_prob:.6f}')
print(f'Ones count: {format(best_state, "04b").count("1")}')