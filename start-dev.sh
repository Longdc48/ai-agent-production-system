#!/bin/bash
# ===================================================
#  一键启动开发环境 (Git Bash / VS Code 终端)
#  用法: bash start-dev.sh
#
#  同时启动后端 (port 8000) 和前端 (port 5173)
#  按 Ctrl+C 停止所有服务
# ===================================================
set -e

# ── 确保 Node.js 在 PATH 上 ──
export PATH="$PATH:/c/Program Files/nodejs"

# ── 修复 Windows GBK 编码问题 ──
export PYTHONIOENCODING=utf-8

ROOT="$(cd "$(dirname "$0")" && pwd)"

echo "╔══════════════════════════════════════════════╗"
echo "║  🏭 AI Agent 工业生产优化系统 — 开发模式      ║"
echo "╚══════════════════════════════════════════════╝"
echo ""

cleanup() {
    echo ""
    echo "🛑 停止所有服务..."
    kill $BACKEND_PID 2>/dev/null || true
    kill $FRONTEND_PID 2>/dev/null || true
    exit 0
}
trap cleanup INT

# ── 后端 ──
echo "▶ 启动后端 (FastAPI + Uvicorn)..."
cd "$ROOT/backend"
if [ ! -d ".venv" ]; then
    echo "❌ backend/.venv 不存在！"
    exit 1
fi
source .venv/Scripts/activate
python -m uvicorn src.main:app --reload --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!
cd "$ROOT"

# ── 前端 ──
echo "▶ 启动前端 (Vite + React)..."
cd "$ROOT/frontend"
if [ ! -d "node_modules" ]; then
    echo "   安装前端依赖..."
    npm install
fi
npm run dev &
FRONTEND_PID=$!
cd "$ROOT"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  ✅ 后端:  http://localhost:8000"
echo "     📡 API 文档: http://localhost:8000/docs"
echo "     ❤️  Health:  http://localhost:8000/health"
echo "  ✅ 前端:  http://localhost:5173"
echo ""
echo "  按 Ctrl+C 停止所有服务"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# 等待任意子进程退出
wait
