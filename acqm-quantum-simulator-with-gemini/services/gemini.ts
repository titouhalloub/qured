import { GoogleGenAI } from "@google/genai";

const ai = new GoogleGenAI({ apiKey: process.env.API_KEY });

export interface GeminiResponse {
  text: string;
  error?: string;
}

/**
 * edits or generates a QASM circuit based on user instruction.
 * Uses gemini-3-pro-preview for complex coding tasks.
 */
export const generateOrEditCircuit = async (
  currentCircuit: string,
  instruction: string
): Promise<string> => {
  try {
    const prompt = `
    You are an expert Quantum Computing Engineer and QASM 2.0 specialist.
    
    Current Circuit (may be empty):
    ${currentCircuit}
    
    User Instruction:
    ${instruction}
    
    Task:
    Generate or modify the OpenQASM 2.0 code based strictly on the user instruction.
    - If the user asks to create a specific state (e.g., Bell state, GHZ), generate the complete QASM.
    - If modifying, preserve existing logic unless told otherwise.
    - Ensure valid QASM 2.0 syntax.
    - return ONLY the QASM code. Do not wrap in markdown code blocks. Do not add explanations.
    `;

    const response = await ai.models.generateContent({
      model: 'gemini-3-pro-preview',
      contents: prompt,
    });

    // Strip markdown code blocks if the model adds them despite instructions
    let code = response.text.trim();
    if (code.startsWith('```qasm')) {
      code = code.replace(/^```qasm/, '').replace(/```$/, '');
    } else if (code.startsWith('```')) {
      code = code.replace(/^```/, '').replace(/```$/, '');
    }
    
    return code.trim();
  } catch (error) {
    console.error("Gemini Edit Error:", error);
    throw new Error("Failed to edit circuit. Please try again.");
  }
};

/**
 * Analyzes the circuit or results.
 * Uses gemini-2.5-flash for speed.
 */
export const analyzeCircuitOrResults = async (
  context: string,
  question: string
): Promise<string> => {
  try {
    const prompt = `
    You are a Quantum Computing Professor.
    
    Context (Circuit Code or Simulation Results):
    ${context}
    
    User Question/Request:
    ${question}
    
    Provide a concise, insightful explanation. Focus on quantum interference, gate logic, and probability amplitudes.
    `;

    const response = await ai.models.generateContent({
      model: 'gemini-2.5-flash',
      contents: prompt,
    });

    return response.text;
  } catch (error) {
    console.error("Gemini Analysis Error:", error);
    return "Error retrieving analysis from Gemini.";
  }
};