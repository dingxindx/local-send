"""
设备发现API
"""

from flask import Blueprint, jsonify, request
import socket

devices_bp = Blueprint("devices", __name__)

# 全局设备发现服务实例（在app.py中初始化）
discovery_service = None

def init_discovery(service):
    global discovery_service
    discovery_service = service

@devices_bp.route("", methods=["GET"])
def get_devices():
    """获取发现的设备列表"""
    if not discovery_service:
        return jsonify({"error": "Discovery service not initialized"}), 500

    peers = discovery_service.get_peers()
    devices = []

    for ip, info in peers.items():
        devices.append({
            "id": info.get("device_id", f"device-{ip}"),
            "name": info.get("name", "Unknow Device"),
            "ip": ip,
            "port": info.get("port", 5000),
            "protocol": info.get("protocol", "http"),
            "last_seen": info.get("last_seen"),
            "online": True
        })

    return jsonify({
        "devices": devices,
        "self": {
            "name": socket.gethostname(),
            "ip": get_local_ip(),
            "port": 5000
        }
    })

@devices_bp.route("/send", methods=["POST"])
def send_to_device():
    """发送文件到指定设备"""
    data = request.json

    if not data or "target_ip" not in data or "files" not in data:
        return jsonify({"error": "Missing target_ip or files"}), 400

    target_ip = data["target_ip"]
    files = data["files"]  # 文件列表，包含name和path

    # 这里可以实现转发逻辑
    # 实际实现中，前段可以直接发送到目标设备的API

    return jsonify({
        "success": True,
        "message": f"Will send {len(files)} files to {target_ip}",
        "target": target_ip
    })

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockename()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"
