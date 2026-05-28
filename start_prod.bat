@echo off
REM ============================================
REM LocalSend 生产模式一键启动脚本 (Windows)
REM ============================================

chcp 65001 >nul
setlocal enabledelayedexpansion

echo.
echo 🚀 启动 LocalSend 生产模式...
echo.

REM 获取脚本所在目录
set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"

REM 检查 conda 是否安装
where conda >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ 错误: 未找到 conda，请先安装 Anaconda 或 Miniconda
    echo    下载地址: https://www.anaconda.com/products/individual
    pause
    exit /b 1
)

REM 激活 conda 环境
echo 📦 激活 Python 环境...
call conda activate local-send
if %errorlevel% neq 0 (
    echo ❌ 错误: 未找到 local-send 环境，请先创建
    echo    运行: conda create -n local-send python=3.12
    pause
    exit /b 1
)

REM 检查前端是否已构建
if not exist "frontend\dist" (
    echo 🔧 前端未构建，开始构建...
    
    where npm >nul 2>&1
    if %errorlevel% neq 0 (
        echo ❌ 错误: 未找到 npm，无法构建前端
        echo    下载地址: https://nodejs.org/
        pause
        exit /b 1
    )
    
    cd frontend
    if not exist "node_modules" (
        echo    安装前端依赖...
        npm install --registry=https://registry.npmmirror.com
    )
    echo    构建前端...
    npm run build
    cd ..
    echo ✅ 前端构建完成
) else (
    echo ✅ 前端已构建
)

REM 启动后端服务
echo.
echo 🔌 启动后端服务...
echo 访问地址: http://localhost:5000
echo.
cd backend
python app.py

endlocal
pause
