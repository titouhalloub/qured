"""
PPS Scout Diagnostic Test Suite
Tests the hybrid engine on sliced sub-circuits and compares against exact simulation.
"""
import sft_core as sft
import numpy as np
from collections import defaultdict

def parse_qasm_slice(filename, max_gates=None):
    """Parse QASM and return only the first max_gates gates."""
    with open(filename, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    gate_lines = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith('OPENQASM') or line.startswith('include') or line.startswith('qreg'):
            continue
        gate_lines.append(line)
        if max_gates and len(gate_lines) >= max_gates:
            break
    
    return '\n'.join(['OPENQASM 2.0;', 'include "qelib1.inc";', 'qreg q[56];', ''] + gate_lines)

def exact_statevector_simulation_simple(qasm_text, target_qubit):
    """
    Crude exact simulation: track |0> and |1> amplitudes for target_qubit.
    This is NOT a full statevector sim - just a sanity check on expectation values.
    For proper validation, use Qiskit or similar.
    """
    # For now, return None to indicate "not implemented"
    # In practice, you'd use Qiskit: 
    #   qc = QuantumCircuit.from_qasm_str(qasm_text)
    #   result = Statevector(qc)
    #   return expectation of Z on target_qubit
    return None

def run_pps_diagnostics(qasm_text, max_qubits_to_test=5):
    """Run PPS Scout with detailed diagnostics."""
    print("="*60)
    print("PPS SCOUT DIAGNOSTICS")
    print("="*60)
    
    results = []
    for k in range(max_qubits_to_test):
        print(f"\n--- Qubit {k} ---")
        result = sft.run_hybrid_simulation(qasm_text, f'Z_{k}')
        results.append(result)
    
    return results

def analyze_circuit_structure(filename):
    """Analyze the circuit to understand gate distribution."""
    with open(filename, 'r', encoding='utf-8') as f:
        content = f.read()
    
    lines = [l.strip() for l in content.split('\n') if l.strip() and not l.strip().startswith(('OPENQASM', 'include', 'qreg'))]
    
    gate_counts = defaultdict(int)
    qubit_degree = defaultdict(int)  # How many gates touch each qubit
    rzz_count = 0
    u_count = 0
    
    for line in lines:
        parts = line.split()
        if not parts:
            continue
        gate_name = parts[0].split('(')[0].lower()
        gate_counts[gate_name] += 1
        
        # Count qubit involvement
        if 'q[' in line:
            qubit_indices = [int(part.split('[')[1].split(']')[0]) for part in line.split() if 'q[' in part]
            for q in qubit_indices:
                qubit_degree[q] += 1
        
        if gate_name == 'rzz':
            rzz_count += 1
        elif gate_name == 'u':
            u_count += 1
    
    print("="*60)
    print("CIRCUIT STRUCTURE ANALYSIS")
    print("="*60)
    print(f"Total gates: {len(lines)}")
    print(f"Gate breakdown: {dict(gate_counts)}")
    print(f"RZZ gates: {rzz_count}")
    print(f"U gates: {u_count}")
    print(f"\nQubit degree distribution:")
    for q in sorted(qubit_degree.keys()):
        print(f"  Qubit {q:2d}: {qubit_degree[q]:3d} gates")
    
    avg_degree = sum(qubit_degree.values()) / len(qubit_degree) if qubit_degree else 0
    print(f"\nAverage degree: {avg_degree:.1f} gates per qubit")
    
    return gate_counts, qubit_degree

if __name__ == "__main__":
    import sys
    
    print("P9 Circuit Analysis")
    print("="*60)
    
    # Analyze full circuit structure
    gate_counts, qubit_degree = analyze_circuit_structure('P9_hqap_1917.qasm')
    
    # Test on sliced circuits of increasing size
    for slice_size in [50, 100, 200]:
        print(f"\n{'='*60}")
        print(f"TESTING FIRST {slice_size} GATES")
        print(f"{'='*60}")
        
        qasm_slice = parse_qasm_slice('P9_hqap_1917.qasm', max_gates=slice_size)
        
        # Run PPS diagnostics
        try:
            results = run_pps_diagnostics(qasm_slice, max_qubits_to_test=3)
            print(f"\nResults for first {slice_size} gates:")
            for i, res in enumerate(results):
                print(f"  Qubit {i}: {res}")
        except Exception as e:
            print(f"ERROR running PPS on {slice_size} gates: {e}")
        
        # Try exact simulation if available
        for q in range(3):
            exact = exact_statevector_simulation_simple(qasm_slice, q)
            if exact is not None:
                print(f"  Exact <Z_{q}> = {exact:.6f}")