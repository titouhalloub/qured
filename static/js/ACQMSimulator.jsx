const ACQMSimulator = () => {
  const { useState, useRef, useEffect } = React;

  const [circuit, setCircuit] = useState('');

  useEffect(() => {
    feather.replace();
  });
  const [isRunning, setIsRunning] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [progress, setProgress] = useState(0);
  const [stats, setStats] = useState({
    totalGates: 0,
    processedGates: 0,
    activePaths: 1,
    maxPaths: 0,
    memoryUsed: '0 KB',
    pruningEvents: 0,
    avgPathWeight: 1.0,
    validSolutions: 0
  });
  const [topPaths, setTopPaths] = useState([]);
  const [validSolutions, setValidSolutions] = useState([]);
  const [log, setLog] = useState([]);
  const [chartData, setChartData] = useState([]);
  
  const simulatorRef = useRef(null);
  const workerRef = useRef(null);

  // Simulator class
  class ConstraintBasedSimulator {
    constructor(nQubits, maxPaths = 50000, pruneThreshold = 1e-8) {
      this.nQubits = nQubits;
      this.maxPaths = maxPaths;
      this.pruneThreshold = pruneThreshold;
      
      // HQAP constraints
      this.targetZeros = 27;
      this.targetOnes = nQubits - 27;
      
      // Reference strings for overlap constraints
      this.Y = "00111110110110101010100001011000001100101101011001101010";
      this.Z = "01110110011110100010100001111000111100101111011101101110";
      this.targetOverlapY = 37;
      this.targetOverlapZ = 38;

      this.submissions = [
        ["11110000001111010100000111111000111110001100010000011111", 28],
        ["11010000001101010100000111111000111110001100010000011111", 28],
        ["10100000011001011100000101111000101010001100010000000110", 28],
        ["11110000001101010100000111111100111110001100010000011111", 28],
        ["10100000000000000100000000111100000000100000000000000101", 27],
        ["01100101101110011010100101110011010100010110110110010101", 33],
        ["11001101001001010111111000010110000011001011010110011010", 33]
      ];
      
      // Start with single configuration: all zeros
      this.paths = new Map();
      const initialConfig = '0'.repeat(nQubits);
      this.paths.set(initialConfig, 1.0);
      
      this.gateCount = 0;
      this.pruneCount = 0;
      this.maxPathsReached = 1;
    }
    
    // Calculate bit overlap between two binary strings
    calculateOverlap(config, reference) {
      let overlap = 0;
      for (let i = 0; i < Math.min(config.length, reference.length); i++) {
        if (config[i] === reference[i]) overlap++;
      }
      return overlap;
    }
    
    // Score a configuration based on all constraints
    scoreConfiguration(config) {
      const zeroCount = (config.match(/0/g) || []).length;
      const overlapY = this.calculateOverlap(config, this.Y);
      const overlapZ = this.calculateOverlap(config, this.Z);
      
      // Distance from ideal constraints
      const zeroDistance = Math.abs(zeroCount - this.targetZeros);
      const overlapYDistance = Math.abs(overlapY - this.targetOverlapY);
      const overlapZDistance = Math.abs(overlapZ - this.targetOverlapZ);
      
      // Constraint satisfaction score (higher is better)
      const zeroScore = 1.0 / (1.0 + zeroDistance);
      const yScore = 1.0 / (1.0 + overlapYDistance);
      const zScore = 1.0 / (1.0 + overlapZDistance);
      
      // Combined score with equal weighting
      return (zeroScore + yScore + zScore) / 3.0;
    }
    
    // Check if configuration satisfies all constraints exactly
    isValidSolution(config) {
      const zeroCount = (config.match(/0/g) || []).length;
      const overlapY = this.calculateOverlap(config, this.Y);
      const overlapZ = this.calculateOverlap(config, this.Z);
      
      return zeroCount === this.targetZeros &&
             overlapY === this.targetOverlapY &&
             overlapZ === this.targetOverlapZ;
    }

    applyUGate(theta, phi, lambda, qubit) {
      const newPaths = new Map();
      
      // U gate matrix elements
      const c = Math.cos(theta / 2);
      const s = Math.sin(theta / 2);
      
      // For each existing path, branch into 0 and 1 outcomes
      for (const [config, weight] of this.paths) {
        const configArray = config.split('');
        const currentVal = configArray[qubit];
        
        // Probability amplitudes (simplified - ignoring phase for visualization)
        let prob0, prob1;
        if (currentVal === '0') {
          prob0 = c * c;
          prob1 = s * s;
        } else {
          prob0 = s * s;
          prob1 = c * c;
        }
        
        // Branch 0
        if (prob0 > this.pruneThreshold) {
          const config0 = configArray.slice();
          config0[qubit] = '0';
          const key0 = config0.join('');
          newPaths.set(key0, (newPaths.get(key0) || 0) + weight * prob0);
        }
        
        // Branch 1
        if (prob1 > this.pruneThreshold) {
          const config1 = configArray.slice();
          config1[qubit] = '1';
          const key1 = config1.join('');
          newPaths.set(key1, (newPaths.get(key1) || 0) + weight * prob1);
        }
      }
      
      this.paths = newPaths;
      this.gateCount++;
      this.pruneIfNeeded();
    }

    applyRZZGate(theta, qubit1, qubit2) {
      // RZZ creates correlation constraint
      // Favors same parity if theta > 0, different parity if theta < 0
      
      const newPaths = new Map();
      const c2 = Math.cos(theta / 2) ** 2;
      const s2 = Math.sin(theta / 2) ** 2;
      
      for (const [config, weight] of this.paths) {
        const v1 = config[qubit1];
        const v2 = config[qubit2];
        
        // Calculate satisfaction based on parity
        let satisfaction;
        if (v1 === v2) {
          // Same values
          satisfaction = theta >= 0 ? c2 : s2;
        } else {
          // Different values
          satisfaction = theta >= 0 ? s2 : c2;
        }
        
        // Apply constraint (paths violating constraint get reduced weight)
        const newWeight = weight * (0.5 + 0.5 * satisfaction);
        
        if (newWeight > this.pruneThreshold) {
          newPaths.set(config, newWeight);
        }
      }
      
      this.paths = newPaths;
      this.gateCount++;
      this.pruneIfNeeded();
    }

    pruneIfNeeded() {
      if (this.paths.size <= this.maxPaths) {
        this.renormalize();
        return;
      }

      const validPaths = [];
      const otherPaths = [];

      for (const [config, weight] of this.paths.entries()) {
        if (this.isValidSolution(config)) {
          validPaths.push([config, weight]);
        } else {
          otherPaths.push([config, weight]);
        }
      }

      // If we have enough valid paths, we can prune from them
      if (validPaths.length >= this.maxPaths) {
        validPaths.sort((a, b) => b[1] - a[1]); // Sort by weight
        this.paths = new Map(validPaths.slice(0, this.maxPaths));
        this.pruneCount++;
        this.renormalize();
        return;
      }

      // Otherwise, keep all valid paths and fill the rest with the best other paths
      const otherPathsWithScore = otherPaths.map(([config, weight]) => {
        const constraintScore = this.scoreConfiguration(config);
        const effectiveWeight = weight * (1.0 + 2.0 * constraintScore);
        return [config, weight, effectiveWeight];
      });

      otherPathsWithScore.sort((a, b) => b[2] - a[2]);

      const newPaths = new Map(validPaths);
      const remainingSlots = this.maxPaths - validPaths.length;

      for (let i = 0; i < Math.min(remainingSlots, otherPathsWithScore.length); i++) {
        const [config, weight] = otherPathsWithScore[i];
        newPaths.set(config, weight);
      }
      
      this.paths = newPaths;
      this.pruneCount++;
      this.renormalize();
    }

    renormalize() {
      const total = Array.from(this.paths.values()).reduce((a, b) => a + b, 0);
      if (total > 0) {
        for (const [config, weight] of this.paths) {
          this.paths.set(config, weight / total);
        }
      }
      
      this.maxPathsReached = Math.max(this.maxPathsReached, this.paths.size);
    }

    getStats() {
      const weights = Array.from(this.paths.values());
      const avgWeight = weights.reduce((a, b) => a + b, 0) / weights.length;
      
      // Count valid solutions
      const validCount = Array.from(this.paths.keys())
        .filter(config => this.isValidSolution(config))
        .length;
      
      return {
        activePaths: this.paths.size,
        maxPaths: this.maxPathsReached,
        memoryUsed: `${((this.paths.size * this.nQubits) / 1024).toFixed(2)} KB`,
        pruningEvents: this.pruneCount,
        avgPathWeight: avgWeight.toFixed(8),
        gatesProcessed: this.gateCount,
        validSolutions: validCount
      };
    }
    
    getAllValidSolutions() {
      return Array.from(this.paths.entries())
        .filter(([config]) => this.isValidSolution(config))
        .map(([config, weight]) => {
          const zeroCount = (config.match(/0/g) || []).length;
          const overlapY = this.calculateOverlap(config, this.Y);
          const overlapZ = this.calculateOverlap(config, this.Z);
          
          return {
            config,
            weight: weight.toFixed(8),
            percentage: (weight * 100).toFixed(4),
            zeroCount,
            overlapY,
            overlapZ
          };
        })
        .sort((a, b) => parseFloat(b.weight) - parseFloat(a.weight));
    }

    getTopPaths(n = 10) {
      return Array.from(this.paths.entries())
        .map(([config, weight]) => {
          const zeroCount = (config.match(/0/g) || []).length;
          const overlapY = this.calculateOverlap(config, this.Y);
          const overlapZ = this.calculateOverlap(config, this.Z);
          const isValid = this.isValidSolution(config);
          
          return { config, weight, zeroCount, overlapY, overlapZ, isValid };
        })
        .sort((a, b) => b.weight - a.weight)
        .slice(0, n)
        .map(({ config, weight, zeroCount, overlapY, overlapZ, isValid }) => ({
          config,
          weight: weight.toFixed(6),
          percentage: (weight * 100).toFixed(2),
          zeroCount,
          overlapY,
          overlapZ,
          isValid
        }));
    }
  }

  // Parse QASM circuit - IMPROVED VERSION
  const parseQASM = (qasmCode) => {
    const lines = qasmCode.split('\n');
    const gates = [];
    let nQubits = 0;
    
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i].trim();
      
      // Skip empty lines and comments
      if (!line || line.startsWith('//')) continue;
      
      // Skip header lines
      if (line.startsWith('OPENQASM') || 
          line.startsWith('include') || 
          line.startsWith('qreg') || 
          line.startsWith('creg')) {
        continue;
      }
      
      // Remove trailing semicolon
      const cleaned = line.replace(/;/g, '').trim();
      if (!cleaned) continue;
      
      // Parse U gate with flexible regex
      // Matches: u(theta,phi,lambda) q[i]
      const uMatch = cleaned.match(/^u\s*\(\s*([^,]+)\s*,\s*([^,]+)\s*,\s*([^)]+)\s*\)\s+q\s*\[\s*(\d+)\s*\]/);
      if (uMatch) {
        const [, thetaStr, phiStr, lambdaStr, qubitStr] = uMatch;
        
        // Parse each parameter (handles scientific notation, pi, etc.)
        const parseParam = (str) => {
          const cleaned = str.trim().replace(/pi/gi, Math.PI.toString());
          try {
            return eval(cleaned);
          } catch (e) {
            return parseFloat(cleaned);
          }
        };
        
        gates.push({
          type: 'u',
          params: [parseParam(thetaStr), parseParam(phiStr), parseParam(lambdaStr)],
          qubits: [parseInt(qubitStr)]
        });
        nQubits = Math.max(nQubits, parseInt(qubitStr) + 1);
        continue;
      }
      
      // Parse RZZ gate with flexible regex
      // Matches: rzz(theta) q[i],q[j]
      const rzzMatch = cleaned.match(/^rzz\s*\(\s*([^)]+)\s*\)\s+q\s*\[\s*(\d+)\s*\]\s*,\s*q\s*\[\s*(\d+)\s*\]/);
      if (rzzMatch) {
        const [, thetaStr, q1Str, q2Str] = rzzMatch;
        
        const parseParam = (str) => {
          const cleaned = str.trim().replace(/pi/gi, Math.PI.toString());
          try {
            return eval(cleaned);
          } catch (e) {
            return parseFloat(cleaned);
          }
        };
        
        gates.push({
          type: 'rzz',
          params: [parseParam(thetaStr)],
          qubits: [parseInt(q1Str), parseInt(q2Str)]
        });
        nQubits = Math.max(nQubits, parseInt(q1Str) + 1, parseInt(q2Str) + 1);
        continue;
      }
      
      // If we reach here, line wasn't parsed - only log if it looks like a gate
      if (cleaned.length > 0 && !cleaned.startsWith('barrier')) {
        console.warn(`Line ${i + 1} not parsed: "${line}"`);
      }
    }
    
    return { gates, nQubits };
  };

  // Run simulation
  const runSimulation = async () => {
    if (!circuit.trim()) {
      addLog('Error: No circuit loaded', 'error');
      return;
    }

    setIsRunning(true);
    setIsPaused(false);
    setProgress(0);
    setLog([]);
    setChartData([]);
    
    try {
      const { gates, nQubits } = parseQASM(circuit);
      
      addLog(`Parsed circuit: ${gates.length} gates, ${nQubits} qubits`, 'info');
      
      if (gates.length !== 5807) {
        addLog(`⚠ Warning: Expected 5807 gates but found ${gates.length}`, 'error');
      }
      
      const simulator = new ConstraintBasedSimulator(nQubits, 100000, 1e-8);
      simulatorRef.current = simulator;
      
      addLog(`Max paths: 100,000 | Prune threshold: 1e-8`, 'info');
      addLog(`Constraint 1: Exactly 27 zeros (29 ones)`, 'info');
      addLog(`Constraint 2: Overlap with Y = 37 bits`, 'info');
      addLog(`Constraint 3: Overlap with Z = 38 bits`, 'info');
      
      setStats(prev => ({ ...prev, totalGates: gates.length }));
      
      const updateInterval = Math.max(1, Math.floor(gates.length / 100));
      const newChartData = [];
      
      for (let i = 0; i < gates.length && !isPaused; i++) {
        const gate = gates[i];
        
        if (gate.type === 'u') {
          simulator.applyUGate(...gate.params, gate.qubits[0]);
        } else if (gate.type === 'rzz') {
          simulator.applyRZZGate(gate.params[0], gate.qubits[0], gate.qubits[1]);
        }
        
        if (i % updateInterval === 0 || i === gates.length - 1) {
          const currentStats = simulator.getStats();
          setStats({
            totalGates: gates.length,
            processedGates: i + 1,
            activePaths: currentStats.activePaths,
            maxPaths: currentStats.maxPaths,
            memoryUsed: currentStats.memoryUsed,
            pruningEvents: currentStats.pruningEvents,
            avgPathWeight: currentStats.avgPathWeight,
            validSolutions: currentStats.validSolutions
          });
          
          setProgress(((i + 1) / gates.length) * 100);
          setTopPaths(simulator.getTopPaths(10));
          
          newChartData.push({
            gate: i + 1,
            paths: currentStats.activePaths
          });
          
          if (i % (updateInterval * 5) === 0) {
            addLog(`Gate ${i + 1}/${gates.length}: ${currentStats.activePaths} active paths, ${currentStats.validSolutions} valid`, 'info');
          }
          
          // Allow UI to update
          await new Promise(resolve => setTimeout(resolve, 0));
        }
      }
      
      setChartData(newChartData);
      addLog('Simulation complete!', 'success');
      
      const allValidSolutions = simulator.getAllValidSolutions();
      setValidSolutions(allValidSolutions);
      
      addLog(`Total viable configurations: ${simulator.paths.size}`, 'success');
      addLog(`Valid solutions (all constraints): ${allValidSolutions.length}`, 'success');
      
      if (allValidSolutions.length > 0) {
        addLog(`✓ FOUND ${allValidSolutions.length} VALID SOLUTION(S)!`, 'success');
        allValidSolutions.forEach((sol, idx) => {
          addLog(`  #${idx + 1}: Weight ${sol.weight} (${sol.percentage}%)`, 'success');
          addLog(`       ${sol.config}`, 'success');
        });
      } else {
        const topSolution = simulator.getTopPaths(1)[0];
        addLog(`✗ No fully valid solutions found`, 'error');
        addLog(`  Best candidate:`, 'error');
        addLog(`  Zeros: ${topSolution.zeroCount} (target: 27)`, 'error');
        addLog(`  Overlap Y: ${topSolution.overlapY} (target: 37)`, 'error');
        addLog(`  Overlap Z: ${topSolution.overlapZ} (target: 38)`, 'error');
        addLog(`  Try increasing maxPaths to 100,000+`, 'error');
      }
      
    } catch (error) {
      addLog(`Error: ${error.message}`, 'error');
      console.error(error);
    }
    
    setIsRunning(false);
  };

  const addLog = (message, type = 'info') => {
    setLog(prev => [...prev, { message, type, time: new Date().toLocaleTimeString() }]);
  };

  const handleFileUpload = (event) => {
    const file = event.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = (e) => {
        setCircuit(e.target.result);
        addLog(`Loaded circuit: ${file.name}`, 'info');
      };
      reader.onerror = () => {
        addLog('Error reading file', 'error');
      };
      reader.readAsText(file);
    }
  };

  const handlePaste = async () => {
    try {
      const text = await navigator.clipboard.readText();
      setCircuit(text);
      addLog('Circuit pasted from clipboard', 'info');
    } catch (err) {
      addLog('Failed to paste - please paste directly into text area', 'error');
    }
  };

  const loadExample = () => {
    const exampleCircuit = `OPENQASM 2.0;
include "qelib1.inc";
qreg q[8];
u(1.434,-2.769,0.454) q[0];
u(2.808,2.099,-2.638) q[1];
u(0.392,2.846,1.996) q[2];
u(1.239,0.110,1.244) q[3];
u(1.370,-0.029,1.716) q[4];
u(0.758,-2.830,1.285) q[5];
u(1.432,-3.099,-1.868) q[6];
u(0.097,-2.184,-2.531) q[7];
rzz(-1.571) q[0],q[1];
rzz(-1.571) q[1],q[2];
rzz(-1.571) q[2],q[3];
rzz(-1.571) q[3],q[4];
rzz(-1.571) q[4],q[5];
rzz(-1.571) q[5],q[6];
rzz(-1.571) q[6],q[7];
rzz(-1.571) q[7],q[0];`;
    
    setCircuit(exampleCircuit);
    addLog('Loaded example 8-qubit circuit', 'info');
  };

  const reset = () => {
    setIsRunning(false);
    setIsPaused(false);
    setProgress(0);
    setStats({
      totalGates: 0,
      processedGates: 0,
      activePaths: 1,
      maxPaths: 0,
      memoryUsed: '0 KB',
      pruningEvents: 0,
      avgPathWeight: 1.0,
      validSolutions: 0
    });
    setTopPaths([]);
    setValidSolutions([]);
    setChartData([]);
    simulatorRef.current = null;
  };

  return (
    <div className="w-full h-screen bg-gray-900 text-gray-100 p-4 overflow-auto">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="mb-6">
          <h1 className="text-3xl font-bold mb-2 text-blue-400">
            ACQM Constraint-Based Quantum Simulator
          </h1>
          <p className="text-gray-400">
            Simulating quantum circuits via path constraint propagation
          </p>
        </div>

        {/* Main Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          
          {/* Left Column: Circuit Input & Controls */}
          <div className="lg:col-span-1 space-y-4">
            
            {/* Circuit Input */}
            <div className="bg-gray-800 rounded-lg p-4">
              <h2 className="text-lg font-semibold mb-3 text-blue-300">Circuit Input</h2>
              
              <div className="space-y-2 mb-3">
                <button
                  onClick={loadExample}
                  className="w-full bg-blue-600 hover:bg-blue-700 px-3 py-2 rounded text-sm"
                >
                  Load Example (8 qubits)
                </button>
                
                <button
                  onClick={handlePaste}
                  className="w-full bg-purple-600 hover:bg-purple-700 px-3 py-2 rounded text-sm flex items-center justify-center"
                >
                  <i data-feather="download" className="w-4 h-4 mr-2"></i>
                  Paste from Clipboard
                </button>
              </div>
              
              <div className="text-xs text-gray-400 mb-2">
                Or paste your QASM circuit directly below:
              </div>
              
              <textarea
                value={circuit}
                onChange={(e) => setCircuit(e.target.value)}
                className="w-full h-64 bg-gray-900 border border-gray-700 rounded p-2 text-xs font-mono"
                placeholder="Paste QASM circuit here..."
              />
            </div>

            {/* Controls */}
            <div className="bg-gray-800 rounded-lg p-4">
              <h2 className="text-lg font-semibold mb-3 text-blue-300">Controls</h2>
              
              <div className="space-y-2">
                <button
                  onClick={runSimulation}
                  disabled={isRunning}
                  className="w-full bg-green-600 hover:bg-green-700 disabled:bg-gray-600 px-4 py-2 rounded flex items-center justify-center"
                >
                  <i data-feather="play" className="w-4 h-4 mr-2"></i>
                  Run Simulation
                </button>
                
                <button
                  onClick={reset}
                  className="w-full bg-red-600 hover:bg-red-700 px-4 py-2 rounded flex items-center justify-center"
                >
                  <i data-feather="rotate-ccw" className="w-4 h-4 mr-2"></i>
                  Reset
                </button>
              </div>

              {/* Progress */}
              {isRunning && (
                <div className="mt-4">
                  <div className="flex justify-between text-sm mb-1">
                    <span>Progress</span>
                    <span>{progress.toFixed(1)}%</span>
                  </div>
                  <div className="w-full bg-gray-700 rounded-full h-2">
                    <div 
                      className="bg-blue-500 h-2 rounded-full transition-all"
                      style={{ width: `${progress}%` }}
                    />
                  </div>
                </div>
              )}
            </div>

            {/* Info Box */}
            <div className="bg-blue-900/30 border border-blue-700 rounded-lg p-4">
              <div className="flex items-start">
                <i data-feather="info" className="w-5 h-5 mr-2 mt-0.5 flex-shrink-0 text-blue-400"></i>
                <div className="text-sm text-gray-300">
                  <p className="font-semibold mb-1">HQAP Constraints:</p>
                  <ul className="list-disc list-inside space-y-1 text-xs">
                    <li>Exactly 27 zeros (29 ones)</li>
                    <li>Overlap with Y: exactly 37 bits</li>
                    <li>Overlap with Z: exactly 38 bits</li>
                    <li>Max paths: 100,000 (14 MB memory)</li>
                    <li>Prune threshold: 1e-8</li>
                  </ul>
                  <p className="text-xs text-gray-400 mt-2">
                    Expected: 5807 gates (3890 U + 1917 RZZ)
                  </p>
                </div>
              </div>
            </div>
          </div>

          {/* Right Column: Results & Visualization */}
          <div className="lg:col-span-2 space-y-4">
            
            {/* Statistics */}
            <div className="bg-gray-800 rounded-lg p-4">
              <h2 className="text-lg font-semibold mb-3 text-blue-300">Statistics</h2>
              
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <div className="bg-gray-900 rounded p-3">
                  <div className="text-xs text-gray-400">Gates Processed</div>
                  <div className="text-xl font-bold">{stats.processedGates}/{stats.totalGates}</div>
                </div>
                
                <div className="bg-gray-900 rounded p-3">
                  <div className="text-xs text-gray-400">Active Paths</div>
                  <div className="text-xl font-bold text-green-400">{stats.activePaths}</div>
                </div>
                
                <div className="bg-gray-900 rounded p-3">
                  <div className="text-xs text-gray-400">Max Paths</div>
                  <div className="text-xl font-bold text-yellow-400">{stats.maxPaths}</div>
                </div>
                
                <div className="bg-gray-900 rounded p-3">
                  <div className="text-xs text-gray-400">Memory Used</div>
                  <div className="text-xl font-bold text-blue-400">{stats.memoryUsed}</div>
                </div>
                
                <div className="bg-gray-900 rounded p-3">
                  <div className="text-xs text-gray-400">Pruning Events</div>
                  <div className="text-xl font-bold text-purple-400">{stats.pruningEvents}</div>
                </div>
                
                <div className="bg-gray-900 rounded p-3">
                  <div className="text-xs text-gray-400">Valid Solutions</div>
                  <div className="text-xl font-bold text-cyan-400">{stats.validSolutions}</div>
                </div>
              </div>
            </div>

            {/* All Valid Solutions Section */}
            {validSolutions.length > 0 && (
              <div className="bg-gray-800 rounded-lg p-4">
                <h2 className="text-lg font-semibold mb-3 text-green-300">
                  All Valid Solutions ({validSolutions.length})
                </h2>
                
                <div className="space-y-3 max-h-96 overflow-y-auto">
                  {validSolutions.map((sol, i) => (
                    <div 
                      key={i} 
                      className="bg-green-900/20 border border-green-700 rounded p-3"
                    >
                      <div className="flex items-center justify-between mb-2">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-bold text-green-400">
                            Solution #{i + 1}
                          </span>
                          <span className="text-xs bg-green-600 px-2 py-0.5 rounded">
                            ✓ ALL CONSTRAINTS MET
                          </span>
                        </div>
                        <div className="text-right">
                          <div className="text-xs text-gray-400">Weight</div>
                          <div className="font-bold text-green-400">{sol.percentage}%</div>
                        </div>
                      </div>
                      
                      <div className="font-mono text-xs bg-gray-900 p-2 rounded mb-2 break-all">
                        {sol.config}
                      </div>
                      
                      <div className="flex gap-4 text-xs">
                        <span className={sol.zeroCount === 27 ? 'text-green-400' : ''}>
                          ✓ Zeros: {sol.zeroCount}/27
                        </span>
                        <span className={sol.overlapY === 37 ? 'text-green-400' : ''}>
                          ✓ Y-overlap: {sol.overlapY}/37
                        </span>
                        <span className={sol.overlapZ === 38 ? 'text-green-400' : ''}>
                          ✓ Z-overlap: {sol.overlapZ}/38
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Path Evolution Chart */}
            <div className="bg-gray-800 rounded-lg p-4">
              <h2 className="text-lg font-semibold mb-3 text-blue-300">Active Paths vs Gate Depth</h2>
              
              {chartData.length > 0 ? (
                <div className="h-64 relative">
                  <svg className="w-full h-full">
                    {/* Axes */}
                    <line x1="40" y1="10" x2="40" y2="240" stroke="#4B5563" strokeWidth="2" />
                    <line x1="40" y1="240" x2="95%" y2="240" stroke="#4B5563" strokeWidth="2" />
                    
                    {/* Y-axis label */}
                    <text x="10" y="130" fill="#9CA3AF" fontSize="12" transform="rotate(-90 10 130)">
                      Active Paths
                    </text>
                    
                    {/* X-axis label */}
                    <text x="50%" y="255" fill="#9CA3AF" fontSize="12" textAnchor="middle">
                      Gate Number
                    </text>
                    
                    {/* Plot line */}
                    <polyline
                      fill="none"
                      stroke="#3B82F6"
                      strokeWidth="2"
                      points={chartData.map((d, i) => {
                        const x = 40 + (i / chartData.length) * (window.innerWidth > 768 ? 600 : 300);
                        const maxPaths = Math.max(...chartData.map(d => d.paths));
                        const y = 240 - (d.paths / maxPaths) * 220;
                        return `${x},${y}`;
                      }).join(' ')}
                    />
                    
                    {/* Data points */}
                    {chartData.map((d, i) => {
                      if (i % Math.max(1, Math.floor(chartData.length / 20)) !== 0) return null;
                      const x = 40 + (i / chartData.length) * (window.innerWidth > 768 ? 600 : 300);
                      const maxPaths = Math.max(...chartData.map(d => d.paths));
                      const y = 240 - (d.paths / maxPaths) * 220;
                      return (
                        <circle
                          key={i}
                          cx={x}
                          cy={y}
                          r="3"
                          fill="#3B82F6"
                        />
                      );
                    })}
                  </svg>
                </div>
              ) : (
                <div className="h-64 flex items-center justify-center text-gray-500">
                  Run simulation to see path evolution
                </div>
              )}
            </div>

            {/* Top Paths */}
            <div className="bg-gray-800 rounded-lg p-4">
              <h2 className="text-lg font-semibold mb-3 text-blue-300">Top Solution Candidates</h2>
              
              {topPaths.length > 0 ? (
                <div className="space-y-2 max-h-64 overflow-y-auto">
                  {topPaths.map((path, i) => (
                    <div 
                      key={i} 
                      className={`rounded p-2 flex items-center justify-between ${path.isValid ? 'bg-green-900/30 border border-green-700' : 'bg-gray-900'}`}
                    >
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-1">
                          <div className="text-xs text-gray-400">Rank #{i + 1}</div>
                          {path.isValid && (
                            <span className="text-xs bg-green-600 px-2 py-0.5 rounded font-bold">
                              ✓ VALID
                            </span>
                          )}
                        </div>
                        <div className="font-mono text-xs mb-1 break-all">{path.config}</div>
                        <div className="flex gap-3 text-xs text-gray-400">
                          <span className={path.zeroCount === 27 ? 'text-green-400' : ''}>
                            Z: {path.zeroCount}/27
                          </span>
                          <span className={path.overlapY === 37 ? 'text-green-400' : ''}>
                            Y: {path.overlapY}/37
                          </span>
                          <span className={path.overlapZ === 38 ? 'text-green-400' : ''}>
                            Z: {path.overlapZ}/38
                          </span>
                        </div>
                      </div>
                      <div className="text-right ml-2">
                        <div className="text-xs text-gray-400">Weight</div>
                        <div className="font-bold text-green-400">{path.percentage}%</div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-gray-500 text-center py-8">
                  No results yet - run a simulation
                </div>
              )}
            </div>

            {/* Log */}
            <div className="bg-gray-800 rounded-lg p-4">
              <h2 className="text-lg font-semibold mb-3 text-blue-300">Execution Log</h2>
              
              <div className="bg-gray-900 rounded p-2 h-48 overflow-y-auto font-mono text-xs">
                {log.length > 0 ? (
                  log.map((entry, i) => (
                    <div 
                      key={i}
                      className={`mb-1 ${entry.type === 'error' ? 'text-red-400' : entry.type === 'success' ? 'text-green-400' : 'text-gray-300'}`}
                    >
                      <span className="text-gray-500">[{entry.time}]</span> {entry.message}
                    </div>
                  ))
                ) : (
                  <div className="text-gray-500">No log entries yet...</div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};


