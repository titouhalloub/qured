"""
sft_sdk.py

A user-friendly Python SDK to wrap the high-performance sft_core Rust library.
This provides a cleaner, more intuitive API for building and simulating circuits.
"""

import sft_core

class QuantumCircuit:
    """
    A class for building quantum circuits to be run on the SFT engine.
    It holds a reference to the underlying Rust state descriptor.
    """
    def __init__(self, n_qubits: int):
        if not isinstance(n_qubits, int) or n_qubits <= 0:
            raise ValueError("Number of qubits must be a positive integer.")
        self.n_qubits = n_qubits
        # The state is an opaque handle to the Rust object
        self._state = sft_core.new_simulation(n_qubits)
        print(f"SDK: Initialized {n_qubits}-qubit circuit.")

    def h(self, qubit: int):
        """Applies a Hadamard gate."""
        self._state = sft_core.apply_hadamard(self._state, qubit)
        return self

    def x(self, qubit: int):
        """Applies a Pauli-X gate."""
        self._state = sft_core.apply_pauli_x(self._state, qubit)
        return self

    def cx(self, control: int, target: int):
        """Applies a CNOT gate."""
        self._state = sft_core.apply_cnot(self._state, control, target)
        return self

    # Add other gate methods as needed (Y, Z, CZ, etc.)
    # ...

    def get_probabilities(self) -> list[float]:
        """Calculates and returns the final measurement probabilities."""
        return sft_core.get_probabilities(self._state)

    def run(self):
        """
        Finalizes the simulation and prepares the results for visualization.
        This method creates the special dictionary the backend looks for.
        """
        print("SDK: Finalizing simulation and preparing results...")
        probabilities = self.get_probabilities()

        # This is the "magic" dictionary that sends data to the visualization tabs
        global __sft_results__
        __sft_results__ = {
            "probabilities": probabilities,
            "state_info": {
                "num_qubits": self.n_qubits,
                "algorithm": "SFT SDK Circuit",
                "simulation_method": "SFT Symbolic (SDK)",
                "complexity": "N/A"
            }
        }
        return __sft_results__

class AnalyticalResult:
    """
    A user-friendly wrapper for the results from the SFT_Direct_Solver.
    It takes the raw result object from the Rust core and provides a clean
    string representation.
    """
    def __init__(self, rust_result):
        self.n_qubits = rust_result.n_qubits
        self.optimal_iterations = rust_result.optimal_iterations
        self.success_probability = rust_result.success_probability

    def __repr__(self):
        return (
            f"--- SFT Analytical Result ---\n"
            f"Algorithm:          Grover's Search\n"
            f"Qubits:             {self.n_qubits}\n"
            f"Search Space:       2^{self.n_qubits}\n"
            f"Optimal Iterations: {self.optimal_iterations}\n"
            f"Success Probability: {self.success_probability:.6%}\n"
            f"-----------------------------"
        )

class SFT_Direct_Solver:
    """
    The engine for the analytical solver. It does not simulate, but
    calls the direct analytical functions in the Rust core.
    """
    def solve_grover(self, n_qubits: int) -> tuple[AnalyticalResult, dict]:
        """
        Analytically solves for the optimal parameters of Grover's algorithm
        by directly calling the high-performance Rust implementation.
        """
        if not isinstance(n_qubits, int) or n_qubits < 2:
            raise ValueError("Grover's algorithm requires at least 2 qubits.")
            
        print(f"[Solver] Calling Rust backend to solve for {n_qubits} qubits...")
        
        try:
            # This is the bridge: call the Rust function from Python
            rust_result = sft_core.solve_grover_analytically_py(n_qubits)

            # --- Visualization Data Preparation ---
            # Cap visualization data generation to prevent MemoryError for large n_qubits.
            # A chart with more than 2^20 bars is not practical anyway.
            VIZ_QUBIT_LIMIT = 20
            sft_results_dict = None

            if n_qubits <= VIZ_QUBIT_LIMIT:
                print(f"[Solver] n_qubits ({n_qubits}) is within visualization limit ({VIZ_QUBIT_LIMIT}). Preparing chart data...")
                num_states = 2**n_qubits
                success_prob = rust_result.success_probability
                other_prob = (1 - success_prob) / (num_states - 1) if num_states > 1 else 0
                
                probabilities = [other_prob] * num_states
                marked_state_index = num_states - 1 
                probabilities[marked_state_index] = success_prob
                
                # Create the special dictionary the backend will detect for visualization
                sft_results_dict = {
                    "probabilities": probabilities,
                    "state_info": {
                        "num_qubits": n_qubits,
                        "algorithm": "Grover's Search (Analytical)",
                        "simulation_method": "SFT Direct Solver",
                        "optimal_iterations": rust_result.optimal_iterations,
                        "success_probability": f"{success_prob:.6%}"
                    }
                }
            else:
                print(f"[Solver] n_qubits ({n_qubits}) exceeds visualization limit ({VIZ_QUBIT_LIMIT}). Skipping chart data generation.")
                # For large n, we don't generate the huge probability list.
                # The user will still see the text-based analytical result.
                sft_results_dict = None

            # Return both the printable result and the visualization dictionary
            return (AnalyticalResult(rust_result), sft_results_dict)
        except ValueError as e:
            print(f"[Solver] Error from Rust core: {e}")
            raise

class QUBOResult:
    """
    A user-friendly wrapper for the results from the SFT_QUBOSolver.
    """
    def __init__(self, rust_result):
        self.solution = rust_result.solution
        self.energy = rust_result.energy
        self.iterations = rust_result.iterations

    def __repr__(self):
        return (
            f"--- SFT QUBO Solver Result ---\n"
            f"Optimal Solution: {self.solution}\n"
            f"Minimum Energy:   {self.energy:.6f}\n"
            f"Iterations:       {self.iterations}\n"
            f"------------------------------"
        )

class SFT_QUBOSolver:
    """
    The engine for solving QUBO problems using the Rust backend.
    """
    def solve(
        self,
        qubo_data, # Can be dense list[list] or sparse list[tuple]
        max_iterations: int = 10000,
        initial_temp: float = 100.0,
        cooling_rate: float = 0.995,
    ) -> tuple[QUBOResult, dict]:
        """
        Solves a QUBO problem using simulated annealing in the Rust core.
        Accepts either a dense matrix (list of lists) or a sparse
        representation (list of (row, col, value) tuples).
        """
        if isinstance(qubo_data[0], list): # Check if dense
            num_vars = len(qubo_data)
            # Convert dense to sparse for Rust
            qubo_sparse = [(r, c, val) for r, row in enumerate(qubo_data) for c, val in enumerate(row) if val != 0]
        else: # Assumes sparse
            qubo_sparse = qubo_data
            num_vars = max(max(r, c) for r, c, val in qubo_sparse) + 1

        print(f"[QUBO Solver] Calling Rust backend to solve {num_vars}x{num_vars} QUBO...")
        
        rust_result = sft_core.solve_qubo_py(
            num_vars, qubo_sparse, max_iterations, initial_temp, cooling_rate
        )

        # For now, we won't create a visualization for QUBO results,
        # but we maintain the same return signature as other solvers.
        viz_data = None

        return (QUBOResult(rust_result), viz_data)

class QUBOFormulator:
    """
    A service to translate high-level optimization problems into QUBO matrices.
    This class acts as the "QUBO translator" you envisioned.
    """
    @staticmethod
    def from_max_cut(graph: list[tuple[int, int]]) -> list[list[float]]:
        """
        Creates a QUBO matrix for a Max-Cut problem.
        The graph is a list of edges, e.g., [(0, 1), (1, 2)].
        """
        num_nodes = 0
        for edge in graph:
            num_nodes = max(num_nodes, edge[0], edge[1])
        num_nodes += 1

        # Initialize an n x n matrix with zeros
        qubo_matrix = [[0.0] * num_nodes for _ in range(num_nodes)]

        # For each edge (i, j), the QUBO formulation is to maximize sum(xi + xj - 2*xi*xj).
        # To minimize, we take the negative: minimize sum(-xi - xj + 2*xi*xj).
        for i, j in graph:
            qubo_matrix[i][i] -= 1.0
            qubo_matrix[j][j] -= 1.0
            qubo_matrix[i][j] += 2.0
        
        return qubo_matrix


class QUBOFormulator:
    """
    A service to translate high-level optimization problems into QUBO matrices.
    This class acts as the "QUBO translator" you envisioned.
    """
    @staticmethod
    def from_max_cut(graph: list[tuple[int, int]]) -> list[list[float]]:

        """
        Creates a QUBO matrix for a Max-Cut problem.
        The graph is a list of edges, e.g., [(0, 1), (1, 2)].
        """
        num_nodes = 0
        for edge in graph:
            num_nodes = max(num_nodes, edge[0], edge[1])
        num_nodes += 1

        # Initialize an n x n matrix with zeros
        qubo_matrix = [[0.0] * num_nodes for _ in range(num_nodes)]

        # For each edge (i, j), the QUBO formulation is to maximize sum(xi + xj - 2*xi*xj).
        # To minimize, we take the negative: minimize sum(-xi - xj + 2*xi*xj).
        for i, j in graph:
            qubo_matrix[i][i] -= 1.0
            qubo_matrix[j][j] -= 1.0
            qubo_matrix[i][j] += 2.0
        
        return qubo_matrix

    @staticmethod
    def from_portfolio_selection(
        expected_returns: list[float],
        covariance_matrix: list[list[float]],
        risk_factor_theta: float,
        return_factor_alpha: float,
        num_assets_to_select: int = None,
        penalty_m: float = 0.0,
    ) -> list[list[float]]:
        """
        Creates a QUBO matrix for a Portfolio Selection problem.
        

        The objective is to minimize:
        H = theta * sum(Cov(i,j) * xi * xj) - alpha * sum(ri * xi) + M * (sum(xi) - C)^2
        where xi are binary variables (1 if asset is selected, 0 otherwise).
        
        Args:
            expected_returns: List of expected returns for each asset (length N).
            covariance_matrix: N x N covariance matrix of asset returns.
            risk_factor_theta: Coefficient for the risk term (theta).

            return_factor_alpha: Coefficient for the return term (alpha).
            num_assets_to_select: Optional. If provided, enforces a constraint
                                  on the number of assets to select (C).
            penalty_m: Penalty coefficient for the constraint (M).
        
        Returns:
            A square QUBO matrix.
        """
        num_assets = len(expected_returns)
        if num_assets == 0:
            raise ValueError("Expected returns list cannot be empty.")
        if len(covariance_matrix) != num_assets or any(len(row) != num_assets for row in covariance_matrix):
            raise ValueError("Covariance matrix must be square and match number of assets.")

        qubo_matrix = [[0.0] * num_assets for _ in range(num_assets)]

        # Populate QUBO matrix based on the expanded objective function
        for i in range(num_assets):
            for j in range(num_assets):
                if i == j:
                    # Diagonal terms: theta * Cov(i,i) - alpha * r_i + M * (1 - 2C)

                    qubo_matrix[i][i] = risk_factor_theta * covariance_matrix[i][i] \
                                      - return_factor_alpha * expected_returns[i]
                    if num_assets_to_select is not None:
                        qubo_matrix[i][i] += penalty_m * (1.0 - 2.0 * num_assets_to_select)
                else:
                    # Off-diagonal terms: theta * Cov(i,j) + M (for i != j)
                    qubo_matrix[i][j] = risk_factor_theta * covariance_matrix[i][j]
                    if num_assets_to_select is not None:
                        qubo_matrix[i][j] += penalty_m

        return qubo_matrix

    @staticmethod
    def generate_synthetic_data(num_assets: int, seed: int = 42) -> tuple[list[float], list[list[float]]]:

        """
        Generates synthetic expected returns and covariance matrix for a given number of assets.
        
        Args:
            num_assets: The number of assets to generate data for.
            seed: Random seed for reproducibility.
        
        Returns:
            A tuple containing the list of expected returns and the covariance matrix.
        """
        import random
        random.seed(seed)

        # Generate random expected returns between 0.01 and 0.15
        expected_returns = [round(random.uniform(0.01, 0.15), 4) for _ in range(num_assets)]

        # Generate a random covariance matrix (positive semi-definite)
        covariance_matrix = [[0.0] * num_assets for _ in range(num_assets)]
        for i in range(num_assets):
            for j in range(num_assets):
                if i == j:
                    covariance_matrix[i][i] = round(random.uniform(0.001, 0.01), 5)
                else:
                    covariance_matrix[i][j] = round(random.uniform(0.000, 0.002), 5)
                    covariance_matrix[j][i] = covariance_matrix[i][j]  # Ensure symmetry

        return expected_returns, covariance_matrix

    @staticmethod
    def from_proportional_portfolio(
        expected_returns: list[float],
        covariance_matrix: list[list[float]],
        risk_factor_theta: float,
        return_factor_alpha: float,
        num_bits_per_asset: int,
    ) -> list[list[float]]:
        """
        Creates a QUBO matrix for Proportional Portfolio Optimization,
        replicating the binarization method from the paper.

        The weight of each asset 'i' is represented as:
        w_i = sum_{k=0}^{K-1} (2^k / (2^K - 1)) * x_{i,k}
        where K is num_bits_per_asset.

        The objective is to minimize:
        H = theta * (risk) - alpha * (return)
        H = theta * sum_{i,j} Cov(i,j) * w_i * w_j - alpha * sum_i r_i * w_i

        This is expanded into a QUBO matrix over all binary variables x_{i,k}.
        """
        num_assets = len(expected_returns)
        K = num_bits_per_asset
        total_vars = num_assets * K

        if num_assets == 0:
            raise ValueError("Expected returns list cannot be empty.")

        qubo_matrix = [[0.0] * total_vars for _ in range(total_vars)]

        # Define the weight scaling factor for binarization
        # The paper uses P_k = 1/2^K, but a more standard approach is to
        # normalize so the max value is 1. We use sum(2^k) for k=0..K-1.
        weight_denominator = float(2**K - 1)

        def get_var_index(asset_idx: int, bit_idx: int) -> int:
            """Helper to map (asset, bit) to a single index in the QUBO matrix."""
            return asset_idx * K + bit_idx

        # --- Populate the QUBO matrix ---
        # The final QUBO matrix Q is the sum of the risk matrix and the return matrix.
        # H = x^T * Q_risk * x + x^T * Q_return * x

        for i in range(num_assets):
            # Part 1: Return part (linear terms, go on the diagonal)
            # This corresponds to: -alpha * sum_i r_i * w_i
            for k in range(K):
                # The weight contribution of this specific binary variable x_{i,k}
                weight_k = (2**k) / weight_denominator
                
                # The linear term for x_{i,k} is -alpha * r_i * weight_k
                # In a QUBO, linear terms (H = a*x) go on the diagonal (Q_ii * x_i^2 = Q_ii * x_i)
                var_idx = get_var_index(i, k)
                qubo_matrix[var_idx][var_idx] -= return_factor_alpha * expected_returns[i] * weight_k

            # Part 2: Risk part (quadratic terms)
            # This corresponds to: theta * sum_{i,j} Cov(i,j) * w_i * w_j
            for j in range(num_assets):
                # Expand w_i * w_j
                # w_i * w_j = (sum_k scale_k * x_ik) * (sum_l scale_l * x_jl)
                #           = sum_{k,l} (scale_k * scale_l) * x_ik * x_jl
                for k in range(K):
                    weight_k = (2**k) / weight_denominator
                    var_idx_ik = get_var_index(i, k)

                    for l in range(K):
                        weight_l = (2**l) / weight_denominator
                        var_idx_jl = get_var_index(j, l)

                        # The coefficient for the x_ik * x_jl term is:
                        # theta * Cov(i,j) * weight_k * weight_l
                        coefficient = risk_factor_theta * covariance_matrix[i][j] * weight_k * weight_l

                        if var_idx_ik == var_idx_jl:
                            # Diagonal term (i=j, k=l)
                            qubo_matrix[var_idx_ik][var_idx_ik] += coefficient
                        else:
                            # Off-diagonal term. Add to the upper triangle.
                            # Note: QUBO solvers often sum Q_ij and Q_ji, so we only need to fill one.
                            # For a symmetric problem, we can add half to each. Here we add full to one.
                            qubo_matrix[var_idx_ik][var_idx_jl] += coefficient

        return qubo_matrix

class ClassicalBenchmark:
    """
    Provides classical algorithms to benchmark against the QUBO solver.
    """
    @staticmethod
    def calculate_efficient_frontier(expected_returns, covariance_matrix, num_points=50):
        """
        Calculates the efficient frontier using classical quadratic programming (SLSQP).

        Args:
            expected_returns (list): List of expected returns for each asset.
            covariance_matrix (list[list]): Covariance matrix of asset returns.
            num_points (int): Number of points to calculate on the frontier.

        Returns:
            A tuple of (risks, returns) for plotting.
        """
        import numpy as np
        from scipy.optimize import minimize

        num_assets = len(expected_returns)
        returns_np = np.array(expected_returns)
        cov_np = np.array(covariance_matrix)
        
        frontier_returns = np.linspace(min(returns_np), max(returns_np), num_points)
        frontier_risks = []

        # Objective function: minimize portfolio variance
        def portfolio_variance(weights):
            return weights.T @ cov_np @ weights

        for r in frontier_returns:
            # Constraints: sum of weights is 1, and portfolio return equals target return
            constraints = (
                {'type': 'eq', 'fun': lambda w: np.sum(w) - 1},
                {'type': 'eq', 'fun': lambda w: w.T @ returns_np - r}
            )
            # Bounds: weights are between 0 and 1
            bounds = tuple((0, 1) for _ in range(num_assets))
            # Initial guess: equal weights
            initial_weights = np.array([1./num_assets] * num_assets)

            # Run the classical optimizer
            result = minimize(portfolio_variance, initial_weights, method='SLSQP', bounds=bounds, constraints=constraints)
            
            if result.success:
                # Store risk (std dev) and return
                frontier_risks.append(np.sqrt(result.fun))

        return frontier_risks, frontier_returns.tolist()