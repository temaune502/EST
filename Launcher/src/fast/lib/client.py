import socket
import json
import threading
import time

class UDPClient:
    def __init__(self, name, callback=None, server_host='127.0.0.1', server_port=5000):
        self.name = name
        self.callback = callback
        self.server_addr = (server_host, server_port)
        self.socket = None
        self.running = True
        self.connected = False
        
        # Ініціалізація сокета
        self._init_socket()

        # Потік для отримання повідомлень
        self.recv_thread = threading.Thread(target=self._listen, daemon=True)
        self.recv_thread.start()

        # Потік для підтримки зв'язку та перепідключення
        self.maintain_thread = threading.Thread(target=self._maintain_connection, daemon=True)
        self.maintain_thread.start()

    def _init_socket(self):
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Встановлюємо таймаут, щоб recvfrom не блокував назавжди
        self.socket.settimeout(2.0)

    def _send_raw(self, data):
        if not self.socket:
            return False
        try:
            self.socket.sendto(json.dumps(data).encode('utf-8'), self.server_addr)
            return True
        except Exception:
            self.connected = False
            return False

    def send(self, receiver, payload):
        """Надсилає дані іншому клієнту (Direct, Group.*, Broadcast)."""
        msg = {
            "type": "data",
            "sender": self.name,
            "receiver": receiver,
            "payload": payload
        }
        return self._send_raw(msg)

    def _listen(self):
        while self.running:
            try:
                if not self.socket:
                    time.sleep(0.1)
                    continue
                
                data, _ = self.socket.recvfrom(4096)
                msg = json.loads(data.decode('utf-8'))
                
                if msg.get('type') == 'ack':
                    self.connected = True
                
                if msg.get('type') == 'data' and self.callback:
                    payload = msg.get('payload')
                    # Викликаємо колбек у новому потоці, щоб не блокувати отримання
                    threading.Thread(target=self.callback, args=(payload,), daemon=True).start()
                
            except socket.timeout:
                continue
            except Exception:
                if self.running:
                    self.connected = False
                    time.sleep(1)

    def _maintain_connection(self):
        """Фоновий потік для серцебиття та перепідключення."""
        last_heartbeat = 0
        while self.running:
            now = time.time()
            
            # Якщо немає зв'язку - намагаємось перепідключитись (handshake)
            if not self.connected:
                self._init_socket()
                self._send_raw({"type": "handshake", "sender": self.name})
                time.sleep(2) # Чекаємо відповіді ack в потоці _listen
            
            # Надсилаємо серцебиття кожні 10 секунд
            elif now - last_heartbeat > 10:
                if self._send_raw({"type": "heartbeat", "sender": self.name}):
                    last_heartbeat = now
                else:
                    self.connected = False
            
            time.sleep(1)

    def close(self):
        self.running = False
        self.connected = False
        if self.socket:
            self.socket.close()
            
def create_client(name, callback=None, server_host='127.0.0.1', server_port=5000):
    # Якщо callback передано як функцію DSL, вона вже є callable об'єктом
    return UDPClient(name=name, callback=callback, server_host=server_host, server_port=server_port)
