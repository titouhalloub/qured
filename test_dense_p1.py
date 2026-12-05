"""Verify dense simulator on P1 (4 qubits) and run on P2 (28 qubits)."""
import sft_core as sft
import time

# --- Verify on P1 ---
print("=== P1 Verification ===")
with open('P9/P1_little_peak.qasm', 'r', encoding='utf-8') as f:
    p1_qasm = f.read()

start = time.time()
result = sft.run_dense_simulation(p1_qasm, 10)
elapsed = time.time() - start

print(f"Elapsed: {elapsed:.3f}s")
print(f"State info: {result['state_info']}")
print(f"Max probability: {result['max_probability']:.6f}")
print("Top states:")
for idx, prob in result['states']:
    bs = format(idx, '04b')
    print(f"  |{bs}>: p={prob:.6f}")

expected_top = 0b1001  # = 9
expected_prob = 0.669346
print(f"\nExpected top: |1001> with p={expected_prob}")
print(f"Got top: |{format(result['states'][0][0], '04b')}> with p={result['states'][0][1]:.6f}")
if result['states'][0][0] == expected_top:
    print("✅ P1 VERIFIED - MATCHES expected result")
else:
    print("❌ MISMATCH!")