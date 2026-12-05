"""Test PPS Scout on sliced sub-circuits of increasing size."""
import sft_core as sft

def make_slice(max_gates):
    with open('P9_hqap_1917.qasm', encoding='utf-8') as f:
        qasm = f.read()
    lines = qasm.split('\n')
    gate_lines = [l.strip() for l in lines if l.strip() and not l.strip().startswith(('OPENQASM','include','qreg'))][:max_gates]
    return '\n'.join(['OPENQASM 2.0;','include "qelib1.inc";','qreg q[56];',''] + gate_lines)

for size in [10, 20, 50, 100]:
    print(f"\n{'='*60}")
    print(f"SLICE: {size} gates")
    print(f"{'='*60}")
    qasm = make_slice(size)
    r = sft.run_hybrid_simulation(qasm, 'FIND_BITSTRING')
    print(f"RESULT: {r}")
    print(f"LEN: {len(r)}, ONES: {r.count('1')}")