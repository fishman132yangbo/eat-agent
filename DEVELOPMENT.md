# 今天吃什么 Agent - 开发指南

## 本地开发环境搭建

### 1. 克隆项目

```bash
cd /Users/boyang/Documents/agent学习计划/what-to-eat-agent
```

### 2. 后端设置

#### 使用 uv（推荐，更快）

```bash
cd backend

# 安装 uv（如果还没安装）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 创建虚拟环境
uv venv

# 激活虚拟环境
source .venv/bin/activate  # macOS/Linux
# 或 .venv\Scripts\activate  # Windows

# 安装依赖
uv pip install -e .

# 配置环境变量
cp .env.example .env
```

#### 使用 pip

```bash
cd backend

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate  # macOS/Linux
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
```

编辑 `backend/.env`，填入你的 API Keys：
```env
DEEPSEEK_API_KEY=sk-xxxxx
AMAP_API_KEY=xxxxx
```

### 3. 启动 Redis

```bash
# macOS (Homebrew)
brew install redis
brew services start redis

# 或使用 Docker
docker run -d -p 6379:6379 redis:7-alpine
```

### 4. 启动后端

```bash
cd backend
python main.py
```

访问 http://localhost:8000/docs 查看 API 文档。

### 5. 前端设置

```bash
cd frontend

# 安装依赖
npm install

# 配置环境变量
cp .env.local.example .env.local
```

编辑 `frontend/.env.local`：
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### 6. 启动前端

```bash
npm run dev
```

访问 http://localhost:3000

## 使用 Docker Compose 快速启动

```bash
# 设置环境变量
export DEEPSEEK_API_KEY=sk-xxxxx
export AMAP_API_KEY=xxxxx

# 启动所有服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

## 测试 API

### 测试对话接口

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "我想吃火锅",
    "session_id": "test-session-123",
    "lat": 39.9042,
    "lng": 116.4074
  }'
```

### 测试推荐接口

```bash
curl -X POST http://localhost:8000/api/recommend \
  -H "Content-Type: application/json" \
  -d '{
    "keyword": "火锅",
    "lat": 39.9042,
    "lng": 116.4074,
    "session_id": "test-session-123"
  }'
```

## 常见问题

### Redis 连接失败
- 检查 Redis 是否运行：`redis-cli ping`
- 检查端口：`lsof -i :6379`

### 定位获取失败
- 确保使用 HTTPS（生产环境）
- 浏览器必须允许定位权限
- 本地开发可使用 localhost（HTTP 也可以）

### CORS 错误
- 检查后端 `config.py` 中的 `CORS_ORIGINS` 配置
- 确保前端地址在允许列表中

### DeepSeek API 报错
- 检查 API Key 是否正确
- 检查账户余额
- 查看 API 文档：https://platform.deepseek.com/api-docs/

### 高德地图 API 报错
- 检查 API Key 是否正确
- 确认选择的是 "Web 服务" 类型
- 检查调用量限制

## 下一步

现在你可以：
1. 修改 PRD 并按需调整代码
2. 添加更多功能（如偏好学习）
3. 优化 UI 设计
4. 部署到生产环境

查看主 README.md 了解更多信息。
