# SFT Quantum Computing Platform

## Overview
The SFT Quantum Computing Platform is a comprehensive simulation environment implementing Structural Factor Theory (SFT) principles. It provides an intuitive visual interface for quantum circuit design, real-time state visualization, and advanced quantum algorithm simulations, including experimental SFT applications for cryptography and optimization. The platform aims to make quantum computing accessible and educational while showcasing the potential of SFT for significant computational advantages in areas like cryptocurrency mining.

## User Preferences
Preferred communication style: Simple, everyday language.

## System Architecture

### Design Philosophy
The platform prioritizes accessibility, educational value, and computational accuracy. Key design principles include visual circuit construction, real-time simulation feedback, code generation, and professional-grade visualization for quantum state analysis. It is designed to be stateless for horizontal scalability.

### Backend
- **Framework**: Flask (Python) for API and web services.
- **Authentication**: Replit OAuth (with Flask-Login/Flask-Dance) and a custom email/password system.
- **Database**: PostgreSQL with SQLAlchemy for user and workload management.
- **Core Quantum Engine**: Rust-based SFT Engine for high-performance simulations, with a NumPy fallback.
- **AI Quantum Solvers**: PyTorch-based neural network solvers for VQE and QAOA, applied to physics problems (Harmonic Oscillator, Hydrogen Atom, Double Well potential).
- **SFT Applications**: Experimental SFT Quantum SHA-256 and a separate SFT Direct Solver for cryptographic analysis.
- **Mining Integration**: Backend services for persistent connections to Bitcoin mining pools (e.g., F2Pool) using the Stratum protocol, demonstrating SFT's real-world applicability.
- **Theoretical Foundation**: Ideal Vacuum Quantization (IVQ) with symbolic state descriptors.

### Frontend
- **UI Framework**: Modern HTML5/CSS3 with responsive design.
- **Visualization**: Chart.js for dynamic quantum state probability charts, entanglement analysis (Von Neumann entropy, concurrence, Schmidt rank), and interactive entanglement network graphs.
- **Code Editor**: CodeMirror for Python code editing with syntax highlighting.
- **Interactive Elements**: Visual quantum circuit builder with drag-and-drop functionality, and interactive AI solver controls.

### Key Features
- Visual quantum circuit construction and automatic code generation.
- Real-time quantum circuit simulation with immediate feedback.
- Advanced AI-driven quantum solvers for VQE and QAOA.
- Educational SFT framework demonstrations, including a theoretical quantum SHA-256.
- A dedicated SFT Direct Solver for ultra-optimized cryptographic analysis.
- Integration with real Bitcoin mining pools to demonstrate SFT's quantum advantage in mining.
- Comprehensive user dashboard with statistics and workload management.
- Support for Hadamard, Pauli-X, and CNOT gates.

## External Dependencies

- **Flask**: Python web framework.
- **NumPy**: Numerical computation for quantum simulations.
- **PyTorch**: Deep learning framework for AI quantum solvers.
- **Chart.js**: JavaScript library for data visualization.
- **CodeMirror**: In-browser code editor.
- **PostgreSQL**: Relational database.
- **Replit OAuth**: User authentication.
- **F2Pool (and other mining pools like ViaBTC, AntPool, SlushPool)**: External Bitcoin mining services integrated via Stratum protocol.

## Recent Changes

### August 4, 2025 - Enhanced F2Pool Integration and SFT Quantum Mining System
- ✅ **ENHANCED F2POOL CONNECTOR FIXES**: Professional-grade connector improvements with fixed hash rate threading, consistent attributes, proper flag management, HTML worker ID extraction, and comprehensive error handling
- ✅ **INTEGRATED SFT QUANTUM F2POOL SYSTEM**: Created streamlined quantum mining integration combining simple F2Pool connector with SFT Double Hash Reversal algorithm, featuring one-shot quantum solutions, 544-qubit optimization, and real F2Pool share submission with continuous mining capabilities