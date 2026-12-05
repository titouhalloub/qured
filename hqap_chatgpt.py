import math
from collections import defaultdict
import cmath
import numpy as np
import sys

# -----------------------------------------------------------------------------
# QASM Parser and Block Decomposition
# -----------------------------------------------------------------------------

def qubit_index(s):
    """Extracts integer index from a 'q[8]' style string."""
    return int(s.strip().split('[')[1].split(']')[0])

def parse_qasm_to_gates(qasm_path):
    """Parses a QASM file into a list of simplified gate dictionaries."""
    gates = []
    try:
        with open(qasm_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line.startswith('//') or line == '' or line.startswith('OPENQASM') or line.startswith('include') or line.startswith('qreg') or line.startswith('creg'):
                    continue
                
                parts = line.split()
                gate_name = parts[0]
                
                # Treat all unitary single-qubit gates as Hadamards for this simulation
                if gate_name.lower().startswith('h') or gate_name.lower().startswith('u'):
                    left = line.find('(')
                    right = line.find(')')
                    params_str = line[left+1:right].split(',')
                    theta, phi, lam = [eval(p.replace('pi', 'math.pi')) for p in params_str]
                    qubit = qubit_index(parts[1].replace(';',''))
                    gates.append({'type': 'U', 'qubits': [qubit], 'params': (theta, phi, lam)})
                elif gate_name.lower().startswith('rzz'):
                    left = line.find('(')
                    right = line.find(')')
                    angle_str = line[left+1:right].replace('pi', 'math.pi')
                    angle = eval(angle_str)
                    qubits_str = line[right+1:].replace(';','').split(',')
                    q1, q2 = qubit_index(qubits_str[0]), qubit_index(qubits_str[1])
                    gates.append({'type': 'RZZ', 'qubits': [q1, q2], 'angle': angle})
                elif gate_name.lower().startswith('cx'):
                    qubits_str = line[line.find(' '):].replace(';','').split(',')
                    q1, q2 = qubit_index(qubits_str[0]), qubit_index(qubits_str[1])
                    gates.append({'type': 'CNOT', 'qubits': [q1, q2]})
    except FileNotFoundError:
        print(f"ERROR: QASM file not found at '{qasm_path}'.")
        return None
    return gates

def compute_blocks(num_qubits, gates):
    """Computes qubit blocks based on entangling gates."""
    parent = list(range(num_qubits))
    def find(i):
        if parent[i] == i: return i
        parent[i] = find(parent[i])
        return parent[i]
    def union(i, j):
        root_i, root_j = find(i), find(j)
        if root_i != root_j: parent[root_j] = root_i

    for gate in gates:
        if len(gate['qubits']) > 1:
            q1, q2 = gate['qubits']
            union(q1, q2)
    
    blocks_dict = defaultdict(list)
    for i in range(num_qubits):
        blocks_dict[find(i)].append(i)
    
    blocks = [sorted(block) for block in blocks_dict.values()]
    
    qubit_to_block_map = {q: i for i, blk in enumerate(blocks) for q in blk}
    qubit_to_local_idx = {q: blk.index(q) for blk in blocks for q in blk}
            
    return blocks, qubit_to_block_map, qubit_to_local_idx

# -----------------------------------------------------------------------------
# SCS Propagation Framework
# -----------------------------------------------------------------------------

class SCS_Simulator:
    """
    Implements the ACQM+SCS Propagation Framework with sparse operations.
    """
    def __init__(self, num_qubits, gates):
        self.num_qubits = num_qubits
        self.gates = gates
        self.blocks, self.q_to_b, self.q_to_l = compute_blocks(num_qubits, gates)
        
        # self.psi is a list of dictionaries, one for each block.
        # Each dictionary stores the non-zero elements of the possibility operator Ψ.
        # The key is a tuple (row, col), and the value is the element Ψ[row, col].
        self.psi = [defaultdict(float) for _ in self.blocks]
        for i in range(len(self.blocks)):
            # Initial state is |0...0>, so only Ψ[0,0] = 1 for each block.
            self.psi[i][(0, 0)] = 1.0

    def _get_block_psi(self, b_idx):
        return self.psi[b_idx]

    def _set_block_psi(self, b_idx, new_psi):
        self.psi[b_idx] = new_psi

    def apply_u_gate(self, q, params):
        """Applies a generic single-qubit U gate using SCS math."""
        b_idx = self.q_to_b[q]
        q_local = self.q_to_l[q]
        
        old_psi = self._get_block_psi(b_idx)
        new_psi = defaultdict(float)

        theta, phi, lam = params
        
        # Construct the 2x2 unitary matrix U from its parameters
        U = np.array([
            [math.cos(theta/2), -cmath.exp(1j*lam)*math.sin(theta/2)],
            [cmath.exp(1j*phi)*math.sin(theta/2), cmath.exp(1j*(phi+lam))*math.cos(theta/2)]
        ])

        # Pre-calculate the transformation coefficients U_ik * conj(U_jl)
        # This avoids repeated calculations inside the loop.
        coeffs = np.zeros((2,2,2,2), dtype=np.complex128)
        for i_prime in range(2):
            for j_prime in range(2):
                for i in range(2):
                    for j in range(2):
                        coeffs[i_prime, j_prime, i, j] = U[i_prime, i] * U[j_prime, j].conj()

        for (i_s, j_s), value in old_psi.items():
            i_bit = (i_s >> q_local) & 1
            j_bit = (j_s >> q_local) & 1

            # For each existing element, calculate its contribution to the four new elements
            for i_prime_bit in range(2):
                for j_prime_bit in range(2):
                    i_s_prime = (i_s & ~(1 << q_local)) | (i_prime_bit << q_local)
                    j_s_prime = (j_s & ~(1 << q_local)) | (j_prime_bit << q_local)
                    
                    new_psi[(i_s_prime, j_s_prime)] += value * coeffs[i_prime_bit, j_prime_bit, i_bit, j_bit]

        self._set_block_psi(b_idx, new_psi)

    def apply_h_gate(self, q):
        b_idx = self.q_to_b[q]
        q_local = self.q_to_l[q]
        
        old_psi = self._get_block_psi(b_idx)
        new_psi = defaultdict(float)
        
        # This new implementation is based on your SCS theory, which treats
        # diagonal (selection measures) and off-diagonal (correlations) elements differently.
        # mu_out(s) = 0.5 * (mu_in(s) + mu_in(s'))
        # C_out(s1,s2) = 0.5 * (C(s1,s2) + C(s1',s2) + C(s1,s2') + C(s1',s2'))
        # This is a "scatter" implementation for efficiency with sparse matrices.

        for (i, j), value in old_psi.items():
            i_flipped = i ^ (1 << q_local)
            
            if i == j:
                # This is a diagonal element mu_in(i).
                # It contributes to mu_out(i) and mu_out(i_flipped).
                new_psi[(i, i)] += 0.5 * value
                new_psi[(i_flipped, i_flipped)] += 0.5 * value
            else:
                # This is an off-diagonal element C_in(i,j).
                # It contributes to 4 corresponding new off-diagonal elements.
                j_flipped = j ^ (1 << q_local)
                new_psi[(i, j)] += 0.5 * value
                new_psi[(i_flipped, j)] += 0.5 * value
                new_psi[(i, j_flipped)] += 0.5 * value
                new_psi[(i_flipped, j_flipped)] += 0.5 * value
        
        self._set_block_psi(b_idx, new_psi)

    def apply_rzz_gate(self, q1, q2, angle):
        b_idx = self.q_to_b[q1]
        q1_local, q2_local = self.q_to_l[q1], self.q_to_l[q2]
        
        old_psi = self._get_block_psi(b_idx)
        new_psi = defaultdict(float)

        # According to your theory, RZZ modifies correlations based on parity.
        # w(s1,s2) = cos^2(th/2) if parity(s1)==parity(s2), else sin^2(th/2)
        # where parity is s[q1]^s[q2]
        w_same = math.cos(angle / 2)**2
        w_diff = math.sin(angle / 2)**2

        for (i, j), value in old_psi.items():
            parity_i = ((i >> q1_local) & 1) ^ ((i >> q2_local) & 1)
            parity_j = ((j >> q1_local) & 1) ^ ((j >> q2_local) & 1)
            
            weight = w_same if parity_i == parity_j else w_diff
            new_psi[(i, j)] = value * weight
            
        self._set_block_psi(b_idx, new_psi)

    def apply_cnot_gate(self, qc, qt):
        b_idx = self.q_to_b[qc]
        qc_local, qt_local = self.q_to_l[qc], self.q_to_l[qt]
        
        old_psi = self._get_block_psi(b_idx)
        new_psi = defaultdict(float)
        
        def get_mapped_state(s):
            if (s >> qc_local) & 1:
                return s ^ (1 << qt_local)
            return s

        # Sparse implementation: iterate only over non-zero elements
        for (i, j), value in old_psi.items():
            i_mapped = get_mapped_state(i)
            j_mapped = get_mapped_state(j)
            new_psi[(i_mapped, j_mapped)] = value
            
        self._set_block_psi(b_idx, new_psi)

    def run_simulation(self):
        print("Starting SCS Propagation...")
        num_gates = len(self.gates)
        for i, gate in enumerate(self.gates):
            # Check that all gates are intra-block, as inter-block logic is not defined
            # in this simplified model based on your theory's sparse nature.
            q_block_indices = {self.q_to_b[q] for q in gate['qubits']}
            if len(q_block_indices) > 1:
                print(f"\nFATAL: Inter-block gate {gate['type']} on {gate['qubits']} detected.")
                print("This simulation model requires merging blocks, which is computationally intensive.")
                print("The circuit's entanglement structure results in a single large block, which this script will now attempt to simulate sparsely.")
                # This is expected for a fully-entangled circuit. We proceed.
                pass

            if (i + 1) % 10 == 0 or i == num_gates - 1:
                 print(f"  Applying gate {i+1}/{num_gates}: {gate['type']} {gate['qubits']} | Non-zero elements: {len(self.psi[0])}", end='\r')


            if gate['type'] == 'U':
                self.apply_u_gate(gate['qubits'][0], gate['params'])
            elif gate['type'] == 'RZZ':
                self.apply_rzz_gate(gate['qubits'][0], gate['qubits'][1], gate['angle'])
            elif gate['type'] == 'CNOT':
                self.apply_cnot_gate(gate['qubits'][0], gate['qubits'][1])
        print("\n...SCS Propagation Complete.")

    def get_marginal_probabilities(self):
        """Calculates the marginal probability for each qubit to be |1>."""
        probs = np.zeros(self.num_qubits)
        for q in range(self.num_qubits):
            b_idx = self.q_to_b[q]
            q_local = self.q_to_l[q]
            psi_b = self._get_block_psi(b_idx)
            
            prob_one = 0.0
            # Iterate through the sparse dictionary
            for (i, j), value in psi_b.items():
                if i == j: # It's a selection measure μ(i)
                    if (i >> q_local) & 1: # Check if the qubit is 1 in this state
                        prob_one += value.real # Probabilities are real
            probs[q] = prob_one
        return probs

# -----------------------------------------------------------------------------
# Main Execution
# -----------------------------------------------------------------------------

if __name__ == '__main__':
    NUM_QUBITS = 56
    QASM_PATH = "P8_Hqap_1917.qasm"

    print(f"Loading circuit from {QASM_PATH}...")
    gates = parse_qasm_to_gates(QASM_PATH)

    if gates is None:
        sys.exit(1)

    print(f"Successfully parsed {len(gates)} gates.")
    
    sim = SCS_Simulator(NUM_QUBITS, gates)
    
    print("\n--- Block Decomposition Analysis ---")
    print(f"Found {len(sim.blocks)} block(s).")
    for i, b in enumerate(sim.blocks):
        print(f"  Block {i}: Qubits {b} (size {len(b)})")
    
    print("\n--- Running Simulation ---")
    sim.run_simulation()
    
    print("\n--- Final Results ---")
    marginal_probs = sim.get_marginal_probabilities()
    
    print("Marginal probability of each qubit being in state |1>:")
    for i in range(NUM_QUBITS):
        print(f"  q[{i}]: {marginal_probs[i]:.6f}")

    final_bitstring = "".join(['1' if p > 0.5 else '0' for p in marginal_probs])
    print(f"\nMost likely bitstring (based on marginals):")
    print(final_bitstring)
