import sft_core
import os

# Load the QASM file content
qasm_file_path = 'P2_swift_rise.qasm'
with open(qasm_file_path, 'r') as f:
    qasm_content = f.read()

# Define the observable to query
# For example, let's find the expectation value of Z on qubit 27
query = "FIND_BITSTRING"

print(f"--- Running Hybrid Simulation for {qasm_file_path} ---")
print(f"--- Finding hidden bitstring ---")

# Run the hybrid simulation
# This will now execute the full Rust engine
final_constraints = sft_core.run_hybrid_simulation(qasm_content, query)

print("\n--- SIMULATION COMPLETE ---")
print("Final bitstring found by the Hybrid Engine:")
print(final_constraints)
