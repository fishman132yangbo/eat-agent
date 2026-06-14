# 今天吃什么 Agent

基于 AI 对话 + 地理位置 + 趣味转盘的轻量级餐厅推荐应用。

## 项目概述

帮助用户在 3 秒内解决"吃什么"的决策问题，提供对话推荐和随机转盘两种交互方式。

**核心特性：**
- 🤖 AI 对话式推荐
- 🎰 趣味转盘随机决策
- 📍 基于地理位置的附近餐厅搜索
- 🔄 智能排序算法
- 💡 AI 生成推荐理由

## 技术栈

### 后端
- **框架**: FastAPI (Python)
- **LLM**: DeepSeek-V3
- **地图**: 高德地图 Web 服务 API
- **缓存**: Redis
- **部署**: Docker + Railway

### 前端
- **框架**: Next.js 15 + React 19
- **样式**: Tailwind CSS
- **语言**: TypeScript
- **定位**: HTML5 Geolocation API
- **部署**: Vercel

## 项目结构

```
what-to-eat-agent/
├── backend/                # 后端服务
│   ├── main.py            # FastAPI 入口
│   ├── config.py          # 配置管理
│   ├── models.py          # 数据模型
│   ├── api/               # API 路由
│   ├── services/          # 业务逻辑
│   └── utils/             # 工具函数
├── frontend/              # 前端应用
│   ├── src/
│   │   ├── app/          # Next.js 页面
│   │   ├── components/   # React 组件
│   │   ├── lib/          # 工具函数
│   │   └── types/        # TypeScript 类型
│   └── public/           # 静态资源
└── README.md
```

## 快速开始

### 前置要求

- Python 3.9+
- Node.js 18+
- Redis
- [uv](https://docs.astral.sh/uv/) (推荐，用于 Python 包管理)
- DeepSeek API Key
- 高德地图 API Key

### 方法 1：一键启动（推荐）

```bash
cd what-to-eat-agent

# 一键启动所有服务
./start.sh
```

这个脚本会自动：
1. 检查并安装 uv
2. 创建虚拟环境
3. 安装所有依赖
4. 启动 Redis（需要手动先启动）
5. 启动后端和前端

**首次运行前需要：**
1. 启动 Redis：`brew services start redis` (macOS)
2. 填写 `backend/.env` 中的 API Keys

### 方法 2：手动启动

#### 2.1 启动后端（使用 uv）

```bash
cd backend

# 安装 uv（如果还没安装）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 创建虚拟环境并安装依赖
uv venv
source .venv/bin/activate
uv pip install -e .

# 配置环境变量
cp .env.example .env
# 编辑 .env，填入 API Keys

# 启动 Redis
brew services start redis  # macOS
# 或 docker run -d -p 6379:6379 redis

# 运行服务
python main.py
```

后端服务将在 `http://localhost:8000` 启动。

#### 2.2 启动前端

```bash
cd frontend

# 安装依赖
npm install

# 配置环境变量
cp .env.local.example .env.local

# 运行开发服务器
npm run dev
```

前端应用将在 `http://localhost:3000` 启动。

### 方法 3：Docker Compose

```bash
# 设置环境变量
export DEEPSEEK_API_KEY=sk-xxxxx
export AMAP_API_KEY=xxxxx

# 启动所有服务
docker-compose up -d
```

### 访问应用

浏览器打开 `http://localhost:3000`

## 获取 API Keys

### DeepSeek API
1. 访问 https://platform.deepseek.com/
2. 注册账号
3. 创建 API Key
4. 复制到 `backend/.env` 的 `DEEPSEEK_API_KEY`

### 高德地图 API
1. 访问 https://lbs.amap.com/
2. 注册开发者账号
3. 创建应用，选择 "Web 服务" 类型
4. 获取 API Key
5. 复制到 `backend/.env` 的 `AMAP_API_KEY`

## API 文档

后端启动后访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### 主要接口

#### POST /api/chat
对话推荐接口

**请求：**
```json
{
  "message": "我想吃火锅",
  "session_id": "uuid",
  "lat": 39.9,
  "lng": 116.4
}
```

**响应：**
```json
{
  "type": "recommendation",
  "data": {
    "restaurant": {
      "name": "海底捞火锅",
      "distance": "500m",
      "rating": 4.8,
      "reason": "人气旺，适合聚餐"
    }
  }
}
```

#### POST /api/recommend
转盘推荐接口

**请求：**
```json
{
  "keyword": "火锅",
  "lat": 39.9,
  "lng": 116.4,
  "session_id": "uuid"
}
```

## 部署

### 后端部署（Railway）

```bash
cd backend
railway login
railway init
railway up
```

### 前端部署（Vercel）

```bash
cd frontend
vercel login
vercel --prod
```

## 功能演进

### 第一版（MVP）- 已实现
- ✅ 对话推荐
- ✅ 转盘功能
- ✅ 定位获取
- ✅ 智能排序
- ✅ "换一个"功能
- ✅ 会话状态管理

### 第二版（规划中）
- ⬜ 用户登录
- ⬜ 偏好学习
- ⬜ 历史记录
- ⬜ 主动推荐
- ⬜ 多轮对话
- ⬜ 复杂偏好筛选

## 开发

### 后端开发

```bash
cd backend

# 运行测试
pytest

# 代码格式化
black .

# 类型检查
mypy .
```

### 前端开发

```bash
cd frontend

# 运行 lint
npm run lint

# 构建
npm run build

# 预览生产构建
npm start
```

## 贡献

欢迎提交 Issue 和 Pull Request！

## 许可

MIT

## 相关文档

- [PRD 文档](../what_to_eat_agent_prd_v2.md)
- [后端 README](backend/README.md)
- [前端 README](frontend/README.md)
- [DeepSeek API 文档](https://platform.deepseek.com/api-docs/)
- [高德地图 API 文档](https://lbs.amap.com/api/webservice/summary)

## 联系方式

如有问题，请提交 Issue 或联系开发团队。
