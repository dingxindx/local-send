## LocalSend

文件传输工具 - 前后端分离架构

### 技术栈

- **后端**: Python 3 + Flask
- **前端**: Vue 3 + Vite

### 项目结构

```
├── backend/
│   ├── api/           # REST API 路由
│   │   ├── files.py   # 文件管理接口
│   │   └── devices.py # 设备管理接口
│   ├── services/      # 业务服务
│   ├── utils/         # 工具函数
│   └── app.py         # 后端入口
├── frontend/
│   ├── src/           # 前端源码
│   │   ├── App.vue    # 主组件
│   │   └── main.js    # 入口文件
│   ├── index.html     # HTML 模板
│   ├── vite.config.js # Vite 配置
│   └── package.json   # 前端依赖
├── LocalSend_Files/   # 上传文件存储目录
└── README.md
```

### 环境准备

```shell
# 创建 Python 环境
conda create -n local-send python=3.12
conda activate local-send

# 安装后端依赖
pip install flask flask-cors flask-socketio

# 安装前端依赖
cd frontend
npm install
```

### 开发模式

**1. 启动后端服务**

```shell
cd backend
python app.py
```

后端服务运行在 `http://localhost:5000`

**2. 启动前端开发服务器**

```shell
cd frontend
npm run dev
```

前端运行在 `http://localhost:5173`

### 生产构建

```shell
# 构建前端
cd frontend
npm run build

# 启动后端（自动提供静态文件）
cd backend
python app.py
```

访问 `http://localhost:5000` 即可使用

### API 接口

| 接口 | 方法 | 描述 |
|------|------|------|
| `/api/files` | GET | 获取文件列表 |
| `/api/files/upload` | POST | 上传文件 |
| `/api/files/download/{filename}` | GET | 下载文件 |
| `/api/files/{filename}` | DELETE | 删除文件 |

### 功能特性

- ✅ 文件上传/下载
- ✅ 文件列表展示
- ✅ 文件删除（带确认提示）
- ✅ 拖拽上传
- ✅ 响应式界面

---

### 🖥️ Windows 平台运行指南

#### 前置条件

1. **安装 Anaconda**
   - 下载地址：[Anaconda 官方下载](https://www.anaconda.com/products/individual)
   - 安装时勾选 "Add Anaconda to my PATH environment variable"
   - 建议安装路径：`C:\Users\你的用户名\anaconda3`

2. **安装 Node.js**
   - 下载地址：[Node.js 官方下载](https://nodejs.org/)
   - 选择 LTS 版本（建议 20.x 或更高）
   - 安装时勾选 "Automatically install the necessary tools"

3. **安装 Git（可选）**
   - 用于克隆项目：[Git 官方下载](https://git-scm.com/download/win)

#### 步骤一：克隆或下载项目

```powershell
# 方法1：使用 Git 克隆（推荐）
git clone <项目仓库地址>
cd local-send

# 方法2：直接解压项目压缩包
# 解压后打开命令提示符，进入项目目录
cd C:\path\to\local-send
```

#### 步骤二：创建并配置 Python 环境

```powershell
# 打开 "Anaconda Prompt (anaconda3)" 或普通命令提示符

# 创建虚拟环境
conda create -n local-send python=3.12 -y

# 激活虚拟环境
conda activate local-send

# 安装后端依赖
pip install flask flask-cors flask-socketio
```

#### 步骤三：安装前端依赖

```powershell
# 进入前端目录
cd frontend

# 安装依赖（首次运行需要几分钟）
npm install

# 回到项目根目录
cd ..
```

#### 步骤四：启动服务

**方式 A：开发模式（推荐调试使用）**

需要打开 **两个命令窗口**：

**窗口1 - 启动后端服务：**
```powershell
# 激活环境
conda activate local-send

# 进入后端目录
cd backend

# 启动服务
python app.py
```

**窗口2 - 启动前端开发服务器：**
```powershell
# 进入前端目录
cd frontend

# 启动开发服务器
npm run dev
```

**方式 B：生产模式（单窗口运行）**

```powershell
# 1. 构建前端
cd frontend
npm run build
cd ..

# 2. 启动后端（自动提供静态文件）
conda activate local-send
cd backend
python app.py
```

#### 步骤五：访问应用

| 运行模式 | 访问地址 |
|---------|---------|
| 开发模式 | 前端: `http://localhost:5173`<br>后端API: `http://localhost:5000/api` |
| 生产模式 | 直接访问: `http://localhost:5000` |

#### Windows 常见问题解决

**1. 端口被占用**

```powershell
# 查找占用 5000 端口的进程
netstat -ano | findstr :5000

# 终止进程（将 <PID> 替换为实际进程ID）
taskkill /F /PID <PID>
```

**2. npm 安装失败**

```powershell
# 尝试使用淘宝镜像
npm install --registry=https://registry.npmmirror.com

# 或配置永久镜像
npm config set registry https://registry.npmmirror.com
```

**3. Python 命令找不到**

- 确保已激活 conda 环境：`conda activate local-send`
- 或使用完整路径：`C:\Users\你的用户名\anaconda3\envs\local-send\python.exe app.py`

**4. 防火墙阻止连接**

- 运行时若出现防火墙提示，选择 "允许访问"
- 或手动在 Windows Defender 防火墙中添加规则，允许 5000 和 5173 端口

**5. 文件上传失败**

- 检查 `LocalSend_Files` 目录是否有写入权限
- 右键目录 → 属性 → 安全 → 确保当前用户有 "写入" 权限

#### 开机自启配置（可选）

1. 创建启动脚本 `start_localsend.bat`：

```bat
@echo off
cd /d "C:\path\to\local-send"
call conda activate local-send
cd backend
python app.py
pause
```

2. 将脚本快捷方式添加到：
   - `C:\Users\你的用户名\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup`

#### 卸载项目

```powershell
# 删除 conda 环境
conda deactivate
conda env remove -n local-send -y

# 删除项目文件夹
# 手动删除项目目录即可
```

---

### 📝 命令速查

```powershell
# 激活环境
conda activate local-send

# 启动后端
cd backend && python app.py

# 启动前端
cd frontend && npm run dev

# 构建前端
cd frontend && npm run build
```
