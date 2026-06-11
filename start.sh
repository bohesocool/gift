#!/bin/bash

echo ""
echo "╔══════════════════════════════════════╗"
echo "║     🌿 薄荷CLI共享池 启动脚本        ║"
echo "╚══════════════════════════════════════╝"
echo ""

# 进入脚本目录
cd "$(dirname "$0")"

# 检查Python
if ! command -v python3 &> /dev/null; then
    echo "[错误] 未找到Python3，请先安装"
    exit 1
fi

# 进入后端目录
cd backend

# 创建虚拟环境
if [ ! -d "venv" ]; then
    echo "[信息] 创建虚拟环境..."
    python3 -m venv venv
fi

# 激活虚拟环境
source venv/bin/activate
export PYTHONUTF8=1

# 安装依赖
echo "[信息] 安装依赖..."
pip install -r requirements.txt -q || pip install -r requirements.txt -q -i https://pypi.tuna.tsinghua.edu.cn/simple

# 创建数据目录
mkdir -p data

# 启动服务
echo ""
echo "[信息] 启动服务..."
echo "[信息] 访问地址: http://localhost:8181"
echo "[信息] 按 Ctrl+C 停止服务"
echo ""

python main.py

