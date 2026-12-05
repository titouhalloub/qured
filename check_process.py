"""Check if the P2 simulation process is still running and its memory usage."""
import subprocess

result = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq python.exe', '/FO', 'CSV'], capture_output=True, text=True)
print(result.stdout)