#!/bin/bash
# ===================================================
#  前端一键启动脚本 (Git Bash)
#  用法: bash start.sh
# ===================================================
set -e

cd "$(dirname "$0")"

echo "🚀 启动 AI Agent 工业生产优化系统 — 前端..."
echo ""

# 检查 node_modules
if [ ! -d "node_modules" ]; then
    echo "❌ node_modules 不存在，正在安装依赖..."
    npm install
fi

echo "✔ Node.js: $(node --version)"
echo "✔ Vite 开发服务器启动中..."
echo ""
echo "   🌐 Dashboard: http://localhost:5173"
echo ""

npm run dev
