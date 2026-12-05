"""Run PPS hybrid simulation on the FULL P2_swift_rise.qasm (28 qubits) to find the peaked bitstring."""
import sft_core as sft
import time

def main():
    with open(r'e:\qured\P9\P2_swift_rise.qasm', 'r', encoding='utf-8') as f:
        full_qasm = f.read()

    # Count qubits and gates
    import re
    n_qubits = 0
    n_gates = 0
    for line in full_qasm.splitlines():
        t = line.strip().lower()
        if t.startswith('qreg'):
            m = re.search(r'\[(\d+)\]', t)
            if m:
                n_qubits = int(m.group(1))
        elif t and not t.startswith(('openqasm', 'include', 'creg')):
            n_gates += 1

    print(f"=== PPS Full Simulation: {n_qubits} qubits, {n_gates} gates ===")
    print("Running PPS hybrid simulation to find peaked bitstring...\n")

    t0 = time.time()
    pps_bs = sft.run_hybrid_simulation(full_qasm, 'FIND_BITSTRING')
    t_pps = time.time() - t0

    print(f"\n=== PEAKED BITSTRING (full {n_qubits}-qubit circuit) ===")
    print(f"PPS bitstring: {pps_bs}  [{t_pps:.1f}s]")

if __name__ == '__main__':
    main()