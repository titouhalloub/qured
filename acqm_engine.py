import math
import cmath
import re
import json


class OptimizedPeakedCircuitSimulator:
    def __init__(self, n_qubits, max_paths=10000000, prune_threshold=1e-18):
        self.n_qubits = n_qubits
        self.max_paths = max_paths
        self.prune_threshold = prune_threshold
        self.reset()

    def reset(self):
        self.paths = {}
        initial_config = '0' * self.n_qubits
        self.paths[initial_config] = {
            'amplitude': complex(1, 0),
            'weight': 1.0,
            'sum_of_magnitudes': 1.0,
            'path_count': 1
        }
        self.interference_count = 0
        self.constructive_count = 0
        self.destructive_count = 0
        self.gate_count = 0
        self.prune_count = 0
        self.max_paths_reached = 1
        self.peak_bitstring = None
        self.peak_probability = 0

    def run_diagnostic(self, gates, target_bitstring):
        diag_paths = {'0' * self.n_qubits: [complex(1, 0)]}
        MAX_DIAG_PATHS = 50000

        for gate in gates:
            new_diag_paths = {}

            def add_to_diag(cfg, amp):
                if cfg != target_bitstring and abs(amp)**2 < 1e-15:
                    return
                
                if cfg not in new_diag_paths:
                    new_diag_paths[cfg] = []
                
                lst = new_diag_paths[cfg]
                
                if cfg == target_bitstring:
                    if len(lst) < MAX_DIAG_PATHS:
                        lst.append(amp)
                    else:
                        lst[MAX_DIAG_PATHS - 1] += amp
                else:
                    if not lst:
                        lst.append(amp)
                    else:
                        lst[0] += amp

            for config, amps in diag_paths.items():
                for amplitude in amps:
                    if gate['type'] == 'u':
                        theta, phi, lam = gate['params']
                        qubit = gate['qubits'][0]
                        cos_theta_2 = math.cos(theta / 2)
                        sin_theta_2 = math.sin(theta / 2)
                        
                        exp_lambda = cmath.rect(1, lam)
                        exp_phi = cmath.rect(1, phi)
                        exp_phi_plus_lambda = exp_phi * exp_lambda
                        neg_exp_lambda = exp_lambda * -1

                        current_val = int(config[qubit])
                        if current_val == 0:
                            amp0 = amplitude * cos_theta_2
                            amp1 = amplitude * sin_theta_2 * neg_exp_lambda
                            add_to_diag(config, amp0)
                            config1 = config[:qubit] + '1' + config[qubit+1:]
                            add_to_diag(config1, amp1)
                        else:
                            amp0 = amplitude * sin_theta_2 * exp_phi
                            amp1 = amplitude * cos_theta_2 * exp_phi_plus_lambda
                            config0 = config[:qubit] + '0' + config[qubit+1:]
                            add_to_diag(config0, amp0)
                            add_to_diag(config, amp1)

                    elif gate['type'] == 'rzz':
                        theta = gate['params'][0]
                        q1, q2 = gate['qubits']
                        v1 = int(config[q1])
                        v2 = int(config[q2])
                        phase = -theta / 2 if v1 == v2 else theta / 2
                        add_to_diag(config, amplitude * cmath.rect(1, phase))
            
            diag_paths = new_diag_paths

        return diag_paths.get(target_bitstring, [])

    def get_deterministic_phase(self, gates, bitstring):
        phase = 0
        for gate in gates:
            if gate['type'] == 'rzz':
                theta = gate['params'][0]
                q1, q2 = gate['qubits']
                v1 = int(bitstring[q1])
                v2 = int(bitstring[q2])
                phase += -theta / 2 if v1 == v2 else theta / 2
        return phase

    def run_headless(self, gates, target_bitstring):
        self.paths = {}
        initial_config = '0' * self.n_qubits
        self.paths[initial_config] = {'amplitude': complex(1, 0), 'weight': 1.0, 'sum_of_magnitudes': 1.0, 'path_count': 1}
        self.gate_count = 0

        for gate in gates:
            if gate['type'] == 'u':
                self.apply_ugate(gate['params'][0], gate['params'][1], gate['params'][2], gate['qubits'][0])
            elif gate['type'] == 'rzz':
                self.apply_rzz_gate(gate['params'][0], gate['qubits'][0], gate['qubits'][1])
        
        final_state = self.paths.get(target_bitstring)
        return final_state['weight'] if final_state else 0.0

    def get_amplitude_headless(self, gates, target_bitstring):
        """A variation of run_headless that returns the final complex amplitude."""
        self.run_headless(gates, target_bitstring) # This populates self.paths
        final_state = self.paths.get(target_bitstring)
        return final_state['amplitude'] if final_state else complex(0, 0)

    def apply_ugate(self, theta, phi, lam, qubit):
        new_paths = {}
        cos_theta_2 = math.cos(theta / 2)
        sin_theta_2 = math.sin(theta / 2)

        exp_lambda = cmath.rect(1, lam)
        exp_phi = cmath.rect(1, phi)
        exp_phi_plus_lambda = exp_phi * exp_lambda
        neg_exp_lambda = exp_lambda * -1

        for config, current_state in self.paths.items():
            current_val = int(config[qubit])
            amplitude = current_state['amplitude']
            sum_of_magnitudes = current_state['sum_of_magnitudes']
            path_count = current_state['path_count']

            if current_val == 0:
                amp0 = amplitude * cos_theta_2
                amp1 = amplitude * sin_theta_2 * neg_exp_lambda
                self.add_to_path(new_paths, config, amp0, sum_of_magnitudes * abs(cos_theta_2), path_count)
                config1 = config[:qubit] + '1' + config[qubit+1:]
                self.add_to_path(new_paths, config1, amp1, sum_of_magnitudes * abs(sin_theta_2), path_count)
            else:
                amp0 = amplitude * sin_theta_2 * exp_phi
                amp1 = amplitude * cos_theta_2 * exp_phi_plus_lambda
                config0 = config[:qubit] + '0' + config[qubit+1:]
                self.add_to_path(new_paths, config0, amp0, sum_of_magnitudes * abs(sin_theta_2), path_count)
                self.add_to_path(new_paths, config, amp1, sum_of_magnitudes * abs(cos_theta_2), path_count)
        
        self.paths = new_paths
        self.gate_count += 1
        self.max_paths_reached = max(self.max_paths_reached, len(self.paths))
        if len(self.paths) > self.max_paths * 1.5:
            self.prune_if_needed()

    def add_to_path(self, path_map, config, amp, sum_mag, parent_path_count):
        weight = abs(amp)**2
        if weight < self.prune_threshold and config not in path_map:
            return

        if config in path_map:
            existing = path_map[config]
            old_magnitude = abs(existing['amplitude'])
            new_amp = existing['amplitude'] + amp
            new_magnitude = abs(new_amp)
            amp_mag = abs(amp)

            if new_magnitude > old_magnitude + amp_mag * 0.01:
                self.constructive_count += 1
            elif new_magnitude < abs(old_magnitude - amp_mag) + 1e-6:
                self.destructive_count += 1
            self.interference_count += 1

            existing['amplitude'] = new_amp
            existing['weight'] = abs(new_amp)**2
            existing['sum_of_magnitudes'] += sum_mag
            existing['path_count'] += parent_path_count
        else:
            path_map[config] = {'amplitude': amp, 'weight': weight, 'sum_of_magnitudes': sum_mag, 'path_count': parent_path_count}

    def apply_rzz_gate(self, theta, qubit1, qubit2):
        phase_same = cmath.rect(1, -theta / 2)
        phase_diff = cmath.rect(1, theta / 2)

        for config, current_state in self.paths.items():
            v1 = int(config[qubit1])
            v2 = int(config[qubit2])
            phase_factor = phase_same if v1 == v2 else phase_diff
            new_amplitude = current_state['amplitude'] * phase_factor
            current_state['amplitude'] = new_amplitude
            current_state['weight'] = abs(new_amplitude)**2
        self.gate_count += 1

    def prune_if_needed(self):
        if len(self.paths) <= self.max_paths:
            return

        path_items = list(self.paths.items())
        path_items.sort(key=lambda item: item[1]['weight'], reverse=True)
        
        self.paths = dict(path_items[:self.max_paths])
        self.prune_count += 1
        self.renormalize()

    def renormalize(self):
        total_weight = sum(p['weight'] for p in self.paths.values())
        if total_weight > 0:
            norm_factor = 1 / math.sqrt(total_weight)
            for path in self.paths.values():
                path['amplitude'] *= norm_factor

    def get_stats(self):
        weights = [s['weight'] for s in self.paths.values()]
        total_weight = sum(weights)
        avg_weight = total_weight / len(weights) if weights else 0
        random_prob = 1 / (2**self.n_qubits)
        significant_configs = sum(1 for w in weights if w > random_prob * 10)
        mem_kb = (len(self.paths) * (self.n_qubits + 64)) / 1024

        return {
            'active_paths': len(self.paths),
            'max_paths': self.max_paths_reached,
            'memory_used': f"{mem_kb:.2f} KB",
            'pruning_events': self.prune_count,
            'avg_path_weight': avg_weight,
            'gates_processed': self.gate_count,
            'significant_configs': significant_configs,
            'interference_events': self.interference_count,
            'constructive_interference': self.constructive_count,
            'destructive_interference': self.destructive_count,
            'interference_ratio': self.constructive_count / self.interference_count if self.interference_count > 0 else 0
        }

    def get_top_paths(self, n=10):
        path_items = [{'config': k, **v} for k, v in self.paths.items()]
        
        sorted_paths = sorted(path_items, key=lambda p: p['weight'], reverse=True)
        
        top_n = sorted_paths[:n]

        return [
            {
                'rank': i + 1,
                'config': item['config'],
                'probability': item['weight'], # Use the key 'probability' and send the raw number
                'weight': f"{item['weight']:.4e}", # Keep 'weight' for other displays if needed
                'percentage': f"{(item['weight'] * 100):.6f}",
                'magnitude': f"{abs(item['amplitude']):.6f}",
                'phase': f"{cmath.phase(item['amplitude']):.4f}",
                'coherence': f"{(abs(item['amplitude']) / item['sum_of_magnitudes'] if item['sum_of_magnitudes'] > 0 else 0):.4f}",
                'path_count': item['path_count'],
                'bitstring': item['config'] # Add bitstring key for consistency
            } for i, item in enumerate(top_n)
        ]

def parse_qasm(qasm_code):
    lines = qasm_code.split('\n')
    gates = []
    n_qubits = 0

    def parse_simple(expr):
        if not expr: return 0
        expr = expr.strip().lower().replace('pi', str(math.pi))
        try:
            return eval(expr, {"__builtins__": None}, {"pi": math.pi})
        except:
            return 0

    for i, line in enumerate(lines):
        line = line.strip()
        if not line or line.startswith(('//', '#', 'OPENQASM', 'include', 'creg', 'barrier', 'measure')):
            continue

        if 'qreg q[' in line:
            match = re.search(r'q\[(\d+)\]', line)
            if match:
                n_qubits = int(match.group(1))
            continue

        line = line.replace(';', '').strip()
        if not line: continue

        u_match = re.match(r'u\s*\(([^)]+)\)\s*q\s*\[(\d+)\]', line, re.IGNORECASE)
        if u_match:
            params_str, qubit_str = u_match.groups()
            params = [parse_simple(p) for p in params_str.split(',')]
            if len(params) == 3:
                gates.append({'type': 'u', 'params': params, 'qubits': [int(qubit_str)], 'line': i + 1})
            continue

        rzz_match = re.match(r'rzz\s*\(([^)]+)\)\s*q\s*\[(\d+)\]\s*,\s*q\s*\[(\d+)\]', line, re.IGNORECASE)
        if rzz_match:
            angle_str, q1_str, q2_str = rzz_match.groups()
            angle = parse_simple(angle_str)
            gates.append({'type': 'rzz', 'params': [angle], 'qubits': [int(q1_str), int(q2_str)], 'line': i + 1})

    return {'gates': gates, 'n_qubits': n_qubits}