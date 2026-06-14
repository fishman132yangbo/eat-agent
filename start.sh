#!/bin/bash

# 今天吃什么 - 快速启动脚本（使用 uv）

set -e

echo "🍜 今天吃什么 - 项目启动"
echo "================================"

# 检查 uv 是否安装
if ! command -v uv &> /dev/null; then
    echo "❌ uv 未安装"
    echo "正在安装 uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    echo "✅ uv 安装完成"
fi

# 检查 Redis 是否运行
if ! command -v redis-cli &> /dev/null || ! redis-cli ping &> /dev/null; then
    echo "⚠️  Redis 未运行"
    echo "请先启动 Redis："
    echo "  macOS: brew services start redis"
    echo "  Docker: docker run -d -p 6379:6379 redis:7-alpine"
    exit 1
fi

echo "✅ Redis 运行中"

# 后端设置
echo ""
echo "📦 设置后端..."
cd backend

if [ ! -f ".env" ]; then
    echo "⚠️  未找到 .env 文件"
    cp .env.example .env
    echo "已创建 .env 文件，请编辑填入 API Keys："
    echo "  - DEEPSEEK_API_KEY"
    echo "  - AMAP_API_KEY"
    echo ""
    read -p "按 Enter 继续（确认已填写 API Keys）..."
fi

# 创建虚拟环境并安装依赖
if [ ! -d ".venv" ]; then
    echo "创建虚拟环境..."
    uv venv
fi

echo "安装依赖..."
source .venv/bin/activate
uv pip install -e .

echo "✅ 后端设置完成"

# 启动后端
echo ""
echo "🚀 启动后端服务..."
python main.py &
BACKEND_PID=$!

cd ..

# 前端设置
echo ""
echo "📦 设置前端..."
cd frontend

if [ ! -f ".env.local" ]; then
    cp .env.local.example .env.local
    echo "✅ 已创建 .env.local"
fi

if [ ! -d "node_modules" ]; then
    echo "安装依赖..."
    npm install
fi

echo "✅ 前端设置完成"

# 启动前端
echo ""
echo "🚀 启动前端服务..."
npm run dev &
FRONTEND_PID=$!

cd ..

echo ""
echo "================================"
echo "✅ 项目启动成功！"
echo ""
echo "访问地址："
echo "  - 前端: http://localhost:3000"
echo "  - 后端: http://localhost:8000"
echo "  - API 文档: http://localhost:8000/docs"
echo ""
echo "按 Ctrl+C 停止所有服务"
echo "================================"

# 等待用户中断
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo ''; echo '👋 服务已停止'; exit 0" INT

wait
