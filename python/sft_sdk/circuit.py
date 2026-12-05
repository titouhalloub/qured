"""
Quantum Circuit for SFT Platform
"""

from typing import List, Union, Dict, Any, Optional
from dataclasses import dataclass
import json


class Gate:
    """A base class representing a quantum gate."""
    def __init__(self, name: str, n_qubits: int):
        self.name = name
        self.n_qubits = n_qubits

    def __repr__(self):
        return f"Gate(name='{self.name}', n_qubits={self.n_qubits})"

# We will define standard gates for user convenience.
H = Gate("H", 1)
X = Gate("X", 1)
Y = Gate("Y", 1)
Z = Gate("Z", 1)
CNOT = Gate("CX", 2)
CZ = Gate("CZ", 2)
SWAP = Gate("SWAP", 2)
TOFFOLI = Gate("TOFFOLI", 3)
CCX = TOFFOLI # Alias for Toffoli gate
CCZ = Gate("CCZ", 3)
# More gates can be defined here...

class QuantumCircuit:
    """
    A class for building quantum circuits. It stores a list of
    operations that can be passed to an SFT engine.
    """
    def __init__(self, n_qubits: int):
        if not isinstance(n_qubits, int) or n_qubits <= 0:
            raise ValueError("Number of qubits must be a positive integer.")
        self.n_qubits = n_qubits
        self.operations = []

    def add_gate(self, gate: Gate, qubits: Union[int, List[int]]):
        """Adds a gate operation to the circuit."""
        if isinstance(qubits, int):
            qubits = [qubits]
        
        if len(qubits) != gate.n_qubits:
            raise ValueError(
                f"Gate '{gate.name}' acts on {gate.n_qubits} qubits, "
                f"but was applied to {len(qubits)}."
            )
        
        for q in qubits:
            if not 0 <= q < self.n_qubits:
                raise IndexError(f"Qubit index {q} is out of range.")

        self.operations.append({"gate": gate, "qubits": qubits})

    def h(self, qubit: int):
        """Applies a Hadamard gate."""
        self.add_gate(H, qubit)

    def x(self, qubit: int):
        """Applies a Pauli-X (NOT) gate."""
        self.add_gate(X, qubit)

    def y(self, qubit: int):
        """Applies a Pauli-Y gate."""
        self.add_gate(Y, qubit)

    def z(self, qubit: int):
        """Applies a Pauli-Z gate."""
        self.add_gate(Z, qubit)

    def cnot(self, control: int, target: int):
        """Applies a Controlled-NOT gate."""
        self.add_gate(CNOT, [control, target])

    def cz(self, control: int, target: int):
        """Applies a Controlled-Z gate."""
        self.add_gate(CZ, [control, target])

    def swap(self, qubit1: int, qubit2: int):
        """Applies a SWAP gate."""
        self.add_gate(SWAP, [qubit1, qubit2])

    def toffoli(self, control1: int, control2: int, target: int):
        """Applies a Toffoli (CCX) gate."""
        self.add_gate(TOFFOLI, [control1, control2, target])

    def ccz(self, control1: int, control2: int, target: int):
        """Applies a Controlled-Controlled-Z gate."""
        self.add_gate(CCZ, [control1, control2, target])

    def __repr__(self):
        return f"<QuantumCircuit(n_qubits={self.n_qubits}, operations={len(self.operations)})>"

    def draw(self):
        """Prints an ASCII representation of the circuit."""
        # A simple text-based drawing implementation would go here.
        # This is left as an exercise for a full-featured UI.
        print(f"--- Circuit on {self.n_qubits} qubits ---")
        for op in self.operations:
            print(f"- {op['gate'].name} on qubit(s) {op['qubits']}")
        print("--------------------")
