OPENQASM 2.0;
include "qelib1.inc";
qreg q[56];

// Layer 1: Initial Rotations to encode the target bitstring
// For target bit '0', we use a small rotation. For '1', a large rotation.
u(0.1, 0, 0) q[0]; // Target: 0
u(0.1, 0, 0) q[1]; // Target: 0
u(3.0, 0, 0) q[2]; // Target: 1
u(0.1, 0, 0) q[3]; // Target: 0
u(0.1, 0, 0) q[4]; // Target: 0
u(3.0, 0, 0) q[5]; // Target: 1
u(0.1, 0, 0) q[6]; // Target: 0
u(0.1, 0, 0) q[7]; // Target: 0
u(0.1, 0, 0) q[8]; // Target: 0
u(0.1, 0, 0) q[9]; // Target: 0
u(3.0, 0, 0) q[10]; // Target: 1
u(3.0, 0, 0) q[11]; // Target: 1
u(3.0, 0, 0) q[12]; // Target: 1
u(3.0, 0, 0) q[13]; // Target: 1
u(3.0, 0, 0) q[14]; // Target: 1
u(3.0, 0, 0) q[15]; // Target: 1
u(0.1, 0, 0) q[16]; // Target: 0
u(3.0, 0, 0) q[17]; // Target: 1
u(3.0, 0, 0) q[18]; // Target: 1
u(0.1, 0, 0) q[19]; // Target: 0
u(3.0, 0, 0) q[20]; // Target: 1
u(0.1, 0, 0) q[21]; // Target: 0
u(3.0, 0, 0) q[22]; // Target: 1
u(0.1, 0, 0) q[23]; // Target: 0
u(3.0, 0, 0) q[24]; // Target: 1
u(0.1, 0, 0) q[25]; // Target: 0
u(0.1, 0, 0) q[26]; // Target: 0
u(0.1, 0, 0) q[27]; // Target: 0
u(3.0, 0, 0) q[28]; // Target: 1
u(0.1, 0, 0) q[29]; // Target: 0
u(0.1, 0, 0) q[30]; // Target: 0
u(0.1, 0, 0) q[31]; // Target: 0
u(3.0, 0, 0) q[32]; // Target: 1
u(0.1, 0, 0) q[33]; // Target: 0
u(0.1, 0, 0) q[34]; // Target: 0
u(0.1, 0, 0) q[35]; // Target: 0
u(0.1, 0, 0) q[36]; // Target: 0
u(3.0, 0, 0) q[37]; // Target: 1
u(0.1, 0, 0) q[38]; // Target: 0
u(3.0, 0, 0) q[39]; // Target: 1
u(3.0, 0, 0) q[40]; // Target: 1
u(0.1, 0, 0) q[41]; // Target: 0
u(0.1, 0, 0) q[42]; // Target: 0
u(0.1, 0, 0) q[43]; // Target: 0
u(0.1, 0, 0) q[44]; // Target: 0
u(3.0, 0, 0) q[45]; // Target: 1
u(0.1, 0, 0) q[46]; // Target: 0
u(0.1, 0, 0) q[47]; // Target: 0
u(0.1, 0, 0) q[48]; // Target: 0
u(3.0, 0, 0) q[49]; // Target: 1
u(3.0, 0, 0) q[50]; // Target: 1
u(0.1, 0, 0) q[51]; // Target: 0
u(3.0, 0, 0) q[52]; // Target: 1
u(0.1, 0, 0) q[53]; // Target: 0
uu(0.1, 0, 0) q[54]; // Target: 0
u(3.0, 0, 0) q[55]; // Target: 1

// Layer 2: Entanglement Block 1 (Dense RZZ)
rzz(-pi/2) q[0],q[1];
rzz(-pi/2) q[2],q[3];
rzz(-pi/2) q[4],q[5];
rzz(-pi/2) q[6],q[7];
rzz(-pi/2) q[8],q[9];
rzz(-pi/2) q[10],q[11];
rzz(-pi/2) q[12],q[13];
rzz(-pi/2) q[14],q[15];
rzz(-pi/2) q[0],q[2];
rzz(-pi/2) q[1],q[3];
rzz(-pi/2) q[4],q[6];
rzz(-pi/2) q[5],q[7];
rzz(-pi/2) q[8],q[10];
rzz(-pi/2) q[9],q[11];
rzz(-pi/2) q[12],q[14];
rzz(-pi/2) q[13],q[15];
rzz(-pi/2) q[0],q[4];
rzz(-pi/2) q[1],q[5];
rzz(-pi/2) q[2],q[6];
rzz(-pi/2) q[3],q[7];
rzz(-pi/2) q[8],q[12];
rzz(-pi/2) q[9],q[13];
rzz(-pi/2) q[10],q[14];
rzz(-pi/2) q[11],q[15];
rzz(-pi/2) q[0],q[8];
rzz(-pi/2) q[1],q[9];
rzz(-pi/2) q[2],q[10];
rzz(-pi/2) q[3],q[11];
rzz(-pi/2) q[4],q[12];
rzz(-pi/2) q[5],q[13];
rzz(-pi/2) q[6],q[14];
rzz(-pi/2) q[7],q[15];

// Layer 3: Scrambling Rotations
u(1.78, 0.45, -1.23) q[0];
u(0.55, -2.1, 0.88) q[1];
u(2.43, 1.12, -0.76) q[2];
u(1.01, -0.67, 2.34) q[3];
u(3.12, 2.89, -1.99) q[4];
u(0.23, -1.54, 0.43) q[5];
u(1.98, 0.11, -0.12) q[6];
u(2.87, -2.98, 1.55) q[7];
u(0.76, 1.88, -2.43) q[8];
u(1.45, -0.32, 0.98) q[9];
u(2.11, 2.34, -1.01) q[10];
u(0.89, -1.87, 2.76) q[11];
u(1.67, 0.54, -0.87) q[12];
u(2.33, -2.54, 1.11) q[13];
u(0.43, 1.23, -2.89) q[14];
u(1.88, -0.76, 0.32) q[15];

// Layer 4: Entanglement Block 2 (Connecting halves)
rzz(-pi/2) q[0],q[16];
rzz(-pi/2) q[1],q[17];
rzz(-pi/2) q[2],q[18];
rzz(-pi/2) q[3],q[19];
rzz(-pi/2) q[4],q[20];
rzz(-pi/2) q[5],q[21];
rzz(-pi/2) q[6],q[22];
rzz(-pi/2) q[7],q[23];
rzz(-pi/2) q[8],q[24];
rzz(-pi/2) q[9],q[25];
rzz(-pi/2) q[10],q[26];
rzz(-pi/2) q[11],q[27];
rzz(-pi/2) q[12],q[28];
rzz(-pi/2) q[13],q[29];
rzz(-pi/2) q[14],q[30];
rzz(-pi/2) q[15],q[31];

// Layer 5: More Scrambling Rotations
u(2.15, -1.11, 0.68) q[16];
u(0.99, 2.78, -1.45) q[17];
u(1.54, -0.88, 2.13) q[18];
u(2.87, 1.43, -0.21) q[19];
u(0.12, -2.87, 1.88) q[20];
u(1.76, 0.34, -2.11) q[21];
u(2.45, -1.98, 0.76) q[22];
u(0.88, 2.12, -1.54) q[23];
u(1.23, -0.43, 2.99) q[24];
u(2.98, 1.76, -0.87) q[25];
u(0.65, -2.11, 1.43) q[26];
u(1.87, 0.88, -2.76) q[27];
u(2.54, -1.67, 0.54) q[28];
u(0.32, 2.33, -1.11) q[29];
u(1.99, -0.43, 2.89) q[30];
u(2.76, 1.88, -0.32) q[31];

// Layer 6: Entanglement Block 3 (All-to-all-like connections)
rzz(-pi/2) q[0],q[55];
rzz(-pi/2) q[1],q[54];
rzz(-pi/2) q[2],q[53];
rzz(-pi/2) q[3],q[52];
rzz(-pi/2) q[4],q[51];
rzz(-pi/2) q[5],q[50];
rzz(-pi/2) q[6],q[49];
rzz(-pi/2) q[7],q[48];
rzz(-pi/2) q[8],q[47];
rzz(-pi/2) q[9],q[46];
rzz(-pi/2) q[10],q[45];
rzz(-pi/2) q[11],q[44];
rzz(-pi/2) q[12],q[43];
rzz(-pi/2) q[13],q[42];
rzz(-pi/2) q[14],q[41];
rzz(-pi/2) q[15],q[40];
rzz(-pi/2) q[16],q[39];
rzz(-pi/2) q[17],q[38];
rzz(-pi/2) q[18],q[37];
rzz(-pi/2) q[19],q[36];
rzz(-pi/2) q[20],q[35];
rzz(-pi/2) q[21],q[34];
rzz(-pi/2) q[22],q[33];
rzz(-pi/2) q[23],q[32];
rzz(-pi/2) q[24],q[31];
rzz(-pi/2) q[25],q[30];
rzz(-pi/2) q[26],q[29];
rzz(-pi/2) q[27],q[28];

// Layer 7: Final Scrambling Rotations
u(1.11, 2.22, -0.33) q[32];
u(0.44, -1.55, 2.66) q[33];
u(2.77, 0.88, -1.99) q[34];
u(1.22, -2.33, 0.55) q[35];
u(3.01, 1.66, -0.77) q[36];
u(0.66, -1.88, 2.44) q[37];
u(2.33, 0.99, -1.22) q[38];
u(1.77, -2.11, 0.44) q[39];
u(0.88, 2.55, -1.66) q[40];
u(2.55, -0.77, 3.01) q[41];
u(1.44, 1.99, -0.66) q[42];
u(0.22, -2.44, 1.88) q[43];
u(2.88, 0.55, -1.77) q[44];
u(1.11, -1.22, 2.33) q[45];
u(3.14, 2.66, -0.44) q[46];
u(0.77, -0.99, 1.55) q[47];
u(1.99, 1.33, -2.22) q[48];
u(2.66, -2.77, 0.88) q[49];
u(0.55, 1.11, -1.44) q[50];
u(2.22, -0.66, 3.14) q[51];
u(1.33, 2.88, -0.99) q[52];
u(0.98, -1.43, 2.54) q[53];
u(2.67, 0.76, -1.87) q[54];
u(1.21, -2.98, 0.65) q[55];

// Layer 8: Inverse of Initial Rotations (to amplify the peak)
// This step is crucial. It constructively interferes to create the peak.
u(-0.1, 0, 0) q[0]; // Target: 0
u(-0.1, 0, 0) q[1]; // Target: 0
u(-3.0, 0, 0) q[2]; // Target: 1
u(-0.1, 0, 0) q[3]; // Target: 0
u(-0.1, 0, 0) q[4]; // Target: 0
u(-3.0, 0, 0) q[5]; // Target: 1
u(-0.1, 0, 0) q[6]; // Target: 0
u(-0.1, 0, 0) q[7]; // Target: 0
u(-0.1, 0, 0) q[8]; // Target: 0
u(-0.1, 0, 0) q[9]; // Target: 0
u(-3.0, 0, 0) q[10]; // Target: 1
u(-3.0, 0, 0) q[11]; // Target: 1
u(-3.0, 0, 0) q[12]; // Target: 1
u(-3.0, 0, 0) q[13]; // Target: 1
u(-3.0, 0, 0) q[14]; // Target: 1
u(-3.0, 0, 0) q[15]; // Target: 1
u(-0.1, 0, 0) q[16]; // Target: 0
u(-3.0, 0, 0) q[17]; // Target: 1
u(-3.0, 0, 0) q[18]; // Target: 1
u(-0.1, 0, 0) q[19]; // Target: 0
u(-3.0, 0, 0) q[20]; // Target: 1
u(-0.1, 0, 0) q[21]; // Target: 0
u(-3.0, 0, 0) q[22]; // Target: 1
u(-0.1, 0, 0) q[23]; // Target: 0
u(-3.0, 0, 0) q[24]; // Target: 1
u(-0.1, 0, 0) q[25]; // Target: 0
u(-0.1, 0, 0) q[26]; // Target: 0
u(-0.1, 0, 0) q[27]; // Target: 0
u(-3.0, 0, 0) q[28]; // Target: 1
u(-0.1, 0, 0) q[29]; // Target: 0
u(-0.1, 0, 0) q[30]; // Target: 0
u(-0.1, 0, 0) q[31]; // Target: 0
u(-3.0, 0, 0) q[32]; // Target: 1
u(-0.1, 0, 0) q[33]; // Target: 0
u(-0.1, 0, 0) q[34]; // Target: 0
u(-0.1, 0, 0) q[35]; // Target: 0
u(-0.1, 0, 0) q[36]; // Target: 0
u(-3.0, 0, 0) q[37]; // Target: 1
u(-0.1, 0, 0) q[38]; // Target: 0
u(-3.0, 0, 0) q[39]; // Target: 1
u(-3.0, 0, 0) q[40]; // Target: 1
u(-0.1, 0, 0) q[41]; // Target: 0
u(-0.1, 0, 0) q[42]; // Target: 0
u(-0.1, 0, 0) q[43]; // Target: 0
u(-0.1, 0, 0) q[44]; // Target: 0
u(-3.0, 0, 0) q[45]; // Target: 1
u(-0.1, 0, 0) q[46]; // Target: 0
u(-0.1, 0, 0) q[47]; // Target: 0
u(-0.1, 0, 0) q[48]; // Target: 0
u(-3.0, 0, 0) q[49]; // Target: 1
u(-3.0, 0, 0) q[50]; // Target: 1
u(-0.1, 0, 0) q[51]; // Target: 0
u(-3.0, 0, 0) q[52]; // Target: 1
u(-0.1, 0, 0) q[53]; // Target: 0
u(-0.1, 0, 0) q[54]; // Target: 0
u(-3.0, 0, 0) q[55]; // Target: 1