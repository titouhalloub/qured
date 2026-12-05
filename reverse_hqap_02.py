import torch
import torch.nn as nn
import torch.optim as optim
import math
import re
import numpy as np

# -----------------------------
# QASM parser
# -----------------------------
def parse_qasm(filename):
    gates = []
    nqubits = 0
    with open(filename, 'r') as f:
        for line in f:
            line = line.strip()
            # qreg
            if line.startswith('qreg'):
                m = re.match(r'qreg q\[(\d+)\];', line)
                if m:
                    nqubits = int(m.group(1))
            # rz
            elif line.startswith('rz'):
                m = re.match(r'rz\(([^)]+)\) q\[(\d+)\];', line)
                if m:
                    angle = float(m.group(1))
                    q = int(m.group(2))
                    gates.append(('rz', q, angle))
            # sx
            elif line.startswith('sx'):
                m = re.match(r'sx q\[(\d+)\];', line)
                if m:
                    q = int(m.group(1))
                    gates.append(('sx', q))
            # cz
            elif line.startswith('cz'):
                m = re.match(r'cz q\[(\d+)\],q\[(\d+)\];', line)
                if m:
                    q1 = int(m.group(1))
                    q2 = int(m.group(2))
                    gates.append(('cz', q1, q2))
    return gates, nqubits

# -----------------------------
# Encode gates to feature vector
# -----------------------------
def gate_to_features(gate, nqubits):
    if gate[0] == 'rz':
        angle = gate[2]
        return [math.sin(angle), math.cos(angle)] + [0]*(2*nqubits - 2)
    elif gate[0] == 'sx':
        q = gate[1]
        vec = [0]*(2*nqubits)
        vec[q] = 1.0
        return vec
    elif gate[0] == 'cz':
        q1, q2 = gate[1], gate[2]
        vec = [0]*(2*nqubits)
        vec[q1] = 1.0
        vec[q2] = 1.0
        return vec
    return [0]*(2*nqubits)

# -----------------------------
# Full-gate NN
# -----------------------------
class FullGateNN(nn.Module):
    def __init__(self, input_dim, hidden1=128, hidden2=64, nout=28):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden1),
            nn.ReLU(),
            nn.Linear(hidden1, hidden2),
            nn.ReLU(),
            nn.Linear(hidden2, nout),
            nn.Sigmoid()
        )
    def forward(self, x):
        return self.net(x)

# -----------------------------
# Main training loop
# -----------------------------
def main(qasm_file, target_bitstring=None, epochs=3000, lr=1e-3):
    gates, nqubits = parse_qasm(qasm_file)
    print(f"Parsed {len(gates)} gates on {nqubits} qubits")
    
    # Flatten all gate features
    features = []
    for g in gates:
        features.extend(gate_to_features(g, nqubits))
    X = torch.tensor(features, dtype=torch.float32).unsqueeze(0)  # shape [1, input_dim]
    input_dim = X.shape[1]
    
    # Target
    if target_bitstring:
        y = torch.tensor([[int(b) for b in target_bitstring]], dtype=torch.float32)
    else:
        y = None
    
    # NN
    model = FullGateNN(input_dim, hidden1=256, hidden2=128, nout=nqubits)
    criterion = nn.BCELoss()
    optimizer = optim.Adam(model.parameters(), lr=lr)
    
    # Training
    for epoch in range(epochs):
        optimizer.zero_grad()
        out = model(X)
        if y is not None:
            loss = criterion(out, y)
        else:
            # Self-consistency loss: maximize sum(sigmoid outputs squared) as a proxy
            loss = -torch.sum(out*(1-out))
        loss.backward()
        optimizer.step()
        
        if epoch % 200 == 0:
            print(f"Epoch {epoch}, loss={loss.item():.6f}")
    
    # Prediction
    with torch.no_grad():
        out = model(X)
        pred_bits = ''.join(['1' if b>0.5 else '0' for b in out[0]])
    print("\n== Predicted bitstring ==")
    print(pred_bits)

# -----------------------------
# Run example
# -----------------------------
if __name__ == "__main__":
    import sys
    qasm_file = sys.argv[1]  # e.g., "P2_swift_rise.qasm"
    main(qasm_file, target_bitstring="1100101101100011011000011100", epochs=1500, lr=1e-3)
