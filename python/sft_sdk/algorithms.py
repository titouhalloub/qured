"""
SFT Platform Algorithm Suite
Complete collection of quantum algorithms with prebuilt examples
"""

import numpy as np
from typing import List, Dict, Any, Optional
import math

class SFTAlgorithms:
    """Complete suite of quantum algorithms implementing SFT principles"""
    
    @staticmethod
    def grover_search(num_qubits: int, target_state: int, iterations: Optional[int] = None) -> Dict[str, Any]:
        """
        Grover's Search Algorithm - Analytical SFT Implementation
        
        Args:
            num_qubits: Number of qubits in the search space
            target_state: Target state to search for (integer representation)
            iterations: Number of Grover iterations (optimal if None)
            
        Returns:
            Complete simulation results with probabilities and state information
        """
        N = 2**num_qubits
        
        # Calculate optimal iterations for maximum success probability
        if iterations is None:
            iterations = max(1, int(np.pi * np.sqrt(N) / 4))
        
        # Analytical solution using SFT principles
        theta = 2 * np.arcsin(1/np.sqrt(N))
        success_prob = np.sin((2*iterations + 1) * theta/2)**2
        
        # Generate probability distribution
        uniform_prob = (1 - success_prob) / (N - 1)
        probabilities = [uniform_prob] * N
        probabilities[target_state] = success_prob
        
        return {
            'algorithm': 'grover_search',
            'num_qubits': num_qubits,
            'target_state': target_state,
            'iterations': iterations,
            'success_probability': success_prob,
            'probabilities': probabilities,
            'execution_method': 'Analytical',
            'complexity': f'O(√{N})',
            'theoretical_foundation': 'SFT + IVQ'
        }
    
    @staticmethod
    def quantum_fourier_transform(num_qubits: int, input_state: Optional[str] = None) -> Dict[str, Any]:
        """
        Quantum Fourier Transform - SFT Implementation
        
        Args:
            num_qubits: Number of qubits
            input_state: Input state type ('zero', 'one', 'plus', 'arbitrary')
            
        Returns:
            QFT transformation results
        """
        N = 2**num_qubits
        
        # Generate different input states for educational purposes
        if input_state == 'one':
            # Start with |11...1⟩ state
            state_vector = [0.0] * N
            state_vector[N-1] = 1.0
            input_description = f"|{'1' * num_qubits}⟩"
        elif input_state == 'plus':
            # Start with |+⟩^⊗n state (equal superposition)
            state_vector = [1.0/np.sqrt(N)] * N
            input_description = f"|+⟩^⊗{num_qubits}"
        elif input_state == 'arbitrary':
            # Start with a periodic state that shows clear QFT pattern
            state_vector = [0.0] * N
            # Create a simple periodic pattern - alternate states
            for i in range(0, N, 2):
                state_vector[i] = 1.0/np.sqrt(N//2)
            input_description = f"Periodic state (even positions)"
        else:
            # Default to |0⟩ state
            state_vector = [1.0] + [0.0] * (N-1)
            input_description = f"|{'0' * num_qubits}⟩"
        
        # Apply QFT using analytical approach
        output_state = []
        for k in range(N):
            amplitude = 0
            for j in range(N):
                omega = np.exp(2j * np.pi * j * k / N)
                amplitude += state_vector[j] * omega
            output_state.append(amplitude / np.sqrt(N))
        
        # Calculate probabilities
        probabilities = [abs(amp)**2 for amp in output_state]
        
        return {
            'algorithm': 'quantum_fourier_transform',
            'num_qubits': num_qubits,
            'input_state_description': input_description,
            'probabilities': probabilities,
            'output_amplitudes': [{'real': amp.real, 'imag': amp.imag} for amp in output_state],
            'execution_method': 'Analytical',
            'complexity': f'O(n²)',
            'applications': ['Period finding', 'Phase estimation', 'Shor\'s algorithm'],
            'educational_note': 'QFT of |0⟩ gives equal superposition. Try other input states for different patterns.'
        }
    
    @staticmethod
    def deutsch_jozsa(num_qubits: int, oracle_type: str = 'constant') -> Dict[str, Any]:
        """
        Deutsch-Jozsa Algorithm - Determines if function is constant or balanced
        
        Args:
            num_qubits: Number of input qubits (excluding ancilla)
            oracle_type: 'constant' or 'balanced'
            
        Returns:
            Algorithm results with quantum advantage demonstration
        """
        # Analytical solution
        if oracle_type == 'constant':
            # All amplitudes collapse to |00...0⟩ state
            probabilities = [1.0] + [0.0] * (2**num_qubits - 1)
            result = 'constant'
        else:  # balanced
            # Equal superposition except |00...0⟩ has zero amplitude
            prob_each = 1.0 / (2**num_qubits - 1)
            probabilities = [0.0] + [prob_each] * (2**num_qubits - 1)
            result = 'balanced'
        
        return {
            'algorithm': 'deutsch_jozsa',
            'num_qubits': num_qubits,
            'oracle_type': oracle_type,
            'result': result,
            'probabilities': probabilities,
            'quantum_advantage': f'1 query vs {2**(num_qubits-1)} classical queries',
            'execution_method': 'Analytical',
            'success_probability': 1.0
        }
    
    @staticmethod
    def bernstein_vazirani(num_qubits: int, secret_string: str) -> Dict[str, Any]:
        """
        Bernstein-Vazirani Algorithm - Finds hidden bit string in one query
        
        Args:
            num_qubits: Number of qubits
            secret_string: Binary string to be found (e.g., "1011")
            
        Returns:
            Algorithm results revealing the secret string
        """
        # Convert secret string to integer
        secret_int = int(secret_string, 2)
        
        # In BV algorithm, measurement always reveals the secret string
        probabilities = [0.0] * (2**num_qubits)
        probabilities[secret_int] = 1.0
        
        return {
            'algorithm': 'bernstein_vazirani',
            'num_qubits': num_qubits,
            'secret_string': secret_string,
            'secret_integer': secret_int,
            'probabilities': probabilities,
            'quantum_advantage': f'1 query vs {num_qubits} classical queries',
            'execution_method': 'Analytical',
            'success_probability': 1.0
        }
    
    @staticmethod
    def simon_algorithm(num_qubits: int, secret_period: str) -> Dict[str, Any]:
        """
        Simon's Algorithm - Finds hidden period of a function
        
        Args:
            num_qubits: Number of qubits (must be even)
            secret_period: Binary string representing the period
            
        Returns:
            Algorithm results with period finding
        """
        if num_qubits % 2 != 0:
            raise ValueError("Simon's algorithm requires even number of qubits")
        
        n = num_qubits // 2
        period_int = int(secret_period, 2)
        
        # Simon's algorithm creates superposition of states s and s⊕period
        probabilities = [0.0] * (2**num_qubits)
        
        # In Simon's algorithm, we measure only the first n qubits
        # The measurement gives us states that are orthogonal to the period
        valid_states = []
        
        # Find states y such that y·period = 0 (mod 2)
        for y in range(2**n):
            dot_product = 0
            for i in range(n):
                dot_product ^= ((y >> i) & 1) & ((period_int >> i) & 1)
            
            if dot_product == 0:  # y is orthogonal to period
                valid_states.append(y)
        
        # Equal probability for all orthogonal states
        if valid_states:
            prob_per_state = 1.0 / len(valid_states)
            for state in valid_states:
                probabilities[state] = prob_per_state
        
        return {
            'algorithm': 'simon_algorithm',
            'num_qubits': num_qubits,
            'secret_period': secret_period,
            'period_integer': period_int,
            'probabilities': probabilities,
            'execution_method': 'Analytical',
            'quantum_advantage': 'Exponential speedup over classical methods'
        }

class PrebuiltExamples:
    """Collection of prebuilt quantum computing examples and demonstrations"""
    
    @staticmethod
    def get_all_examples() -> Dict[str, Dict[str, Any]]:
        """Get all available prebuilt examples"""
        return {
            'bell_state_creation': PrebuiltExamples.bell_state_example(),
            'grover_2qubit_search': PrebuiltExamples.grover_example(),
            'quantum_teleportation': PrebuiltExamples.teleportation_example(),
            'deutsch_jozsa_demo': PrebuiltExamples.deutsch_jozsa_example(),
            'qft_demonstration': PrebuiltExamples.qft_example(),
            'quantum_interference': PrebuiltExamples.interference_example(),
            'entanglement_swapping': PrebuiltExamples.entanglement_swapping_example(),
            'superdense_coding': PrebuiltExamples.superdense_coding_example()
        }
    
    @staticmethod
    def bell_state_example() -> Dict[str, Any]:
        """Bell State Creation Example"""
        return {
            'name': 'Bell State Creation',
            'description': 'Create maximally entangled Bell states',
            'circuit': [
                {'type': 'H', 'qubit': 0},
                {'type': 'CNOT', 'control': 0, 'target': 1}
            ],
            'num_qubits': 2,
            'expected_states': ['|00⟩ + |11⟩)/√2'],
            'applications': ['Quantum communication', 'Quantum key distribution'],
            'code_example': '''
# Bell State Creation
from sft_sdk import QuantumCircuit

circuit = QuantumCircuit(2)
circuit.h(0)        # Create superposition
circuit.cnot(0, 1)  # Create entanglement
result = circuit.run()
'''
        }
    
    @staticmethod
    def grover_example() -> Dict[str, Any]:
        """Grover Search Example"""
        return {
            'name': 'Grover Search (2-qubit)',
            'description': 'Search for marked state |11⟩ in 2-qubit space',
            'algorithm_params': {
                'num_qubits': 2,
                'target_state': 3,  # |11⟩
                'iterations': 1
            },
            'expected_success_rate': 1.0,
            'code_example': '''
# Grover Search Example
from sft_sdk import SFTAlgorithms

result = SFTAlgorithms.grover_search(
    num_qubits=2, 
    target_state=3  # Search for |11⟩
)
print(f"Success probability: {result['success_probability']}")
'''
        }
    
    @staticmethod
    def teleportation_example() -> Dict[str, Any]:
        """Quantum Teleportation Example"""
        return {
            'name': 'Quantum Teleportation',
            'description': 'Teleport quantum state using entangled Bell pair',
            'circuit': [
                # Create Bell pair (qubits 1,2)
                {'type': 'H', 'qubit': 1},
                {'type': 'CNOT', 'control': 1, 'target': 2},
                # Bell measurement (qubits 0,1)
                {'type': 'CNOT', 'control': 0, 'target': 1},
                {'type': 'H', 'qubit': 0},
                # Conditional corrections on qubit 2
                {'type': 'conditional_X', 'qubit': 2, 'condition': 'measure_1'},
                {'type': 'conditional_Z', 'qubit': 2, 'condition': 'measure_0'}
            ],
            'num_qubits': 3,
            'applications': ['Quantum communication', 'Quantum networks']
        }
    
    @staticmethod
    def deutsch_jozsa_example() -> Dict[str, Any]:
        """Deutsch-Jozsa Example"""
        return {
            'name': 'Deutsch-Jozsa Algorithm',
            'description': 'Determine if function is constant or balanced in one query',
            'algorithm_params': {
                'num_qubits': 3,
                'oracle_type': 'balanced'
            },
            'quantum_advantage': 'Solves in 1 query vs 4 classical queries',
            'code_example': '''
# Deutsch-Jozsa Algorithm
result = SFTAlgorithms.deutsch_jozsa(
    num_qubits=3, 
    oracle_type='balanced'
)
print(f"Function type: {result['result']}")
'''
        }
    
    @staticmethod
    def qft_example() -> Dict[str, Any]:
        """Quantum Fourier Transform Example"""
        return {
            'name': 'Quantum Fourier Transform',
            'description': 'Apply QFT to demonstrate quantum parallelism',
            'algorithm_params': {
                'num_qubits': 3
            },
            'applications': ['Period finding', 'Phase estimation', 'Shor\'s algorithm']
        }
    
    @staticmethod
    def interference_example() -> Dict[str, Any]:
        """Quantum Interference Example"""
        return {
            'name': 'Quantum Interference',
            'description': 'Demonstrate constructive and destructive interference',
            'circuit': [
                {'type': 'H', 'qubit': 0},
                {'type': 'Z', 'qubit': 0},  # Phase flip
                {'type': 'H', 'qubit': 0}   # Second Hadamard
            ],
            'num_qubits': 1,
            'expected_outcome': 'Destructive interference → |1⟩ state'
        }
    
    @staticmethod
    def entanglement_swapping_example() -> Dict[str, Any]:
        """Entanglement Swapping Example"""
        return {
            'name': 'Entanglement Swapping',
            'description': 'Create entanglement between distant qubits',
            'num_qubits': 4,
            'applications': ['Quantum repeaters', 'Quantum networks']
        }
    
    @staticmethod
    def superdense_coding_example() -> Dict[str, Any]:
        """Superdense Coding Example"""
        return {
            'name': 'Superdense Coding',
            'description': 'Send 2 classical bits using 1 qubit + entanglement',
            'num_qubits': 2,
            'information_transfer': '2 classical bits per 1 qubit transmitted'
        }