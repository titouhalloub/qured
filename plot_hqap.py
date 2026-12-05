import numpy as np
import re
from math import cos, sin, pi
import csv

class ACQM_SCS_ProbPlotter:
    """
    Calculates the probability of each qubit being in state |0> and |1>
    after each gate application, based on the ACQM+SCS interpretation.
    """
    def __init__(self, qasm_file):
        self.qasm_file = qasm_file  # Updated to store the file
        self.n_qubits = 56
        self.global_gate_list = [] # Stores (gate_idx, type, qubit(s), U_matrix/params) in order
        self.parse_qasm()
        self.total_gates = len(self.global_gate_list)

    def parse_parameter(self, param_str):
        """Parse parameter that might contain pi expressions"""
        param_str = param_str.strip()
        
        if 'pi' in param_str:
            param_str = param_str.replace(' ', '')
            if param_str == 'pi':
                return np.pi
            elif param_str == '-pi':
                return -np.pi
            elif '/2' in param_str:
                if param_str.startswith('-'):
                    return -np.pi/2
                else:
                    return np.pi/2
            elif '*' in param_str:
                parts = param_str.split('*')
                coeff = float(parts[0]) if parts[0] else 1.0
                return coeff * np.pi
            elif 'pi/' in param_str:
                divisor = float(param_str.replace('pi/', ''))
                return np.pi / divisor
        
        try:
            return float(param_str)
        except:
            # Fallback for more complex expressions, use eval with caution
            return eval(param_str.replace('pi', str(np.pi)))

    def u_gate_matrix(self, theta, phi, lam):
        """Generate 2x2 unitary matrix for U(theta, phi, lambda) gate"""
        c = cos(theta/2)
        s = sin(theta/2)
        return np.array([
            [c, -np.exp(1j*lam)*s],
            [np.exp(1j*phi)*s, np.exp(1j*(phi+lam))*c]
        ], dtype=complex)

    def parse_qasm(self):
        """Parse QASM to extract U and RZZ gates in global order"""
        with open(self.qasm_file, 'r') as f:
            lines = f.readlines()
        
        gate_idx_counter = 0
        for line in lines:
            line = line.strip()
            if not line or line.startswith(('OPENQASM', 'include', 'qreg', 'creg', '//')):
                continue
            
            u_match = re.match(r'u\(([^,)]+),([^,)]+),([^,)]+)\)\s*q\[(\d+)\];', line)
            if u_match:
                theta = self.parse_parameter(u_match.group(1))
                phi = self.parse_parameter(u_match.group(2))
                lam = self.parse_parameter(u_match.group(3))
                qubit = int(u_match.group(4))
                
                u_mat = self.u_gate_matrix(theta, phi, lam)
                self.global_gate_list.append((gate_idx_counter, 'u', qubit, u_mat))
                gate_idx_counter += 1
                continue
            
            rzz_match = re.match(r'rzz\(([^)]+)\)\s*q\[(\d+)\],\s*q\[(\d+)\];', line)
            if rzz_match:
                # RZZ gates don't change marginals in this ACQM+SCS model,
                # but they are still a gate application step in the circuit.
                # We record them to correctly index the time steps.
                self.global_gate_list.append((gate_idx_counter, 'rzz', int(rzz_match.group(2)), int(rzz_match.group(3)), self.parse_parameter(rzz_match.group(1))))
                gate_idx_counter += 1
                continue
        
        self.total_gates = gate_idx_counter # Store total number of gates parsed

    def calculate_probabilities_over_time(self):
        """
        Calculates P(1) for each qubit after each gate application.
        Based on ACQM+SCS interpretation: RZZ gates do not affect marginals.
        """
        # probabilities_history[gate_step_idx][qubit_idx] = P(1)
        # +1 for the initial state (before any gates)
        probabilities_history = np.zeros((self.total_gates + 1, self.n_qubits)) 
        
        # History for the off-diagonal density matrix element rho_01
        rho01_history = np.zeros((self.total_gates + 1, self.n_qubits), dtype=complex)

        # Initial state: all |0>, so P(1)=0 for all qubits.
        # probabilities_history[0, :] is already 0.0
        
        U_total_per_qubit = {i: np.eye(2, dtype=complex) for i in range(self.n_qubits)}
        Z_pauli = np.array([[1, 0], [0, -1]], dtype=complex)
        
        # Iterate through gates in their original order
        for current_gate_idx, gate_type, *gate_info in self.global_gate_list:
            if gate_type == 'u':
                qubit, u_mat = gate_info
                # Apply U gate to the cumulative U_total for this qubit
                U_total_per_qubit[qubit] = u_mat @ U_total_per_qubit[qubit]
            # If gate_type is 'rzz', U_total_per_qubit for any qubit is unchanged
            
            # Calculate P(1) for all qubits after this gate application
            for q_idx in range(self.n_qubits):
                U_tot = U_total_per_qubit[q_idx]
                # The density matrix for the qubit is rho = U|0><0|U^dag
                # rho = [[ |U_00|^2, U_00 * U_10* ],
                #        [ U_10 * U_00*, |U_10|^2 ]]
                # where U = [[U_00, U_01], [U_10, U_11]]
                rho_11 = np.abs(U_tot[1, 0])**2 # This is P(1)
                rho_01 = U_tot[0, 0] * U_tot[1, 0].conj()

                M = U_tot.conj().T @ Z_pauli @ U_tot
                expectation_Z = M[0, 0].real # <0|M|0> gives the expectation value of Z
                probabilities_history[current_gate_idx + 1, q_idx] = (1 - expectation_Z) / 2
                rho01_history[current_gate_idx + 1, q_idx] = rho_01
        return probabilities_history, rho01_history

# ============================================================================
# Example usage:
# ============================================================================
if __name__ == "__main__":
    QASM_FILE = "test_circuit_pi.qasm"
    OUTPUT_FILE = "probability_evolution.csv"
    
    try:
        plotter = ACQM_SCS_ProbPlotter(QASM_FILE)
        print(f"Total gates in circuit: {plotter.total_gates}")
    except FileNotFoundError:
        print(f"ERROR: The file '{QASM_FILE}' was not found.")
        print("Please make sure the QASM file is in the same directory as the script.")
        exit()
    
    # This array will have shape (total_gates + 1, num_qubits)
    # Each element is the probability of the qubit being in state |1>
    p1_history, rho01_history = plotter.calculate_probabilities_over_time()

    print("\n" + "="*80)
    print(f"SAVING PROBABILITY EVOLUTION TO '{OUTPUT_FILE}'")
    print("="*80)

    try:
        with open(OUTPUT_FILE, 'w', newline='') as f:
            writer = csv.writer(f)
            
            # Write header row
            header = ["Gate"]
            for i in range(plotter.n_qubits):
                header.extend([f"Q{i}_P1", f"Q{i}_rho01_re", f"Q{i}_rho01_im"])
            writer.writerow(header)
            
            # Write data rows
            for gate_idx in range(plotter.total_gates + 1):
                row = [gate_idx]
                for q_idx in range(plotter.n_qubits):
                    p1 = p1_history[gate_idx, q_idx] 
                    rho01 = rho01_history[gate_idx, q_idx]
                    row.extend([f"{p1:.6f}", f"{rho01.real:.6f}", f"{rho01.imag:.6f}"])
                writer.writerow(row)
        
        print(f"✓ Successfully saved {p1_history.shape[0]} steps of probability data.")
        print(f"Total data points generated: 2 * {plotter.n_qubits} * {plotter.total_gates + 1} = {2 * plotter.n_qubits * (plotter.total_gates + 1)}")

    except IOError as e:
        print(f"ERROR: Could not write to file '{OUTPUT_FILE}': {e}")
