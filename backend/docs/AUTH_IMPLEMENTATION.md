# 微信小程序登录与 JWT 认证

本文档说明微信小程序登录功能和 JWT 认证中间件的实现。

## 功能概述

根据 PRD v2.0 第六.1节，实现了以下功能：

1. 微信小程序登录接口 `POST /api/auth/login`
2. 通过微信 code 换取 openid
3. 生成 JWT token 和会话 ID
4. JWT 认证中间件
5. MongoDB 用户数据持久化

## 文件结构

```
backend/
├── api/
│   └── auth.py                # 认证接口
├── middleware/
│   ├── __init__.py
│   └── jwt_auth.py            # JWT 认证中间件
├── models/
│   ├── __init__.py
│   └── user.py                # 用户数据模型
├── utils/
│   └── database.py            # MongoDB 连接管理
├── config.py                  # 配置（已更新）
├── main.py                    # 应用入口（已更新）
└── requirements.txt           # 依赖（已更新）
```

## 依赖安装

新增依赖：
- `PyJWT==2.8.0` - JWT token 生成和解析
- `motor==3.3.2` - 异步 MongoDB 驱动

安装命令：
```bash
cd backend
pip install -r requirements.txt
```

## 环境变量配置

在 `.env` 文件中添加以下配置：

```bash
# 微信小程序
WECHAT_APP_ID=your_wechat_app_id_here
WECHAT_APP_SECRET=your_wechat_app_secret_here

# JWT
JWT_SECRET_KEY=your_jwt_secret_key_here_please_change_in_production
JWT_ALGORITHM=HS256
JWT_EXPIRE_HOURS=720

# MongoDB
MONGODB_URL=mongodb://localhost:27017
MONGODB_DB_NAME=what_to_eat

# Session (更新为 1 小时)
SESSION_TTL=3600
```

## API 接口

### POST /api/auth/login

微信小程序登录接口。

**请求体：**
```json
{
  "code": "wx_login_code",
  "nickname": "用户昵称",
  "avatar": "https://example.com/avatar.jpg"
}
```

**响应：**
```json
{
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user": {
    "id": "507f1f77bcf86cd799439011",
    "openid": "oX1234567890abcdef",
    "nickname": "用户昵称",
    "avatar": "https://example.com/avatar.jpg",
    "taste_preferences": {
      "favorite_categories": [],
      "avoid_categories": [],
      "spicy_level": "medium",
      "price_range": [30, 100],
      "distance_tolerance": 2000
    },
    "current_status": {
      "health_goal": null,
      "diet_restriction": [],
      "expires_at": null,
      "note": ""
    },
    "stats": {
      "total_recommendations": 0,
      "accepted_count": 0,
      "acceptance_rate": 0.0,
      "most_visited_category": ""
    },
    "created_at": "2025-06-14T10:00:00",
    "last_active_at": "2025-06-14T10:00:00"
  },
  "conversation_id": "conv_abc123...",
  "session_id": "sess_xyz789...",
  "is_new_user": true
}
```

**登录流程：**

1. 接收微信 `code`
2. 调用微信 API (`https://api.weixin.qq.com/sns/jscode2session`) 获取 `openid`
3. 根据 `openid` 查询或创建用户
4. 生成 JWT token（有效期 30 天）
5. 创建新的 `conversation_id`（格式：`conv_{uuid}`）
6. 生成 `session_id`（格式：`sess_{uuid}`）
7. 返回认证信息

## JWT 认证中间件

### 主要函数

#### `create_access_token(user_id: str, openid: str) -> str`

生成 JWT token。

**Payload 结构：**
```json
{
  "sub": "user_id",
  "openid": "oX1234567890abcdef",
  "exp": 1234567890,
  "iat": 1234567890
}
```

#### `decode_access_token(token: str) -> dict`

解码并验证 JWT token。

**异常：**
- `401`: Token 已过期
- `401`: 无效的 Token

#### `get_current_user(credentials) -> dict`

FastAPI 依赖注入函数，从 HTTP Bearer Token 中提取当前用户信息。

**用法：**
```python
from fastapi import Depends
from middleware.jwt_auth import get_current_user

@router.get("/protected")
async def protected_route(current_user: dict = Depends(get_current_user)):
    user_id = current_user["user_id"]
    openid = current_user["openid"]
    return {"message": f"Hello {user_id}"}
```

#### `get_optional_user(credentials) -> Optional[dict]`

可选的用户认证，允许匿名访问。

## 用户数据模型

### User 模型

完整的用户数据结构，参考 PRD 第二.1节。

**主要字段：**
- `openid`: 微信 openid（唯一）
- `nickname`: 昵称
- `avatar`: 头像 URL
- `taste_preferences`: 口味偏好（永久）
  - `favorite_categories`: 喜欢的类型
  - `avoid_categories`: 不喜欢的类型
  - `spicy_level`: 辣度偏好
  - `price_range`: 价格区间
  - `distance_tolerance`: 距离容忍度
- `current_status`: 临时状态
  - `health_goal`: 健康目标（减肥/增肌/养生）
  - `diet_restriction`: 饮食限制
  - `expires_at`: 过期时间
- `preference_conflicts`: 偏好冲突追踪
- `stats`: 统计数据

## MongoDB 集合

### users 集合

存储用户信息，参考 PRD 第六.1节。

**索引：**
- `openid`: 唯一索引

### conversations 集合

存储对话历史。

**结构：**
```json
{
  "_id": ObjectId,
  "conversation_id": "conv_abc123...",
  "user_id": ObjectId,
  "messages": [
    {
      "role": "user|assistant",
      "content": "消息内容",
      "timestamp": ISODate,
      "intent": "意图分类",
      "restaurant_id": "餐厅 ID"
    }
  ],
  "created_at": ISODate,
  "updated_at": ISODate
}
```

## 错误处理

### 微信 API 错误

- `400`: 微信登录失败（code 无效或过期）
- `504`: 微信服务器响应超时
- `503`: 微信服务器连接失败

### JWT 认证错误

- `401`: Token 已过期
- `401`: 无效的 Token
- `401`: 无效的认证信息

## 安全建议

1. **JWT Secret Key**: 生产环境必须使用强随机密钥
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

2. **HTTPS**: 生产环境必须使用 HTTPS

3. **Token 存储**: 小程序端应将 token 存储在 `wx.setStorageSync` 中

4. **Token 刷新**: 当前 token 有效期为 30 天，如需更短有效期，可调整 `JWT_EXPIRE_HOURS`

## 下一步

根据开发计划 Week 2，接下来需要实现：

- [ ] 用户画像管理接口 (`GET/POST /api/user/profile`)
- [ ] 口味偏好设置接口 (`POST /api/user/preferences`)
- [ ] 临时状态管理接口 (`POST /api/user/status`)
- [ ] 偏好冲突追踪逻辑
- [ ] 状态过期处理

## 测试

可以使用以下 curl 命令测试登录接口（需要替换为真实的微信 code）：

```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "code": "your_wechat_code",
    "nickname": "测试用户",
    "avatar": "https://example.com/avatar.jpg"
  }'
```

测试受保护的接口：

```bash
curl -X GET http://localhost:8000/api/protected \
  -H "Authorization: Bearer your_jwt_token"
```
