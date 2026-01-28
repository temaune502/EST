# udp.py
import socket
import json
import threading
import time
import uuid
from typing import Callable, Optional, Any

class UDPClient:
    def __init__(self, server_host: str = None, server_port: int = None, group: str = "DEFAULT", name: str = "Client"):
        self.server_addr = (server_host, server_port) if server_host and server_port else None
        self.group = group
        self.name = name
        self.full_name = f"{group}.{name}"
        self.client_id = None
        
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(1.0)
        
        self.running = False
        self.on_message_cb: Optional[Callable[[str, Any], None]] = None
        self.on_system_cb: Optional[Callable[[str, str], None]] = None
        
        self._lock = threading.Lock()
        self._last_pong = time.time()
        self._registered = False
        self._pending_requests = {} # (type, req_id) -> Event
        self._request_responses = {} # req_id -> payload
        self._last_list_result = None

    @staticmethod
    def discover_server(port: int = 9999, timeout: float = 3.0):
        """Шукає сервер у локальній мережі через Broadcast"""
        temp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        temp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        temp_sock.settimeout(1.0)
        
        msg = json.dumps({"type": "DISCOVER"}).encode()
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            temp_sock.sendto(msg, ('<broadcast>', port))
            try:
                data, addr = temp_sock.recvfrom(1024)
                resp = json.loads(data.decode())
                if resp.get("type") == "OFFER":
                    temp_sock.close()
                    return addr[0], port
            except socket.timeout:
                continue
        
        temp_sock.close()
        return None

    def set_on_message(self, callback: Callable[[str, Any], None]):
        self.on_message_cb = callback

    def set_on_system(self, callback: Callable[[str, str], None]):
        self.on_system_cb = callback

    def _send(self, data: dict):
        try:
            if self.server_addr:
                self.sock.sendto(json.dumps(data).encode(), self.server_addr)
        except Exception:
            pass

    def register(self, properties: dict = None, tags: list = None):
        reg_msg = {
            "type": "REG",
            "group": self.group,
            "name": self.name
        }
        if properties: reg_msg["properties"] = properties
        if tags: reg_msg["tags"] = tags
        self._send(reg_msg)

    def update_profile(self, properties: dict = None, status: str = None, tags: list = None):
        if not self.client_id: return False
        msg = {"type": "UPDATE_PROPS", "id": self.client_id}
        if properties: msg["properties"] = properties
        if status: msg["status"] = status
        if tags: msg["tags"] = tags
        self._send(msg)
        return True

    def send_json(self, msg):
        self._send(msg)

    def send_message(self, target: str, payload: Any, reply_to_id: str = None):
        if not self.client_id: return
        msg = {
            "type": "MSG",
            "from_id": self.client_id,
            "to": target,
            "payload": payload
        }
        if reply_to_id:
            if isinstance(payload, dict):
                payload["reply_to_id"] = reply_to_id
            else:
                msg["payload"] = {"data": payload, "reply_to_id": reply_to_id}
        self._send(msg)

    def ask(self, target: str, payload: Any, timeout: float = 5.0):
        if not self.client_id: return None
        req_id = str(uuid.uuid4())[:8]
        event = threading.Event()
        with self._lock:
            self._pending_requests[req_id] = event
        self.send_message(target, payload, reply_to_id=req_id)
        if event.wait(timeout):
            with self._lock:
                response = self._request_responses.pop(req_id, None)
                self._pending_requests.pop(req_id, None)
            return response
        with self._lock:
            self._pending_requests.pop(req_id, None)
        return None

    def _listen_loop(self):
        while self.running:
            try:
                data, addr = self.sock.recvfrom(4096)
                if not data: continue
                msg = json.loads(data.decode())
                self._handle_incoming(msg)
            except (socket.timeout, ConnectionResetError):
                continue
            except Exception:
                continue

    def _handle_incoming(self, msg: dict):
        msg_type = msg.get("type")
        if msg_type == "REG_ACK":
            with self._lock:
                self.client_id = msg.get("id")
                self._registered = True
                self._last_pong = time.time()
        elif msg_type == "PONG":
            with self._lock:
                self._last_pong = time.time()
        elif msg_type == "MSG":
            payload = msg.get("payload")
            if isinstance(payload, dict) and "reply_to_id" in payload:
                req_id = payload["reply_to_id"]
                with self._lock:
                    if req_id in self._pending_requests:
                        self._request_responses[req_id] = payload.get("data", payload)
                        self._pending_requests[req_id].set()
                        return
            
            if isinstance(payload, dict) and "p2p_action" in payload:
                self._handle_p2p_negotiation(msg.get("from"), payload)
            elif self.on_message_cb:
                self.on_message_cb(msg.get("from"), payload)
        elif msg_type == "LIST_ACK":
            with self._lock:
                self._last_list_result = msg.get("items", [])
                for event in self._pending_requests.values():
                    event.set()
                self._pending_requests.clear()
        elif msg_type == "SYS":
            cmd = msg.get("command")
            if self.on_system_cb:
                self.on_system_cb(cmd, msg.get("reason", ""))
            if cmd == "exit":
                self._registered = False
        elif msg_type == "ERROR":
            pass

    def _handle_p2p_negotiation(self, sender, payload):
        action = payload.get("p2p_action")
        if action == "req":
            port = self._start_p2p_server_thread(sender)
            self.send_message(sender, {"p2p_action": "ready", "port": port})
        elif action == "ready":
            port = payload.get("port")
            if hasattr(self, "_pending_p2p_data"):
                data = self._pending_p2p_data.pop(sender, None)
                if data:
                    threading.Thread(target=self._send_p2p_data, args=(port, data), daemon=True).start()

    def send_large_data(self, target, data):
        if not hasattr(self, "_pending_p2p_data"):
            self._pending_p2p_data = {}
        self._pending_p2p_data[target] = data
        self.send_message(target, {"p2p_action": "req", "size": len(data) if hasattr(data, "__len__") else 0})

    def _start_p2p_server_thread(self, sender):
        tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        tcp_sock.bind(('127.0.0.1', 0))
        port = tcp_sock.getsockname()[1]
        tcp_sock.listen(1)
        
        def server_worker():
            try:
                tcp_sock.settimeout(10.0)
                conn, addr = tcp_sock.accept()
                with conn:
                    received_chunks = []
                    while True:
                        chunk = conn.recv(1024*1024)
                        if not chunk: break
                        received_chunks.append(chunk)
                    full_data = b"".join(received_chunks)
                    try:
                        final_data = json.loads(full_data.decode())
                    except:
                        final_data = full_data
                    if self.on_message_cb:
                        self.on_message_cb(sender, final_data)
            except Exception:
                pass
            finally:
                tcp_sock.close()
        threading.Thread(target=server_worker, daemon=True).start()
        return port

    def _send_p2p_data(self, port, data):
        try:
            tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            tcp_sock.connect(('127.0.0.1', port))
            if isinstance(data, (dict, list)):
                encoded_data = json.dumps(data).encode()
            elif isinstance(data, str):
                encoded_data = data.encode()
            else:
                encoded_data = data
            tcp_sock.sendall(encoded_data)
            tcp_sock.close()
        except Exception:
            pass

    def get_groups(self, timeout=2.0):
        if not self.client_id: return []
        event = threading.Event()
        with self._lock:
            self._pending_requests["groups"] = event
        self._send({"type": "LIST_GROUPS", "id": self.client_id})
        if event.wait(timeout):
            return self._last_list_result
        return []

    def get_clients(self, group=None, tag=None, detailed=False, timeout=2.0):
        if not self.client_id: return []
        event = threading.Event()
        with self._lock:
            self._pending_requests["clients"] = event
        msg = {"type": "LIST_CLIENTS", "id": self.client_id}
        if group: msg["group"] = group
        if tag: msg["tag"] = tag
        if detailed: msg["detailed"] = True
        self._send(msg)
        if event.wait(timeout):
            return self._last_list_result
        return []

    def _heartbeat_loop(self):
        while self.running:
            with self._lock:
                is_registered = self._registered
                last_pong_time = self._last_pong
                cid = self.client_id
            if not is_registered:
                self.register()
                time.sleep(2)
                continue
            if time.time() - last_pong_time > 15:
                with self._lock:
                    self._registered = False
                continue
            self._send({"type": "PING", "id": cid})
            time.sleep(5)

    def start(self):
        self.running = True
        threading.Thread(target=self._listen_loop, daemon=True).start()
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()

    def stop(self):
        if self.running:
            self.unregister()
            self.running = False
            try:
                temp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                if self.server_addr:
                    temp_sock.sendto(b"", self.server_addr)
                temp_sock.close()
            except:
                pass
            self.sock.close()

    def unregister(self):
        if self.client_id:
            self._send({"type": "UNREG", "id": self.client_id})
