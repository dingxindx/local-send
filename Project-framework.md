我来为您实现一个前后端分离的版本，使用现代化的架构设计。前端使用 Vue 3 + Vite，后端保持 Flask 提供 API。

## 项目结构

```
localsend-clone/
├── backend/                 # Flask 后端
│   ├── app.py              # 主入口
│   ├── api/
│   │   ├── __init__.py
│   │   ├── files.py        # 文件相关API
│   │   ├── devices.py      # 设备发现API
│   │   └── websocket.py    # WebSocket处理
│   ├── services/
│   │   ├── __init__.py
│   │   ├── discovery.py    # UDP设备发现
│   │   └── storage.py      # 文件存储管理
│   └── utils/
│       ├── __init__.py
│       └── network.py       # 网络工具
│
├── frontend/                # Vue 3 前端
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── main.js
│       ├── App.vue
│       ├── components/
│       │   ├── DeviceList.vue
│       │   ├── FileUpload.vue
│       │   ├── FileList.vue
│       │   └── QRModal.vue
│       ├── composables/
│       │   ├── useDevices.js
│       │   ├── useFiles.js
│       │   └── useSocket.js
│       └── styles/
│           └── main.css
│
└── start.py                # 一键启动脚本
```

## 后端实现

### `backend/app.py` (主入口)

```python
#!/usr/bin/env python3
"""
LocalSend Clone - 后端主入口
提供REST API和WebSocket服务
"""

from flask import Flask, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO
import os
import sys

# 配置
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), '../LocalSend_Files')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__, static_folder='../frontend/dist')
app.config['SECRET_KEY'] = 'localsend-secret-key'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 * 1024  # 16GB

# CORS配置 - 开发环境允许所有来源
CORS(app, resources={
    r"/api/*": {"origins": "*"},
    r"/socket.io/*": {"origins": "*"}
})

socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading', logger=False)

# 导入并注册蓝图
from api.files import files_bp
from api.devices import devices_bp

app.register_blueprint(files_bp, url_prefix='/api/files')
app.register_blueprint(devices_bp, url_prefix='/api/devices')

# 导入WebSocket处理器
from api.websocket import register_handlers
register_handlers(socketio)

# 前端静态文件服务（生产环境）
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_frontend(path):
    if path.startswith('api/') or path.startswith('socket.io/'):
        return {"error": "Not found"}, 404
    
    dist_path = os.path.join(os.path.dirname(__file__), '../frontend/dist')
    
    # 开发环境：前端独立运行，后端只提供API
    if not os.path.exists(dist_path):
        return {
            "status": "backend_only",
            "message": "前端未构建，请访问 http://localhost:5173 开发服务器",
            "api": "http://localhost:5000/api"
        }, 200
    
    # 生产环境：提供静态文件
    if path == "":
        return send_from_directory(dist_path, 'index.html')
    
    file_path = os.path.join(dist_path, path)
    if os.path.exists(file_path):
        return send_from_directory(dist_path, path)
    
    return send_from_directory(dist_path, 'index.html')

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

if __name__ == '__main__':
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
    
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, use_reloader=False)
```

### `backend/api/files.py` (文件API)

```python
"""
文件管理API - RESTful接口
"""

from flask import Blueprint, request, jsonify, send_file, abort, current_app
from werkzeug.utils import secure_filename
from datetime import datetime
import os
import time

files_bp = Blueprint('files', __name__)

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), '../../LocalSend_Files')
ALLOWED_EXTENSIONS = {
    'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg',
    'mp4', 'mov', 'avi', 'mkv', 'webm',
    'mp3', 'wav', 'flac', 'aac',
    'zip', 'rar', '7z', 'tar', 'gz',
    'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx',
    'apk', 'ipa', 'exe', 'dmg', 'pkg', 'deb',
    'py', 'js', 'html', 'css', 'json', 'xml', 'yaml', 'md'
}

def get_file_type(ext):
    """获取文件类型分类"""
    ext = ext.lower()
    types = {
        'image': ['jpg', 'jpeg', 'png', 'gif', 'webp', 'svg', 'bmp', 'ico'],
        'video': ['mp4', 'mov', 'avi', 'mkv', 'webm', 'flv'],
        'audio': ['mp3', 'wav', 'flac', 'aac', 'ogg', 'm4a'],
        'archive': ['zip', 'rar', '7z', 'tar', 'gz', 'bz2'],
        'document': ['doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'pdf', 'txt', 'md'],
        'code': ['py', 'js', 'html', 'css', 'json', 'xml', 'yaml', 'yml', 'sql'],
        'app': ['apk', 'ipa', 'exe', 'dmg', 'pkg', 'deb', 'rpm']
    }
    for t, exts in types.items():
        if ext in exts:
            return t
    return 'unknown'

def format_size(size):
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} PB"

@files_bp.route('', methods=['GET'])
def list_files():
    """获取文件列表"""
    files = []
    total_size = 0
    
    try:
        items = os.listdir(UPLOAD_FOLDER)
        # 按修改时间排序，最新的在前
        items.sort(key=lambda x: os.path.getmtime(os.path.join(UPLOAD_FOLDER, x)), reverse=True)
        
        for filename in items:
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            if os.path.isfile(filepath):
                size = os.path.getsize(filepath)
                total_size += size
                ext = filename.split('.')[-1] if '.' in filename else ''
                
                files.append({
                    'id': filename,  # 使用文件名作为ID
                    'name': filename,
                    'size': size,
                    'size_formatted': format_size(size),
                    'type': get_file_type(ext),
                    'extension': ext,
                    'created_at': datetime.fromtimestamp(
                        os.path.getctime(filepath)
                    ).isoformat(),
                    'modified_at': datetime.fromtimestamp(
                        os.path.getmtime(filepath)
                    ).isoformat()
                })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    
    return jsonify({
        'files': files,
        'total': len(files),
        'total_size': total_size,
        'total_size_formatted': format_size(total_size)
    })

@files_bp.route('/upload', methods=['POST'])
def upload_file():
    """上传文件"""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Empty filename'}), 400
    
    # 安全检查
    if '.' in file.filename:
        ext = file.filename.rsplit('.', 1)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            return jsonify({'error': f'File type .{ext} not allowed'}), 400
    
    filename = secure_filename(file.filename)
    
    # 处理重名
    base_name = filename
    counter = 1
    while os.path.exists(os.path.join(UPLOAD_FOLDER, filename)):
        name, ext = os.path.splitext(base_name)
        filename = f"{name}_{counter}{ext}"
        counter += 1
    
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    
    try:
        file.save(filepath)
        
        # 触发WebSocket通知
        from flask import current_app
        socketio = current_app.extensions['socketio']
        socketio.emit('file_received', {
            'filename': filename,
            'size': os.path.getsize(filepath)
        }, broadcast=True)
        
        return jsonify({
            'success': True,
            'file': {
                'name': filename,
                'size': format_size(os.path.getsize(filepath))
            }
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@files_bp.route('/<filename>', methods=['GET'])
def download_file(filename):
    """下载文件"""
    try:
        filename = secure_filename(filename)
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        
        if not os.path.exists(filepath):
            abort(404)
            
        return send_file(
            filepath,
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@files_bp.route('/<filename>', methods=['DELETE'])
def delete_file(filename):
    """删除文件"""
    try:
        filename = secure_filename(filename)
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        
        if not os.path.exists(filepath):
            return jsonify({'error': 'File not found'}), 404
            
        os.remove(filepath)
        
        # 通知前端文件已删除
        from flask import current_app
        socketio = current_app.extensions['socketio']
        socketio.emit('file_deleted', {'filename': filename}, broadcast=True)
        
        return jsonify({'success': True, 'message': 'File deleted'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@files_bp.route('/<filename>/preview', methods=['GET'])
def preview_file(filename):
    """预览文件（图片等直接显示）"""
    try:
        filename = secure_filename(filename)
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        
        if not os.path.exists(filepath):
            abort(404)
            
        # 对于图片，直接发送不附加下载头
        ext = filename.split('.')[-1].lower()
        if ext in ['jpg', 'jpeg', 'png', 'gif', 'webp', 'svg', 'bmp']:
            return send_file(filepath)
        
        # 其他文件仍作为附件下载
        return send_file(filepath, as_attachment=True)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
```

### `backend/api/devices.py` (设备API)

```python
"""
设备发现API
"""

from flask import Blueprint, jsonify, request
import socket

devices_bp = Blueprint('devices', __name__)

# 全局设备发现服务实例（在app.py中初始化）
discovery_service = None

def init_discovery(service):
    global discovery_service
    discovery_service = service

@devices_bp.route('', methods=['GET'])
def get_devices():
    """获取发现的设备列表"""
    if not discovery_service:
        return jsonify({'error': 'Discovery service not initialized'}), 500
    
    peers = discovery_service.get_peers()
    devices = []
    
    for ip, info in peers.items():
        devices.append({
            'id': info.get('device_id', f"device-{ip}"),
            'name': info.get('name', 'Unknown Device'),
            'ip': ip,
            'port': info.get('port', 5000),
            'protocol': info.get('protocol', 'http'),
            'last_seen': info.get('last_seen'),
            'online': True
        })
    
    return jsonify({
        'devices': devices,
        'self': {
            'name': socket.gethostname(),
            'ip': get_local_ip(),
            'port': 5000
        }
    })

@devices_bp.route('/send', methods=['POST'])
def send_to_device():
    """发送文件到指定设备"""
    data = request.json
    
    if not data or 'target_ip' not in data or 'files' not in data:
        return jsonify({'error': 'Missing target_ip or files'}), 400
    
    target_ip = data['target_ip']
    files = data['files']  # 文件列表，包含name和path
    
    # 这里可以实现转发逻辑
    # 实际实现中，前端可以直接发送到目标设备的API
    
    return jsonify({
        'success': True,
        'message': f'Will send {len(files)} files to {target_ip}',
        'target': target_ip
    })

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"
```

### `backend/services/discovery.py` (设备发现服务)

```python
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
        sock.bind(('', DISCOVERY_PORT))
        sock.settimeout(1)
        
        while self.running:
            try:
                data, addr = sock.recvfrom(1024)
                if addr[0] == self._get_local_ip():
                    continue
                    
                message = json.loads(data.decode())
                
                if message.get('type') == 'discovery':
                    with self.lock:
                        old_peers = dict(self.peers)
                        self.peers[addr[0]] = {
                            'name': message.get('name', 'Unknown'),
                            'device_id': message.get('device_id'),
                            'port': message.get('port', HTTP_PORT),
                            'protocol': message.get('protocol', 'http'),
                            'last_seen': time.time()
                        }
                        
                        # 如果有新设备或设备更新，通知前端
                        if self.socketio and (addr[0] not in old_peers or 
                            old_peers[addr[0]].get('name') != message.get('name')):
                            self.socketio.emit('device_update', {
                                'ip': addr[0],
                                'name': message.get('name')
                            }, broadcast=True)
                    
                    # 回复自己的信息
                    response = self._create_message()
                    sock.sendto(json.dumps(response).encode(), addr)
                    
            except socket.timeout:
                continue
            except Exception as e:
                pass
                
    def _broadcast(self):
        """广播自己的存在"""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        message = json.dumps(self._create_message()).encode()
        
        while self.running:
            try:
                sock.sendto(message, ('<broadcast>', DISCOVERY_PORT))
                sock.sendto(message, ('255.255.255.255', DISCOVERY_PORT))
            except Exception as e:
                pass
            time.sleep(3)
            
    def _cleanup(self):
        """清理过期设备"""
        while self.running:
            with self.lock:
                now = time.time()
                expired = [ip for ip, info in self.peers.items() 
                          if now - info['last_seen'] > 30]
                for ip in expired:
                    del self.peers[ip]
                    if self.socketio:
                        self.socketio.emit('device_offline', {'ip': ip}, broadcast=True)
            time.sleep(5)
            
    def _create_message(self):
        return {
            'type': 'discovery',
            'name': self.device_name,
            'device_id': self.device_id,
            'port': HTTP_PORT,
            'protocol': 'http',
            'timestamp': time.time()
        }
        
    def get_peers(self):
        with self.lock:
            return dict(self.peers)
            
    def _get_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"
```

### `backend/api/websocket.py` (WebSocket处理器)

```python
"""
WebSocket事件处理
"""

def register_handlers(socketio):
    
    @socketio.on('connect')
    def handle_connect():
        print(f'Client connected: {socketio.request.sid}')
        
    @socketio.on('disconnect')
    def handle_disconnect():
        print(f'Client disconnected: {socketio.request.sid}')
        
    @socketio.on('ping')
    def handle_ping():
        return {'status': 'pong', 'timestamp': __import__('time').time()}
```

## 前端实现

### `frontend/package.json`

```json
{
  "name": "localsend-frontend",
  "private": true,
  "version": "1.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite --host",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "vue": "^3.4.21",
    "socket.io-client": "^4.7.4",
    "axios": "^1.6.7",
    "qrcode.vue": "^3.4.1"
  },
  "devDependencies": {
    "@vitejs/plugin-vue": "^5.0.4",
    "vite": "^5.1.6"
  }
}
```

### `frontend/vite.config.js`

```javascript
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:5000',
        changeOrigin: true
      },
      '/socket.io': {
        target: 'ws://localhost:5000',
        ws: true,
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true
  }
})
```

### `frontend/index.html`

```html
<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <link rel="icon" type="image/svg+xml" href="/vite.svg" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
    <title>LocalSend - 局域网文件传输</title>
  </head>
  <body>
    <div id="app"></div>
    <script type="module" src="/src/main.js"></script>
  </body>
</html>
```

### `frontend/src/main.js`

```javascript
import { createApp } from 'vue'
import App from './App.vue'
import './styles/main.css'

const app = createApp(App)
app.mount('#app')
```

### `frontend/src/App.vue` (主组件)

```vue
<template>
  <div class="app">
    <header class="header">
      <div class="logo-section">
        <span class="logo">📡</span>
        <h1>LocalSend</h1>
      </div>
      <div class="device-info">
        <span class="status-dot" :class="{ online: isOnline }"></span>
        <span>{{ deviceInfo.name }}</span>
        <span class="divider">•</span>
        <span class="ip">{{ deviceInfo.ip }}:{{ deviceInfo.port }}</span>
        <button class="btn-icon" @click="showQR = true" title="显示二维码">
          📱
        </button>
      </div>
    </header>

    <main class="main">
      <DeviceList 
        :devices="devices" 
        :selected="selectedDevice"
        @select="selectDevice"
        @refresh="refreshDevices"
      />

      <FileUpload 
        :target-device="selectedDevice"
        @upload-success="handleUploadSuccess"
        @upload-error="handleUploadError"
      />

      <FileList 
        :files="files" 
        :loading="filesLoading"
        @refresh="loadFiles"
        @delete="deleteFile"
        @download="downloadFile"
      />
    </main>

    <QRModal v-model:show="showQR" :url="deviceUrl" />

    <div class="toast-container">
      <TransitionGroup name="toast">
        <div 
          v-for="toast in toasts" 
          :key="toast.id" 
          class="toast"
          :class="toast.type"
        >
          {{ toast.message }}
        </div>
      </TransitionGroup>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import axios from 'axios'
import { io } from 'socket.io-client'

import DeviceList from './components/DeviceList.vue'
import FileUpload from './components/FileUpload.vue'
import FileList from './components/FileList.vue'
import QRModal from './components/QRModal.vue'

// 状态
const deviceInfo = ref({ name: '', ip: '127.0.0.1', port: 5000 })
const devices = ref([])
const files = ref([])
const filesLoading = ref(false)
const selectedDevice = ref(null)
const showQR = ref(false)
const isOnline = ref(true)
const toasts = ref([])
const socket = ref(null)

// 计算属性
const deviceUrl = computed(() => {
  return `http://${deviceInfo.value.ip}:${deviceInfo.value.port}`
})

// 方法
let toastId = 0
function showToast(message, type = 'info', duration = 3000) {
  const id = ++toastId
  toasts.value.push({ id, message, type })
  setTimeout(() => {
    toasts.value = toasts.value.filter(t => t.id !== id)
  }, duration)
}

async function loadDeviceInfo() {
  try {
    const { data } = await axios.get('/api/devices')
    deviceInfo.value = data.self
    devices.value = data.devices
  } catch (e) {
    console.error('Failed to load device info:', e)
  }
}

async function refreshDevices() {
  try {
    const { data } = await axios.get('/api/devices')
    devices.value = data.devices
    showToast(`发现 ${data.devices.length} 个设备`, 'success')
  } catch (e) {
    showToast('刷新设备失败', 'error')
  }
}

function selectDevice(device) {
  selectedDevice.value = selectedDevice.value?.id === device.id ? null : device
  if (selectedDevice.value) {
    showToast(`已选择: ${device.name}`, 'info')
  }
}

async function loadFiles() {
  filesLoading.value = true
  try {
    const { data } = await axios.get('/api/files')
    files.value = data.files
  } catch (e) {
    showToast('加载文件列表失败', 'error')
  } finally {
    filesLoading.value = false
  }
}

async function deleteFile(file) {
  try {
    await axios.delete(`/api/files/${encodeURIComponent(file.name)}`)
    showToast('文件已删除', 'success')
    loadFiles()
  } catch (e) {
    showToast('删除失败', 'error')
  }
}

function downloadFile(file) {
  window.location.href = `/api/files/${encodeURIComponent(file.name)}`
  showToast(`开始下载: ${file.name}`, 'success')
}

function handleUploadSuccess(file) {
  showToast(`上传成功: ${file.name}`, 'success')
  loadFiles()
}

function handleUploadError(error) {
  showToast(`上传失败: ${error}`, 'error')
}

// WebSocket连接
function initSocket() {
  socket.value = io({
    transports: ['websocket'],
    reconnection: true
  })

  socket.value.on('connect', () => {
    isOnline.value = true
    console.log('WebSocket connected')
  })

  socket.value.on('disconnect', () => {
    isOnline.value = false
  })

  socket.value.on('file_received', (data) => {
    showToast(`📥 收到新文件: ${data.filename}`, 'success')
    loadFiles()
  })

  socket.value.on('file_deleted', (data) => {
    loadFiles()
  })

  socket.value.on('device_update', (data) => {
    refreshDevices()
  })

  socket.value.on('device_offline', (data) => {
    devices.value = devices.value.filter(d => d.ip !== data.ip)
  })
}

// 生命周期
onMounted(() => {
  loadDeviceInfo()
  loadFiles()
  initSocket()
  
  // 定时刷新
  const interval = setInterval(() => {
    refreshDevices()
  }, 5000)
  
  onUnmounted(() => {
    clearInterval(interval)
    socket.value?.disconnect()
  })
})
</script>
```

### `frontend/src/components/DeviceList.vue`

```vue
<template>
  <section class="card device-card">
    <div class="card-header">
      <h2>
        <span class="icon">📱</span>
        附近设备
      </h2>
      <span class="badge">{{ devices.length }}</span>
      <button class="btn-text" @click="$emit('refresh')">
        🔄 刷新
      </button>
    </div>

    <div v-if="devices.length === 0" class="empty-state">
      <div class="empty-icon">🔍</div>
      <p>正在搜索附近设备...</p>
      <p class="hint">请确保设备在同一WiFi网络</p>
    </div>

    <div v-else class="device-grid">
      <div
        v-for="device in devices"
        :key="device.id"
        class="device-item"
        :class="{ active: selected?.id === device.id }"
        @click="$emit('select', device)"
      >
        <div class="device-icon">💻</div>
        <div class="device-name">{{ device.name }}</div>
        <div class="device-ip">{{ device.ip }}:{{ device.port }}</div>
        <div v-if="selected?.id === device.id" class="selected-badge">
          ✓ 已选择
        </div>
      </div>
    </div>

    <div v-if="selected" class="selection-info">
      <p>文件将发送到: <strong>{{ selected.name }}</strong></p>
      <button class="btn-text" @click="$emit('select', selected)">
        取消选择
      </button>
    </div>
  </section>
</template>

<script setup>
defineProps({
  devices: {
    type: Array,
    default: () => []
  },
  selected: {
    type: Object,
    default: null
  }
})

defineEmits(['select', 'refresh'])
</script>

<style scoped>
.device-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}

.card-header h2 {
  font-size: 18px;
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
}

.badge {
  background: var(--primary);
  color: white;
  padding: 2px 10px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 600;
}

.btn-text {
  margin-left: auto;
  background: none;
  border: none;
  color: var(--primary);
  cursor: pointer;
  font-size: 14px;
  padding: 4px 8px;
  border-radius: 6px;
  transition: background 0.2s;
}

.btn-text:hover {
  background: var(--primary-light);
}

.device-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: 12px;
}

.device-item {
  background: var(--bg);
  border-radius: 16px;
  padding: 20px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s ease;
  border: 2px solid transparent;
  position: relative;
}

.device-item:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.08);
}

.device-item.active {
  border-color: var(--primary);
  background: rgba(124, 58, 237, 0.05);
}

.device-icon {
  font-size: 40px;
  margin-bottom: 8px;
}

.device-name {
  font-weight: 600;
  font-size: 14px;
  margin-bottom: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.device-ip {
  font-size: 12px;
  color: var(--text-secondary);
}

.selected-badge {
  position: absolute;
  top: 8px;
  right: 8px;
  background: var(--primary);
  color: white;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
}

.empty-state {
  text-align: center;
  padding: 40px;
  color: var(--text-secondary);
}

.empty-icon {
  font-size: 48px;
  margin-bottom: 16px;
  opacity: 0.5;
}

.hint {
  font-size: 13px;
  margin-top: 8px;
  opacity: 0.7;
}

.selection-info {
  margin-top: 16px;
  padding: 12px;
  background: var(--primary-light);
  border-radius: 12px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 14px;
}
</style>
```

### `frontend/src/components/FileUpload.vue`

```vue
<template>
  <section class="card upload-card">
    <div class="card-header">
      <h2>
        <span class="icon">📤</span>
        {{ targetDevice ? `发送到 ${targetDevice.name}` : '上传文件' }}
      </h2>
    </div>

    <div
      class="upload-zone"
      :class="{ dragover: isDragging }"
      @click="triggerFileInput"
      @drop.prevent="handleDrop"
      @dragover.prevent="isDragging = true"
      @dragleave.prevent="isDragging = false"
    >
      <input
        ref="fileInput"
        type="file"
        multiple
        @change="handleFileSelect"
        style="display: none"
      />
      
      <div class="upload-content">
        <span class="upload-icon">📁</span>
        <p class="upload-title">
          {{ isUploading ? '正在上传...' : '点击或拖拽文件到这里' }}
        </p>
        <p class="upload-hint">
          {{ targetDevice ? `文件将发送至 ${targetDevice.ip}` : '文件将保存到本机' }}
        </p>
      </div>

      <!-- 进度条 -->
      <div v-if="isUploading" class="progress-wrapper">
        <div class="progress-info">
          <span class="filename">{{ currentFile }}</span>
          <span class="percent">{{ progress }}%</span>
        </div>
        <div class="progress-bar">
          <div class="progress-fill" :style="{ width: progress + '%' }"></div>
        </div>
      </div>
    </div>

    <!-- 上传队列 -->
    <div v-if="queue.length > 0 && !isUploading" class="queue-info">
      <p>等待上传: {{ queue.length }} 个文件</p>
    </div>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import axios from 'axios'

const props = defineProps({
  targetDevice: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['upload-success', 'upload-error'])

const fileInput = ref(null)
const isDragging = ref(false)
const isUploading = ref(false)
const progress = ref(0)
const currentFile = ref('')
const queue = ref([])

function triggerFileInput() {
  if (!isUploading.value) {
    fileInput.value.click()
  }
}

function handleDrop(e) {
  isDragging.value = false
  const files = Array.from(e.dataTransfer.files)
  handleFiles(files)
}

function handleFileSelect(e) {
  const files = Array.from(e.target.files)
  handleFiles(files)
  e.target.value = '' // 重置input
}

async function handleFiles(files) {
  // 添加到队列
  queue.value.push(...files)
  
  // 开始处理队列
  if (!isUploading.value) {
    processQueue()
  }
}

async function processQueue() {
  if (queue.value.length === 0) return
  
  isUploading.value = true
  const file = queue.value.shift()
  currentFile.value = file.name
  progress.value = 0
  
  try {
    if (props.targetDevice) {
      // 发送到其他设备
      await uploadToDevice(file, props.targetDevice)
    } else {
      // 上传到本机
      await uploadToLocal(file)
    }
    
    emit('upload-success', { name: file.name })
  } catch (error) {
    emit('upload-error', error.message || '上传失败')
  } finally {
    isUploading.value = false
    progress.value = 0
    
    // 继续处理队列
    if (queue.value.length > 0) {
      setTimeout(processQueue, 100)
    }
  }
}

function uploadToLocal(file) {
  return new Promise((resolve, reject) => {
    const formData = new FormData()
    formData.append('file', file)
    
    const xhr = new XMLHttpRequest()
    
    xhr.upload.addEventListener('progress', (e) => {
      if (e.lengthComputable) {
        progress.value = Math.round((e.loaded / e.total) * 100)
      }
    })
    
    xhr.addEventListener('load', () => {
      if (xhr.status === 201 || xhr.status === 200) {
        resolve()
      } else {
        reject(new Error(`HTTP ${xhr.status}`))
      }
    })
    
    xhr.addEventListener('error', () => reject(new Error('Network error')))
    
    xhr.open('POST', '/api/files/upload')
    xhr.send(formData)
  })
}

async function uploadToDevice(file, device) {
  // 跨设备上传：直接发送到目标设备的API
  const formData = new FormData()
  formData.append('file', file)
  
  // 使用代理或直连
  const url = props.targetDevice 
    ? `http://${device.ip}:${device.port}/api/files/upload`
    : '/api/files/upload'
  
  // 注意：跨域需要目标设备允许，或通过后端转发
  // 这里简化处理，实际生产环境建议通过后端转发
  await axios.post(url, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (e.total) {
        progress.value = Math.round((e.loaded / e.total) * 100)
      }
    },
    timeout: 30000
  })
}
</script>

<style scoped>
.upload-card {
  margin-bottom: 20px;
}

.card-header {
  margin-bottom: 20px;
}

.card-header h2 {
  font-size: 18px;
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
}

.upload-zone {
  border: 3px dashed var(--primary-light);
  border-radius: 20px;
  padding: 48px 32px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s ease;
  background: linear-gradient(135deg, rgba(124,58,237,0.03) 0%, rgba(167,139,250,0.03) 100%);
  position: relative;
  overflow: hidden;
}

.upload-zone:hover:not(.uploading) {
  border-color: var(--primary);
  background: linear-gradient(135deg, rgba(124,58,237,0.06) 0%, rgba(167,139,250,0.06) 100%);
  transform: translateY(-2px);
}

.upload-zone.dragover {
  border-color: var(--primary);
  background: rgba(124, 58, 237, 0.1);
  transform: scale(1.02);
}

.upload-icon {
  font-size: 64px;
  display: block;
  margin-bottom: 16px;
}

.upload-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text);
  margin-bottom: 8px;
}

.upload-hint {
  font-size: 14px;
  color: var(--text-secondary);
}

.progress-wrapper {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  padding: 20px 32px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
}

.progress-info {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 14px;
}

.progress-info .filename {
  color: var(--text);
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 70%;
}

.progress-info .percent {
  color: var(--primary);
  font-weight: 600;
}

.progress-bar {
  height: 6px;
  background: var(--border);
  border-radius: 3px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--primary) 0%, var(--primary-light) 100%);
  border-radius: 3px;
  transition: width 0.3s ease;
}

.queue-info {
  margin-top: 16px;
  padding: 12px;
  background: var(--bg);
  border-radius: 12px;
  text-align: center;
  font-size: 14px;
  color: var(--text-secondary);
}
</style>
```

### `frontend/src/components/FileList.vue`

```vue
<template>
  <section class="card file-card">
    <div class="card-header">
      <h2>
        <span class="icon">📥</span>
        接收的文件
      </h2>
      <span class="badge">{{ files.length }}</span>
      <span v-if="totalSize" class="size-total">{{ totalSize }}</span>
      <button class="btn-text" @click="$emit('refresh')">
        🔄 刷新
      </button>
    </div>

    <div v-if="loading" class="loading-state">
      <div class="spinner"></div>
      <p>加载中...</p>
    </div>

    <div v-else-if="files.length === 0" class="empty-state">
      <div class="empty-icon">📂</div>
      <p>暂无文件</p>
      <p class="hint">上传的文件将显示在这里</p>
    </div>

    <ul v-else class="file-list">
      <li
        v-for="file in files"
        :key="file.id"
        class="file-item"
      >
        <div 
          class="file-icon" 
          :style="{ background: getIconBg(file.type), color: getIconColor(file.type) }"
        >
          {{ getFileIcon(file) }}
        </div>
        
        <div class="file-info">
          <div class="file-name" :title="file.name">{{ file.name }}</div>
          <div class="file-meta">
            <span>{{ file.size_formatted }}</span>
            <span>{{ formatTime(file.modified_at) }}</span>
            <span class="file-type">{{ file.extension.toUpperCase() }}</span>
          </div>
        </div>

        <div class="file-actions">
          <button 
            class="btn-action preview" 
            @click="preview(file)"
            v-if="isPreviewable(file)"
            title="预览"
          >
            👁️
          </button>
          <button 
            class="btn-action download" 
            @click="$emit('download', file)"
            title="下载"
          >
            ⬇️
          </button>
          <button 
            class="btn-action delete" 
            @click="confirmDelete(file)"
            title="删除"
          >
            🗑️
          </button>
        </div>
      </li>
    </ul>
  </section>
</template>

<script setup>
defineProps({
  files: {
    type: Array,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  },
  totalSize: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['refresh', 'delete', 'download'])

const fileTypeConfig = {
  image: { icon: '🖼️', bg: '#f3e8ff', color: '#7c3aed' },
  video: { icon: '🎬', bg: '#fee2e2', color: '#dc2626' },
  audio: { icon: '🎵', bg: '#dcfce7', color: '#16a34a' },
  archive: { icon: '📦', bg: '#fef3c7', color: '#d97706' },
  document: { icon: '📝', bg: '#dbeafe', color: '#2563eb' },
  code: { icon: '💻', bg: '#e0e7ff', color: '#4f46e5' },
  app: { icon: '📱', bg: '#d1fae5', color: '#059669' },
  unknown: { icon: '📄', bg: '#f3f4f6', color: '#6b7280' }
}

function getFileIcon(file) {
  return fileTypeConfig[file.type]?.icon || '📄'
}

function getIconBg(type) {
  return fileTypeConfig[type]?.bg || '#f3f4f6'
}

function getIconColor(type) {
  return fileTypeConfig[type]?.color || '#6b7280'
}

function isPreviewable(file) {
  return ['image', 'video'].includes(file.type)
}

function preview(file) {
  if (file.type === 'image') {
    window.open(`/api/files/${encodeURIComponent(file.name)}/preview`, '_blank')
  }
}

function formatTime(isoString) {
  const date = new Date(isoString)
  const now = new Date()
  const diff = now - date
  
  // 小于1小时显示"刚刚"或分钟
  if (diff < 60000) return '刚刚'
  if (diff < 3600000) return `${Math.floor(diff/60000)}分钟前`
  if (diff < 86400000) return `${Math.floor(diff/3600000)}小时前`
  
  return date.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
}

function confirmDelete(file) {
  if (confirm(`确定要删除 "${file.name}" 吗？`)) {
    emit('delete', file)
  }
}
</script>

<style scoped>
.file-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}

.card-header h2 {
  font-size: 18px;
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
}

.badge {
  background: var(--primary);
  color: white;
  padding: 2px 10px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 600;
}

.size-total {
  margin-left: auto;
  font-size: 13px;
  color: var(--text-secondary);
  background: var(--bg);
  padding: 4px 12px;
  border-radius: 12px;
}

.btn-text {
  background: none;
  border: none;
  color: var(--primary);
  cursor: pointer;
  font-size: 14px;
  padding: 4px 8px;
  border-radius: 6px;
  transition: background 0.2s;
}

.btn-text:hover {
  background: var(--primary-light);
}

.loading-state {
  text-align: center;
  padding: 60px;
  color: var(--text-secondary);
}

.spinner {
  width: 40px;
  height: 40px;
  border: 3px solid var(--border);
  border-top-color: var(--primary);
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin: 0 auto 16px;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.empty-state {
  text-align: center;
  padding: 60px;
  color: var(--text-secondary);
}

.empty-icon {
  font-size: 56px;
  margin-bottom: 16px;
  opacity: 0.4;
}

.hint {
  font-size: 13px;
  margin-top: 8px;
  opacity: 0.7;
}

.file-list {
  list-style: none;
}

.file-item {
  display: flex;
  align-items: center;
  padding: 16px;
  background: var(--bg);
  border-radius: 16px;
  margin-bottom: 12px;
  transition: all 0.3s ease;
  animation: slideIn 0.3s ease;
}

@keyframes slideIn {
  from {
    opacity: 0;
    transform: translateX(-20px);
  }
  to {
    opacity: 1;
    transform: translateX(0);
  }
}

.file-item:hover {
  transform: translateX(4px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.08);
}

.file-icon {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
  margin-right: 16px;
  flex-shrink: 0;
}

.file-info {
  flex: 1;
  min-width: 0;
}

.file-name {
  font-weight: 600;
  font-size: 15px;
  margin-bottom: 6px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.file-meta {
  font-size: 12px;
  color: var(--text-secondary);
  display: flex;
  gap: 12px;
  align-items: center;
}

.file-type {
  background: var(--border);
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 600;
  text-transform: uppercase;
}

.file-actions {
  display: flex;
  gap: 8px;
}

.btn-action {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  border: none;
  background: white;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  transition: all 0.2s;
  box-shadow: 0 2px 8px rgba(0,0,0,0.06);
}

.btn-action:hover {
  transform: scale(1.1);
}

.btn-action.download:hover {
  background: var(--primary);
  color: white;
}

.btn-action.delete:hover {
  background: var(--error);
  color: white;
}

.btn-action.preview:hover {
  background: var(--success);
  color: white;
}
</style>
```

### `frontend/src/components/QRModal.vue`

```vue
<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="show" class="modal-overlay" @click="close">
        <div class="modal-content" @click.stop>
          <h3>📱 扫码连接</h3>
          <div class="qr-wrapper">
            <QrcodeVue :value="url" :size="200" level="H" />
          </div>
          <p class="url-text">{{ url }}</p>
          <p class="hint">使用手机浏览器扫描二维码快速连接</p>
          <button class="btn-close" @click="close">关闭</button>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import QrcodeVue from 'qrcode.vue'

const props = defineProps({
  show: {
    type: Boolean,
    default: false
  },
  url: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:show'])

function close() {
  emit('update:show', false)
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.6);
  backdrop-filter: blur(8px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 20px;
}

.modal-content {
  background: white;
  border-radius: 24px;
  padding: 32px;
  text-align: center;
  max-width: 90%;
  width: 360px;
  box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
}

.modal-content h3 {
  margin: 0 0 20px;
  font-size: 20px;
  color: var(--text);
}

.qr-wrapper {
  padding: 20px;
  background: white;
  border-radius: 16px;
  box-shadow: 0 4px 20px rgba(0,0,0,0.08);
  display: inline-block;
  margin-bottom: 20px;
}

.url-text {
  font-family: monospace;
  font-size: 13px;
  color: var(--primary);
  background: var(--bg);
  padding: 8px 16px;
  border-radius: 8px;
  margin-bottom: 12px;
  word-break: break-all;
}

.hint {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 24px;
}

.btn-close {
  width: 100%;
  padding: 14px;
  background: var(--primary);
  color: white;
  border: none;
  border-radius: 12px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.btn-close:hover {
  background: var(--primary-dark);
  transform: translateY(-1px);
}

/* Transition animations */
.modal-enter-active,
.modal-leave-active {
  transition: all 0.3s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
  transform: scale(0.95);
}

.modal-enter-to,
.modal-leave-from {
  opacity: 1;
  transform: scale(1);
}
</style>
```

### `frontend/src/styles/main.css` (全局样式)

```css
:root {
  --primary: #7c3aed;
  --primary-dark: #6d28d9;
  --primary-light: #ddd6fe;
  --bg: #f5f5f7;
  --card: #ffffff;
  --text: #111827;
  --text-secondary: #6b7280;
  --border: #e5e7eb;
  --success: #10b981;
  --error: #ef4444;
  --warning: #f59e0b;
}

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
  -webkit-tap-highlight-color: transparent;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.6;
  min-height: 100vh;
  -webkit-font-smoothing: antialiased;
}

#app {
  min-height: 100vh;
}

.app {
  max-width: 900px;
  margin: 0 auto;
  padding: 20px;
}

/* Header */
.header {
  text-align: center;
  padding: 30px 0 40px;
}

.logo-section {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  margin-bottom: 16px;
}

.logo {
  font-size: 40px;
}

.header h1 {
  font-size: 32px;
  font-weight: 800;
  background: linear-gradient(135deg, var(--primary) 0%, var(--primary-dark) 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  letter-spacing: -0.5px;
}

.device-info {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  background: var(--card);
  padding: 10px 20px;
  border-radius: 30px;
  font-size: 14px;
  color: var(--text-secondary);
  box-shadow: 0 2px 12px rgba(0,0,0,0.06);
}

.status-dot {
  width: 8px;
  height: 8px;
  background: var(--success);
  border-radius: 50%;
  position: relative;
}

.status-dot::after {
  content: '';
  position: absolute;
  top: -4px;
  left: -4px;
  right: -4px;
  bottom: -4px;
  border-radius: 50%;
  border: 2px solid var(--success);
  animation: pulse 2s infinite;
}

.status-dot.offline {
  background: var(--text-secondary);
}

.status-dot.offline::after {
  display: none;
}

@keyframes pulse {
  0% { transform: scale(0.8); opacity: 1; }
  100% { transform: scale(1.3); opacity: 0; }
}

.divider {
  opacity: 0.3;
}

.ip {
  font-family: monospace;
  font-size: 13px;
}

.btn-icon {
  background: none;
  border: none;
  font-size: 20px;
  cursor: pointer;
  padding: 4px;
  border-radius: 6px;
  transition: background 0.2s;
  margin-left: 4px;
}

.btn-icon:hover {
  background: var(--primary-light);
}

/* Main content */
.main {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* Card base */
.card {
  background: var(--card);
  border-radius: 24px;
  padding: 28px;
  box-shadow: 0 4px 24px rgba(0,0,0,0.06);
}

/* Toast notifications */
.toast-container {
  position: fixed;
  bottom: 24px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 1001;
  display: flex;
  flex-direction: column;
  gap: 10px;
  pointer-events: none;
}

.toast {
  background: var(--text);
  color: white;
  padding: 14px 28px;
  border-radius: 30px;
  font-size: 14px;
  font-weight: 500;
  box-shadow: 0 8px 30px rgba(0,0,0,0.2);
  pointer-events: auto;
  min-width: 200px;
  text-align: center;
}

.toast.success {
  background: var(--success);
}

.toast.error {
  background: var(--error);
}

.toast.warning {
  background: var(--warning);
  color: var(--text);
}

/* Toast transitions */
.toast-enter-active,
.toast-leave-active {
  transition: all 0.3s ease;
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(20px) scale(0.9);
}

/* Responsive */
@media (max-width: 640px) {
  .app {
    padding: 16px;
  }
  
  .header {
    padding: 20px 0 30px;
  }
  
  .header h1 {
    font-size: 24px;
  }
  
  .device-info {
    font-size: 12px;
    padding: 8px 16px;
    flex-wrap: wrap;
    justify-content: center;
  }
  
  .card {
    padding: 20px;
    border-radius: 20px;
  }
}
```

## 一键启动脚本

### `start.py` (项目根目录)

```python
#!/usr/bin/env python3
"""
LocalSend Clone - 一键启动脚本
支持开发模式和生产模式
"""

import os
import sys
import subprocess
import argparse
import time
import signal

def check_dependencies():
    """检查并安装依赖"""
    print("🔍 检查依赖...")
    
    # 后端依赖
    try:
        import flask
        import flask_cors
        import flask_socketio
    except ImportError:
        print("📦 安装后端依赖...")
        subprocess.run([sys.executable, "-m", "pip", "install", 
                       "flask", "flask-cors", "flask-socketio", 
                       "werkzeug", "qrcode[pil]"], check=True)
    
    # 检查前端
    frontend_dir = os.path.join(os.path.dirname(__file__), "frontend")
    if not os.path.exists(os.path.join(frontend_dir, "node_modules")):
        if os.path.exists(os.path.join(frontend_dir, "package.json")):
            print("📦 安装前端依赖...")
            subprocess.run(["npm", "install"], cwd=frontend_dir, check=True)

def start_backend():
    """启动后端服务"""
    backend_dir = os.path.join(os.path.dirname(__file__), "backend")
    env = os.environ.copy()
    env["PYTHONPATH"] = backend_dir
    
    return subprocess.Popen(
        [sys.executable, "app.py"],
        cwd=backend_dir,
        env=env
    )

def start_frontend():
    """启动前端开发服务器"""
    frontend_dir = os.path.join(os.path.dirname(__file__), "frontend")
    return subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=frontend_dir
    )

def build_frontend():
    """构建前端生产版本"""
    frontend_dir = os.path.join(os.path.dirname(__file__), "frontend")
    print("🔨 构建前端...")
    result = subprocess.run(["npm", "run", "build"], cwd=frontend_dir)
    return result.returncode == 0

def main():
    parser = argparse.ArgumentParser(description="LocalSend Clone 启动器")
    parser.add_argument("--prod", action="store_true", help="生产模式（仅后端+静态文件）")
    parser.add_argument("--build", action="store_true", help="构建前端")
    args = parser.parse_args()
    
    check_dependencies()
    
    if args.build:
        build_frontend()
        return
    
    if args.prod:
        # 生产模式：确保前端已构建
        dist_dir = os.path.join(os.path.dirname(__file__), "frontend", "dist")
        if not os.path.exists(dist_dir):
            print("⚠️  前端未构建，正在构建...")
            if not build_frontend():
                print("❌ 构建失败")
                return
        
        print("🚀 启动生产模式...")
        backend = start_backend()
        
        try:
            backend.wait()
        except KeyboardInterrupt:
            print("\n👋 正在关闭...")
            backend.terminate()
    else:
        # 开发模式：同时启动前后端
        print("🚀 启动开发模式...")
        print("   后端: http://localhost:5000")
        print("   前端: http://localhost:5173")
        print("   按 Ctrl+C 停止所有服务\n")
        
        backend = start_backend()
        time.sleep(2)  # 等待后端启动
        frontend = start_frontend()
        
        def signal_handler(sig, frame):
            print("\n👋 正在关闭服务...")
            backend.terminate()
            frontend.terminate()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        
        try:
            # 等待任意进程结束
            while True:
                if backend.poll() is not None:
                    print("⚠️  后端服务已停止")
                    frontend.terminate()
                    break
                if frontend.poll() is not None:
                    print("⚠️  前端服务已停止")
                    backend.terminate()
                    break
                time.sleep(1)
        except KeyboardInterrupt:
            signal_handler(None, None)

if __name__ == "__main__":
    main()
```

## 启动方式

```bash
# 1. 开发模式（推荐开发时使用）
# 前后端分离运行，前端有热更新
python start.py

# 2. 生产模式
# 前端构建为静态文件，由后端统一服务
python start.py --prod

# 3. 仅构建前端
python start.py --build
```

## 架构优势

| 特性           | 前后端分离前       | 前后端分离后                 |
| -------------- | ------------------ | ---------------------------- |
| **开发体验**   | 修改前端需重启后端 | 前端热更新，独立开发         |
| **代码组织**   | 混合在一起         | 清晰分层，易于维护           |
| **技术栈**     | 受限               | 前端可用Vue生态，后端专注API |
| **部署灵活性** | 单一服务           | 可独立部署，支持CDN          |
| **团队协作**   | 冲突多             | 前后端可并行开发             |
| **性能**       | 服务端渲染         | 客户端渲染+CDN缓存           |

这个架构完全实现了LocalSend的核心功能，同时具备了现代化Web应用的工程化优势。