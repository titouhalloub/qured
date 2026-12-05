import React, { useState, useRef, useEffect } from 'react';
import { Play, Pause, RotateCcw, Upload, Download, Info, Zap, Search, Sparkles, MessageSquare, X, ChevronRight, Bug, Activity, TrendingUp, Radar, Microscope, ListFilter } from 'lucide-react';
import { generateOrEditCircuit, analyzeCircuitOrResults } from '../services/gemini';

// --- Complex Class ---
class Complex {
  real: number;
  imag: number;
  constructor(real: number, imag = 0) {
    this.real = real;
    this.imag = imag;
  }
  static fromAngle(magnitude: number, angle: number) {
    return new Complex(magnitude * Math.cos(angle), magnitude * Math.sin(angle));
  }
  add(other: Complex) {
    return new Complex(this.real + other.real, this.imag + other.imag);
  }
  subtract(other: Complex) {
    return new Complex(this.real - other.real, this.imag - other.imag);
  }
  multiply(other: Complex | number) {
    if (typeof other === 'number') {
      return new Complex(this.real * other, this.imag * other);
    }
    return new Complex(
      this.real * other.real - this.imag * other.imag,
      this.real * other.imag + this.imag * other.real
    );
  }
  magnitude() {
    return Math.sqrt(this.real * this.real + this.imag * this.imag);
  }
  magnitudeSquared() {
    return this.real * this.real + this.imag * this.imag;
  }
  phase() {
    return Math.atan2(this.imag, this.real);
  }
}

// --- Optimized Simulator Logic ---
class OptimizedPeakedCircuitSimulator {
  nQubits: number;
  maxPaths: number;
  pruneThreshold: number;
  // State includes pathCount for diagnostics
  paths: Map<string, { amplitude: Complex; weight: number; sumOfMagnitudes: number; pathCount: number }>;
  
  interferenceCount = 0;
  constructiveCount = 0;
  destructiveCount = 0;
  gateCount = 0;
  pruneCount = 0;
  maxPathsReached = 1;
  peakBitstring: string | null = null;
  peakProbability = 0;

  constructor(nQubits: number, maxPaths = 10000000, pruneThreshold = 1e-18) {
    this.nQubits = nQubits;
    this.maxPaths = maxPaths;
    this.pruneThreshold = pruneThreshold;
    this.paths = new Map();
    this.reset();
  }

  reset() {
    this.paths = new Map();
    const initialConfig = '0'.repeat(this.nQubits);
    this.paths.set(initialConfig, {
      amplitude: new Complex(1, 0),
      weight: 1.0,
      sumOfMagnitudes: 1.0,
      pathCount: 1
    });
    this.interferenceCount = 0;
    this.constructiveCount = 0;
    this.destructiveCount = 0;
    this.gateCount = 0;
    this.pruneCount = 0;
    this.maxPathsReached = 1;
    this.peakBitstring = null;
    this.peakProbability = 0;
  }

  // --- Diagnostic Mode: Run with unmerged paths for a specific target ---
  runDiagnostic(gates: any[], targetBitstring: string) {
    // Custom internal structure for this run
    let diagPaths = new Map<string, Complex[]>();
    diagPaths.set('0'.repeat(this.nQubits), [new Complex(1, 0)]);
    
    // Safety cap for diagnostic paths
    const MAX_DIAG_PATHS = 50000;

    for (const gate of gates) {
       const newDiagPaths = new Map<string, Complex[]>();
       
       const add = (cfg: string, amp: Complex) => {
         // If probability is too low, prune (unless it's our target!)
         if (cfg !== targetBitstring && amp.magnitudeSquared() < 1e-15) return;
         
         if (!newDiagPaths.has(cfg)) {
            newDiagPaths.set(cfg, []);
         }
         const list = newDiagPaths.get(cfg)!;
         
         // CRITICAL: For the target, we NEVER merge to preserve interference details.
         // For others, we merge to save RAM.
         if (cfg === targetBitstring) {
            // Safety cap: if we have too many paths, stop adding or merge
            if (list.length < MAX_DIAG_PATHS) {
                list.push(amp);
            } else {
                // If exceeded, merge into the last element to prevent crash, 
                // but mark it (conceptually this loses granularity)
                list[MAX_DIAG_PATHS - 1] = list[MAX_DIAG_PATHS - 1].add(amp);
            }
         } else {
            if (list.length === 0) list.push(amp);
            else list[0] = list[0].add(amp);
         }
       };

       for (const [config, amps] of diagPaths.entries()) {
          for (const amplitude of amps) {
             if (gate.type === 'u') {
                const [theta, phi, lambda] = gate.params;
                const qubit = gate.qubits[0];
                const cosTheta2 = Math.cos(theta / 2);
                const sinTheta2 = Math.sin(theta / 2);
                const expLambda = Complex.fromAngle(1, lambda);
                const expPhi = Complex.fromAngle(1, phi);
                const expPhiPlusLambda = expPhi.multiply(expLambda);
                const negExpLambda = expLambda.multiply(-1);

                const currentVal = config.charCodeAt(qubit) - 48;
                if (currentVal === 0) {
                    const amp0 = amplitude.multiply(cosTheta2);
                    const amp1 = amplitude.multiply(sinTheta2).multiply(negExpLambda);
                    add(config, amp0);
                    const config1 = config.substring(0, qubit) + '1' + config.substring(qubit + 1);
                    add(config1, amp1);
                } else {
                    const amp0 = amplitude.multiply(sinTheta2).multiply(expPhi);
                    const amp1 = amplitude.multiply(cosTheta2).multiply(expPhiPlusLambda);
                    const config0 = config.substring(0, qubit) + '0' + config.substring(qubit + 1);
                    add(config0, amp0);
                    add(config, amp1);
                }
             } else if (gate.type === 'rzz') {
                const [theta] = gate.params;
                const [q1, q2] = gate.qubits;
                const v1 = config.charCodeAt(q1) - 48;
                const v2 = config.charCodeAt(q2) - 48;
                const phase = (v1 === v2) ? -theta/2 : theta/2;
                add(config, amplitude.multiply(Complex.fromAngle(1, phase)));
             }
          }
       }
       
       diagPaths = newDiagPaths;
    }

    return diagPaths.get(targetBitstring) || [];
  }

  // Helper: Get expected phase from RZZ/Diagonal gates only
  getDeterministicPhase(gates: any[], bitstring: string): number {
    let phase = 0;
    for (const gate of gates) {
       if (gate.type === 'rzz') {
          const [theta] = gate.params;
          const [q1, q2] = gate.qubits;
          const v1 = bitstring.charCodeAt(q1) - 48;
          const v2 = bitstring.charCodeAt(q2) - 48;
          phase += (v1 === v2) ? -theta/2 : theta/2;
       }
    }
    return phase;
  }

  runHeadless(gates: any[], targetBitstring: string): number {
    this.paths = new Map();
    const initialConfig = '0'.repeat(this.nQubits);
    this.paths.set(initialConfig, { amplitude: new Complex(1, 0), weight: 1.0, sumOfMagnitudes: 1.0, pathCount: 1 });
    this.gateCount = 0;

    for (const gate of gates) {
      if (gate.type === 'u') {
        this.applyUGate(gate.params[0], gate.params[1], gate.params[2], gate.qubits[0]);
      } else if (gate.type === 'rzz') {
        this.applyRZZGate(gate.params[0], gate.qubits[0], gate.qubits[1]);
      }
    }
    
    const state = this.paths.get(targetBitstring);
    return state ? state.weight : 0.0;
  }

  applyUGate(theta: number, phi: number, lambda: number, qubit: number) {
    const newPaths = new Map<string, { amplitude: Complex; weight: number; sumOfMagnitudes: number; pathCount: number }>();
    const cosTheta2 = Math.cos(theta / 2);
    const sinTheta2 = Math.sin(theta / 2);
    
    const expLambda = Complex.fromAngle(1, lambda);
    const expPhi = Complex.fromAngle(1, phi);
    const expPhiPlusLambda = expPhi.multiply(expLambda);
    const negExpLambda = expLambda.multiply(-1);

    for (const [config, state] of this.paths.entries()) {
      const currentVal = config.charCodeAt(qubit) - 48; // '0' or '1'
      const amplitude = state.amplitude;
      const currentSumMag = state.sumOfMagnitudes;
      const currentPathCount = state.pathCount;

      if (currentVal === 0) {
        // |0> -> cos(theta/2)|0> - e^{i*lambda}sin(theta/2)|1>
        const amp0 = amplitude.multiply(cosTheta2);
        const amp1 = amplitude.multiply(sinTheta2).multiply(negExpLambda);

        this.addToPath(newPaths, config, amp0, currentSumMag * Math.abs(cosTheta2), currentPathCount);
        const config1 = config.substring(0, qubit) + '1' + config.substring(qubit + 1);
        this.addToPath(newPaths, config1, amp1, currentSumMag * Math.abs(sinTheta2), currentPathCount);

      } else { // currentVal === 1
        // |1> -> e^{i*phi}sin(theta/2)|0> + e^{i*(phi+lambda)}cos(theta/2)|1>
        const amp0 = amplitude.multiply(sinTheta2).multiply(expPhi);
        const amp1 = amplitude.multiply(cosTheta2).multiply(expPhiPlusLambda);

        const config0 = config.substring(0, qubit) + '0' + config.substring(qubit + 1);
        this.addToPath(newPaths, config0, amp0, currentSumMag * Math.abs(sinTheta2), currentPathCount);
        this.addToPath(newPaths, config, amp1, currentSumMag * Math.abs(cosTheta2), currentPathCount);
      }
    }
    
    this.paths = newPaths;
    this.gateCount++;
    this.maxPathsReached = Math.max(this.maxPathsReached, this.paths.size);
    
    if (this.paths.size > this.maxPaths * 1.5) {
      this.pruneIfNeeded();
    }
  }

  addToPath(map: Map<string, { amplitude: Complex; weight: number; sumOfMagnitudes: number; pathCount: number }>, config: string, amp: Complex, sumMag: number, parentPathCount: number) {
    const weight = amp.magnitudeSquared();
    if (weight < this.pruneThreshold && !map.has(config)) return;

    const existing = map.get(config);
    if (existing) {
      const oldMagnitude = existing.amplitude.magnitude();
      const newAmp = existing.amplitude.add(amp);
      const newMagnitude = newAmp.magnitude();
      const ampMag = amp.magnitude();

      if (newMagnitude > oldMagnitude + ampMag * 0.01) {
        this.constructiveCount++;
      } else if (newMagnitude < Math.abs(oldMagnitude - ampMag) + 0.000001) {
        this.destructiveCount++;
      }
      this.interferenceCount++;

      existing.amplitude = newAmp;
      existing.weight = newAmp.magnitudeSquared();
      existing.sumOfMagnitudes += sumMag;
      existing.pathCount += parentPathCount; 
    } else {
      map.set(config, { amplitude: amp, weight: weight, sumOfMagnitudes: sumMag, pathCount: parentPathCount });
    }
  }

  applyRZZGate(theta: number, qubit1: number, qubit2: number) {
    const phaseSame = Complex.fromAngle(1, -theta/2);
    const phaseDiff = Complex.fromAngle(1, theta/2);

    for (const [config, state] of this.paths.entries()) {
      const v1 = config.charCodeAt(qubit1) - 48;
      const v2 = config.charCodeAt(qubit2) - 48;
      
      const phaseFactor = (v1 === v2) ? phaseSame : phaseDiff;
      const newAmplitude = state.amplitude.multiply(phaseFactor);

      state.amplitude = newAmplitude;
      state.weight = newAmplitude.magnitudeSquared();
    }
    this.gateCount++;
  }

  pruneIfNeeded() {
    if (this.paths.size <= this.maxPaths) return;
    
    const sorted = Array.from(this.paths.entries())
      .sort((a, b) => b[1].weight - a[1].weight)
      .slice(0, this.maxPaths);
    
    this.paths = new Map(sorted);
    this.pruneCount++;
    this.renormalize();
  }

  renormalize() {
    let total = 0;
    for (const state of this.paths.values()) {
      total += state.weight;
    }
    
    if (total > 0) {
      const normFactor = 1 / Math.sqrt(total);
      for (const state of this.paths.values()) {
        state.amplitude = state.amplitude.multiply(normFactor);
        state.weight = state.amplitude.magnitudeSquared();
        state.sumOfMagnitudes *= normFactor; 
        // Path count is integer, doesn't scale
      }
    }
  }

  discoverPeak() {
    let maxWeight = 0;
    let peakConfig = null;
    let peakAmplitude = null;
    
    for (const [config, state] of this.paths.entries()) {
      if (state.weight > maxWeight) {
        maxWeight = state.weight;
        peakConfig = config;
        peakAmplitude = state.amplitude;
      }
    }
    
    this.peakBitstring = peakConfig;
    this.peakProbability = maxWeight;
    
    return {
      bitstring: peakConfig,
      probability: maxWeight,
      amplitude: peakAmplitude,
      relativeToRandom: maxWeight * Math.pow(2, this.nQubits)
    };
  }

  getStats() {
    const weights = Array.from(this.paths.values()).map(s => s.weight);
    const totalWeight = weights.reduce((a, b) => a + b, 0);
    const avgWeight = totalWeight / (weights.length || 1);
    const randomProb = 1 / Math.pow(2, this.nQubits);
    const significantConfigs = weights.filter(w => w > randomProb * 10).length;
    
    const bytesPerPath = this.nQubits + 64; 
    const memKB = (this.paths.size * bytesPerPath) / 1024;

    return {
      activePaths: this.paths.size,
      maxPaths: this.maxPathsReached,
      memoryUsed: `${memKB.toFixed(2)} KB`,
      pruningEvents: this.pruneCount,
      avgPathWeight: avgWeight,
      gatesProcessed: this.gateCount,
      significantConfigs: significantConfigs,
      interferenceEvents: this.interferenceCount,
      constructiveInterference: this.constructiveCount,
      destructiveInterference: this.destructiveCount,
      interferenceRatio: this.interferenceCount > 0 ? (this.constructiveCount / this.interferenceCount) : 0
    };
  }

  getTopPaths(n = 10) {
    return Array.from(this.paths.entries())
      .map(([config, state]) => ({
        config,
        weight: state.weight,
        amplitude: state.amplitude,
        magnitude: state.amplitude.magnitude(),
        phase: state.amplitude.phase(),
        sumOfMagnitudes: state.sumOfMagnitudes,
        pathCount: state.pathCount,
        coherence: state.sumOfMagnitudes > 0 ? state.amplitude.magnitude() / state.sumOfMagnitudes : 0
      }))
      .sort((a, b) => b.weight - a.weight)
      .slice(0, n)
      .map((item, idx) => ({
        rank: idx + 1,
        config: item.config,
        weight: item.weight.toExponential(4),
        percentage: (item.weight * 100).toFixed(6),
        magnitude: item.magnitude.toFixed(6),
        phase: item.phase.toFixed(4),
        relativeToRandom: (item.weight * Math.pow(2, this.nQubits)).toFixed(2),
        coherence: item.coherence.toFixed(4),
        pathCount: item.pathCount
      }));
  }
}

const ACQMSimulator = () => {
  const [circuit, setCircuit] = useState('');
  const [activeTab, setActiveTab] = useState<'code' | 'train' | 'detect'>('code');
  
  // Simulation State
  const [isRunning, setIsRunning] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [progress, setProgress] = useState(0);
  const [discoveredPeak, setDiscoveredPeak] = useState<any>(null);
  const [peakAnalysis, setPeakAnalysis] = useState<string[]>([]);
  const [interferenceStats, setInterferenceStats] = useState({
    constructive: 0,
    destructive: 0,
    interferenceEvents: 0
  });
  const [stats, setStats] = useState({
    totalGates: 0,
    processedGates: 0,
    activePaths: 1,
    maxPaths: 0,
    memoryUsed: '0 KB',
    pruningEvents: 0,
    avgPathWeight: 1.0,
    validSolutions: 0,
    interferenceRatio: 0
  });
  const [topPaths, setTopPaths] = useState<any[]>([]);
  const [log, setLog] = useState<any[]>([]);
  
  // Training State
  const [isTraining, setIsTraining] = useState(false);
  const [trainingTarget, setTrainingTarget] = useState('');
  const [trainingIters, setTrainingIters] = useState(100);
  const [trainingHistory, setTrainingHistory] = useState<any[]>([]);
  
  // SFT Detection State
  const [sftResults, setSftResults] = useState<any[]>([]);
  const [isDetecting, setIsDetecting] = useState(false);

  // Gemini UI States
  const [showGeminiModal, setShowGeminiModal] = useState(false);
  const [geminiMode, setGeminiMode] = useState<'edit' | 'analyze'>('edit');
  const [geminiInput, setGeminiInput] = useState('');
  const [isGeminiLoading, setIsGeminiLoading] = useState(false);
  const [geminiResponse, setGeminiResponse] = useState('');

  const simulatorRef = useRef<any>(null);
  const stopRef = useRef(false);

  // --- ROBUST QASM PARSER ---
  const parseQASM = (qasmCode: string) => {
    const lines = qasmCode.split('\n');
    const gates: any[] = [];
    let nQubits = 0;
    
    const parseSimple = (expr: string): number => {
      if (!expr) return 0;
      expr = expr.trim().toLowerCase();
      expr = expr.replace(/pi/g, Math.PI.toString());
      if (expr === '-pi/2') return -Math.PI/2;
      if (expr === 'pi/2') return Math.PI/2;
      try {
        expr = expr.split('//')[0].trim();
        return new Function('return ' + expr)();
      } catch {
        return 0;
      }
    };
    
    for (let i = 0; i < lines.length; i++) {
      let line = lines[i].trim();
      if (!line || line.startsWith('//') || line.startsWith('#')) continue;
      
      if (line.includes('qreg') && line.includes('q[')) {
        const match = line.match(/q\[(\d+)\]/);
        if (match) nQubits = parseInt(match[1]);
        continue;
      }
      
      if (line.startsWith('OPENQASM') || line.startsWith('include') || line.startsWith('creg') || line.startsWith('barrier') || line.startsWith('measure')) {
        continue;
      }
      
      line = line.replace(/;/g, '').trim();
      if (!line) continue;
      
      if (line.startsWith('u') && line.includes('(')) {
        try {
          const match = line.match(/u\s*\(([^)]+)\)\s*q\s*\[(\d+)\]/i);
          if (match) {
            const paramsStr = match[1];
            const qubit = parseInt(match[2]);
            const params = paramsStr.split(',').map(p => parseSimple(p));
            if (params.length === 3) {
              gates.push({ type: 'u', params: params, qubits: [qubit], line: i + 1 });
              nQubits = Math.max(nQubits, qubit + 1);
            }
          }
        } catch (e) {}
        continue;
      }
      
      if (line.startsWith('rzz') && line.includes('(')) {
        try {
          const match = line.match(/rzz\s*\(([^)]+)\)\s*q\s*\[(\d+)\]\s*,\s*q\s*\[(\d+)\]/i);
          if (match) {
            const angle = parseSimple(match[1]);
            const qubit1 = parseInt(match[2]);
            const qubit2 = parseInt(match[3]);
            gates.push({ type: 'rzz', params: [angle], qubits: [qubit1, qubit2], line: i + 1 });
            nQubits = Math.max(nQubits, qubit1 + 1, qubit2 + 1);
          }
        } catch (e) {}
        continue;
      }
    }
    
    const uCount = gates.filter(g => g.type === 'u').length;
    const rzzCount = gates.filter(g => g.type === 'rzz').length;
    return { gates, nQubits, uCount, rzzCount };
  };

  const debugParsing = () => {
    if (!circuit.trim()) {
      addLog("No circuit to debug", 'error');
      return;
    }
    const { gates, nQubits, uCount, rzzCount } = parseQASM(circuit);
    addLog(`Diagnostic: ${gates.length} gates parsed.`, gates.length === 0 ? 'error' : 'info');
    addLog(`Stats: ${nQubits} qubits, ${uCount} U, ${rzzCount} RZZ`, 'info');
    if (gates.length > 0) {
      addLog(`Last parsed gate at line ${gates[gates.length-1].line}`, 'info');
    }
  };

  const runSimulation = async () => {
    if (!circuit.trim()) {
      addLog('Error: No circuit loaded', 'error');
      return;
    }
    setIsRunning(true);
    setIsPaused(false);
    stopRef.current = false;
    setProgress(0);
    setLog([]);
    setDiscoveredPeak(null);
    setPeakAnalysis([]);
    
    try {
      const { gates, nQubits, uCount, rzzCount } = parseQASM(circuit);
      if (gates.length === 0) throw new Error("No gates were parsed from the input!");

      addLog(`✓ Parsed ${gates.length} gates, ${nQubits} qubits`, 'success');
      
      const simulator = new OptimizedPeakedCircuitSimulator(nQubits, 10000, 1e-18);
      simulatorRef.current = simulator;
      
      setStats(prev => ({ ...prev, totalGates: gates.length }));
      
      const batchSize = 100;
      const logFrequency = 500;
      
      for (let batchStart = 0; batchStart < gates.length; batchStart += batchSize) {
        if (stopRef.current) break;
        if (isPaused) {
           await new Promise(resolve => setTimeout(resolve, 100));
           batchStart -= batchSize; 
           continue;
        }

        const batchEnd = Math.min(batchStart + batchSize, gates.length);
        for (let i = batchStart; i < batchEnd; i++) {
          const gate = gates[i];
          try {
            if (gate.type === 'u') simulator.applyUGate(gate.params[0], gate.params[1], gate.params[2], gate.qubits[0]);
            else if (gate.type === 'rzz') simulator.applyRZZGate(gate.params[0], gate.qubits[0], gate.qubits[1]);
          } catch (e) {}
        }

        const currentGateIndex = batchEnd;
        if (currentGateIndex % logFrequency === 0 || currentGateIndex === gates.length) {
          const currentStats = simulator.getStats();
          setStats(prev => ({ ...prev, ...currentStats, processedGates: currentGateIndex }));
          setInterferenceStats({
            constructive: currentStats.constructiveInterference,
            destructive: currentStats.destructiveInterference,
            interferenceEvents: currentStats.interferenceEvents
          });
          setProgress((currentGateIndex / gates.length) * 100);
          setTopPaths(simulator.getTopPaths(10));
          await new Promise(resolve => setTimeout(resolve, 0));
        }
      }
      
      if (!stopRef.current) {
        const peak = simulator.discoverPeak();
        if (peak && peak.bitstring) {
          setDiscoveredPeak(peak);
          const randomProb = 1 / Math.pow(2, nQubits);
          const peakFactor = peak.probability / randomProb;
          setPeakAnalysis([
            `Bitstring: ${peak.bitstring}`,
            `Probability: ${peak.probability.toExponential(4)}`,
            `Enhancement: ${peakFactor.toFixed(0)}x over random`
          ]);
          addLog(`✅ Peak discovered!`, 'success');
        }
      }
    } catch (error: any) {
      addLog(`❌ Simulation error: ${error.message}`, 'error');
    }
    setIsRunning(false);
  };

  const runDeepDiagnosis = async (candidate: string) => {
    addLog(`🔍 Diagnosing candidate: ${candidate}`, 'info');
    const { gates } = parseQASM(circuit);
    if (!simulatorRef.current) return;
    
    // Fetch Global Stats from the main simulation state (Correct History)
    const globalState = simulatorRef.current.paths.get(candidate);

    // Run diagnostic to get terminal path components
    const paths = simulatorRef.current.runDiagnostic(gates, candidate);
    const nPaths = paths.length;
    
    console.log("\n" + "=".repeat(60));
    console.log(`SFT DIAGNOSTICS FOR CANDIDATE: ${candidate}`);
    console.log("=".repeat(60));

    // REPORT GLOBAL METRICS (The Truth about Coherence)
    if (globalState) {
        console.log(`\nGLOBAL PATH HISTORY (Accumulated during simulation):`);
        console.log(`  Net Probability:   ${globalState.weight.toExponential(4)}`);
        console.log(`  Total Path Count:  ${globalState.pathCount}`);
        console.log(`  Vector Magnitude:  ${globalState.amplitude.magnitude().toExponential(4)}`);
        console.log(`  Scalar Sum (Abs):  ${globalState.sumOfMagnitudes.toExponential(4)}`);
        
        const globalCoherence = globalState.sumOfMagnitudes > 0 ? 
            (globalState.amplitude.magnitude() / globalState.sumOfMagnitudes) : 0;
            
        console.log(`  Global Coherence:  ${globalCoherence.toFixed(6)}`);
        addLog(`Global Coherence: ${globalCoherence.toFixed(4)}`, 'info');
        
        if (globalCoherence < 0.01) {
            console.log(`  -> STATE IS DOMINATED BY DESTRUCTIVE INTERFERENCE`);
        } else if (globalCoherence > 0.9) {
            console.log(`  -> STATE IS DOMINATED BY CONSTRUCTIVE INTERFERENCE`);
        }
    } else {
        console.log(`\nGlobal state not found (likely pruned).`);
    }

    if (nPaths === 0) {
        addLog(`❌ No terminal paths found for ${candidate}`, 'error');
        console.log("ERROR: Bitstring not found in diagnostic run!");
        return;
    }

    // Phase Statistics on Terminal Paths
    const phases = paths.map(p => {
        let ph = p.phase() % (2*Math.PI);
        if (ph < 0) ph += 2*Math.PI;
        return ph;
    });
    const amps = paths.map(p => p.magnitude());
    
    // Local Vector sum
    let sumReal = 0, sumImag = 0, scalarSum = 0;
    paths.forEach(p => {
        sumReal += p.real;
        sumImag += p.imag;
        scalarSum += p.magnitude();
    });
    const totalAmp = new Complex(sumReal, sumImag);
    const totalMag = totalAmp.magnitude();
    
    // Statistics
    const meanPhase = totalAmp.phase();
    const avgLinearPhase = phases.reduce((a,b)=>a+b,0) / nPaths;
    const phaseVar = phases.reduce((a,b) => a + Math.pow(b - avgLinearPhase, 2), 0) / nPaths;
    const minPhase = Math.min(...phases);
    const maxPhase = Math.max(...phases);

    console.log(`\nTerminal Phase Statistics (Last Step):`);
    console.log(`  Mean phase: ${meanPhase.toFixed(3)} rad`);
    console.log(`  Phase variance: ${phaseVar.toFixed(3)}`);
    console.log(`  Min phase: ${minPhase.toFixed(3)} rad`);
    console.log(`  Max phase: ${maxPhase.toFixed(3)} rad`);

    // Rayleigh Test (Circular Uniformity)
    let rSumReal = 0, rSumImag = 0;
    phases.forEach(p => {
        rSumReal += Math.cos(p);
        rSumImag += Math.sin(p);
    });
    const R = Math.sqrt(rSumReal*rSumReal + rSumImag*rSumImag) / nPaths;
    
    console.log(`\nPhase Uniformity Test:`);
    console.log(`  Rayleigh R statistic: ${R.toFixed(3)}`);
    console.log(`  (R=0 -> uniform phases, R=1 -> all same phase)`);
    
    addLog(`Phase Uniformity (Rayleigh R): ${R.toFixed(3)}`, R < 0.1 ? 'error' : 'success');
    if (R < 0.1) {
        addLog(`❌ Phases are uniformly distributed (Destructive)`, 'error');
    } else {
        addLog(`✅ Phases show alignment structure`, 'success');
    }

    // Amplitude Distribution
    const maxAmp = Math.max(...amps);
    const minAmp = Math.min(...amps);

    console.log(`\nAmplitude Distribution (Terminal):`);
    console.log(`  Total |amplitude|: ${scalarSum.toExponential(3)}`);
    console.log(`  Max single path: ${maxAmp.toExponential(3)}`);
    console.log(`  Min single path: ${minAmp.toExponential(3)}`);

    console.log("=".repeat(60) + "\n");
  };

  const runSFTScan = async () => {
    if (!simulatorRef.current || topPaths.length === 0) {
      addLog('Error: Run simulation first to get candidates', 'error');
      return;
    }
    
    setIsDetecting(true);
    setSftResults([]);
    addLog('🔍 Starting SFT Detective Scan...', 'info');

    const { gates, nQubits } = parseQASM(circuit);
    const candidates = simulatorRef.current.getTopPaths(20); 
    
    const results = [];

    // Helper to perturb and run
    const perturbAndMeasure = (originalGates: any[], paramIndices: {g:number, p:number}[], bitstring: string) => {
       const sim = new OptimizedPeakedCircuitSimulator(nQubits, 2000, 1e-12);
       const testGates = JSON.parse(JSON.stringify(originalGates));
       
       paramIndices.forEach(idx => {
          testGates[idx.g].params[idx.p] += Math.PI / 2;
       });
       
       const wPlus = sim.runHeadless(testGates, bitstring);
       
       paramIndices.forEach(idx => {
          testGates[idx.g].params[idx.p] -= Math.PI; // -pi/2 relative to original
       });
       
       const wMinus = sim.runHeadless(testGates, bitstring);
       
       // Handle near-zero edge cases to avoid perfect 1.0 or 0
       const sqrtPlus = Math.sqrt(Math.max(0, wPlus));
       const sqrtMinus = Math.sqrt(Math.max(0, wMinus));
       
       return Math.abs(sqrtPlus - sqrtMinus);
    };

    let processed = 0;
    for (const cand of candidates) {
        // 1. SFT Coherence 
        const coherence = parseFloat(cand.coherence);
        const amplitude = parseFloat(cand.magnitude);
        
        // 2. Gradient Stability (Improved)
        const sensitivities = [];
        for(let k=0; k<5; k++) {
           const randGateIdx = Math.floor(Math.random() * gates.length);
           if (gates[randGateIdx].params.length > 0) {
              const randParamIdx = Math.floor(Math.random() * gates[randGateIdx].params.length);
              const sens = perturbAndMeasure(gates, [{g: randGateIdx, p: randParamIdx}], cand.config);
              sensitivities.push(sens);
           }
        }
        const avgSensitivity = sensitivities.reduce((a,b)=>a+b, 0) / (sensitivities.length || 1);
        const gradientScore = 1 / (1 + avgSensitivity * 100); // Increased sensitivity scaling

        // 3. RZZ Alignment Score
        const expectedPhase = simulatorRef.current.getDeterministicPhase(gates, cand.config);
        const actualPhase = parseFloat(cand.phase);
        // Compare actual phase to expected phase (modulo 2pi)
        let phaseDiff = Math.abs(actualPhase - expectedPhase) % (2*Math.PI);
        if (phaseDiff > Math.PI) phaseDiff = 2*Math.PI - phaseDiff;
        const alignmentScore = 1 / (1 + phaseDiff);

        // 4. Path Count Boost
        const pathCount = cand.pathCount || 1;
        const pathScore = Math.min(1.0, Math.log10(pathCount) / 5); // Log scale score for paths

        // Composite SFT Score
        const sftScore = (amplitude * 0.3) + (coherence * 0.25) + (gradientScore * 0.2) + (alignmentScore * 0.15) + (pathScore * 0.1);

        results.push({
           config: cand.config,
           amplitude: amplitude,
           coherence: coherence,
           gradientScore: gradientScore,
           alignmentScore: alignmentScore,
           pathCount: pathCount,
           sftScore: sftScore,
           rawWeight: cand.weight
        });
        
        processed++;
        if (processed % 5 === 0) await new Promise(r => setTimeout(r, 0));
    }

    results.sort((a,b) => b.sftScore - a.sftScore);
    setSftResults(results);
    setIsDetecting(false);
    addLog('✅ SFT Analysis Complete', 'success');
  };

  const runSPSATraining = async () => {
    if (!circuit.trim()) {
      addLog('Error: No circuit to train', 'error');
      return;
    }
    if (!trainingTarget || !/^[01]+$/.test(trainingTarget)) {
      addLog('Error: Invalid target bitstring', 'error');
      return;
    }
    
    setIsTraining(true);
    setTrainingHistory([]);
    stopRef.current = false;
    
    try {
      const { gates, nQubits } = parseQASM(circuit);
      if (trainingTarget.length !== nQubits) {
        addLog(`Error: Target length ${trainingTarget.length} != Qubits ${nQubits}`, 'error');
        setIsTraining(false);
        return;
      }

      addLog(`🚀 Starting SPSA training for target: ${trainingTarget}`, 'info');

      // Flatten parameters
      let params: number[] = [];
      const paramMap: {gateIdx: number, paramIdx: number}[] = [];
      gates.forEach((g, gIdx) => {
        g.params.forEach((p: number, pIdx: number) => {
          params.push(p);
          paramMap.push({ gateIdx: gIdx, paramIdx: pIdx });
        });
      });

      const simulator = new OptimizedPeakedCircuitSimulator(nQubits, 5000, 1e-12); 
      const c = 0.1, a = 0.05, alpha = 0.602, gamma = 0.101, A = trainingIters * 0.1;
      
      let bestProb = 0;
      let bestParams = [...params];

      for (let k = 1; k <= trainingIters; k++) {
        if (stopRef.current) break;

        const ak = a / Math.pow(k + A, alpha);
        const ck = c / Math.pow(k, gamma);
        
        const delta = params.map(() => (Math.random() > 0.5 ? 1 : -1));
        
        const updateGates = (pVector: number[]) => {
           paramMap.forEach((map, idx) => {
              gates[map.gateIdx].params[map.paramIdx] = pVector[idx];
           });
        };

        updateGates(params.map((p, i) => p + ck * delta[i]));
        const probPlus = simulator.runHeadless(gates, trainingTarget);

        updateGates(params.map((p, i) => p - ck * delta[i]));
        const probMinus = simulator.runHeadless(gates, trainingTarget);

        const grad = (probPlus - probMinus) / (2 * ck);
        params = params.map((p, i) => p + ak * grad * delta[i]);
        
        updateGates(params);
        const currentProb = simulator.runHeadless(gates, trainingTarget);

        if (currentProb > bestProb) {
          bestProb = currentProb;
          bestParams = [...params];
        }

        setTrainingHistory(prev => [...prev.slice(-49), { iter: k, prob: currentProb }]);
        if (k % 5 === 0) {
            await new Promise(resolve => setTimeout(resolve, 0));
        }
      }

      addLog(`Training complete. Best Prob: ${bestProb.toExponential(4)}`, 'success');
      
      paramMap.forEach((map, idx) => {
         gates[map.gateIdx].params[map.paramIdx] = bestParams[idx];
      });
      
      const lines = circuit.split('\n');
      gates.forEach((g) => {
         if (g.type === 'u') {
            lines[g.line - 1] = `u(${g.params[0].toFixed(6)},${g.params[1].toFixed(6)},${g.params[2].toFixed(6)}) q[${g.qubits[0]}]; // Optimized`;
         } else if (g.type === 'rzz') {
            lines[g.line - 1] = `rzz(${g.params[0].toFixed(6)}) q[${g.qubits[0]}],q[${g.qubits[1]}]; // Optimized`;
         }
      });
      
      const newCircuit = lines.join('\n');
      setCircuit(newCircuit);
      addLog('✨ Circuit code updated with optimized parameters', 'success');

    } catch (e: any) {
        addLog(`Training error: ${e.message}`, 'error');
    }
    setIsTraining(false);
  };

  const addLog = (message: string, type = 'info') => {
    const timestamp = new Date().toLocaleTimeString();
    setLog(prev => [...prev.slice(-50), { message, type, timestamp }]);
  };

  const handleFileUpload = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = (e) => {
        setCircuit(e.target?.result as string);
        addLog(`📁 Loaded circuit: ${file.name}`, 'info');
      };
      reader.readAsText(file);
    }
  };

  const reset = () => {
    stopRef.current = true;
    setCircuit(''); 
    setLog([]); 
    setStats(prev => ({...prev, activePaths: 0})); 
    setDiscoveredPeak(null);
    setIsRunning(false);
    setIsTraining(false);
    setTrainingHistory([]);
    setSftResults([]);
  };

  // --- GEMINI HANDLERS ---
  const handleOpenGemini = (mode: 'edit' | 'analyze', initialQuery = '') => {
    setGeminiMode(mode);
    setGeminiInput(initialQuery);
    setGeminiResponse('');
    setShowGeminiModal(true);
  };

  const handleGeminiSubmit = async () => {
    if (!geminiInput.trim()) return;
    setIsGeminiLoading(true);
    setGeminiResponse('');

    try {
      if (geminiMode === 'edit') {
        const newCode = await generateOrEditCircuit(circuit, geminiInput);
        setCircuit(newCode);
        setGeminiResponse("Circuit updated successfully based on your instructions.");
        addLog("✨ Circuit updated by Gemini", "success");
        setTimeout(() => setShowGeminiModal(false), 2000);
      } else {
        let context = "";
        if (discoveredPeak) {
            context = `Circuit Gates: ${circuit.substring(0, 1000)}... 
            Simulation Results: Found peak ${discoveredPeak.bitstring} with probability ${discoveredPeak.probability}. 
            Interference Events: ${interferenceStats.interferenceEvents}.
            Constructive: ${interferenceStats.constructive}, Destructive: ${interferenceStats.destructive}.`;
        } else {
            context = `Circuit Code: ${circuit.substring(0, 2000)}...`;
        }
        
        const analysis = await analyzeCircuitOrResults(context, geminiInput);
        setGeminiResponse(analysis);
      }
    } catch (e) {
      setGeminiResponse("Error processing request. Please check your API key and try again.");
    } finally {
      setIsGeminiLoading(false);
    }
  };

  const exampleCircuit = `OPENQASM 2.0;
include "qelib1.inc";
qreg q[4];
u(1.57,0,0) q[0];
u(1.57,0,0) q[1];
rzz(3.14159) q[0],q[1];
u(1.57,0,0) q[0];
u(1.57,0,0) q[1];`;

  return (
    <div className="w-full min-h-screen bg-gray-950 text-gray-100 p-4 font-sans selection:bg-blue-500/30">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="mb-8 flex flex-col md:flex-row items-center justify-between gap-4">
          <div>
            <h1 className="text-4xl font-bold bg-gradient-to-r from-blue-400 via-purple-400 to-indigo-400 bg-clip-text text-transparent flex items-center gap-2">
               <Zap className="w-8 h-8 text-blue-400" /> ACQM Simulator
            </h1>
            <p className="text-gray-400 text-sm mt-1">Quantum Circuit Simulator with Gemini Intelligence</p>
          </div>
          <div className="flex gap-2">
            <button onClick={() => handleOpenGemini('analyze', 'Explain the potential purpose of this circuit.')} className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-purple-600 to-indigo-600 rounded-lg hover:from-purple-700 hover:to-indigo-700 transition-all font-medium text-sm shadow-lg shadow-purple-900/20">
              <Sparkles className="w-4 h-4" /> Ask Gemini
            </button>
          </div>
        </div>

        {/* Main Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          
          {/* Left Column (Input & Controls) */}
          <div className="lg:col-span-4 space-y-6">
            <div className="bg-gray-900/50 backdrop-blur-sm rounded-xl border border-gray-800 p-1 flex flex-col h-[600px]">
              {/* Tab Header */}
              <div className="flex border-b border-gray-800">
                <button 
                    onClick={() => setActiveTab('code')}
                    className={`flex-1 p-3 text-sm font-medium flex items-center justify-center gap-2 transition-colors ${activeTab === 'code' ? 'text-blue-400 border-b-2 border-blue-400 bg-blue-500/5' : 'text-gray-400 hover:text-gray-200'}`}
                >
                    <div className="w-2 h-2 rounded-full bg-blue-500"></div> Code
                </button>
                <button 
                    onClick={() => setActiveTab('train')}
                    className={`flex-1 p-3 text-sm font-medium flex items-center justify-center gap-2 transition-colors ${activeTab === 'train' ? 'text-purple-400 border-b-2 border-purple-400 bg-purple-500/5' : 'text-gray-400 hover:text-gray-200'}`}
                >
                    <Activity className="w-4 h-4" /> Train
                </button>
                <button 
                    onClick={() => setActiveTab('detect')}
                    className={`flex-1 p-3 text-sm font-medium flex items-center justify-center gap-2 transition-colors ${activeTab === 'detect' ? 'text-emerald-400 border-b-2 border-emerald-400 bg-emerald-500/5' : 'text-gray-400 hover:text-gray-200'}`}
                >
                    <Radar className="w-4 h-4" /> Detect
                </button>
              </div>

              {/* Content Area */}
              <div className="flex-1 p-4 overflow-hidden flex flex-col">
                {activeTab === 'code' ? (
                   <>
                        <div className="flex justify-between items-center mb-2">
                             <div className="text-xs text-gray-400">OpenQASM 2.0</div>
                             <button onClick={() => handleOpenGemini('edit', 'Create a 3-qubit GHZ state circuit')} className="text-xs flex items-center gap-1 text-blue-400 hover:text-blue-300 transition-colors">
                                <Sparkles className="w-3 h-3" /> AI Edit
                             </button>
                        </div>
                        <textarea
                            value={circuit}
                            onChange={(e) => setCircuit(e.target.value)}
                            className="flex-1 w-full bg-gray-950 border border-gray-800 rounded-lg p-3 text-xs font-mono text-gray-300 focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/50 outline-none transition-all resize-none mb-4"
                            placeholder="Paste OpenQASM 2.0 code here..."
                            spellCheck="false"
                        />
                        
                        <div className="grid grid-cols-2 gap-2 mb-4">
                            <button onClick={() => setCircuit(exampleCircuit)} className="px-3 py-2 bg-gray-800 hover:bg-gray-700 rounded-lg text-xs font-medium transition-colors">
                                Load Example
                            </button>
                            <label className="px-3 py-2 bg-gray-800 hover:bg-gray-700 rounded-lg text-xs font-medium transition-colors text-center cursor-pointer">
                                Upload .qasm
                                <input type="file" accept=".qasm,.txt" onChange={handleFileUpload} className="hidden" />
                            </label>
                        </div>

                        <div className="flex gap-2">
                            <button
                                onClick={runSimulation}
                                disabled={isRunning || isTraining}
                                className={`flex-1 py-3 rounded-lg flex items-center justify-center font-bold text-sm transition-all ${
                                isRunning 
                                    ? 'bg-gray-800 text-gray-500 cursor-not-allowed' 
                                    : 'bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white shadow-lg shadow-emerald-900/20'
                                }`}
                            >
                                {isRunning ? <span className="animate-pulse">Simulating...</span> : <><Play className="w-4 h-4 mr-2" /> Run</>}
                            </button>
                            
                            <button
                                onClick={debugParsing}
                                className="w-12 bg-gray-800 hover:bg-gray-700 rounded-lg flex items-center justify-center text-gray-400 hover:text-white transition-all"
                                title="Debug Parsing"
                            >
                                <Bug className="w-4 h-4" />
                            </button>

                            <button
                                onClick={reset}
                                className="w-12 bg-gray-800 hover:bg-gray-700 rounded-lg flex items-center justify-center text-gray-400 hover:text-white transition-all"
                                title="Reset"
                            >
                                <RotateCcw className="w-4 h-4" />
                            </button>
                        </div>
                   </>
                ) : activeTab === 'train' ? (
                    <div className="flex flex-col h-full space-y-4">
                        <div className="space-y-3">
                            <div>
                                <label className="text-xs text-gray-400 block mb-1">Target Bitstring</label>
                                <input 
                                    type="text" 
                                    value={trainingTarget}
                                    onChange={(e) => setTrainingTarget(e.target.value.replace(/[^01]/g, ''))}
                                    className="w-full bg-gray-950 border border-gray-800 rounded-lg p-3 text-sm font-mono focus:border-purple-500/50 outline-none"
                                    placeholder="e.g. 0101"
                                />
                            </div>
                            <div>
                                <label className="text-xs text-gray-400 block mb-1">Iterations</label>
                                <input 
                                    type="number" 
                                    value={trainingIters}
                                    onChange={(e) => setTrainingIters(parseInt(e.target.value))}
                                    className="w-full bg-gray-950 border border-gray-800 rounded-lg p-3 text-sm font-mono focus:border-purple-500/50 outline-none"
                                />
                            </div>
                        </div>

                        <div className="flex-1 bg-gray-950 border border-gray-800 rounded-lg p-3 relative overflow-hidden">
                             <div className="absolute top-2 left-3 text-xs text-gray-500 font-bold">LOSS (Prob)</div>
                             <div className="flex items-end h-full gap-[1px] pt-4">
                                {trainingHistory.map((h, i) => (
                                    <div 
                                        key={i} 
                                        className="flex-1 bg-purple-500/50 hover:bg-purple-400 transition-colors min-w-[2px]"
                                        style={{ height: `${Math.min(100, h.prob * 5000)}%` }} 
                                        title={`Iter ${h.iter}: ${h.prob.toExponential(2)}`}
                                    ></div>
                                ))}
                             </div>
                        </div>

                        <button
                            onClick={isTraining ? () => { stopRef.current = true; } : runSPSATraining}
                            disabled={!circuit || !trainingTarget}
                            className={`w-full py-3 rounded-lg flex items-center justify-center font-bold text-sm transition-all ${
                                isTraining
                                ? 'bg-red-900/50 hover:bg-red-900/70 text-red-200 border border-red-800'
                                : 'bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white shadow-lg shadow-purple-900/20'
                            }`}
                        >
                            {isTraining ? (
                                <><Activity className="w-4 h-4 mr-2 animate-pulse" /> Stop Training</>
                            ) : (
                                <><TrendingUp className="w-4 h-4 mr-2" /> Start Training</>
                            )}
                        </button>
                    </div>
                ) : (
                    // DETECT TAB
                    <div className="flex flex-col h-full space-y-4">
                        <div className="bg-gray-900/50 p-3 rounded-lg border border-gray-800 text-xs text-gray-400">
                           The SFT Detective analyzes candidates using phase coherence, path counts, and RZZ alignment to find hidden quantum peaks.
                        </div>
                        
                        <div className="flex-1 overflow-y-auto space-y-2 pr-1">
                            {sftResults.length === 0 ? (
                                <div className="text-center text-gray-500 py-10 flex flex-col items-center">
                                    <Radar className="w-10 h-10 mb-2 opacity-20" />
                                    <p>No detection results</p>
                                    <p className="text-xs opacity-50">Run simulation first, then scan</p>
                                </div>
                            ) : (
                                sftResults.map((res, i) => (
                                    <div key={i} className="bg-gray-950 p-2 rounded border border-gray-800 flex justify-between items-center hover:bg-gray-900 transition-colors group">
                                        <div className="flex-1">
                                            <div className="flex items-center gap-2">
                                                 <div className="font-mono text-emerald-400 text-xs">{res.config.substring(0, 8)}...</div>
                                                 <span className="text-[9px] bg-gray-800 px-1 rounded text-gray-400">{res.pathCount} paths</span>
                                            </div>
                                            <div className="text-[10px] text-gray-500">Score: {res.sftScore.toFixed(3)} | Align: {res.alignmentScore.toFixed(2)}</div>
                                        </div>
                                        <div className="text-right flex items-center gap-2">
                                            <div className="hidden group-hover:block">
                                                <button onClick={() => runDeepDiagnosis(res.config)} className="p-1.5 bg-blue-500/10 hover:bg-blue-500/20 text-blue-400 rounded transition-colors" title="Deep Diagnosis">
                                                    <Microscope className="w-3 h-3" />
                                                </button>
                                            </div>
                                            <div>
                                                <div className="text-[10px] text-gray-400">Coh: {res.coherence.toFixed(2)}</div>
                                                <div className="text-[10px] text-gray-400">Grad: {res.gradientScore.toFixed(2)}</div>
                                            </div>
                                        </div>
                                    </div>
                                ))
                            )}
                        </div>

                        <button
                            onClick={runSFTScan}
                            disabled={isDetecting || topPaths.length === 0}
                            className={`w-full py-3 rounded-lg flex items-center justify-center font-bold text-sm transition-all ${
                                isDetecting
                                ? 'bg-gray-800 text-gray-500'
                                : 'bg-gradient-to-r from-emerald-600 to-cyan-600 hover:from-emerald-500 hover:to-cyan-500 text-white shadow-lg shadow-emerald-900/20'
                            }`}
                        >
                            {isDetecting ? (
                                <><div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin mr-2"></div> Scanning...</>
                            ) : (
                                <><Search className="w-4 h-4 mr-2" /> Run SFT Detective</>
                            )}
                        </button>
                    </div>
                )}
              </div>
            </div>

            {/* Live Stats */}
            <div className="bg-gray-900/50 backdrop-blur-sm rounded-xl border border-gray-800 p-5">
              <h2 className="text-sm uppercase tracking-wider text-gray-500 font-bold mb-4">Live Metrics</h2>
              <div className="grid grid-cols-2 gap-4">
                 <div className="bg-gray-950/50 p-3 rounded-lg border border-gray-800/50">
                    <div className="text-xs text-gray-500">Active Paths</div>
                    <div className="text-xl font-mono text-blue-400">{stats.activePaths.toLocaleString()}</div>
                 </div>
                 <div className="bg-gray-950/50 p-3 rounded-lg border border-gray-800/50">
                    <div className="text-xs text-gray-500">Interference Events</div>
                    <div className="text-xl font-mono text-purple-400">{interferenceStats.interferenceEvents.toLocaleString()}</div>
                 </div>
                 <div className="bg-gray-950/50 p-3 rounded-lg border border-gray-800/50">
                    <div className="text-xs text-gray-500">Constructive</div>
                    <div className="text-xl font-mono text-emerald-400">{interferenceStats.constructive.toLocaleString()}</div>
                 </div>
                 <div className="bg-gray-950/50 p-3 rounded-lg border border-gray-800/50">
                    <div className="text-xs text-gray-500">Destructive</div>
                    <div className="text-xl font-mono text-rose-400">{interferenceStats.destructive.toLocaleString()}</div>
                 </div>
              </div>
            </div>
          </div>

          {/* Right Column (Results) */}
          <div className="lg:col-span-8 space-y-6">
            
            {/* Main Visualizer Area */}
            <div className="bg-gray-900 rounded-xl border border-gray-800 min-h-[300px] flex flex-col relative overflow-hidden">
                <div className="absolute top-0 left-0 w-full h-1 bg-gray-800">
                    <div className="h-full bg-gradient-to-r from-blue-500 to-purple-500 transition-all duration-300" style={{ width: `${progress}%` }}></div>
                </div>
                
                {/* Visualizer Content depends on activeTab or Simulation State */}
                {activeTab === 'detect' && sftResults.length > 0 ? (
                    <div className="flex-1 p-8 flex flex-col">
                        <h2 className="text-xl font-bold text-white mb-4 flex items-center gap-2"><Radar className="w-5 h-5 text-emerald-400"/> SFT Signature Analysis</h2>
                        
                        <div className="flex-1 flex gap-8">
                             {/* Scatter Plot */}
                             <div className="flex-1 bg-gray-950 rounded-lg border border-gray-800 relative">
                                 <div className="absolute inset-0 m-4 border-l border-b border-gray-700"></div>
                                 <div className="absolute bottom-2 right-4 text-xs text-gray-500">Amplitude</div>
                                 <div className="absolute top-4 left-2 text-xs text-gray-500 -rotate-90">Alignment</div>
                                 
                                 {sftResults.map((res, i) => (
                                     <div 
                                        key={i}
                                        className={`absolute w-3 h-3 rounded-full hover:scale-150 transition-transform cursor-pointer border border-black/50 ${i===0 ? 'bg-emerald-400 z-10 shadow-lg shadow-emerald-500/50' : 'bg-blue-500/50'}`}
                                        style={{
                                            left: `${Math.min(95, (res.amplitude * 50) + 5)}%`, // Scaling for viz
                                            bottom: `${Math.min(95, (res.alignmentScore * 90) + 5)}%`
                                        }}
                                        title={`${res.config} (Score: ${res.sftScore.toFixed(2)})`}
                                        onClick={() => runDeepDiagnosis(res.config)}
                                     ></div>
                                 ))}
                             </div>
                             
                             {/* Top Candidate Details */}
                             <div className="w-64 space-y-4">
                                 <div className="bg-gray-800/50 p-4 rounded-lg">
                                     <div className="text-xs text-gray-400 uppercase">Top HQAP Candidate</div>
                                     <div className="font-mono text-xl text-emerald-400 break-all my-2">
                                         {sftResults[0].config.substring(0,16)}...
                                     </div>
                                     <div className="space-y-1 text-sm">
                                         <div className="flex justify-between">
                                             <span className="text-gray-500">SFT Score</span>
                                             <span className="text-emerald-400 font-bold">{sftResults[0].sftScore.toFixed(3)}</span>
                                         </div>
                                         <div className="flex justify-between">
                                             <span className="text-gray-500">Path Count</span>
                                             <span>{sftResults[0].pathCount}</span>
                                         </div>
                                         <div className="flex justify-between">
                                             <span className="text-gray-500">Alignment</span>
                                             <span>{sftResults[0].alignmentScore.toFixed(3)}</span>
                                         </div>
                                         <div className="flex justify-between">
                                             <span className="text-gray-500">Gradient</span>
                                             <span>{sftResults[0].gradientScore.toFixed(3)}</span>
                                         </div>
                                     </div>
                                     <button 
                                        onClick={() => runDeepDiagnosis(sftResults[0].config)}
                                        className="mt-3 w-full py-2 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 rounded text-xs transition-colors flex items-center justify-center gap-2"
                                     >
                                        <Microscope className="w-3 h-3"/> Deep Diagnosis
                                     </button>
                                 </div>
                             </div>
                        </div>
                    </div>
                ) : discoveredPeak ? (
                    <div className="flex-1 p-8 flex flex-col items-center justify-center text-center">
                        <div className="w-20 h-20 rounded-full bg-emerald-500/10 flex items-center justify-center mb-6 animate-pulse">
                            <Search className="w-10 h-10 text-emerald-400" />
                        </div>
                        <h2 className="text-3xl font-bold text-white mb-2">Peak Discovered</h2>
                        <div className="text-5xl font-mono font-black text-transparent bg-clip-text bg-gradient-to-r from-emerald-400 to-cyan-400 mb-6 tracking-wider break-all">
                            {discoveredPeak.bitstring}
                        </div>
                        <div className="flex gap-8 text-sm">
                            <div>
                                <div className="text-gray-500 mb-1">Probability</div>
                                <div className="text-xl font-mono text-emerald-400">{discoveredPeak.probability.toExponential(4)}</div>
                            </div>
                            <div>
                                <div className="text-gray-500 mb-1">Amplification</div>
                                <div className="text-xl font-mono text-yellow-400">
                                    {(discoveredPeak.probability * Math.pow(2, simulatorRef.current?.nQubits || 4)).toFixed(0)}x
                                </div>
                            </div>
                        </div>
                        <button 
                           onClick={() => handleOpenGemini('analyze', `Why did the circuit converge on ${discoveredPeak.bitstring}? Analyze the interference patterns.`)}
                           className="mt-8 flex items-center gap-2 text-sm text-purple-400 hover:text-purple-300 transition-colors"
                        >
                            <Sparkles className="w-4 h-4" /> Ask Gemini to explain this result
                        </button>
                    </div>
                ) : (
                    <div className="flex-1 flex flex-col items-center justify-center text-gray-600 p-8">
                        {isRunning || isTraining || isDetecting ? (
                             <div className="flex flex-col items-center gap-4">
                                <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
                                {isTraining ? (
                                    <>
                                        <p className="animate-pulse text-purple-400 font-medium">Training Circuit Parameters...</p>
                                        <p className="text-xs text-gray-500">Optimizing gate angles for target {trainingTarget}</p>
                                    </>
                                ) : isDetecting ? (
                                    <>
                                        <p className="animate-pulse text-emerald-400 font-medium">Running SFT Detection...</p>
                                        <p className="text-xs text-gray-500">Analyzing RZZ alignment and phase variance</p>
                                    </>
                                ) : (
                                    <>
                                        <p className="animate-pulse">Simulating Quantum Interference...</p>
                                        <p className="text-xs text-gray-500">Processing {stats.processedGates.toLocaleString()} / {stats.totalGates.toLocaleString()} gates</p>
                                    </>
                                )}
                             </div>
                        ) : (
                             <>
                                <Zap className="w-12 h-12 mb-4 opacity-20" />
                                <p>Run simulation, training, or detection</p>
                             </>
                        )}
                    </div>
                )}
            </div>

            {/* Bottom Panel: Paths & Logs */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                 {/* Top Paths */}
                 <div className="bg-gray-900/50 border border-gray-800 rounded-xl p-4 h-64 overflow-hidden flex flex-col">
                    <h3 className="text-sm font-bold text-gray-400 mb-3 flex items-center justify-between">
                        <span>Top Configurations</span>
                        <span className="text-xs font-normal text-gray-600">Sorted by probability</span>
                    </h3>
                    <div className="overflow-y-auto flex-1 pr-2 space-y-2">
                        {topPaths.map((path, i) => (
                            <div key={i} className="flex items-center justify-between p-2 rounded bg-gray-950/50 border border-gray-800/50 text-xs">
                                <div className="flex items-center gap-3">
                                    <span className={`w-5 h-5 flex items-center justify-center rounded text-[10px] font-bold ${i===0 ? 'bg-yellow-500/20 text-yellow-500' : 'bg-gray-800 text-gray-500'}`}>#{path.rank}</span>
                                    <span className="font-mono text-gray-300 break-all">{path.config.length > 20 ? path.config.substring(0, 8) + '...' + path.config.substring(path.config.length - 8) : path.config}</span>
                                </div>
                                <div className="flex gap-2">
                                     <span title="Coherence" className="font-mono text-gray-500">{path.coherence} C</span>
                                     <span title="Path Count" className="font-mono text-gray-500">{path.pathCount} P</span>
                                     <span className="font-mono text-blue-400">{path.percentage}%</span>
                                </div>
                            </div>
                        ))}
                        {topPaths.length === 0 && <div className="text-center text-gray-600 text-xs mt-10">No data available</div>}
                    </div>
                 </div>

                 {/* Logs */}
                 <div className="bg-gray-900/50 border border-gray-800 rounded-xl p-4 h-64 overflow-hidden flex flex-col">
                    <h3 className="text-sm font-bold text-gray-400 mb-3">System Log</h3>
                    <div className="overflow-y-auto flex-1 font-mono text-xs space-y-1">
                        {log.map((entry, i) => (
                            <div key={i} className={`${entry.type === 'error' ? 'text-red-400' : entry.type === 'warning' ? 'text-yellow-400' : entry.type === 'success' ? 'text-emerald-400' : 'text-gray-500'}`}>
                                <span className="opacity-50">[{entry.timestamp}]</span> {entry.message}
                            </div>
                        ))}
                        {log.length === 0 && <div className="text-center text-gray-600 mt-10">System ready...</div>}
                    </div>
                 </div>
            </div>

          </div>
        </div>

        {/* Gemini Modal */}
        {showGeminiModal && (
          <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
            <div className="bg-gray-900 border border-gray-700 rounded-2xl shadow-2xl max-w-2xl w-full flex flex-col max-h-[80vh]">
              <div className="p-4 border-b border-gray-800 flex justify-between items-center bg-gray-900 rounded-t-2xl">
                <h3 className="text-lg font-bold text-white flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-purple-400" /> 
                  {geminiMode === 'edit' ? 'Generate / Edit Circuit' : 'Analyze & Explain'}
                </h3>
                <button onClick={() => setShowGeminiModal(false)} className="text-gray-400 hover:text-white"><X className="w-5 h-5"/></button>
              </div>
              
              <div className="flex-1 overflow-y-auto p-6 space-y-4">
                 {geminiResponse ? (
                    <div className="prose prose-invert max-w-none">
                        <div className="bg-gray-800/50 p-4 rounded-xl border border-gray-700 text-gray-200 text-sm leading-relaxed whitespace-pre-wrap">
                            {geminiResponse}
                        </div>
                    </div>
                 ) : (
                    <div className="flex flex-col items-center justify-center py-10 text-gray-500">
                        <div className="w-16 h-16 rounded-full bg-purple-500/10 flex items-center justify-center mb-4">
                            <MessageSquare className="w-8 h-8 text-purple-400/50" />
                        </div>
                        <p>{geminiMode === 'edit' ? 'Describe the quantum circuit you want to create.' : 'Ask a question about your simulation results.'}</p>
                    </div>
                 )}
              </div>

              <div className="p-4 border-t border-gray-800 bg-gray-900 rounded-b-2xl">
                <div className="relative">
                    <input 
                        type="text" 
                        value={geminiInput}
                        onChange={(e) => setGeminiInput(e.target.value)}
                        placeholder={geminiMode === 'edit' ? "e.g., Create a Bell state using H and CX gates..." : "e.g., Why is there destructive interference?"}
                        className="w-full bg-gray-950 border border-gray-700 rounded-xl pl-4 pr-12 py-4 text-sm focus:border-purple-500 focus:ring-1 focus:ring-purple-500 outline-none"
                        onKeyDown={(e) => e.key === 'Enter' && handleGeminiSubmit()}
                    />
                    <button 
                        onClick={handleGeminiSubmit}
                        disabled={isGeminiLoading || !geminiInput.trim()}
                        className="absolute right-2 top-2 bottom-2 aspect-square bg-purple-600 hover:bg-purple-500 rounded-lg flex items-center justify-center text-white transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                        {isGeminiLoading ? <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></div> : <ChevronRight className="w-5 h-5" />}
                    </button>
                </div>
              </div>
            </div>
          </div>
        )}

      </div>
    </div>
  );
};

export default ACQMSimulator;