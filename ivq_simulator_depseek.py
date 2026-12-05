import numpy as np
import re
from math import cos, sin, pi

class ACQM_SCS_Solver:
    """
    Exact hidden bitstring extraction using ACQM+SCS formalism
    Theory: Ψ_final = |z*⟩⟨z*|, so Tr(Z_i Ψ) = (-1)^{z_i^*}
    Key insight: U^† Z_i U depends only on U gates on qubit i
    RZZ gates commute with Z_i and cancel out!
    """
    
    def __init__(self, qasm_file):
        self.qasm_file = qasm_file
        self.n_qubits = 56
        self.u_gates = {i: [] for i in range(self.n_qubits)}
        
    def parse_parameter(self, param_str):
        """Parse parameter that might contain pi expressions"""
        param_str = param_str.strip()
        
        if 'pi' in param_str:
            # Handle pi expressions
            if param_str == 'pi':
                return pi
            elif param_str == '-pi':
                return -pi
            elif '/2' in param_str:
                if param_str.startswith('-'):
                    return -pi/2
                else:
                    return pi/2
            elif '*2' in param_str:
                return 2*pi
            elif '*pi' in param_str:
                coeff = float(param_str.replace('*pi', ''))
                return coeff * pi
            elif 'pi/' in param_str:
                divisor = float(param_str.replace('pi/', ''))
                return pi / divisor
        
        return float(param_str)
    
    def parse_qasm(self):
        """Parse QASM file and extract U gates for each qubit"""
        with open(self.qasm_file, 'r') as f:
            lines = f.readlines()
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith('//') or line.startswith('OPENQASM') or line.startswith('include') or line.startswith('qreg') or line.startswith('creg'):
                continue
            
            # Parse U gate: u(theta,phi,lambda) q[i];
            # Handle various formats including pi expressions
            u_pattern = r'u\(([^,)]+),([^,)]+),([^,)]+)\) q\[(\d+)\];'
            u_match = re.match(u_pattern, line)
            
            if u_match:
                try:
                    theta_str = u_match.group(1)
                    phi_str = u_match.group(2)
                    lam_str = u_match.group(3)
                    qubit = int(u_match.group(4))
                    
                    # Parse parameters (handle pi expressions)
                    theta = self.parse_parameter(theta_str)
                    phi = self.parse_parameter(phi_str)
                    lam = self.parse_parameter(lam_str)
                    
                    # Store in order of appearance
                    self.u_gates[qubit].append((theta, phi, lam))
                except Exception as e:
                    print(f"Warning: Could not parse line: {line}")
                    print(f"Error: {e}")
            
            # Parse RZZ gate (note: doesn't affect Z_i expectation!)
            rzz_pattern = r'rzz\(([^)]+)\) q\[(\d+)\],q\[(\d+)\];'
            rzz_match = re.match(rzz_pattern, line)
            if rzz_match:
                # RZZ gates commute with Z_i, so they don't affect our calculation
                # We just note them for verification
                pass
            
            # Also handle gates without trailing semicolon
            if not line.endswith(';'):
                line += ';'
                u_match = re.match(u_pattern, line)
                if u_match:
                    try:
                        theta_str = u_match.group(1)
                        phi_str = u_match.group(2)
                        lam_str = u_match.group(3)
                        qubit = int(u_match.group(4))
                        
                        theta = self.parse_parameter(theta_str)
                        phi = self.parse_parameter(phi_str)
                        lam = self.parse_parameter(lam_str)
                        
                        self.u_gates[qubit].append((theta, phi, lam))
                    except:
                        pass
    
    def u_gate_matrix(self, theta, phi, lam):
        """Generate 2x2 unitary matrix for U(theta, phi, lambda) gate"""
        c = cos(theta/2)
        s = sin(theta/2)
        
        U = np.array([
            [c, -np.exp(1j*lam) * s],
            [np.exp(1j*phi) * s, np.exp(1j*(phi + lam)) * c]
        ], dtype=complex)
        
        return U
    
    def compute_qubit_expectation(self, qubit):
        """
        Compute Tr(Z_i Ψ) = ⟨0|U_i^† Z_i U_i|0⟩
        where U_i is product of all U gates on qubit i IN ORDER
        """
        if not self.u_gates[qubit]:
            # No U gates on this qubit, stays in |0⟩
            return 1.0
        
        # Start with identity
        U_total = np.eye(2, dtype=complex)
        
        # Apply U gates IN THE ORDER THEY APPEAR in the circuit
        for theta, phi, lam in self.u_gates[qubit]:
            U = self.u_gate_matrix(theta, phi, lam)
            U_total = U @ U_total  # Matrix multiplication in correct order
        
        # Pauli Z matrix
        Z = np.array([[1, 0], [0, -1]], dtype=complex)
        
        # Compute M = U_total^† Z U_total
        M = U_total.conj().T @ Z @ U_total
        
        # ⟨0|M|0⟩ = M[0,0]
        expectation = M[0, 0]
        
        # Should be real due to Hermiticity
        if abs(expectation.imag) > 1e-10:
            print(f"Warning: Expectation for qubit {qubit} has imaginary part: {expectation.imag}")
        
        return expectation.real
    
    def get_bitstring(self):
        """Extract hidden bitstring using ACQM+SCS exact method"""
        self.parse_qasm()
        
        # Verify we parsed all qubits
        total_u_gates = sum(len(gates) for gates in self.u_gates.values())
        print(f"Parsed {total_u_gates} U gates across {self.n_qubits} qubits")
        
        bitstring = ['0'] * self.n_qubits
        
        print("=" * 60)
        print("ACQM+SCS HIDDEN BITSTRING EXTRACTION")
        print("=" * 60)
        print("\nTheory: Ψ_final = |z*⟩⟨z*|")
        print("Therefore: Tr(Z_i Ψ) = (-1)^{z_i^*} = +1 (bit 0) or -1 (bit 1)")
        print("\nKey insight: U^† Z_i U depends ONLY on U gates on qubit i")
        print("RZZ(-π/2) gates commute with Z_i and cancel out!")
        print("=" * 60)
        
        for qubit in range(self.n_qubits):
            expectation = self.compute_qubit_expectation(qubit)
            
            # Determine bit value
            if expectation > 0:
                bit = 0
            else:
                bit = 1
            
            bitstring[qubit] = str(bit)
            
            # Print detailed info
            num_u_gates = len(self.u_gates[qubit])
            print(f"Qubit {qubit:2d}: Expectation = {expectation:8.6f} | Bit = {bit} | U gates = {num_u_gates}")
            
            # Check if expectation is close to ±1 (deterministic)
            if abs(abs(expectation) - 1.0) > 1e-10:
                print(f"  ⚠️  Not perfectly deterministic: |⟨Z⟩| = {abs(expectation):.6f}")
        
        print("=" * 60)
        print(f"\nEXTRACTED BITSTRING (56 bits):")
        result = "".join(bitstring)
        print(result)
        
        # Also print in chunks for verification
        print("\nFormatted (8-bit chunks):")
        for i in range(0, 56, 8):
            chunk = "".join(bitstring[i:i+8])
            print(f"Bits {i:2d}-{i+7:2d}: {chunk}")
        
        return result
    
    def verify_determinism(self):
        """Check if circuit produces deterministic output"""
        print("\n" + "=" * 60)
        print("DETERMINISM VERIFICATION")
        print("=" * 60)
        
        perfect_determinism = True
        for qubit in range(self.n_qubits):
            expectation = self.compute_qubit_expectation(qubit)
            if abs(abs(expectation) - 1.0) > 1e-6:
                perfect_determinism = False
                print(f"Qubit {qubit}: |⟨Z⟩| = {abs(expectation):.6f} ≠ 1 → Probabilistic")
            else:
                print(f"Qubit {qubit}: |⟨Z⟩| = {abs(expectation):.6f} = 1 → Deterministic")
        
        if perfect_determinism:
            print("\n✓ CIRCUIT IS DETERMINISTIC: Always produces same bitstring")
        else:
            print("\n⚠ CIRCUIT IS PROBABILISTIC: Produces bitstring with some probability")
            print("Our method gives the MOST LIKELY bitstring")
        
        return perfect_determinism
    
    def compute_probabilities(self):
        """Compute probability of each bit being 1"""
        print("\n" + "=" * 60)
        print("BIT PROBABILITIES")
        print("=" * 60)
        
        probs = []
        for qubit in range(self.n_qubits):
            expectation = self.compute_qubit_expectation(qubit)
            # ⟨Z⟩ = 1 - 2p(1) ⇒ p(1) = (1 - ⟨Z⟩)/2
            prob_1 = (1 - expectation) / 2
            probs.append(prob_1)
            print(f"Qubit {qubit:2d}: P(1) = {prob_1:.6f}, P(0) = {1-prob_1:.6f}")
        
        # Save probabilities to a file for other scripts to use
        prob_file = "qubit_probabilities.txt"
        with open(prob_file, "w") as f:
            for p in probs:
                f.write(f"{p}\n")
        print(f"\nSaved bit probabilities to '{prob_file}'")
        
        return probs
    
    def analyze_u_gate_patterns(self):
        """Analyze U gate parameters for insights"""
        print("\n" + "=" * 60)
        print("U GATE PARAMETER ANALYSIS")
        print("=" * 60)
        
        for qubit in range(self.n_qubits):
            if self.u_gates[qubit]:
                first_theta = self.u_gates[qubit][0][0]
                last_theta = self.u_gates[qubit][-1][0]
                
                # Simple heuristic: sin²(θ/2) ≈ probability of |1⟩ after first U
                initial_prob_1 = sin(first_theta/2)**2
                
                print(f"Qubit {qubit:2d}: {len(self.u_gates[qubit]):2d} U gates | "
                      f"First θ={first_theta:.3f} (P₁≈{initial_prob_1:.3f}) | "
                      f"Last θ={last_theta:.3f}")


# ============================================================================
# MAIN EXECUTION
# ============================================================================

def main():
    # Try multiple possible file names
    possible_files = ["circuit.qasm", "input.qasm", "quantum_circuit.qasm", "challenge.qasm"]
    
    qasm_file = None
    for file in possible_files:
        try:
            with open(file, 'r') as f:
                content = f.read()
                qasm_file = file
                print(f"Found QASM file: {file}")
                break
        except FileNotFoundError:
            continue
    
    if qasm_file is None:
        # Ask user for filename
        qasm_file = input("Enter QASM filename: ")
        try:
            with open(qasm_file, 'r') as f:
                content = f.read()
        except FileNotFoundError:
            print(f"Error: File '{qasm_file}' not found.")
            print("Please make sure the QASM file is in the current directory.")
            return None
    
    print("ACQM+SCS QUANTUM CIRCUIT ANALYZER")
    print("=" * 60)
    
    # Create solver
    solver = ACQM_SCS_Solver(qasm_file)
    
    # Extract bitstring using exact ACQM+SCS method
    bitstring = solver.get_bitstring()
    
    # Verify determinism
    solver.verify_determinism()
    
    # Compute probabilities
    solver.compute_probabilities()
    
    # Analyze patterns
    solver.analyze_u_gate_patterns()
    
    print("\n" + "=" * 60)
    print("FINAL RESULT")
    print("=" * 60)
    print(f"Hidden bitstring: {bitstring}")
    
    # Save to file
    with open("extracted_bitstring.txt", "w") as f:
        f.write(bitstring)
    print(f"Saved to 'extracted_bitstring.txt'")
    
    return bitstring


# Alternative: Direct computation without file I/O
def compute_from_qasm_string(qasm_string):
    """Compute directly from QASM string (for Colab/Jupyter)"""
    solver = ACQM_SCS_Solver("dummy.qasm")
    
    # Parse QASM string
    lines = qasm_string.strip().split('\n')
    n_qubits = 56
    u_gates = {i: [] for i in range(n_qubits)}
    
    for line in lines:
        line = line.strip()
        if not line or line.startswith('//') or line.startswith('OPENQASM') or line.startswith('include') or line.startswith('qreg') or line.startswith('creg'):
            continue
        
        # Parse U gate
        u_pattern = r'u\(([^,)]+),([^,)]+),([^,)]+)\) q\[(\d+)\];'
        u_match = re.match(u_pattern, line)
        
        if u_match:
            try:
                theta_str = u_match.group(1)
                phi_str = u_match.group(2)
                lam_str = u_match.group(3)
                qubit = int(u_match.group(4))
                
                theta = solver.parse_parameter(theta_str)
                phi = solver.parse_parameter(phi_str)
                lam = solver.parse_parameter(lam_str)
                
                u_gates[qubit].append((theta, phi, lam))
            except:
                # Try adding semicolon
                if not line.endswith(';'):
                    line += ';'
                    u_match = re.match(u_pattern, line)
                    if u_match:
                        try:
                            theta_str = u_match.group(1)
                            phi_str = u_match.group(2)
                            lam_str = u_match.group(3)
                            qubit = int(u_match.group(4))
                            
                            theta = solver.parse_parameter(theta_str)
                            phi = solver.parse_parameter(phi_str)
                            lam = solver.parse_parameter(lam_str)
                            
                            u_gates[qubit].append((theta, phi, lam))
                        except:
                            pass
    
    # Replace solver's u_gates
    solver.u_gates = u_gates
    solver.n_qubits = n_qubits
    
    # Compute bitstring
    bitstring = ['0'] * n_qubits
    
    for qubit in range(n_qubits):
        if not u_gates[qubit]:
            expectation = 1.0
        else:
            U_total = np.eye(2, dtype=complex)
            for theta, phi, lam in u_gates[qubit]:
                U = solver.u_gate_matrix(theta, phi, lam)
                U_total = U @ U_total
            
            Z = np.array([[1, 0], [0, -1]], dtype=complex)
            M = U_total.conj().T @ Z @ U_total
            expectation = M[0, 0].real
        
        bitstring[qubit] = '0' if expectation > 0 else '1'
    
    return ''.join(bitstring)


if __name__ == "__main__":
    # Run main analysis
    hidden_bitstring = main()
    
    if hidden_bitstring:
        print("\n" + "=" * 60)
        print("QUICK USAGE:")
        print("=" * 60)
        print("For Colab/Jupyter:")
        print("bitstring = compute_from_qasm_string(qasm_text)")