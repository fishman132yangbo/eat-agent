# 推荐会话与排除列表管理实现说明

## 实现的功能

### 1. SessionManager (`backend/utils/session_manager.py`)

推荐会话管理器，负责 RecommendationSession 的完整生命周期管理。

#### 核心功能

**Session 创建与获取**
- `create_session()`: 创建新 session，自动生成 `sess_xxx` 格式的 ID
- `get_session()`: 获取 session，支持自动刷新 TTL（默认开启）
- `get_or_create_session()`: 获取已有 session 或创建新的（智能合并）

**Keyword 管理**
- `update_keyword()`: 更新关键词
  - 检测 keyword 变化（从"火锅"改成"日料"）
  - keyword 变化时自动清空 `excluded_restaurant_ids`
  - keyword 不变时保留排除列表

**排除列表管理**
- `add_excluded_restaurant()`: 添加餐厅到排除列表（自动去重）
- `clear_excluded_restaurants()`: 清空排除列表
- `get_excluded_restaurants()`: 获取排除列表

**位置管理**
- `update_location()`: 更新用户位置

**Session 状态检查**
- `session_exists()`: 检查 session 是否存在
- `get_session_ttl()`: 获取剩余 TTL
- `delete_session()`: 删除 session

**TTL 自动刷新**
- 每次交互（`get_session()`, `update_keyword()`, `add_excluded_restaurant()` 等）都会自动刷新 TTL
- TTL 默认 1 小时（在 `config.py` 中配置）

---

### 2. 推荐 API 重构 (`backend/api/recommend.py`)

#### 实现的流程

```
1. 搜索附近餐厅（高德地图 API）
   ↓
2. 获取/创建 session（自动刷新 TTL）
   ↓
3. 更新 keyword（自动检测变化并清空排除列表）
   ↓
4. 过滤已排除的餐厅
   ↓
5. 排序并选择最优推荐
   ↓
6. 生成推荐理由（LLM）
   ↓
7. 添加到排除列表
   ↓
8. 返回推荐结果 + session_id
```

#### 关键逻辑

**Keyword 变化检测**
```python
# keyword 从"火锅"改成"日料"时，自动清空排除列表
old_keyword = session.get("last_keyword")
keyword_changed = old_keyword and old_keyword != request.keyword

if request.keyword:
    session = session_manager.update_keyword(
        session_id=session_id,
        new_keyword=request.keyword,
        clear_excluded_on_change=True  # keyword 变化时清空
    )
```

**"换一个"完整流程**
```
用户："换一个"
  ↓
前端传相同的 keyword（如"火锅"）
  ↓
后端检测到 keyword 未变化
  ↓
保留排除列表（["火锅A"]）
  ↓
推荐火锅B
  ↓
将火锅B 加入排除列表（["火锅A", "火锅B"]）
```

**推荐完全排除时的错误提示**
```python
if not sorted_restaurants:
    if keyword_changed:
        # 刚换了类型还没有推荐，说明搜索结果为空
        raise HTTPException(
            status_code=404,
            detail=f"附近没有找到{request.keyword}餐厅 😢"
        )
    else:
        # 同一类型的餐厅都推荐完了
        raise HTTPException(
            status_code=404,
            detail=f"附近的{request.keyword}都推荐过啦，要不换个类型试试？ 🤔"
        )
```

---

### 3. 数据模型更新 (`backend/models.py`)

**RecommendRequest**
```python
class RecommendRequest(BaseModel):
    keyword: str
    lat: float
    lng: float
    session_id: Optional[str] = None  # 可选，如果没有则创建新 session
    user_id: Optional[str] = None  # 可选，用于创建 session
    conversation_id: Optional[str] = None  # 可选，用于关联对话
    exclude_ids: Optional[List[str]] = None  # 已废弃，保留向后兼容
```

**RecommendationResponse**
```python
class RecommendationResponse(BaseModel):
    restaurant: Restaurant
    session_id: str  # 返回 session_id 供客户端后续使用
```

---

## 核心规则实现

### 1. Session 自动刷新 TTL ✅

每次交互都会刷新 TTL：
- `get_session(auto_refresh=True)`: 获取时刷新
- `update_keyword()`: 更新关键词时刷新
- `add_excluded_restaurant()`: 添加排除时刷新
- `update_location()`: 更新位置时刷新
- `clear_excluded_restaurants()`: 清空排除时刷新

### 2. excluded_ids 逻辑（keyword 变化时清空）✅

```python
# 在 SessionManager.update_keyword() 中实现
old_keyword = session.get("last_keyword")
keyword_changed = old_keyword and old_keyword != new_keyword

if keyword_changed and clear_excluded_on_change:
    session["excluded_restaurant_ids"] = []
```

### 3. "换一个"完整流程 ✅

- 前端传相同的 keyword
- 后端检测到 keyword 未变化
- 保留排除列表
- 推荐同类型的下一家餐厅

### 4. 推荐完全排除时的错误提示 ✅

根据场景给出不同提示：
- **刚换类型**：附近没有找到{keyword}餐厅 😢
- **同类型推荐完**：附近的{keyword}都推荐过啦，要不换个类型试试？ 🤔

---

## 测试覆盖

### 1. `tests/test_session_manager.py`

- Session 创建（基础 / 带位置）
- 获取已有 session / 创建新 session
- Keyword 管理（首次设置 / 相同 keyword / keyword 变化）
- 排除列表管理（添加 / 去重 / 清空 / 获取）
- 位置管理
- Session 状态检查（存在 / 不存在 / TTL / 删除）
- TTL 自动刷新（自动 / 手动禁用）
- **完整推荐流程**：创建 → 推荐 → 换一个 → 换类型

### 2. `tests/test_recommend_api.py`

- 首次推荐
- "换一个"（相同 keyword）
- 换 keyword 清空排除列表
- 所有餐厅都被排除（错误提示）
- 附近没有餐厅（错误提示）
- Session 自动刷新（连续请求）
- 向后兼容性（session_id 可选）

---

## 使用示例

### 场景 1：首次推荐

**请求**
```json
POST /api/recommend
{
  "keyword": "火锅",
  "lat": 39.9042,
  "lng": 116.4074,
  "user_id": "user_123",
  "conversation_id": "conv_456"
}
```

**响应**
```json
{
  "restaurant": {
    "id": "rest_1",
    "name": "海底捞火锅",
    "distance": "500m",
    "rating": 4.5,
    "address": "...",
    "reason": "这家火锅评分很高，距离近，推荐！",
    "map_url": "..."
  },
  "session_id": "sess_abc123"
}
```

**后台行为**
- 创建新 session（`sess_abc123`）
- `last_keyword` = "火锅"
- `excluded_restaurant_ids` = ["rest_1"]
- TTL 1 小时

---

### 场景 2：换一个（相同类型）

**请求**
```json
POST /api/recommend
{
  "keyword": "火锅",
  "lat": 39.9042,
  "lng": 116.4074,
  "session_id": "sess_abc123"
}
```

**响应**
```json
{
  "restaurant": {
    "id": "rest_2",
    "name": "小龙坎火锅",
    "distance": "800m",
    "rating": 4.3,
    ...
  },
  "session_id": "sess_abc123"
}
```

**后台行为**
- 检测到 keyword 未变化（"火锅" → "火锅"）
- **保留排除列表**：["rest_1"]
- 过滤掉 rest_1，推荐 rest_2
- 更新排除列表：["rest_1", "rest_2"]
- **刷新 TTL**（重新计时 1 小时）

---

### 场景 3：换类型

**请求**
```json
POST /api/recommend
{
  "keyword": "日料",
  "lat": 39.9042,
  "lng": 116.4074,
  "session_id": "sess_abc123"
}
```

**响应**
```json
{
  "restaurant": {
    "id": "rest_10",
    "name": "藏寿司",
    "distance": "600m",
    "rating": 4.6,
    ...
  },
  "session_id": "sess_abc123"
}
```

**后台行为**
- 检测到 keyword 变化（"火锅" → "日料"）
- **清空排除列表**：[] ← 之前的 ["rest_1", "rest_2"] 清空
- `last_keyword` = "日料"
- 推荐日料 rest_10
- 更新排除列表：["rest_10"]
- **刷新 TTL**

---

### 场景 4：推荐完了

**请求**
```json
POST /api/recommend
{
  "keyword": "火锅",
  "lat": 39.9042,
  "lng": 116.4074,
  "session_id": "sess_abc123"
}
```

**响应（404）**
```json
{
  "detail": "附近的火锅都推荐过啦,要不换个类型试试？ 🤔"
}
```

**后台行为**
- 检测到所有火锅都在排除列表中
- **不清空排除列表**（按 PRD 规则）
- 返回友好错误提示

---

## 对比 PRD v2.0

| 需求 | 状态 | 说明 |
|------|------|------|
| Session 自动刷新 TTL | ✅ | 每次交互刷新，TTL 1 小时 |
| excluded_ids 逻辑 | ✅ | keyword 变化时清空 |
| "换一个"完整流程 | ✅ | 保持 keyword，不清空排除列表 |
| 推荐完全排除时的错误提示 | ✅ | 区分两种场景给出不同提示 |
| Session 生命周期管理 | ✅ | 创建、获取、更新、删除、状态检查 |
| 向后兼容性 | ✅ | session_id 可选，自动创建 |

---

## 下一步建议

1. **集成到对话系统**
   - 在 `/api/chat/message` 中使用 `SessionManager`
   - 对话意图识别后调用推荐 API

2. **增强错误处理**
   - 处理 Redis 连接失败
   - 处理 session 不存在时的边界情况

3. **监控与日志**
   - 记录 session 创建/过期事件
   - 监控排除列表大小（异常检测）

4. **性能优化**
   - Redis pipeline 批量操作
   - Session 预热机制

5. **前端集成**
   - 前端缓存 session_id
   - 实现"换一个"按钮逻辑
