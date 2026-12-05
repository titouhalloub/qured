"""Run P2_swift_rise.qasm (28 qubits, 2310 gates) using dense simulator."""
import sft_core as sft
import time

with open('P9/P2_swift_rise.qasm', 'r', encoding='utf-8') as f:
    p2_qasm = f.read()

print("=== P2 Dense Simulation (28 qubits, 2310 gates) ===")
print("State: 2^28 = 268,435,456 amplitudes (4.0 GB)")
print("Starting simulation...")

start = time.time()
result = sft.run_dense_simulation(p2_qasm, 10)
elapsed = time.time() - start

print(f"\nElapsed: {elapsed:.1f}s")
print(f"State info: {result['state_info']}")
print(f"Max probability: {result['max_probability']:.8f}")
print("\nTop 10 states:")
for idx, prob in result['states']:
    bs = format(idx, '028b')
    ones = bs.count('1')
    print(f"  |{bs}>  ones={ones:2d}  p={prob:.8f} ({prob*100:.4f}%)")

# Interpret the top bitstring
top_idx, top_prob = result['states'][0]
top_bs = format(top_idx, '028b')
print(f"\n=== RESULT ===")
print(f"Top bitstring: {top_bs}")
print(f"Top probability: {top_prob:.8f} ({top_prob*100:.4f}%)")
print(f"Ones count: {top_bs.count('1')}")