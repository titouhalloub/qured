"""Test PPS Scout on all available QASM circuits."""
import sft_core as sft
import os

circuits = ['P1_little_peak.qasm', 'P2_swift_rise.qasm', 'P8_Hqap_1917.qasm', 'P9_hqap_1917.qasm']

for name in circuits:
    if not os.path.exists(name):
        print(f"SKIP: {name} not found")
        continue
    print(f"\n{'='*60}")
    print(f"CIRCUIT: {name}")
    print(f"{'='*60}")
    with open(name, 'r', encoding='utf-8') as f:
        qasm = f.read()
    lines = [l.strip() for l in qasm.split('\n') if l.strip() and not l.strip().startswith(('OPENQASM','include','qreg'))]
    print(f"Gates: {len(lines)}")
    try:
        r = sft.run_hybrid_simulation(qasm, 'FIND_BITSTRING')
        print(f"RESULT: {r}")
        print(f"LEN: {len(r)}, ONES: {r.count('1')}")
    except Exception as e:
        print(f"ERROR: {e}")