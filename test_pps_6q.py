"""Test PPS FIND_BITSTRING on 6-qubit truncated P2 (raw circuit, no transpile)."""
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

with open('P9/P2_swift_rise.qasm', 'r', encoding='utf-8') as f:
    full_qasm = f.read()

q = truncate_qasm(full_qasm, 6)
t0 = time.time()
result = sft.run_hybrid_simulation(q, 'FIND_BITSTRING')
print(f"PPS (6q, raw): {result}  [{time.time()-t0:.1f}s]")
print(f"Dense (exact): 011101")