"""
Result classes for the SFT platform.
"""

import numpy as np
from typing import Dict

class SimulationResult:
    """Holds the results from a step-by-step simulation."""
    def __init__(self, n_qubits: int, probabilities: np.ndarray, shots: int):
        self.n_qubits = n_qubits
        self.probabilities = probabilities
        self.shots = shots
        self._counts = None

    def get_counts(self) -> Dict[str, int]:
        """Simulates measurement shots based on the final probabilities."""
        if self._counts is None:
            outcomes = np.random.choice(2**self.n_qubits, size=self.shots, p=self.probabilities)
            counts = {}
            for outcome in outcomes:
                label = f"{outcome:0{self.n_qubits}b}"
                counts[label] = counts.get(label, 0) + 1
            self._counts = counts
        return self._counts

    def __repr__(self):
        return f"<SimulationResult(n_qubits={self.n_qubits}, shots={self.shots})>"


class AnalyticalResult:
    """Holds the results from a direct analytical solver."""
    def __init__(self, n_qubits: int, optimal_iterations: int, success_probability: float):
        self.n_qubits = n_qubits
        self.optimal_iterations = optimal_iterations
        self.success_probability = success_probability

    def __repr__(self):
        return (
            f"-- SFT Analytical Result --\n"
            f"Qubits:             {self.n_qubits}\n"
            f"Search Space:       2^{self.n_qubits}\n"
            f"Optimal Iterations: {self.optimal_iterations}\n"
            f"Success Probability: {self.success_probability:.6%}\n"
            f"-----------------------------"
        )

