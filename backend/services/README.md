# 偏好冲突检测和状态过期处理服务

## 概述

实现了 PRD v2.0 第七.3节要求的偏好冲突追踪和状态过期管理功能。

## 服务说明

### 1. ConflictTracker（偏好冲突追踪器）

负责检测、记录和管理用户偏好冲突。

**核心功能：**
- 检测显式和隐式偏好冲突
- 记录冲突到 `preference_conflicts`
- 30天时间窗口自动清理旧冲突
- 累积2次冲突后触发延迟确认

**使用示例：**

```python
from services.conflict_tracker import ConflictTracker
from models.user import User

tracker = ConflictTracker()

# 1. 检测冲突
conflict = tracker.detect_conflict(
    user=user,
    field="spicy_level",
    requested_value="medium",
    context="想吃川菜"
)

if conflict:
    # 2. 记录冲突
    should_confirm = tracker.record_conflict(
        user=user,
        field="spicy_level",
        requested_value="medium",
        context="想吃川菜"
    )
    
    if should_confirm:
        # 达到阈值（2次），需要确认用户
        summary = tracker.get_conflict_summary(user, "spicy_level")
        print(f"检测到 {summary['conflict_count']} 次冲突")
        # 生成确认对话...

# 3. 用户确认后清除冲突
tracker.clear_conflict(user, "spicy_level")

# 4. 更新用户偏好到数据库
await db.users.update_one(
    {"openid": user.openid},
    {"$set": {"preference_conflicts": [c.dict() for c in user.preference_conflicts]}}
)
```

**支持的冲突类型：**

| 字段 | 冲突条件 | 示例 |
|------|---------|------|
| `spicy_level` | 用户设置 "none" 但请求辣的 | 偏好"不吃辣"，说"想吃川菜" |
| `avoid_categories` | 请求的类型在避免列表中 | 避免"西餐"，说"想吃西餐" |

---

### 2. StatusManager（状态过期管理器）

负责检查和处理用户临时状态的过期。

**核心功能：**
- 检查状态过期（7天/30天规则）
- 设置和延长用户状态
- 清空过期状态
- 生成过期提示消息

**使用示例：**

```python
from services.status_manager import StatusManager
from models.user import User

manager = StatusManager()

# 1. 检查状态过期
expiry_info = manager.check_status_expiry(user)

if expiry_info:
    action = expiry_info["action"]
    
    if action == "prompt":
        # 7天内过期：主动询问用户
        message = manager.generate_prompt_message(user, expiry_info)
        # 发送消息给用户...
        
    elif action == "silent_clear":
        # 30天内过期：静默清空
        old_status = manager.clear_status(user, save_to_history=True)
        
    elif action == "full_clear":
        # 30天后：完全清空
        manager.clear_status(user)

# 2. 设置新状态
expires_at = manager.set_status(
    user=user,
    health_goal="减肥",
    diet_restriction=["低油", "少盐"],
    duration_days=14,
    note="坚持两周"
)

# 3. 延长状态
new_expires_at = manager.extend_status(user, additional_days=7)

# 4. 查询状态
is_active = manager.is_status_active(user)
remaining_days = manager.get_remaining_days(user)

print(f"状态有效：{is_active}, 剩余 {remaining_days} 天")

# 5. 更新到数据库
await db.users.update_one(
    {"openid": user.openid},
    {"$set": {"current_status": user.current_status.dict()}}
)
```

**过期处理规则：**

| 过期时间 | 动作 | 说明 |
|---------|------|------|
| 0-7天 | `prompt` | 主动询问用户是否继续 |
| 8-30天 | `silent_clear` | 静默清空但保留历史 |
| 30天+ | `full_clear` | 完全清空 |

---

## 集成到 API

### 在对话接口中使用

```python
from fastapi import APIRouter
from services.conflict_tracker import ConflictTracker
from services.status_manager import StatusManager

router = APIRouter()
tracker = ConflictTracker()
manager = StatusManager()

@router.post("/chat/message")
async def send_message(request: ChatRequest):
    user = await get_user(request.user_id)
    
    # 1. 检查状态过期
    expiry_info = manager.check_status_expiry(user)
    if expiry_info and expiry_info["action"] == "prompt":
        # 返回过期提示
        return {
            "type": "status_expired",
            "message": manager.generate_prompt_message(user, expiry_info),
            "actions": ["继续", "不继续"]
        }
    
    # 2. LLM 意图识别
    intent_result = await llm_service.extract_intent(request.message, user)
    
    # 3. 检测偏好冲突
    if intent_result.get("conflict_detected"):
        conflict_info = intent_result["conflict_detected"]
        
        conflict = tracker.detect_conflict(
            user=user,
            field=conflict_info["field"],
            requested_value=conflict_info["requested_value"],
            context=request.message
        )
        
        if conflict:
            if conflict_info["type"] == "explicit":
                # 显式冲突：立即确认
                return {
                    "type": "conflict_confirmation",
                    "message": "你之前说不吃辣的呀，是改变想法了吗？",
                    "actions": ["是的，我现在能吃辣了", "只是今天想吃", "我还是不吃辣"]
                }
            else:
                # 隐式冲突：记录并检查是否触发确认
                should_confirm = tracker.record_conflict(
                    user=user,
                    field=conflict_info["field"],
                    requested_value=conflict_info["requested_value"],
                    context=request.message
                )
                
                if should_confirm:
                    summary = tracker.get_conflict_summary(user, conflict_info["field"])
                    return {
                        "type": "conflict_confirmation",
                        "message": f"我发现你最近常提辣的餐厅（{summary['conflict_count']}次），但你之前说过不吃辣 🤔 是改变想法了吗？",
                        "actions": ["是的", "没有"]
                    }
    
    # 4. 更新数据库
    await db.users.update_one(
        {"openid": user.openid},
        {"$set": {
            "preference_conflicts": [c.dict() for c in user.preference_conflicts],
            "current_status": user.current_status.dict()
        }}
    )
    
    # 5. 继续正常推荐流程...
    return await recommend(user, intent_result)
```

---

## 测试

运行测试：

```bash
cd backend

# 运行冲突追踪测试
python -m pytest tests/test_conflict_tracker.py -v

# 运行状态管理测试
python -m pytest tests/test_status_manager.py -v

# 运行所有测试
python -m pytest tests/ -v
```

测试覆盖率：
- ✅ ConflictTracker: 10个测试用例全部通过
- ✅ StatusManager: 16个测试用例全部通过

---

## 数据库Schema

### preference_conflicts 字段

存储在 `users` 集合中：

```javascript
{
  "preference_conflicts": [
    {
      "field": "spicy_level",
      "original_value": "none",
      "conflicting_requests": [
        {
          "requested_value": "medium",
          "timestamp": ISODate("2025-06-10T10:00:00Z"),
          "context": "想吃川菜"
        },
        {
          "requested_value": "hot",
          "timestamp": ISODate("2025-06-12T15:30:00Z"),
          "context": "想吃火锅"
        }
      ],
      "conflict_count": 2,
      "last_conflict_at": ISODate("2025-06-12T15:30:00Z")
    }
  ]
}
```

### current_status 字段

存储在 `users` 集合中：

```javascript
{
  "current_status": {
    "health_goal": "减肥",
    "diet_restriction": ["低油", "少盐"],
    "expires_at": ISODate("2025-06-30T00:00:00Z"),
    "note": "夏天要瘦身"
  }
}
```

---

## 参考文档

- [PRD v2.0 - 第七.3节](../../PRD_v2.0.md#73-偏好冲突处理)
- [CONTEXT.md - 术语表](../../CONTEXT.md)
