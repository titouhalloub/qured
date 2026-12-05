"""Compare PPS <Z_k> expectations against exact dense <Z_k> for truncated P2 circuits.
The bitstring-folding metric is invalid for non-peaked states; the proper check is
comparing expectation values directly.
"""
import sft_core as sft
import re, time

def truncate_qasm(qasm, n_qubits):
    lines = []
    for line in qasm.splitlines():
        t = line.strip().lower()
        if not t or t.startswith('openqasm') or t.startswith('include'):
            continue
        if t.startswith('qreg'):
            lines.append(f"qreg q[{n_qubits}];")
            continue
        qubits = [int(x) for x in re.findall(r'q\[(\d+)\]', t)]
        if qubits and all(q < n_qubits for q in qubits):
            lines.append(line)
    return '\n'.join(lines)

def main():
    with open(r'e:\qured\P9\P2_swift_rise.qasm', 'r', encoding='utf-8') as f:
        full_qasm = f.read()

    print("=== PPS <Z_k> vs Exact Dense <Z_k> ===")
    print("(truncated P2 circuits; bitstring-folding is invalid for non-peaked states)\n")

    for n in [6, 10]:
        qasm = truncate_qasm(full_qasm, n)
        n_gates = sum(1 for l in qasm.splitlines() if l.strip() and not l.strip().startswith(('qreg','openqasm','include')))

        print(f"--- {n} qubits ({n_gates} gates) ---")

        # Exact dense <Z_k>
        t0 = time.time()
        dense = sft.compute_dense_zk(qasm)
        dense_zk = dense['zk']
        t_dense = time.time() - t0
        print(f"  Dense <Z_k>: {[f'{v:+.4f}' for v in dense_zk]}  [{t_dense:.1f}s]")

        # PPS <Z_k> (prints to stdout)
        t0 = time.time()
        pps_bs = sft.run_hybrid_simulation(qasm, 'FIND_BITSTRING')
        t_pps = time.time() - t0
        print(f"  PPS bitstring: {pps_bs}  [{t_pps:.1f}s]")
        print()

if __name__ == '__main__':
    main()