"""Compute EXACT dense <Z_k> for the full 28-qubit P2_swift_rise.qasm.
This is the ground-truth peaked bitstring (no truncation, no approximation).
Requires ~4GB RAM for the 2^28 state vector.
"""
import sft_core as sft
import time

def main():
    with open(r'e:\qured\P9\P2_swift_rise.qasm', 'r', encoding='utf-8') as f:
        full_qasm = f.read()

    print("=== EXACT DENSE <Z_k> for full 28-qubit circuit ===")
    print("Running compute_dense_zk...")
    t0 = time.time()
    dense = sft.compute_dense_zk(full_qasm)
    zk = dense['zk']
    t_elapsed = time.time() - t0
    print(f"Dense <Z_k>: {[f'{v:+.6f}' for v in zk]}  [{t_elapsed:.1f}s]")

    # Build peaked bitstring from signs
    bs = ''.join('1' if v < 0 else '0' for v in zk)
    print(f"\n=== PEAKED BITSTRING (exact dense, ground truth) ===")
    print(f"{bs}  [{t_elapsed:.1f}s]")

if __name__ == '__main__':
    main()