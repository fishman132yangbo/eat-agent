# 今天吃什么 - 后端

基于 FastAPI + DeepSeek + 高德地图的餐厅推荐服务。

## 技术栈

- **框架**: FastAPI
- **LLM**: DeepSeek-V3
- **地图 API**: 高德地图 Web 服务 API
- **缓存**: Redis
- **Python**: 3.9+

## 项目结构

```
backend/
├── main.py                 # FastAPI 入口
├── config.py               # 配置管理
├── models.py               # 数据模型
├── requirements.txt        # 依赖
├── .env.example           # 环境变量示例
├── api/
│   ├── chat.py            # 对话接口
│   └── recommend.py       # 推荐接口
├── services/
│   ├── llm.py             # LLM 服务
│   ├── map.py             # 地图服务
│   └── ranking.py         # 排序服务
└── utils/
    └── redis_client.py    # Redis 客户端
```

## 快速开始

### 1. 安装依赖

#### 使用 uv（推荐）

```bash
cd backend

# 安装 uv（如果还没安装）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 创建虚拟环境并安装依赖
uv venv
source .venv/bin/activate  # macOS/Linux
# 或 .venv\Scripts\activate  # Windows

# 安装项目依赖
uv pip install -e .
```

#### 使用 pip

```bash
cd backend
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env` 文件，填入你的 API Key：

```env
DEEPSEEK_API_KEY=your_deepseek_api_key
AMAP_API_KEY=your_amap_api_key
```

### 3. 启动 Redis

```bash
# macOS
brew services start redis

# Linux
sudo systemctl start redis

# Docker
docker run -d -p 6379:6379 redis:latest
```

### 4. 运行服务

```bash
python main.py
```

服务将在 `http://localhost:8000` 启动。

### 5. 查看 API 文档

浏览器访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## API 接口

### POST /api/chat

对话接口，处理用户消息。

**请求：**
```json
{
  "message": "我想吃火锅",
  "session_id": "uuid",
  "lat": 39.9,
  "lng": 116.4
}
```

**响应（推荐结果）：**
```json
{
  "type": "recommendation",
  "data": {
    "restaurant": {
      "id": "B001",
      "name": "海底捞火锅",
      "distance": "500m",
      "rating": 4.8,
      "address": "朝阳区xxx",
      "reason": "人气旺，适合聚餐",
      "map_url": "https://uri.amap.com/..."
    }
  }
}
```

### POST /api/recommend

推荐接口，根据关键词推荐（主要用于转盘）。

**请求：**
```json
{
  "keyword": "火锅",
  "lat": 39.9,
  "lng": 116.4,
  "session_id": "uuid",
  "exclude_ids": ["B001"]
}
```

**响应：**
```json
{
  "restaurant": {
    "id": "B002",
    "name": "小龙坎火锅",
    "distance": "800m",
    "rating": 4.7,
    "address": "海淀区xxx",
    "reason": "麻辣鲜香，性价比高",
    "map_url": "https://uri.amap.com/..."
  }
}
```

## 获取 API Key

### DeepSeek API
1. 访问 https://platform.deepseek.com/
2. 注册账号
3. 创建 API Key

### 高德地图 API
1. 访问 https://lbs.amap.com/
2. 注册开发者账号
3. 创建应用，选择 "Web 服务" 类型
4. 获取 API Key

## 部署

### Docker 部署

```bash
# 构建镜像
docker build -t what-to-eat-backend .

# 运行容器
docker run -d \
  -p 8000:8000 \
  -e DEEPSEEK_API_KEY=your_key \
  -e AMAP_API_KEY=your_key \
  --name what-to-eat-api \
  what-to-eat-backend
```

### Railway 部署

1. 连接 GitHub 仓库
2. 配置环境变量
3. 自动部署

## 开发

### 运行测试

```bash
pytest
```

### 代码格式化

```bash
black .
```

## License

MIT
