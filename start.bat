@echo off
chcp 65001 >nul
echo.
echo ╔══════════════════════════════════════╗
echo ║     🌿 薄荷CLI共享池 启动脚本        ║
echo ╚══════════════════════════════════════╝
echo.

REM 检查是否安装Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到Python，请先安装Python 3.11+
    pause
    exit /b 1
)

REM 进入后端目录
cd /d "%~dp0backend"

REM 检查虚拟环境
if not exist "venv" (
    echo [信息] 创建虚拟环境...
    python -m venv venv
)

REM 激活虚拟环境
call venv\Scripts\activate.bat
set PYTHONUTF8=1

REM 安装依赖
echo [信息] 安装依赖...
pip install -r requirements.txt -q || pip install -r requirements.txt -q -i https://pypi.tuna.tsinghua.edu.cn/simple

REM 创建数据目录
if not exist "data" mkdir data

REM 启动服务
echo.
echo [信息] 启动服务...
echo [信息] 访问地址: http://localhost:8181
echo [信息] 按 Ctrl+C 停止服务
echo.
python main.py

