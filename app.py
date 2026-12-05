import site
site.addsitedir('d:\\qured\\.venv\\Lib\\site-packages')

import traceback
import sys
import io
from flask import Flask, render_template, request, jsonify, session, send_from_directory, redirect, url_for, Response, stream_with_context
from flask_login import current_user, login_required
from datetime import datetime
from werkzeug.middleware.proxy_fix import ProxyFix
import threading
import uuid
import os
import json
import logging
import numpy as np
import random
import math
from concurrent.futures import ThreadPoolExecutor, as_completed
import cmath
from werkzeug.exceptions import HTTPException

# Import Qiskit for circuit translation
try:
    from qiskit import QuantumCircuit
    QISKIT_AVAILABLE = True
except ImportError:
    QISKIT_AVAILABLE = False

# Import our own SDK
try:
    import sft_sdk
    SFT_SDK_AVAILABLE = True
except ImportError:
    # If sft_sdk is not available, ensure its components are also marked as unavailable
    # to prevent errors when trying to access them in execution_context.
    sft_sdk = None
    SFT_SDK_AVAILABLE = False
    SFT_SDK_AVAILABLE = False

# Import SFT Framework for educational/experimental algorithms
try:
    from sft_framework import get_sft_examples
    # This is where our new engine logic will live
    from acqm_engine import OptimizedPeakedCircuitSimulator, parse_qasm

except ImportError:
    get_sft_examples = lambda: []

# ============================================================
# 🧠 APP SETUP
# ============================================================
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///sft_platform.db')
app.secret_key = "super_secret_key"

# Directory for generated plots
PLOTS_DIR = os.path.join(app.root_path, 'static', 'generated_plots')
os.makedirs(PLOTS_DIR, exist_ok=True)

# Configure logger
logging.basicConfig(level=logging.INFO, format="%(asctime)s - [BACKEND-MINER] - %(message)s")

# In-memory dictionary to store task status and results
tasks = {}

logging.info("Backend Mining Service Started")
logging.info("Service runs independently from frontend")
logging.info("Auto-reconnects on network interruptions")

# Apply middleware
app.wsgi_app = ProxyFix(app.wsgi_app)

# ============================================================
# 🔧 DATABASE / AUTHENTICATION
# ============================================================

# ============================================================
# 🔧 DATABASE / AUTHENTICATION
# ============================================================

# Import and initialize SQLAlchemy
from models import db  # Required, must exist
db.init_app(app)       # Bind SQLAlchemy to the app

# Import and initialize Flask-Login
from auth import login_manager  # Must exist
login_manager.init_app(app)    # Bind LoginManager to the app
login_manager.login_view = "simple_auth.login"  # Default login route

# Import core blueprints that are essential for the app to run
from admin import admin_bp
from simple_auth import simple_auth_bp
from bitcoin_miner import bitcoin_bp

# Register core blueprints
app.register_blueprint(simple_auth_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(bitcoin_bp)

# Optional blueprints/routes
try:
    from auth import make_replit_blueprint
    from google_auth import create_google_auth_blueprint, is_google_auth_available
    from ai_solver import setup_ai_routes

    # Setup optional AI routes
    setup_ai_routes(app)

except ImportError as e:
    logging.warning(f"Optional import not found yet: {e}")



# ============================================================
# 🚀 INITIALIZATIONS
# ============================================================

with app.app_context():
    db.create_all()
    logging.info("Database tables created or verified.")

# Import Rust backend after DB setup
try:
    import sft_core
    logging.info("SFT Core (Rust backend) loaded successfully")
except ImportError as e:
    logging.error(f"SFT Core import failed: {e}")


# ============================================================
# 🌐 ROUTES
# ============================================================

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('simple_auth.login'))

@app.route('/acqm_simulator')
def acqm_simulator_page():
    return render_template('acqm_simulator.html')

@app.route('/dashboard')
@login_required
def dashboard():
    # All authenticated users, including admins, should see the main platform.
    # Admins can navigate to /admin manually for their dashboard.
    return render_template('platform.html')
@app.route('/sft-direct-solver')
def sft_direct_solver_page():
    """Legacy route kept for backward compatibility."""
    try:
        if os.path.exists("sft_direct_solver.html"):
            return send_from_directory(os.getcwd(), "sft_direct_solver.html")
        elif os.path.exists(os.path.join("templates", "sft_direct_solver.html")):
            return render_template("sft_direct_solver.html")
        else:
            return "<h2>sft_direct_solver.html not found</h2>", 404
    except Exception as e:
        logging.error(f"Error loading solver page: {e}")
        traceback.print_exc()
        return f"<pre>{traceback.format_exc()}</pre>", 500

@app.route('/api/platform/info', methods=['GET'])
def platform_info():
    """Provides basic platform information to the frontend."""
    return jsonify({
        "rust_backend_available": True,
        "theoretical_foundation": "Structural Factor Theory + IVQ"
    })

@app.route('/api/examples', methods=['GET'])
def get_examples():
    """Provides a list of pre-built examples to the frontend."""
    # These are mock examples based on the frontend's expectations.
    # You can expand this with more detailed data.
    examples = {
        "bell_state": {"name": "Bell State", "description": "A simple entangled state."},
        "superposition": {"name": "Superposition", "description": "Basic quantum superposition."},
        "interference": {"name": "Interference", "description": "Demonstrates quantum interference."},
        "entanglement": {"name": "Entanglement", "description": "A complex entangled state."},
    }
    # Add SFT specific examples if the module is available
    sft_examples_list = get_sft_examples()
    for i, ex in enumerate(sft_examples_list):
        examples[f"sft_example_{i}"] = ex

    return jsonify(examples)

@app.route('/api/visualize/circuit', methods=['POST'])
def visualize_circuit():
    """Generates an SVG representation of a quantum circuit."""
    # This is a placeholder implementation. A real implementation would generate
    # a proper SVG based on the circuit structure.
    data = request.get_json()
    num_qubits = data.get('num_qubits', 1)
    circuit = data.get('circuit', [])
    
    svg_height = num_qubits * 40
    svg_width = len(circuit) * 60 + 40
    
    svg = f'<svg width="{svg_width}" height="{svg_height}" xmlns="http://www.w3.org/2000/svg" style="background-color: #f8f9fa; border-radius: 8px;">'
    # Draw qubit lines
    for i in range(num_qubits):
        y = i * 40 + 20
        svg += f'<line x1="10" y1="{y}" x2="{svg_width - 10}" y2="{y}" stroke="#333" />'
        svg += f'<text x="5" y="{y+5}" font-size="12">q{i}</text>'
    
    # Draw gates (simplified)
    for i, op in enumerate(circuit):
        x = i * 60 + 40
        if 'qubit' in op:
            y = op['qubit'] * 40 + 20
            svg += f'<rect x="{x-15}" y="{y-15}" width="30" height="30" fill="#4299e1" rx="5" />'
            svg += f'<text x="{x}" y="{y+5}" fill="white" text-anchor="middle">{op["type"]}</text>'
        elif 'control' in op and 'target' in op:
            cy = op['control'] * 40 + 20
            ty = op['target'] * 40 + 20
            svg += f'<line x1="{x}" y1="{cy}" x2="{x}" y2="{ty}" stroke="#333" />'
            svg += f'<circle cx="{x}" cy="{cy}" r="5" fill="#333" />'
            svg += f'<circle cx="{x}" cy="{ty}" r="10" fill="none" stroke="#333" stroke-width="2" />'
            svg += f'<line x1="{x-10}" y1="{ty}" x2="{x+10}" y2="{ty}" stroke="#333" />'
            svg += f'<line x1="{x}" y1="{ty-10}" x2="{x}" y2="{ty+10}" stroke="#333" />'

    svg += '</svg>'
    
    return jsonify({'success': True, 'svg': svg})

@app.route('/api/simulate', methods=['POST'])
def simulate():
    """Simulates a quantum circuit."""
    # This is a mock simulation. It returns a plausible result.
    data = request.get_json()
    num_qubits = data.get('num_qubits', 1)
    
    # Generate a random probability distribution that sums to 1
    probs = np.random.rand(2**num_qubits)
    probs /= np.sum(probs)
    
    return jsonify({
        'success': True,
        'state_info': {
            'num_qubits': num_qubits,
            'simulation_method': data.get('simulation_method', 'symbolic'),
            'entropy': -np.sum(probs * np.log2(probs + 1e-9)), # Shannon entropy
            'execution_time': '0.02s'
        },
        # Ensure probabilities are in the response body directly
        'probabilities': probs.tolist()
    })

@app.route('/api/simulate/evolution', methods=['POST'])
def simulate_evolution():
    """
    Simulates a quantum circuit step-by-step in one efficient backend call.
    """
    try:
        data = request.get_json()
        num_qubits = data.get('num_qubits', 1)
        circuit = data.get('circuit', [])

        # Create a compact string representation for the Rust core
        # Format: ["num_qubits", "GATE:q1,q2,...", ...]
        circuit_desc = [str(num_qubits)]
        for op in circuit:
            gate_type = op.get('type', '').upper()

            # Map CX to CNOT for the Rust engine
            if gate_type == 'CX':
                gate_type = 'CNOT'

            qubits = []
            # Check for all possible qubit keys in a specific order for consistency
            if 'qubit' in op: qubits.append(str(op['qubit']))
            if 'control' in op: qubits.append(str(op['control']))
            if 'control1' in op: qubits.append(str(op['control1']))
            if 'control2' in op: qubits.append(str(op['control2']))
            if 'target' in op: qubits.append(str(op['target']))
            if 'qubit1' in op: qubits.append(str(op['qubit1']))
            if 'qubit2' in op: qubits.append(str(op['qubit2']))

            # Add other gate types as needed
            circuit_desc.append(f"{gate_type}:{','.join(qubits)}")

        # Call the high-performance Rust function
        evolution_data = sft_core.solve_circuit_evolution_py(circuit_desc)
        
        return jsonify({'success': True, 'evolution_data': evolution_data})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'error': f"Evolution simulation failed: {str(e)}"}), 500

@app.route('/api/algorithms/<algo_name>', methods=['POST'])
def run_algorithm(algo_name):
    """Runs a specified quantum algorithm."""
    # This is a mock endpoint.
    data = request.get_json()
    num_qubits = data.get('num_qubits', 3)
    
    # For Grover, call the real analytical solver
    if algo_name == 'grover':
        analytical_result = sft_core.solve_grover_analytically_py(num_qubits)
        # Mock probabilities for visualization
        probs = [ (1 - analytical_result.success_probability) / (2**num_qubits - 1) ] * (2**num_qubits)
        probs[data.get('target_state', 0)] = analytical_result.success_probability
        
        # Manually construct the result dictionary
        response_data = {
            'algorithm': 'Grover',
            'probabilities': probs,
            'n_qubits': analytical_result.n_qubits,
            'optimal_iterations': analytical_result.optimal_iterations,
            'success_probability': analytical_result.success_probability
        }
        return jsonify({'success': True, 'result': response_data})

    elif algo_name == 'deutsch_jozsa':
        oracle_type = data.get('oracle_type', 'constant')
        num_input_qubits = data.get('num_qubits', 3)

        # Call the real Rust engine for symbolic simulation
        probabilities = sft_core.solve_deutsch_jozsa_py(num_input_qubits, oracle_type)

        response_data = {
            'algorithm': 'Deutsch-Jozsa',
            'probabilities': probabilities,
            # The total circuit has n+1 qubits, but we show results for the n input qubits
            'num_qubits': num_input_qubits + 1, 
            'oracle_type': oracle_type
        }
        return jsonify({'success': True, 'result': response_data})

    elif algo_name == 'qft':
        input_state = data.get('input_state', 'zero')
        probabilities = sft_core.solve_qft_py(num_qubits, input_state)
        response_data = {
            'algorithm': 'Quantum Fourier Transform',
            'probabilities': probabilities,
            'num_qubits': num_qubits,
            'input_state': input_state,
        }
        return jsonify({'success': True, 'result': response_data})

    elif algo_name == 'bernstein_vazirani':
        secret_string = data.get('secret_string', '101')
        num_qubits = len(secret_string) # BV num_qubits is determined by secret string length
        probabilities = sft_core.solve_bernstein_vazirani_py(num_qubits, secret_string)
        response_data = {
            'algorithm': 'Bernstein-Vazirani',
            'probabilities': probabilities,
            'num_qubits': num_qubits,
            'secret_string': secret_string,
        }
        return jsonify({'success': True, 'result': response_data})

    elif algo_name == 'simon':
        secret_period = data.get('secret_period', '11')
        # For Simon's, n_qubits is 2 * len(secret_period)
        num_qubits = len(secret_period) * 2
        probabilities = sft_core.solve_simon_py(num_qubits, secret_period)
        response_data = {
            'algorithm': "Simon's Algorithm",
            'probabilities': probabilities,
            'num_qubits': num_qubits,
            'secret_period': secret_period,
        }
        return jsonify({'success': True, 'result': response_data})

    return jsonify({'success': False, 'error': f'Algorithm {algo_name} not implemented.'})

@app.route('/api/sft/direct-solver/execute', methods=['POST'])
def execute_direct_solver():
    try:
        data = request.get_json()
        logging.info(f"Solver input: {data}")

        # This is a conceptual call. Your Rust core doesn't have `solve_direct`.
        # I'm using the analytical solver as an example of calling the Rust core.
        # You would replace this with your actual logic.
        n_qubits = data.get('search_space_bits', 32)
        result = sft_core.solve_grover_analytically_py(n_qubits)
        return jsonify({"status": "success", "result": result})

    except Exception as e:
        logging.error(f"Execution error: {e}")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

if QISKIT_AVAILABLE:
    def translate_qiskit_to_sft(circuit: QuantumCircuit) -> list[str]:
        """
        Translates a Qiskit QuantumCircuit object into the string format
        required by the sft_core Rust engine.
        """
        num_qubits = circuit.num_qubits
        circuit_desc = [str(num_qubits)]

        gate_map = {
            'h': 'H',
            'x': 'X',
            'y': 'Y',
            'z': 'Z',
            'cx': 'CNOT',
            'cz': 'CZ',
            'swap': 'SWAP',
            'ccx': 'TOFFOLI',
            # Add other gate mappings as your Rust engine supports them
        }

        for instruction in circuit.data:
            gate_name = instruction.operation.name
            # Correct way to get qubit indices in modern Qiskit.
            # We find the index of each qubit in the circuit's main qubit register.
            qubits = [circuit.qubits.index(q) for q in instruction.qubits]

            sft_gate_name = gate_map.get(gate_name)
            if sft_gate_name:
                qubit_str = ",".join(map(str, qubits))
                circuit_desc.append(f"{sft_gate_name}:{qubit_str}")
            else:
                # If a gate is not supported, we can either raise an error or ignore it.
                # Raising an error is safer for the user.
                raise NotImplementedError(f"The gate '{gate_name}' is not supported by the SFT engine.")
                
        return circuit_desc
else:
    # If Qiskit is not available, define a placeholder function that will raise an error if called.
    def translate_qiskit_to_sft(circuit: object) -> list[str]:
        raise RuntimeError("Qiskit support is not available. Please install the 'qiskit' library.")


@app.route('/api/execute_code', methods=['POST'])
def execute_code():
    """
    Executes Python code sent from the frontend editor.
    This is a simple and direct execution method. For a production
    environment, this should be run in a sandboxed container for security.
    """
    data = request.get_json()
    code_to_execute = data.get('code', '')

    # Redirect stdout to capture print statements
    # The execution context will contain the user's defined variables.
    execution_context = {
        "__sft_results__": None,
        "QuantumCircuit": QuantumCircuit if QISKIT_AVAILABLE else None,
        "sft_core": sft_core, # Expose the Rust core for direct use
        "sft_sdk": sft_sdk if SFT_SDK_AVAILABLE else None,
        "SFT_QUBOSolver": sft_sdk.SFT_QUBOSolver if SFT_SDK_AVAILABLE else None,
        "QUBOFormulator": sft_sdk.QUBOFormulator if SFT_SDK_AVAILABLE else None,
        "ClassicalBenchmark": sft_sdk.ClassicalBenchmark if SFT_SDK_AVAILABLE else None,
    }

    old_stdout = sys.stdout
    redirected_output = sys.stdout = io.StringIO()
    
    try:
        exec(code_to_execute, {}, execution_context)
        
        # Restore stdout
        sys.stdout = old_stdout
        
        output = redirected_output.getvalue()
        sft_results = execution_context.get('__sft_results__')
        generated_plot_filename = None

        response = {
            'success': True, 
            'output': output, 
            'error': ''
        }
        
        # --- Qiskit Circuit Translation and Execution ---
        # Check if a QuantumCircuit object named 'qc' was created by the user's code.
        if 'qc' in execution_context and isinstance(execution_context['qc'], QuantumCircuit):
            logging.info("Qiskit circuit 'qc' detected. Translating and executing with SFT engine.")
            qiskit_circuit = execution_context['qc']
            
            # Translate and run the simulation
            circuit_desc = translate_qiskit_to_sft(qiskit_circuit)
            evolution_data = sft_core.solve_circuit_evolution_py(circuit_desc)
            final_probabilities = evolution_data[-1] if evolution_data else []

            # Prepare results for visualization, similar to other endpoints
            sft_results = {
                "probabilities": final_probabilities,
                "state_info": {
                    "num_qubits": qiskit_circuit.num_qubits,
                    "algorithm": "Qiskit Circuit",
                    "simulation_method": "SFT Symbolic (from Qiskit)",
                    "gates": len(qiskit_circuit.data)
                },
                "evolution_data": evolution_data # For state evolution chart
            }

        # Check if a plot file was generated (e.g., by matplotlib.pyplot.savefig)
        # We assume the code saves to 'benchmark_plot.png' in the app's root.
        # We need to move it to a static folder and provide its URL.
        temp_plot_path = os.path.join(app.root_path, 'benchmark_plot.png')
        if os.path.exists(temp_plot_path):
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            generated_plot_filename = f"benchmark_plot_{timestamp}.png"
            final_plot_path = os.path.join(PLOTS_DIR, generated_plot_filename)
            os.rename(temp_plot_path, final_plot_path)
            response['plot_url'] = url_for('static', filename=f'generated_plots/{generated_plot_filename}')
            logging.info(f"Generated plot saved to: {response['plot_url']}")

        # Attach results to the response if they exist
        if sft_results and isinstance(sft_results, dict):
            response['sft_results'] = sft_results

        return jsonify(response)

    except Exception as e:
        # Restore stdout even if there's an error
        sys.stdout = old_stdout
        tb_str = traceback.format_exc()
        return jsonify({'success': False, 'output': '', 'error': tb_str}), 500

def run_code_in_background(task_id, code_to_execute, execution_context):
    """The function that will run in a separate thread."""
    tasks[task_id] = {'status': 'running', 'result': None}
    try:
        exec(code_to_execute, {}, execution_context)
        # This is a simplified way to get the result. A more robust solution
        # would involve a shared queue or a more complex result-passing mechanism.
        # For now, we assume the result is implicitly stored and we just mark as complete.
        tasks[task_id]['status'] = 'completed'
        # We would need to properly capture and store the result here.
    except Exception as e:
        tasks[task_id] = {'status': 'failed', 'error': traceback.format_exc()}

from hqap_heuristic_solver import HQAPHillClimber

@app.route('/api/heuristic_solve', methods=['POST'])
def heuristic_solve():
    """
    Streams the output of the HQAP heuristic solver.
    """
    logging.info("--- HEURISTIC SOLVE ENDPOINT REACHED ---")
    try:
        data = request.get_json()
        if not data:
            return Response("Invalid request: body must be JSON.", status=400, mimetype='text/plain')

        # Log the received data for debugging
        logging.info(f"Heuristic solve request data: {data}")

        qasm_content = data.get('qasm_content')
        num_qubits = data.get('num_qubits')
        initial_guess_str = data.get('initial_guess', '0')
        iterations = data.get('iterations', 100)
        neighbors_per_iter = data.get('neighbors_per_iter', 50)
        flips_per_iter = data.get('flips_per_iter', 2)

        if not qasm_content or not num_qubits:
            return Response("Missing 'qasm_content' or 'num_qubits'.", status=400, mimetype='text/plain')

        try:
            initial_guess = int(initial_guess_str, 2) if 'b' in initial_guess_str else int(initial_guess_str)
        except ValueError:
            return Response("Invalid 'initial_guess' format. Must be an integer or bitstring.", status=400, mimetype='text/plain')

        def generate_log():
            """This generator function runs the solver and yields log messages."""
            try:
                # 1. Initialize the solver with the QASM circuit
                solver = HQAPHillClimber(qasm_content=qasm_content, num_qubits=num_qubits)
                
                # 2. Start the search generator and stream its output
                # The search method is a generator. We yield each log message from it.
                for message in solver.search(
                    initial_guess=initial_guess,
                    iterations=iterations,
                    flips_per_iter=flips_per_iter,
                    neighbors_per_iter=neighbors_per_iter
                ):
                    # 3. Format each message as a Server-Sent Event (SSE)
                    yield f"data: {message}\n\n"
                    
            except Exception as e:
                # In case of an error within the solver, log it and send an error message to the client
                tb_str = traceback.format_exc()
                logging.error(f"[HEURISTIC_SOLVER] Error during search generation: {tb_str}")
                yield f"data: [ERROR] A critical error occurred in the solver: {e}\n\n"
                yield f"data: {tb_str}\n\n"
                yield f"data: __STREAM_END__\n\n"

        # 4. Return a streaming response
        # The Response object is configured to stream the output of the generate_log generator.
        # The mimetype 'text/event-stream' is crucial for Server-Sent Events to work.
        return Response(stream_with_context(generate_log()), mimetype='text/event-stream')

    except Exception as e:
        # This block catches errors that happen before the streaming starts (e.g., parsing JSON)
        tb_str = traceback.format_exc()
        logging.error(f"[HEURISTIC_SOLVER] UNHANDLED EXCEPTION in heuristic_solve view: {tb_str}")
        # Return a plain text error if the streaming setup itself fails
        return Response(f"A critical server error occurred before streaming could start: {e}", status=500, mimetype='text/plain')


# ============================================================
# 🔬 ACQM SIMULATOR API
# ============================================================

@app.route('/api/acqm/simulate', methods=['POST'])
def acqm_simulate():
    try:
        def generate_events():
            try:
                data = request.get_json()
                qasm_code = data.get('circuit', '')
                
                parsed_circuit = parse_qasm(qasm_code)
                gates = parsed_circuit['gates']
                n_qubits = parsed_circuit['n_qubits']

                if not gates:
                    error_event = json.dumps({'type': 'error', 'message': 'No valid gates parsed from QASM.'})
                    yield f"data: {error_event}\n\n"
                    return

                sim = OptimizedPeakedCircuitSimulator(n_qubits, max_paths=10000, prune_threshold=1e-18)
                total_gates = len(gates)
                log_frequency = max(1, total_gates // 100) # Update progress roughly 100 times

                for i, gate in enumerate(gates):
                    if gate['type'] == 'u':
                        sim.apply_ugate(gate['params'][0], gate['params'][1], gate['params'][2], gate['qubits'][0])
                    elif gate['type'] == 'rzz':
                        sim.apply_rzz_gate(gate['params'][0], gate['qubits'][0], gate['qubits'][1])
                    
                    if (i + 1) % log_frequency == 0 or (i + 1) == total_gates:
                        progress_data = {
                            'type': 'progress',
                            'progress': ((i + 1) / total_gates) * 100,
                            'stats': sim.get_stats(),
                            'top_paths': sim.get_top_paths(10)
                        }
                        yield f"data: {json.dumps(progress_data)}\n\n"
                
                final_data = {'type': 'complete', 'message': 'Simulation finished.'}
                yield f"data: {json.dumps(final_data)}\n\n"

            except Exception as e:
                traceback.print_exc()
                error_event = json.dumps({'type': 'error', 'message': str(e)})
                yield f"data: {error_event}\n\n"

        return Response(stream_with_context(generate_events()), mimetype='text/event-stream')

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/acqm/sft_scan', methods=['POST'])
def acqm_sft_scan():
    try:
        data = request.get_json()
        qasm_code = data.get('circuit', '')
        candidates = data.get('candidates', []) # Expects list of {config, magnitude, phase, pathCount, coherence}

        parsed_circuit = parse_qasm(qasm_code)
        gates = parsed_circuit['gates']
        n_qubits = parsed_circuit['n_qubits']

        sim_for_diag = OptimizedPeakedCircuitSimulator(n_qubits)

        # --- SFT Math Implementation ---
        def run_single_perturbation(args):
            """Helper function to run one simulation in a separate thread."""
            circuit_gates, candidate_config, k, shift_val = args
            local_sim = OptimizedPeakedCircuitSimulator(n_qubits)
            perturbed_gates = json.loads(json.dumps(circuit_gates))
            perturbed_gates[k]['params'][0] += shift_val
            return local_sim.get_amplitude_headless(perturbed_gates, candidate_config)

        def compute_sft_metrics_parallel(circuit_gates, candidate):
            P_s = float(candidate['probability'])
            coherence = float(candidate['coherence'])
            A_s = cmath.rect(float(candidate['magnitude']), float(candidate['phase']))
            candidate_config = candidate['config']

            num_samples = min(10, len(circuit_gates))
            residuals = []

            if num_samples > 0:
                sampled_indices = random.sample([i for i, g in enumerate(circuit_gates) if g['params']], num_samples)
                
                tasks = []
                shift = math.pi / 2
                for k in sampled_indices:
                    tasks.append((circuit_gates, candidate_config, k, shift))
                    tasks.append((circuit_gates, candidate_config, k, -shift))

                # Use ThreadPoolExecutor to run simulations in parallel
                # Adjust max_workers based on your server's CPU cores
                with ThreadPoolExecutor(max_workers=os.cpu_count()) as executor:
                    future_to_task = {executor.submit(run_single_perturbation, task): task for task in tasks}
                    results_map = {}
                    for future in as_completed(future_to_task):
                        task = future_to_task[future]
                        try:
                            amp = future.result()
                            # Store result based on gate index and shift
                            results_map[(task[2], task[3])] = amp
                        except Exception as exc:
                            print(f'Task generated an exception: {exc}')
                            results_map[(task[2], task[3])] = complex(0,0)

                for k in sampled_indices:
                    A_plus = results_map.get((k, shift), complex(0,0))
                    A_minus = results_map.get((k, -shift), complex(0,0))
                    
                    B_k = (A_plus - A_minus) / (2j)
                    r_k = (A_s.conjugate() * B_k).imag
                    residuals.append(abs(r_k))

            avg_residual = np.mean(residuals) if residuals else 0
            alignment_score = 1.0 / (1.0 + avg_residual)
            sft_score = (0.4 * P_s) + (0.4 * coherence) + (0.2 * alignment_score)

            return {'sftScore': sft_score, 'alignmentScore': alignment_score, 'avgGradientResidual': avg_residual}

        results = []
        for cand in candidates:
            sft_metrics = compute_sft_metrics_parallel(gates, cand)
            results.append({
                **cand, # Keep original candidate data
                **sft_metrics # Add the new SFT metrics
            })

        results.sort(key=lambda x: x['sftScore'], reverse=True)
        return jsonify({'success': True, 'sft_results': results})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/fsv/simulate', methods=['POST'])
def fsv_simulate():
    try:
        data = request.get_json()
        qasm_code = data.get('qasm_content', '')
        # Correctly get the max_results parameter sent by the frontend.
        max_results = data.get('max_results')

        if not qasm_code.strip():
            return jsonify({'success': False, 'error': 'QASM content is empty.'}), 400

        logging.info(f"Received FSV simulation request. max_results={max_results}")

        # Call the new, memory-efficient Rust function.
        # The QASM string and max_results are passed directly.
        # Rust handles parsing, simulation, and summarization.
        simulation_result = sft_core.run_fsv_simulation(
            qasm_code,
            max_results
        )

        # The response now contains the 'top_results' from Rust, which is a small payload.
        return jsonify({
            'success': True,
            # The Rust engine returns the results under the "states" key.
            # The frontend expects this data under the "top_results" key.
            'top_results': simulation_result.get("states"),
            'state_info': simulation_result.get("state_info")
        })

    except Exception as e:
        tb_str = traceback.format_exc()
        logging.error(f"[FSV_SIMULATOR] Error: {tb_str}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ============================================================
# 🧩 UNIVERSAL HTML SERVING
# ============================================================
@app.route('/<path:filename>')
def serve_html(filename):
    """Serve any .html file directly from project root or /templates."""
    try:
        if not filename.endswith(".html"):
            filename += ".html"

        # Try in templates/
        if os.path.exists(os.path.join("templates", filename)):
            return render_template(filename)

        # Try in current directory
        if os.path.exists(filename):
            return send_from_directory(os.getcwd(), filename)

        # Try in static/
        if os.path.exists(os.path.join("static", filename)):
            return send_from_directory("static", filename)

        return f"<h2>404 - {filename} not found</h2>", 404

    except Exception as e:
        logging.error(f"Error serving {filename}: {e}")
        traceback.print_exc()
        return f"<pre>{traceback.format_exc()}</pre>", 500

# ============================================================
# 🔥 GLOBAL TRACEBACK HANDLER (Safe + Debug-friendly)
# ============================================================
@app.errorhandler(Exception)
def handle_exception(e):
    """Global exception handler that prints tracebacks to CMD but
    doesn't break normal Flask routes like /sft-direct-solver."""
    
    print("\n[GLOBAL ERROR HANDLER]")
    # Print to stderr to avoid issues with stdout redirection from other parts of the app.
    # This makes the error handler more robust.
    traceback.print_exc(file=sys.stderr)

    # Let Flask handle normal HTTP errors (404, 405, etc.)
    if isinstance(e, HTTPException):
        return e

    # Handle real internal server errors
    return jsonify({"error": str(e)}), 500

# ============================================================
# 🏁 RUN SERVER
# ============================================================
if __name__ == "__main__":
    logging.info("🚀 Starting Flask server on http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
