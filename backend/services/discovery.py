"""
UDP设备发现服务 - 类似LocalSend的协议
"""

import socket
import threading
import json
import time

DISCOVERY_PORT = 53317
HTTP_PORT = 5000

class DeviceDiscovery:
    def __init__(self, socketio=None):
        self.socketio = socketio
        self.peers = {}
        self.running = False
        self.lock = threading.Lock()
        self.device_id = f"python-{socket.gethostname()}-{int(time.time())}"
        self.device_name = socket.gethostname()

    def start(self):
        self.running = True
        threading.Thread(target=self._listen, daemon=True).start()
        threading.Thread(target=self._broadcast, daemon=True).start()
        threading.Thread(target=self._cleanup, daemon=True).start()
        print("🔍 设备发现服务已启动")

    def stop(self):
        self.running = False

    def _listen(self):
        """监听UDP广播"""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", DISCOVERY_PORT))
        sock.settimeout(1)

        while self.running:
            try:
                data, addr = sock.recvfrom(1024)
                if addr[0] == self._get_local_ip():
                    continue

                message = json.loads(data.decode())

                if message.get("type") == "discovery":
                    with self.lock:
                        self.peers[addr[0]] = {
                            "name": message.get("name", "Unknown"),
                            "device_id": message.get("device_id"),
                            "port": message.get("port", HTTP_PORT),
                            "protocol": message.get("protocol", "http"),
                            "last_seen": time.time()
                        }

                    if self.socketio:
                        self.socketio.emit("device_discovered", {
                            "ip": addr[0],
                            "name": self.peers[addr[0]]["name"]
                        })
            except:
                pass

    def _broadcast(self):
        """发送广播包"""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(1)

        while self.running:
            try:
                message = json.dumps({
                    "type": "discovery",
                    "device_id": self.device_id,
                    "name": self.device_name,
                    "port": HTTP_PORT,
                    "protocol": "http"
                })
                sock.sendto(message.encode(), ("255.255.255.255", DISCOVERY_PORT))
                time.sleep(5)
            except:
                pass

    def _cleanup(self):
        """清理超时设备"""
        while self.running:
            try:
                with self.lock:
                    now = time.time()
                    to_remove = [ip for ip, info in self.peers.items() 
                                if now - info.get("last_seen", 0) > 30]
                    for ip in to_remove:
                        del self.peers[ip]
                time.sleep(10)
            except:
                pass

    def get_peers(self):
        """获取所有发现的设备"""
        with self.lock:
            return dict(self.peers)

    def _get_local_ip(self):
        """获取本地IP"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"
