#!/usr/bin/env python3
"""
LocalSend - 后端主入口
提供REST API和WebSocket服务
"""

from flask import Flask, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO
import os
import sys

# 配置
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "../LocalSend_Files")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__, static_folder="../frontend/dist")
app.config["SECRET_KEY"] = "localsend-secret-key"
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024 * 1024  # 16GB

# SocketIO配置
socketio = SocketIO(app, cors_allowed_origins="*")

# CORS配置 - 开发环境允许所有来源
CORS(app, resources={
    r"/api/*": {"origins": "*"},
    r"/socket.io/*": {"origins": "*"}
})

# 导入并注册蓝图
from api.files import files_bp
from api.devices import devices_bp

app.register_blueprint(files_bp, url_prefix="/api/files")
app.register_blueprint(devices_bp, url_prefix="/api/devices")

# 导入WebSocket处理器
from api.websocket import register_handlers
register_handlers(socketio)

# 前段静态文件服务（生产环境）
@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    if path.startswith("api/") or path.startswith("socket.io/"):
        return {"error": "Not found"}, 404

    dist_path = os.path.join(os.path.dirname(__file__), "../frontend/dist")

    # 开发环境：前端独立运行，后端只提供API
    if not os.path.exists(dist_path):
        return {
            "status": "backend_only",
            "message": "前端未构建，请访问 http://localhost:5173 开发服务器",
            "api": "http://localhost:5000/api"
        }, 200

    # 生产环境：提供静态文件
    if path == "":
        return send_from_directory(dist_path, "index.html")

    file_path = os.path.join(dist_path, path)
    if os.path.exists(file_path):
        return send_from_directory(dist_path, path)

    return send_from_directory(dist_path, "index.html")

def get_local_ip():
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

if __name__ == "__main__":
    from services.discovery import DeviceDiscovery

    # 启动设备发现服务
    discovery = DeviceDiscovery(socketio)
    discovery.start()

    ip = get_local_ip()

    print(f"""
    ╔══════════════════════════════════════════════════╗
    ║           🚀 LocalSend 后端服务已启动            ║
    ╠══════════════════════════════════════════════════╣
    ║  API地址: http://{ip}:5000/api                     ║
    ║  WebSocket: ws://{ip}:5000/socket.io               ║
    ╠══════════════════════════════════════════════════╣
    ║  开发模式: 前端运行在 http://localhost:5173         ║
    ║  生产模式: 访问 http://{ip}:5000                   ║
    ╚══════════════════════════════════════════════════╝
    """)

    socketio.run(app, host="0.0.0.0", port=5000, debug=False, use_reloader=False)
