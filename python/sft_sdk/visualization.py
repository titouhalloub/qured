"""
SFT Platform Advanced Visualization Suite
Complete visualization tools for quantum states, circuits, and algorithms
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple
import json

class QuantumVisualizer:
    """Advanced quantum state and circuit visualization"""
    
    @staticmethod
    def generate_probability_chart_data(probabilities: List[float], num_qubits: int) -> Dict[str, Any]:
        """
        Generate Chart.js compatible data for probability bar charts
        
        Args:
            probabilities: List of measurement probabilities
            num_qubits: Number of qubits in the system
            
        Returns:
            Chart.js configuration for interactive bar chart
        """
        # Generate state labels (|000⟩, |001⟩, etc.)
        labels = []
        for i in range(len(probabilities)):
            binary_str = format(i, f'0{num_qubits}b')
            labels.append(f'|{binary_str}⟩')
        
        # Color coding based on probability magnitude
        colors = []
        for prob in probabilities:
            if prob > 0.7:
                colors.append('rgba(255, 99, 132, 0.8)')   # High probability - Red
            elif prob > 0.3:
                colors.append('rgba(54, 162, 235, 0.8)')   # Medium probability - Blue
            elif prob > 0.1:
                colors.append('rgba(255, 206, 86, 0.8)')   # Low probability - Yellow
            else:
                colors.append('rgba(201, 203, 207, 0.3)')  # Very low - Gray
        
        return {
            'type': 'bar',
            'data': {
                'labels': labels,
                'datasets': [{
                    'label': 'Measurement Probability',
                    'data': probabilities,
                    'backgroundColor': colors,
                    'borderColor': [color.replace('0.8', '1').replace('0.3', '0.8') for color in colors],
                    'borderWidth': 2
                }]
            },
            'options': {
                'responsive': True,
                'plugins': {
                    'title': {
                        'display': True,
                        'text': f'Quantum State Probabilities ({num_qubits} qubits)',
                        'font': {'size': 16}
                    },
                    'legend': {
                        'display': True,
                        'position': 'top'
                    }
                },
                'scales': {
                    'y': {
                        'beginAtZero': True,
                        'max': 1.0,
                        'title': {
                            'display': True,
                            'text': 'Probability'
                        }
                    },
                    'x': {
                        'title': {
                            'display': True,
                            'text': 'Quantum States'
                        }
                    }
                },
                'animation': {
                    'duration': 1000,
                    'easing': 'easeInOutQuart'
                }
            }
        }
    
    @staticmethod
    def generate_circuit_diagram_svg(circuit: List[Dict[str, Any]], num_qubits: int) -> str:
        """
        Generate SVG representation of quantum circuit
        
        Args:
            circuit: List of quantum gates and operations
            num_qubits: Number of qubits in the circuit
            
        Returns:
            SVG string representing the quantum circuit
        """
        # Circuit dimensions
        gate_width = 60
        gate_height = 40
        qubit_spacing = 80
        gate_spacing = 100
        margin = 50
        
        # Calculate total dimensions
        total_width = margin * 2 + len(circuit) * gate_spacing + gate_width
        total_height = margin * 2 + (num_qubits - 1) * qubit_spacing
        
        svg_elements = []
        
        # SVG header
        svg_elements.append(f'<svg width="{total_width}" height="{total_height}" xmlns="http://www.w3.org/2000/svg">')
        
        # Background
        svg_elements.append(f'<rect width="{total_width}" height="{total_height}" fill="#f8f9fa" stroke="#dee2e6" stroke-width="2"/>')
        
        # Draw qubit lines (darker and thicker for better visibility)
        for qubit in range(num_qubits):
            y = margin + qubit * qubit_spacing
            svg_elements.append(f'<line x1="{margin}" y1="{y}" x2="{total_width - margin}" y2="{y}" stroke="#000000" stroke-width="3"/>')
            # Qubit label (darker and bolder)
            svg_elements.append(f'<text x="{margin - 30}" y="{y + 5}" font-family="Arial, sans-serif" font-size="16" font-weight="bold" text-anchor="middle" fill="#000000">q{qubit}</text>')
        
        # Draw gates
        for gate_idx, gate in enumerate(circuit):
            x = margin + gate_idx * gate_spacing
            
            if gate['type'] == 'H':
                # Hadamard gate
                qubit = gate['qubit']
                y = margin + qubit * qubit_spacing
                svg_elements.append(f'<rect x="{x}" y="{y - gate_height//2}" width="{gate_width}" height="{gate_height}" fill="#4CAF50" stroke="#000000" stroke-width="3" rx="5"/>')
                svg_elements.append(f'<text x="{x + gate_width//2}" y="{y + 5}" font-family="Arial, sans-serif" font-size="16" font-weight="bold" text-anchor="middle" fill="white">H</text>')
            
            elif gate['type'] == 'X':
                # Pauli-X gate
                qubit = gate['qubit']
                y = margin + qubit * qubit_spacing
                svg_elements.append(f'<rect x="{x}" y="{y - gate_height//2}" width="{gate_width}" height="{gate_height}" fill="#FF5722" stroke="#000000" stroke-width="3" rx="5"/>')
                svg_elements.append(f'<text x="{x + gate_width//2}" y="{y + 5}" font-family="Arial, sans-serif" font-size="16" font-weight="bold" text-anchor="middle" fill="white">X</text>')
            
            elif gate['type'] == 'Y':
                # Pauli-Y gate
                qubit = gate['qubit']
                y = margin + qubit * qubit_spacing
                svg_elements.append(f'<rect x="{x}" y="{y - gate_height//2}" width="{gate_width}" height="{gate_height}" fill="#9C27B0" stroke="#000000" stroke-width="3" rx="5"/>')
                svg_elements.append(f'<text x="{x + gate_width//2}" y="{y + 5}" font-family="Arial, sans-serif" font-size="16" font-weight="bold" text-anchor="middle" fill="white">Y</text>')
            
            elif gate['type'] == 'Z':
                # Pauli-Z gate
                qubit = gate['qubit']
                y = margin + qubit * qubit_spacing
                svg_elements.append(f'<rect x="{x}" y="{y - gate_height//2}" width="{gate_width}" height="{gate_height}" fill="#2196F3" stroke="#000000" stroke-width="3" rx="5"/>')
                svg_elements.append(f'<text x="{x + gate_width//2}" y="{y + 5}" font-family="Arial, sans-serif" font-size="16" font-weight="bold" text-anchor="middle" fill="white">Z</text>')
            
            elif gate['type'] in ['CNOT', 'CX', 'CZ']:
                # Two-qubit controlled gates
                control = gate['control']
                target = gate['target']
                control_y = margin + control * qubit_spacing
                target_y = margin + target * qubit_spacing
                
                # Control circle (filled black for better visibility)
                svg_elements.append(f'<circle cx="{x + gate_width//2}" cy="{control_y}" r="10" fill="#000000" stroke="#000000" stroke-width="2"/>')
                
                # Connection line (thicker and darker)
                min_y = min(control_y, target_y)
                max_y = max(control_y, target_y)
                svg_elements.append(f'<line x1="{x + gate_width//2}" y1="{min_y}" x2="{x + gate_width//2}" y2="{max_y}" stroke="#000000" stroke-width="3"/>')
                
                if gate['type'] in ['CNOT', 'CX']:
                    # Target circle with cross (CNOT/CX)
                    svg_elements.append(f'<circle cx="{x + gate_width//2}" cy="{target_y}" r="18" fill="white" stroke="#000000" stroke-width="3"/>')
                    svg_elements.append(f'<line x1="{x + gate_width//2 - 12}" y1="{target_y}" x2="{x + gate_width//2 + 12}" y2="{target_y}" stroke="#000000" stroke-width="3"/>')
                    svg_elements.append(f'<line x1="{x + gate_width//2}" y1="{target_y - 12}" x2="{x + gate_width//2}" y2="{target_y + 12}" stroke="#000000" stroke-width="3"/>')
                elif gate['type'] == 'CZ':
                    # Target filled circle (CZ)
                    svg_elements.append(f'<circle cx="{x + gate_width//2}" cy="{target_y}" r="10" fill="#000000" stroke="#000000" stroke-width="2"/>')
            
            elif gate['type'] == 'SWAP':
                # SWAP gate
                qubit1 = gate['qubit1']
                qubit2 = gate['qubit2']
                qubit1_y = margin + qubit1 * qubit_spacing
                qubit2_y = margin + qubit2 * qubit_spacing
                
                # Connection line (vertical)
                svg_elements.append(f'<line x1="{x + gate_width//2}" y1="{qubit1_y}" x2="{x + gate_width//2}" y2="{qubit2_y}" stroke="#000000" stroke-width="3"/>')
                
                # SWAP symbols (X marks)
                for qubit_y in [qubit1_y, qubit2_y]:
                    # Draw X mark
                    svg_elements.append(f'<line x1="{x + gate_width//2 - 12}" y1="{qubit_y - 12}" x2="{x + gate_width//2 + 12}" y2="{qubit_y + 12}" stroke="#000000" stroke-width="3"/>')
                    svg_elements.append(f'<line x1="{x + gate_width//2 - 12}" y1="{qubit_y + 12}" x2="{x + gate_width//2 + 12}" y2="{qubit_y - 12}" stroke="#000000" stroke-width="3"/>')
            
            elif gate['type'] in ['CCZ', 'TOFFOLI']:
                # Three-qubit gates
                control1 = gate['control1']
                control2 = gate['control2']
                target = gate['target']
                control1_y = margin + control1 * qubit_spacing
                control2_y = margin + control2 * qubit_spacing
                target_y = margin + target * qubit_spacing
                
                # Control circles (filled black)
                svg_elements.append(f'<circle cx="{x + gate_width//2}" cy="{control1_y}" r="10" fill="#000000" stroke="#000000" stroke-width="2"/>')
                svg_elements.append(f'<circle cx="{x + gate_width//2}" cy="{control2_y}" r="10" fill="#000000" stroke="#000000" stroke-width="2"/>')
                
                # Connection lines
                min_y = min(control1_y, control2_y, target_y)
                max_y = max(control1_y, control2_y, target_y)
                svg_elements.append(f'<line x1="{x + gate_width//2}" y1="{min_y}" x2="{x + gate_width//2}" y2="{max_y}" stroke="#000000" stroke-width="3"/>')
                
                if gate['type'] == 'CCZ':
                    # CCZ target (filled circle)
                    svg_elements.append(f'<circle cx="{x + gate_width//2}" cy="{target_y}" r="10" fill="#000000" stroke="#000000" stroke-width="2"/>')
                elif gate['type'] == 'TOFFOLI':
                    # Toffoli target (circle with cross)
                    svg_elements.append(f'<circle cx="{x + gate_width//2}" cy="{target_y}" r="18" fill="white" stroke="#000000" stroke-width="3"/>')
                    svg_elements.append(f'<line x1="{x + gate_width//2 - 12}" y1="{target_y}" x2="{x + gate_width//2 + 12}" y2="{target_y}" stroke="#000000" stroke-width="3"/>')
                    svg_elements.append(f'<line x1="{x + gate_width//2}" y1="{target_y - 12}" x2="{x + gate_width//2}" y2="{target_y + 12}" stroke="#000000" stroke-width="3"/>')
        
        # Title
        svg_elements.append(f'<text x="{total_width//2}" y="25" font-family="Arial, sans-serif" font-size="18" font-weight="bold" text-anchor="middle">Quantum Circuit Diagram</text>')
        
        # Close SVG
        svg_elements.append('</svg>')
        
        return '\n'.join(svg_elements)
    
    @staticmethod
    def generate_bloch_sphere_data(state_vector: List[complex]) -> Dict[str, Any]:
        """
        Generate Bloch sphere representation for single qubit states
        
        Args:
            state_vector: Complex amplitudes [α, β] for |ψ⟩ = α|0⟩ + β|1⟩
            
        Returns:
            Bloch sphere coordinates and visualization data
        """
        if len(state_vector) != 2:
            raise ValueError("Bloch sphere visualization only supports single qubit states")
        
        alpha, beta = state_vector[0], state_vector[1]
        
        # Calculate Bloch sphere coordinates
        # For |ψ⟩ = α|0⟩ + β|1⟩, Bloch vector is:
        # x = 2 * Re(α* β)
        # y = 2 * Im(α* β)  
        # z = |α|² - |β|²
        
        x = 2 * (alpha.conjugate() * beta).real
        y = 2 * (alpha.conjugate() * beta).imag
        z = abs(alpha)**2 - abs(beta)**2
        
        # Calculate spherical coordinates
        r = np.sqrt(x**2 + y**2 + z**2)
        theta = np.arccos(z / r) if r > 0 else 0  # Polar angle
        phi = np.arctan2(y, x)  # Azimuthal angle
        
        return {
            'cartesian': {'x': x, 'y': y, 'z': z},
            'spherical': {
                'r': r,
                'theta': theta * 180 / np.pi,  # Convert to degrees
                'phi': phi * 180 / np.pi
            },
            'state_info': {
                'alpha': {'real': alpha.real, 'imag': alpha.imag, 'magnitude': abs(alpha)},
                'beta': {'real': beta.real, 'imag': beta.imag, 'magnitude': abs(beta)},
                'phase_difference': (np.angle(beta) - np.angle(alpha)) * 180 / np.pi
            },
            'visualization_type': 'bloch_sphere'
        }
    
    @staticmethod
    def generate_state_evolution_data(states: List[List[float]], labels: List[str]) -> Dict[str, Any]:
        """
        Generate data for visualizing quantum state evolution over time
        
        Args:
            states: List of probability distributions at each time step
            labels: Labels for each time step
            
        Returns:
            Chart.js configuration for line chart showing evolution
        """
        num_states = len(states[0]) if states else 0
        
        # Create datasets for each quantum state
        datasets = []
        colors = [
            'rgba(255, 99, 132, 0.8)',   # Red
            'rgba(54, 162, 235, 0.8)',   # Blue  
            'rgba(255, 206, 86, 0.8)',   # Yellow
            'rgba(75, 192, 192, 0.8)',   # Green
            'rgba(153, 102, 255, 0.8)',  # Purple
            'rgba(255, 159, 64, 0.8)',   # Orange
            'rgba(199, 199, 199, 0.8)',  # Gray
            'rgba(83, 102, 255, 0.8)'    # Indigo
        ]
        
        for state_idx in range(num_states):
            binary_label = format(state_idx, f'0{int(np.log2(num_states))}b')
            state_probs = [state[state_idx] for state in states]
            
            datasets.append({
                'label': f'|{binary_label}⟩',
                'data': state_probs,
                'borderColor': colors[state_idx % len(colors)],
                'backgroundColor': colors[state_idx % len(colors)].replace('0.8', '0.2'),
                'borderWidth': 2,
                'fill': False,
                'tension': 0.4
            })
        
        return {
            'type': 'line',
            'data': {
                'labels': labels,
                'datasets': datasets
            },
            'options': {
                'responsive': True,
                'plugins': {
                    'title': {
                        'display': True,
                        'text': 'Quantum State Evolution',
                        'font': {'size': 16}
                    },
                    'legend': {
                        'display': True,
                        'position': 'right'
                    }
                },
                'scales': {
                    'y': {
                        'beginAtZero': True,
                        'max': 1.0,
                        'title': {
                            'display': True,
                            'text': 'Probability'
                        }
                    },
                    'x': {
                        'title': {
                            'display': True,
                            'text': 'Evolution Steps'
                        }
                    }
                },
                'interaction': {
                    'intersect': False,
                    'mode': 'index'
                }
            }
        }

class CircuitDiagramGenerator:
    """Specialized circuit diagram generation with advanced features"""
    
    @staticmethod
    def generate_algorithm_diagram(algorithm_name: str, num_qubits: int, **kwargs) -> str:
        """Generate specialized circuit diagrams for known algorithms"""
        
        if algorithm_name == 'grover':
            return CircuitDiagramGenerator._generate_grover_diagram(num_qubits, **kwargs)
        elif algorithm_name == 'qft':
            return CircuitDiagramGenerator._generate_qft_diagram(num_qubits)
        elif algorithm_name == 'deutsch_jozsa':
            return CircuitDiagramGenerator._generate_deutsch_jozsa_diagram(num_qubits, **kwargs)
        elif algorithm_name == 'bell_state':
            return CircuitDiagramGenerator._generate_bell_state_diagram()
        else:
            raise ValueError(f"Algorithm diagram not implemented for: {algorithm_name}")
    
    @staticmethod
    def _generate_grover_diagram(num_qubits: int, iterations: int = 1) -> str:
        """Generate Grover's algorithm circuit diagram"""
        # Implementation would create detailed Grover circuit with oracle and diffusion operator
        circuit = []
        
        # Initial superposition
        for qubit in range(num_qubits):
            circuit.append({'type': 'H', 'qubit': qubit})
        
        # Grover iterations
        for iteration in range(iterations):
            # Oracle (simplified)
            circuit.append({'type': 'Z', 'qubit': num_qubits - 1, 'label': f'Oracle {iteration + 1}'})
            
            # Diffusion operator
            for qubit in range(num_qubits):
                circuit.append({'type': 'H', 'qubit': qubit})
            for qubit in range(num_qubits):
                circuit.append({'type': 'X', 'qubit': qubit})
            
            # Multi-controlled Z
            if num_qubits > 1:
                circuit.append({'type': 'CNOT', 'control': 0, 'target': 1, 'label': 'Diffusion'})
            
            for qubit in range(num_qubits):
                circuit.append({'type': 'X', 'qubit': qubit})
            for qubit in range(num_qubits):
                circuit.append({'type': 'H', 'qubit': qubit})
        
        return QuantumVisualizer.generate_circuit_diagram_svg(circuit, num_qubits)
    
    @staticmethod
    def _generate_qft_diagram(num_qubits: int) -> str:
        """Generate QFT circuit diagram"""
        circuit = []
        
        for qubit in range(num_qubits):
            circuit.append({'type': 'H', 'qubit': qubit})
            
            # Controlled rotations
            for control_qubit in range(qubit + 1, num_qubits):
                power = control_qubit - qubit + 1
                circuit.append({
                    'type': 'CR', 
                    'control': control_qubit, 
                    'target': qubit,
                    'label': f'R{power}'
                })
        
        return QuantumVisualizer.generate_circuit_diagram_svg(circuit, num_qubits)
    
    @staticmethod
    def _generate_deutsch_jozsa_diagram(num_qubits: int, oracle_type: str = 'balanced') -> str:
        """Generate Deutsch-Jozsa circuit diagram"""
        circuit = []
        
        # Initial superposition
        for qubit in range(num_qubits):
            circuit.append({'type': 'H', 'qubit': qubit})
        
        # Oracle
        circuit.append({'type': 'Oracle', 'qubits': list(range(num_qubits)), 'oracle_type': oracle_type})
        
        # Final Hadamards
        for qubit in range(num_qubits):
            circuit.append({'type': 'H', 'qubit': qubit})
        
        return QuantumVisualizer.generate_circuit_diagram_svg(circuit, num_qubits)
    
    @staticmethod
    def _generate_bell_state_diagram() -> str:
        """Generate Bell state creation circuit diagram"""
        circuit = [
            {'type': 'H', 'qubit': 0},
            {'type': 'CNOT', 'control': 0, 'target': 1}
        ]
        return QuantumVisualizer.generate_circuit_diagram_svg(circuit, 2)