#!/bin/bash
# ============================================
# LocalSend 生产模式一键启动脚本 (macOS/Linux)
# ============================================

set -e

echo "🚀 启动 LocalSend 生产模式..."

# 获取脚本所在目录
SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" &>/dev/null && pwd)
cd "$SCRIPT_DIR"

# 检查 conda 是否安装
if ! command -v conda &> /dev/null; then
    echo "❌ 错误: 未找到 conda，请先安装 Anaconda 或 Miniconda"
    exit 1
fi

# 激活 conda 环境
echo "📦 激活 Python 环境..."
if conda info --envs | grep -q "local-send"; then
    source "$(conda info --base)/etc/profile.d/conda.sh"
    conda activate local-send
else
    echo "❌ 错误: 未找到 local-send 环境，请先创建"
    echo "   运行: conda create -n local-send python=3.12"
    exit 1
fi

# 检查前端是否已构建
if [ ! -d "frontend/dist" ]; then
    echo "🔧 前端未构建，开始构建..."
    if command -v npm &> /dev/null; then
        cd frontend
        npm install 2>/dev/null || true
        npm run build
        cd ..
    else
        echo "❌ 错误: 未找到 npm，无法构建前端"
        exit 1
    fi
else
    echo "✅ 前端已构建"
fi

# 启动后端服务
echo "🔌 启动后端服务..."
cd backend
python app.py
