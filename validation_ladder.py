"""Validation ladder: compare PPS vs exact dense simulation on truncated P2 circuits.
Truncates P2_swift_rise.qasm to the first N qubits (keeping only gates on qubits < N),
then runs both exact dense and PPS to compare recovered bitstrings.
"""
import sft_core as sft
import time
import re

def truncate_qasm(qasm, n_qubits):
    """Keep only gates acting on qubits < n_qubits."""
    lines = []
    for line in qasm.splitlines():
        t = line.strip().lower()
        if not t or t.startswith('openqasm') or t.startswith('include'):
            continue
        if t.startswith('qreg'):
            lines.append(f"qreg q[{n_qubits}];")
            continue
        # Extract all qubit indices
        qubits = [int(x) for x in re.findall(r'q\[(\d+)\]', t)]
        if qubits and all(q < n_qubits for q in qubits):
            lines.append(line)
    return '\n'.join(lines)

def run_dense(qasm, n_qubits):
    """Run exact dense simulation, return top bitstring."""
    result = sft.run_dense_simulation(qasm, 1)
    top_idx, _ = result['states'][0]
    return format(top_idx, f'0{n_qubits}b')

def run_pps(qasm, n_qubits):
    """Run PPS FIND_BITSTRING, return recovered bitstring."""
    return sft.run_hybrid_simulation(qasm, 'FIND_BITSTRING')

def main():
    with open('P9/P2_swift_rise.qasm', 'r', encoding='utf-8') as f:
        full_qasm = f.read()

    print("=== Validation Ladder: PPS vs Exact Dense ===")
    print("(truncated P2 circuits, same gate structure)\n")

    for n in [6, 10, 14, 18]:
        qasm = truncate_qasm(full_qasm, n)
        n_gates = sum(1 for l in qasm.splitlines() if l.strip() and not l.strip().startswith(('qreg','openqasm','include')))

        print(f"--- {n} qubits ({n_gates} gates) ---")

        # Exact dense
        t0 = time.time()
        dense_bs = run_dense(qasm, n)
        t_dense = time.time() - t0
        print(f"  Dense (exact): {dense_bs}  [{t_dense:.1f}s]")

        # PPS
        t0 = time.time()
        pps_bs = run_pps(qasm, n)
        t_pps = time.time() - t0
        print(f"  PPS:           {pps_bs}  [{t_pps:.1f}s]")

        # Compare
        matches = sum(1 for x, y in zip(dense_bs, pps_bs) if x == y)
        print(f"  Match: {matches}/{n}  ({matches/n*100:.0f}%)\n")

if __name__ == '__main__':
    main()