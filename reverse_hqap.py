import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
import re

# --------------------------
# 1. QASM Parser (simplified)
# --------------------------
def parse_qasm(qasm_file):
    """
    Parse QASM file to extract gate info (U gates + RZZ gates)
    Returns: gates = list of dicts, n_qubits
    """
    gates = []
    n_qubits = 0
    with open(qasm_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line.startswith('qreg'):
                m = re.search(r'qreg q\[(\d+)\];', line)
                if m:
                    n_qubits = int(m.group(1))
            elif line.startswith('u') or line.startswith('rz') or line.startswith('rzz'):
                gates.append(line)
    return gates, n_qubits

# --------------------------
# 2. Convert gates to feature vector
# --------------------------
def gates_to_features(gates, n_qubits):
    """
    Convert gate sequence into a fixed-length feature vector
    Example: each qubit gets one-hot per gate
    """
    features = []
    for gate in gates:
        vec = np.zeros(n_qubits)
        qubits = re.findall(r'q\[(\d+)\]', gate)
        for q in qubits:
            vec[int(q)] = 1
        features.append(vec)
    return np.concatenate(features)  # flatten

# --------------------------
# 3. Dataset (partial bits allowed)
# --------------------------
dataset = [
    ("11110000001111010100000111111000111110001100010000011111", 28),
    ("11010000001101010100000111111000111110001100010000011111", 28),
    ("10100000011001011100000101111000101010001100010000000110", 28),
    ("11110000001101010100000111111100111110001100010000011111", 28),
    ("10100000000000000100000000111100000000100000000000000101", 27),
    ("01100101101110011010100101110011010100010110110110010101", 33),
    ("11001101001001010111111000010110000011001011010110011010", 33),
    ("00111110110110101010100001011000001100101101011001101010", 37),
    ("01110110011110100010100001111000111100101111011101101110", 38),
]

# Convert dataset to tensors
def process_dataset(dataset):
    X_list = []
    Y_list = []
    mask_list = []
    for bitstr, n_known in dataset:
        Y = torch.tensor([int(b) for b in bitstr], dtype=torch.float32)
        mask = torch.zeros_like(Y)
        mask[:n_known] = 1.0  # first n_known bits are valid
        X_list.append(None)  # placeholder, will fill per QASM later
        Y_list.append(Y)
        mask_list.append(mask)
    return X_list, Y_list, mask_list

# --------------------------
# 4. Neural Network
# --------------------------
class HQAPNet(nn.Module):
    def __init__(self, input_dim, output_dim):
        super().__init__()
        self.fc1 = nn.Linear(input_dim, 256)
        self.fc2 = nn.Linear(256, 128)
        self.fc3 = nn.Linear(128, output_dim)
    
    def forward(self, x):
        x = F.relu(self.fc1(x))
        x = F.relu(self.fc2(x))
        x = torch.sigmoid(self.fc3(x))
        return x

# --------------------------
# 5. Training Loop
# --------------------------
def train_model(model, X_vecs, Y_list, mask_list, epochs=2000, lr=1e-3):
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    criterion = nn.BCELoss(reduction='none')  # we apply mask manually

    for epoch in range(epochs):
        total_loss = 0
        for i in range(len(Y_list)):
            X_vec = X_vecs[i]
            Y = Y_list[i]
            mask = mask_list[i]
            optimizer.zero_grad()
            out = model(X_vec)
            loss = criterion(out, Y)
            masked_loss = (loss * mask).sum() / mask.sum()  # only known bits
            masked_loss.backward()
            optimizer.step()
            total_loss += masked_loss.item()
        if epoch % 200 == 0:
            print(f"Epoch {epoch}, avg_loss={total_loss/len(Y_list):.6f}")
    return model

# --------------------------
# 6. Main
# --------------------------
def main():
    import sys
    qasm_file = sys.argv[1]
    gates, n_qubits = parse_qasm(qasm_file)
    X_vec = torch.tensor(gates_to_features(gates, n_qubits), dtype=torch.float32)
    
    X_list, Y_list, mask_list = process_dataset(dataset)
    # Fill X_vec for each dataset sample
    for i in range(len(X_list)):
        X_list[i] = X_vec

    model = HQAPNet(input_dim=X_vec.shape[0], output_dim=n_qubits)
    model = train_model(model, X_list, Y_list, mask_list, epochs=2000, lr=1e-3)

    # Predict all dataset bitstrings
    print("\n== Predicted bitstrings ==")
    for i, (Y, mask) in enumerate(zip(Y_list, mask_list)):
        pred = model(X_vec).detach().numpy()
        pred_bits = ''.join(['1' if p>0.5 else '0' for p in pred])
        print(f"Sample {i+1}: {pred_bits}  (match {mask.sum().item()}/{n_qubits} bits)")

if __name__ == "__main__":
    main()
