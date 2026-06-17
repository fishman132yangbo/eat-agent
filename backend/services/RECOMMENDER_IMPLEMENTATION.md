# 个性化推荐系统实现文档

## 📁 实现的文件

### 1. `/Users/boyang/Documents/agent学习计划/what-to-eat-agent/backend/services/health_filter.py`

**功能**：健康过滤模块，根据用户的健康目标对餐厅进行过滤和评分

**核心方法**：
- `calculate_health_score(restaurant, health_goal)` - 计算餐厅的健康评分（-1.0 ~ 1.0）
- `filter_by_health_goal(restaurants, health_goal, threshold)` - 根据健康目标过滤餐厅
- `get_health_tips(health_goal)` - 获取健康目标的提示语

**健康评分规则**（根据 PRD v2.0 第 3.4 节）：

```python
"减肥": {
    # 优先推荐
    "沙拉": 1.0, "轻食": 1.0, "日料": 0.8, "蒸菜": 0.9
    "椰子鸡": 0.7, "潮汕牛肉火锅": 0.6
    
    # 避免推荐
    "火锅": -0.6, "烧烤": -0.8, "油炸": -1.0
    "炸鸡": -1.0, "汉堡": -0.9
}

"增肌": {
    # 优先推荐
    "牛排": 1.0, "鸡胸肉": 1.0, "健身餐": 1.0
    "烤肉": 0.8, "海鲜": 0.8
    
    # 避免推荐
    "甜品": -0.9, "蛋糕": -0.9, "快餐": -0.7
}

"养生": {
    # 优先推荐
    "清淡": 1.0, "蒸菜": 1.0, "粥": 0.9, "素食": 0.9
    "药膳": 1.0, "养生汤": 1.0
    
    # 避免推荐
    "烧烤": -0.9, "麻辣烫": -0.8, "油炸": -1.0
}
```

---

### 2. `/Users/boyang/Documents/agent学习计划/what-to-eat-agent/backend/services/recommender.py`

**功能**：个性化推荐引擎，实现三级优先级排序

**核心方法**：
- `recommend_personalized(restaurants, user, user_lat, user_lng, exclude_ids)` - 个性化推荐主入口
- `_apply_hard_constraints(restaurants, avoid_categories, exclude_ids)` - 优先级1：硬约束
- `_apply_soft_constraints(restaurants, health_goal)` - 优先级2：软约束
- `_calculate_comprehensive_score(restaurant, user, user_lat, user_lng)` - 优先级3：综合评分
- `_generate_reason(restaurant, user)` - LLM 生成推荐理由

**推荐流程**（根据 PRD v2.0 第 3.4 节）：

```
1. 用户输入 + 定位
   ↓
2. LLM 意图解析（已有 intent_analyzer.py）
   ↓
3. POI 搜索（已有 map.py）
   ↓
4. 多层过滤
   ├─ 优先级 1（硬约束）：avoid_categories
   │  - 用户明确说不吃的，绝不推荐
   │  - 排除 exclude_ids（已推荐过的）
   │  - 过滤评分 < 3.5 的餐厅
   │
   ├─ 优先级 2（软约束）：health_goal
   │  - 计算健康评分
   │  - 过滤健康评分 < -0.5 的餐厅
   │  - 不会完全过滤，只是降低优先级
   │
   └─ 优先级 3（加分项）：favorite_categories
      - 综合评分计算
      - 喜欢的品类 +15% 加分
   ↓
5. 智能排序（综合评分公式）
   score = 0.5 * rating_score          (评分权重 50%)
         + 0.3 * popularity_score      (人气权重 30%)
         + 0.2 * distance_score        (距离权重 20%)
         + 0.15 * favorite_bonus       (喜好加分)
         + 0.1 * health_bonus          (健康加分)
         + random_factor (0-0.1)       (随机因子)
   ↓
6. LLM 生成推荐理由（50-100字，口语化，带 emoji）
```

---

## 🎯 三级优先级排序示例

**用户设置**：
```python
user.taste_preferences = {
    "avoid_categories": ["日料", "沙拉"],
    "favorite_categories": ["火锅"],
    "spicy_level": "medium"
}
user.current_status = {
    "health_goal": "减肥"
}
```

**推荐逻辑**：

1. **优先级 1（硬约束）**：
   - ❌ 排除所有"日料"和"沙拉"餐厅
   - ❌ 排除已推荐过的餐厅
   - ❌ 排除评分 < 3.5 的餐厅

2. **优先级 2（软约束）**：
   - 在剩余餐厅中，计算健康评分
   - 火锅健康评分：-0.6（减肥不推荐）
   - 但不会完全过滤掉（阈值 -0.5）
   - 优先推荐：椰子鸡火锅（+0.7）、清汤火锅（+0.7）

3. **优先级 3（加分项）**：
   - 用户喜欢"火锅"
   - 椰子鸡火锅得分 = 基础分 + 0.15（喜好加分）+ 0.07（健康加分）
   - 麻辣火锅得分 = 基础分 + 0.15（喜好加分）- 0.06（健康扣分）

**推荐结果**：
```
🍲 椰子鸡火锅（评分 4.8）
💡 你喜欢的火锅！椰子鸡清淡不油腻，减肥期间也可以吃哦 🥥
   距离你只有 800 米，评分很高，值得一试！
```

---

## 🔄 与现有代码的集成

### 需要修改的文件

#### 1. `backend/api/recommend.py`

将现有的简单排序替换为个性化推荐：

```python
# 旧代码（删除）
from services.ranking import ranking_service
sorted_restaurants = ranking_service.rank_restaurants(...)

# 新代码（替换）
from services.recommender import recommender_service
from models.user import User

# 获取用户对象
user = await get_current_user(request)  # 需要实现

# 个性化推荐
sorted_restaurants = recommender_service.recommend_personalized(
    restaurants=restaurants,
    user=user,
    user_lat=request.lat,
    user_lng=request.lng,
    exclude_ids=exclude_ids
)

# 推荐理由已经在 sorted_restaurants[i]["reason"] 中
```

#### 2. 添加用户认证中间件

需要在 `api/recommend.py` 中获取当前用户：

```python
from fastapi import Depends
from utils.auth import get_current_user

@router.post("/recommend")
async def recommend(
    request: RecommendRequest,
    user: User = Depends(get_current_user)
):
    ...
```

---

## 📊 评分公式详解

### 基础评分（0-1）

```python
# 1. 评分归一化
rating_score = rating / 5.0  # 4.5分 -> 0.9

# 2. 距离归一化（5km 内）
distance_score = max(0, 1 - distance_meters / 5000)
# 500米 -> 0.9
# 2500米 -> 0.5
# 5000米+ -> 0.0

# 3. 人气度（暂时固定，后续可接入真实数据）
popularity_score = 0.7
```

### 加分项（bonus）

```python
# 4. 喜好加分
if restaurant.category in user.favorite_categories:
    favorite_bonus = 0.15  # +15%

# 5. 健康加分/扣分
health_bonus = health_score * 0.1
# 健康评分 +1.0 -> +0.1
# 健康评分 -1.0 -> -0.1

# 6. 随机因子（增加多样性）
random_factor = random.uniform(0, 0.1)
```

### 最终评分

```python
final_score = (
    rating_score * 0.5 +         # 评分 50%
    popularity_score * 0.3 +     # 人气 30%
    distance_score * 0.2 +       # 距离 20%
    favorite_bonus +             # 喜好加分
    health_bonus +               # 健康加分
    random_factor                # 随机因子
)
```

---

## ✅ 实现的需求对照

根据 PRD v2.0 第 3.4 节：

| 需求 | 状态 | 实现位置 |
|------|------|----------|
| 三级优先级排序 | ✅ 完成 | `recommender.py` |
| 硬约束：avoid_categories | ✅ 完成 | `_apply_hard_constraints()` |
| 软约束：health_goal | ✅ 完成 | `_apply_soft_constraints()` |
| 加分项：favorite_categories | ✅ 完成 | `_calculate_comprehensive_score()` |
| 健康过滤逻辑 | ✅ 完成 | `health_filter.py` |
| 排序公式 | ✅ 完成 | `_calculate_comprehensive_score()` |
| LLM 生成推荐理由 | ✅ 完成 | `_generate_reason()` |
| 50-100字，口语化 | ✅ 完成 | 调用 `llm_service.generate_reason()` |
| 结合用户状态 | ✅ 完成 | 传入 `user_profile` |

---

## 🚀 下一步工作

1. **集成到 API**：修改 `backend/api/recommend.py`，替换现有的简单排序
2. **测试**：编写单元测试验证推荐逻辑
3. **优化**：根据实际数据调整评分权重
4. **监控**：添加推荐效果统计（接受率、用户反馈）

---

## 📝 使用示例

```python
from services.recommender import recommender_service
from models.user import User

# 构造用户对象
user = User(
    openid="test_user",
    nickname="小明",
    taste_preferences={
        "favorite_categories": ["火锅", "日料"],
        "avoid_categories": ["西餐"],
        "spicy_level": "medium"
    },
    current_status={
        "health_goal": "减肥"
    }
)

# 个性化推荐
recommendations = recommender_service.recommend_personalized(
    restaurants=raw_restaurants,
    user=user,
    user_lat=39.9042,
    user_lng=116.4074,
    exclude_ids=["rest_123", "rest_456"]
)

# 结果
print(recommendations[0])
# {
#   "id": "rest_789",
#   "name": "椰子鸡火锅",
#   "rating": 4.8,
#   "distance": "800m",
#   "_final_score": 0.92,
#   "_health_score": 0.7,
#   "reason": "你喜欢的火锅！椰子鸡清淡不油腻，减肥期间也可以吃哦 🥥..."
# }
```
