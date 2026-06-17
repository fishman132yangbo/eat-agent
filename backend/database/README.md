# MongoDB 和 Redis 数据模型

本目录包含所有数据库相关的模型和操作。

## 📁 文件结构

```
database/
├── __init__.py           # 便捷导入
├── mongodb.py            # MongoDB ODM 模型（Beanie）
├── redis.py              # Redis 会话模型和操作
└── init.py               # 数据库初始化
```

---

## 🗄️ MongoDB 模型

使用 **Motor** (异步驱动) + **Beanie** (异步 ODM)

### User（用户）

```python
from database import User, TastePreferences, CurrentStatus

# 创建用户
user = User(
    openid="wx_xxx",
    nickname="小明",
    taste_preferences=TastePreferences(
        favorite_categories=["火锅", "日料"],
        avoid_categories=["西餐"],
        spicy_level="medium"
    )
)
await user.insert()

# 查询用户
user = await User.find_one(User.openid == "wx_xxx")

# 更新用户
user.taste_preferences.favorite_categories.append("川菜")
await user.save()
```

### Conversation（对话）

```python
from database import Conversation, Message

# 创建对话
conversation = Conversation(
    conversation_id="conv_xxx",
    user_id=str(user.id),
    messages=[]
)
await conversation.insert()

# 添加消息
conversation.messages.append(Message(
    role="user",
    content="今天吃什么",
    intent="recommendation"
))
await conversation.save()
```

### RecommendationHistory（推荐历史）

```python
from database import RecommendationHistory

# 记录推荐
history = RecommendationHistory(
    user_id=str(user.id),
    restaurant_id="poi_xxx",
    restaurant_name="海底捞",
    category="火锅",
    location={"lat": 39.9042, "lng": 116.4074}
)
await history.insert()
```

---

## 🔴 Redis 模型

使用 **redis-py** + Pydantic 模型

### RecommendationSession（推荐会话）

```python
from database import RecommendationSession, RecommendationSessionManager

# 初始化管理器
manager = RecommendationSessionManager()

# 创建会话
session = RecommendationSession(
    session_id="sess_xxx",
    user_id=str(user.id),
    conversation_id="conv_xxx",
    last_keyword="火锅",
    excluded_restaurant_ids=["poi_001"]
)
manager.create_session(session)

# 获取会话
session = manager.get_session("sess_xxx")

# 更新会话（自动刷新 TTL）
manager.update_session("sess_xxx", last_keyword="日料")

# 添加排除餐厅
manager.add_excluded_restaurant("sess_xxx", "poi_002")

# 更新关键词（自动清空排除列表）
manager.update_keyword("sess_xxx", "川菜", clear_excluded=True)

# 刷新 TTL
manager.refresh_ttl("sess_xxx")
```

---

## 🚀 初始化数据库

在 `main.py` 中：

```python
from fastapi import FastAPI
from database.init import init_databases, close_databases
from config import settings

app = FastAPI()

@app.on_event("startup")
async def startup():
    await init_databases(
        mongodb_uri=settings.mongodb_uri,
        mongodb_name=settings.mongodb_name,
        redis_host=settings.redis_host,
        redis_port=settings.redis_port,
        redis_db=settings.redis_db
    )

@app.on_event("shutdown")
async def shutdown():
    await close_databases()
```

---

## 🔑 关键特性

### 1. 自动刷新 TTL

每次操作会话时，自动延长 TTL 至 1 小时：

```python
# 任何更新操作都会刷新 TTL
manager.update_session("sess_xxx", last_keyword="火锅")
manager.add_excluded_restaurant("sess_xxx", "poi_001")
manager.update_keyword("sess_xxx", "日料")
```

### 2. Keyword 变化时清空排除列表

```python
# 当用户从"火锅"切换到"日料"时，自动清空排除列表
manager.update_keyword("sess_xxx", "日料", clear_excluded=True)
```

### 3. 偏好冲突追踪

```python
# 记录偏好冲突
user.preference_conflicts.append(PreferenceConflict(
    field="spicy_level",
    original_value="none",
    conflicting_requests=[
        ConflictingRequest(
            requested_value="medium",
            context="想吃川菜"
        )
    ],
    conflict_count=1
))
await user.save()
```

---

## 📊 数据关系

```
User (MongoDB)
  ├── taste_preferences (永久偏好)
  ├── current_status (临时状态，带过期时间)
  └── preference_conflicts (冲突追踪)

Conversation (MongoDB)
  ├── user_id → User._id
  └── messages[] (消息列表)

RecommendationSession (Redis, TTL=1h)
  ├── user_id → User._id
  ├── conversation_id → Conversation.conversation_id
  ├── excluded_restaurant_ids[] (排除列表)
  └── last_keyword (上次关键词)

RecommendationHistory (MongoDB)
  ├── user_id → User._id
  └── restaurant_id (推荐的餐厅)
```

---

## ⚠️ 注意事项

1. **TTL 管理**：Redis 会话 TTL 为 1 小时，每次交互自动刷新
2. **排除列表**：在会话生命周期内永不清空，除非 keyword 变化
3. **异步操作**：MongoDB 操作都是异步的，记得用 `await`
4. **索引优化**：已在 User、Conversation 上创建索引，提升查询性能

---

## 🔗 相关文档

- PRD v2.0：`/PRD_v2.0.md` 第六节
- API 模型：`/backend/models/conversation.py`、`/backend/models/session.py`
