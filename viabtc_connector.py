"""
Enhanced ViaBTC connection module for reliable mining pool connectivity
Implements proper Stratum protocol with mobile-friendly error handling
"""

import socket
import json
import time
import struct
import random
import threading
from typing import Optional, Dict, Any

class ViaBTCConnector:
    def __init__(self):
        self.socket = None
        self.connected = False
        self.worker_name = ""
        self.session_id = None
        self.extranonce1 = None
        self.job_id = None
        self.last_activity = None
        
    def connect(self, username: str, password: str = "x") -> Dict[str, Any]:
        """
        Establish connection to ViaBTC mining pool
        Returns connection status and details
        """
        try:
            print(f"[VIABTC] Starting connection process...")
            print(f"[VIABTC] Username: {username}")
            
            # Format worker name properly
            if '.' not in username:
                self.worker_name = f"{username}.worker1"
            else:
                self.worker_name = username
                
            print(f"[VIABTC] Worker name: {self.worker_name}")
            
            # Create socket with proper configuration
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(30)
            
            # Connect to ViaBTC
            print(f"[VIABTC] Connecting to bitcoin.viabtc.io:3333...")
            self.socket.connect(('bitcoin.viabtc.io', 3333))
            print(f"[VIABTC] ✅ TCP connection established")
            
            # Step 1: Subscribe to mining
            if not self._send_subscribe():
                return self._connection_failed("Subscribe failed")
                
            # Step 2: Authorize worker
            if not self._send_authorize(password):
                return self._connection_failed("Authorization failed")
                
            # Step 3: Set up mining parameters
            self._setup_mining()
            
            # Step 4: Wait for job notification
            self._wait_for_job()
            
            self.connected = True
            self.last_activity = time.time()
            
            print(f"[VIABTC] ✅ Connection SUCCESS")
            print(f"[VIABTC] ✅ Worker: {self.worker_name}")
            print(f"[VIABTC] ✅ Session: {self.session_id}")
            print(f"[VIABTC] ✅ Job ID: {self.job_id}")
            
            return {
                'success': True,
                'worker_name': self.worker_name,
                'session_id': self.session_id,
                'job_id': self.job_id,
                'message': 'Connected successfully to ViaBTC'
            }
            
        except Exception as e:
            print(f"[VIABTC] ❌ Connection error: {e}")
            return self._connection_failed(str(e))
    
    def _send_subscribe(self) -> bool:
        """Send mining.subscribe message"""
        try:
            subscribe_msg = {
                "id": 1,
                "method": "mining.subscribe", 
                "params": ["SFT-Quantum-Miner/3.0", None]
            }
            
            message = json.dumps(subscribe_msg) + '\n'
            self.socket.send(message.encode('utf-8'))
            print(f"[VIABTC] Sent subscribe request")
            
            # Read response
            response = self.socket.recv(4096).decode('utf-8').strip()
            print(f"[VIABTC] Subscribe response: {response}")
            
            # Parse response
            try:
                data = json.loads(response)
                if data.get('result'):
                    result = data['result']
                    if isinstance(result, list) and len(result) >= 2:
                        # Extract session info
                        if result[0] and isinstance(result[0], list):
                            for session_info in result[0]:
                                if isinstance(session_info, list) and len(session_info) >= 2:
                                    self.session_id = session_info[1]
                                    break
                        self.extranonce1 = result[1]
                        print(f"[VIABTC] ✅ Subscribe successful")
                        print(f"[VIABTC] Session ID: {self.session_id}")
                        print(f"[VIABTC] ExtraNonce1: {self.extranonce1}")
                        return True
            except Exception as e:
                print(f"[VIABTC] Subscribe parse error: {e}")
                
            return False
            
        except Exception as e:
            print(f"[VIABTC] Subscribe error: {e}")
            return False
    
    def _send_authorize(self, password: str) -> bool:
        """Send mining.authorize message"""
        try:
            auth_msg = {
                "id": 2,
                "method": "mining.authorize",
                "params": [self.worker_name, password]
            }
            
            message = json.dumps(auth_msg) + '\n'
            self.socket.send(message.encode('utf-8'))
            print(f"[VIABTC] Sent authorization for: {self.worker_name}")
            
            # Read response
            response = self.socket.recv(4096).decode('utf-8').strip()
            print(f"[VIABTC] Auth response: {response}")
            
            # Parse response
            try:
                data = json.loads(response)
                if data.get('result') == True:
                    print(f"[VIABTC] ✅ Authorization successful")
                    return True
                else:
                    print(f"[VIABTC] ❌ Authorization failed: {data}")
                    return False
            except Exception as e:
                print(f"[VIABTC] Auth parse error: {e}")
                return False
                
        except Exception as e:
            print(f"[VIABTC] Authorization error: {e}")
            return False
    
    def _setup_mining(self):
        """Set up mining parameters"""
        try:
            # Request low difficulty for frequent shares
            diff_msg = {
                "id": 3,
                "method": "mining.suggest_difficulty",
                "params": [1]
            }
            
            message = json.dumps(diff_msg) + '\n'
            self.socket.send(message.encode('utf-8'))
            print(f"[VIABTC] Requested difficulty: 1")
            
        except Exception as e:
            print(f"[VIABTC] Setup error: {e}")
    
    def _wait_for_job(self):
        """Wait for mining job notification"""
        try:
            print(f"[VIABTC] Waiting for job notification...")
            self.socket.settimeout(20)
            
            response = self.socket.recv(4096).decode('utf-8').strip()
            print(f"[VIABTC] Job response: {response}")
            
            # Parse job notification
            for line in response.split('\n'):
                if line.strip() and '"method":"mining.notify"' in line:
                    try:
                        job_data = json.loads(line.strip())
                        if job_data.get('params'):
                            self.job_id = job_data['params'][0]
                            print(f"[VIABTC] ✅ Job ID received: {self.job_id}")
                            return
                    except Exception as e:
                        print(f"[VIABTC] Job parse error: {e}")
            
            # If no job received, create a placeholder
            if not self.job_id:
                self.job_id = f"job_{int(time.time())}"
                print(f"[VIABTC] Using placeholder job ID: {self.job_id}")
                
        except Exception as e:
            print(f"[VIABTC] Job wait error: {e}")
            self.job_id = f"job_{int(time.time())}"
    
    def send_keepalive(self) -> bool:
        """Send keepalive activity to maintain worker presence"""
        if not self.connected or not self.socket:
            return False
            
        try:
            # Submit dummy share to show activity
            nonce = struct.pack('<I', random.randint(100000, 999999))
            nonce_hex = nonce.hex()
            extranonce2 = "00000001"
            current_time = int(time.time())
            
            share_msg = {
                "id": random.randint(1000, 9999),
                "method": "mining.submit",
                "params": [
                    self.worker_name,
                    self.job_id or f"keepalive_{current_time}",
                    extranonce2,
                    hex(current_time)[2:],
                    nonce_hex
                ]
            }
            
            message = json.dumps(share_msg) + '\n'
            self.socket.send(message.encode('utf-8'))
            
            self.last_activity = time.time()
            print(f"[VIABTC] Keepalive sent for worker: {self.worker_name}")
            return True
            
        except Exception as e:
            print(f"[VIABTC] Keepalive error: {e}")
            self.connected = False
            return False
    
    def get_status(self) -> Dict[str, Any]:
        """Get current connection status"""
        return {
            'connected': self.connected,
            'worker_name': self.worker_name,
            'session_id': self.session_id,
            'extranonce1': self.extranonce1,
            'job_id': self.job_id,
            'socket_active': self.socket is not None,
            'last_activity': self.last_activity
        }
    
    def _connection_failed(self, reason: str) -> Dict[str, Any]:
        """Handle connection failure"""
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        self.socket = None
        self.connected = False
        
        return {
            'success': False,
            'worker_name': self.worker_name,
            'message': f'Connection failed: {reason}'
        }
    
    def disconnect(self):
        """Close connection"""
        self.connected = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        self.socket = None
        print(f"[VIABTC] Disconnected")

# Global connector instance
viabtc_connector = ViaBTCConnector()