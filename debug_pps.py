"""Debug PPS path evolution for first 10 gates of P2."""
import sft_core as sft

with open('P9/P2_swift_rise.qasm', 'r', encoding='utf-8') as f:
    p2_qasm = f.read()

# Monkey-patch to debug
import sft_core.hybrid_engine as he
orig_run = he.PPSScout.run

def debug_run(self, observable, circuit):
    paths = [he.PauliPath { pauli: p.clone(), coeff: c, phase: 0 } for (c, p) in observable.terms]
    print(f"Initial paths: {len(paths)}")
    for (i, gate) in circuit[:10].iter().rev().enumerate():  # Only first 10 gates
        next_paths = []
        for path in paths:
            branched = self.apply_gate_to_path(path, gate)
            next_paths.extend(branched)
        paths = self.combine_and_truncate(next_paths)
        print(f"Gate {i}: {len(paths)} paths, top: {paths[0].coeff:.4f} * {paths[0].pauli}")
    return self.generate_report(paths)

he.PPSScout.run = debug_run

result = sft.run_hybrid_simulation(p2_qasm, 'FIND_BITSTRING')
print(f"Result: {result}")