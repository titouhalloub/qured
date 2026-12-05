# Expose the primary user-facing classes at the top level of the package.
from .circuit import QuantumCircuit, Gate, H, X, CNOT
from .engine import SFT_Symbolic_Engine, SFT_Direct_Solver
from .result import SimulationResult, AnalyticalResult

__all__ = [
    "QuantumCircuit",
    "Gate",
    "H", "X", "CNOT",
    "SFT_Symbolic_Engine",
    "SFT_Direct_Solver",
    "SimulationResult",
    "AnalyticalResult"
]
