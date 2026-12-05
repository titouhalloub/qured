"""Simulate P2_swift_rise.qasm using SFTEngine full statevector."""
import sft_core as sft

with open('P9/P2_swift_rise.qasm', 'r', encoding='utf-8') as f:
    qasm = f.read()

lines = qasm.split('\n')
gate_lines = [l.strip() for l in lines if l.strip() and not l.strip().startswith(('OPENQASM', 'include', 'qreg'))]

print(f"P2: {len(gate_lines)} gates on 28 qubits")
print("Simulating full statevector...")

engine = sft.SFTEngine(28)
for gate in gate_lines:
    try:
        engine.apply_gate_from_str(gate)
    except Exception as e:
        print(f"ERROR on gate '{gate}': {e}")
        raise

probs = engine.get_probabilities()
print(f"State vector size: {len(probs)}")

# Find top bitstring
max_prob = max(probs)
max_idx = probs.index(max_prob)
bitstring = format(max_idx, '028b')
print(f"Top bitstring: {bitstring}")
print(f"Probability: {max_prob:.6f}")

# Count ones
ones = bitstring.count('1')
print(f"ONES: {ones}")

# Show top 5
top5 = sorted(enumerate(probs), key=lambda x: -x[1])[:5]
print("\nTop 5 states:")
for idx, p in top5:
    bs = format(idx, '028b')
    print(f"  {bs}: {p:.6f}")