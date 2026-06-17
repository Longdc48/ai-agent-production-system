#!/bin/bash
# ===================================================
#  后端一键启动脚本 (Git Bash)
#  用法: bash start.sh
# ===================================================
set -e

cd "$(dirname "$0")"

echo "🚀 启动 AI Agent 工业生产优化系统 — 后端..."
echo ""

# 检查 .venv
if [ ! -d ".venv" ]; then
    echo "❌ .venv 不存在，请先运行: pip install -r requirements.txt"
    exit 1
fi

# 修复 Windows GBK 编码问题
export PYTHONIOENCODING=utf-8

# 激活虚拟环境
source .venv/Scripts/activate

echo "✔ Python: $(python --version)"
echo "✔ FastAPI + Uvicorn 启动中..."
echo ""
echo "   📡 API 文档: http://localhost:8000/docs"
echo "   ❤️  Health:  http://localhost:8000/health"
echo "   🔌 WebSocket: ws://localhost:8000/ws"
echo ""

python -m uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
