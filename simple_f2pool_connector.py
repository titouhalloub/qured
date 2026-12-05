"""
Simple F2Pool connector for SFT quantum mining integration
Streamlined version focused on core mining.submit functionality
"""

import json
import socket
import time

class F2PoolConnector:
    def __init__(self, username, worker_name, sock):
        self.username = username      # Example: 'yourf2poolusername'
        self.worker_name = worker_name  # Example: 'worker1'
        self.sock = sock              # Active socket connected to F2Pool
        self.job_id = None            # To be updated from mining.notify
        self.extranonce2 = "00000001" # You can increment this per job
        self.difficulty = 1           # Received from set_difficulty
        self.rpc_id = 10              # Keep incrementing for each request

    def send_submit(self, job_id, nonce, ntime, sft_hash=None):
        """Send mining.submit with custom nonce and hash from SFT engine."""
        self.rpc_id += 1
        worker_fullname = f"{self.username}.{self.worker_name}"

        # Standard Stratum mining.submit format (without optional sft_hash)
        submit_payload = {
            "id": self.rpc_id,
            "method": "mining.submit",
            "params": [
                worker_fullname,     # worker
                job_id,              # job_id from mining.notify
                self.extranonce2,    # usually fixed or incremented per job
                ntime,               # time (usually 4-byte hex)
                nonce,               # SFT engine computed nonce
            ]
        }

        # Add SFT hash if provided (for pools that support custom validation)
        if sft_hash:
            submit_payload["params"].append(sft_hash)

        message = json.dumps(submit_payload) + "\n"
        try:
            self.sock.sendall(message.encode())
            print(f"[SFT-F2POOL] Sent mining.submit for job {job_id}: {message.strip()}")
            return True
        except socket.error as e:
            print(f"[SFT-F2POOL] Submit failed: {e}")
            return False

    def update_job(self, job_id, difficulty=None):
        """Update current job parameters from mining.notify"""
        self.job_id = job_id
        if difficulty:
            self.difficulty = difficulty
        print(f"[SFT-F2POOL] Job updated: {job_id}, difficulty: {self.difficulty}")

    def increment_extranonce2(self):
        """Increment extranonce2 for next submission"""
        current = int(self.extranonce2, 16)
        self.extranonce2 = f"{current + 1:08x}"
        return self.extranonce2

# Global simple connector instance
simple_f2pool_connector = F2PoolConnector("mining_user", "worker1", None)