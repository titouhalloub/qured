# SFT Quantum Computing Platform

A cutting-edge quantum computing simulation platform implementing Structural Factor Theory (SFT) principles.

## Features

- **Quantum Circuit Builder**: Interactive visual circuit construction
- **Real-time Simulation**: High-performance quantum state simulation using NumPy
- **Code Generation**: Automatic Python code generation from visual circuits
- **Advanced Visualization**: Dynamic quantum state visualization with Chart.js
- **CodeMirror Integration**: Professional code editing environment

## Supported Quantum Gates

- Hadamard Gate (H)
- Pauli-X Gate (X)
- CNOT Gate (Controlled-NOT)

## Technology Stack

- **Backend**: Python/Flask for quantum simulation engine
- **Frontend**: HTML5, CSS3, JavaScript with Chart.js and CodeMirror
- **Computation**: NumPy for high-performance quantum state calculations

## Usage

1. Start the application: `python app.py`
2. Open your browser to `http://localhost:5000`
3. Build quantum circuits using the visual interface
4. Run simulations and view results in real-time

## API Endpoints

- `/` - Main application interface
- `/api/simulate` - Quantum circuit simulation endpoint
- `/health` - Health check endpoint