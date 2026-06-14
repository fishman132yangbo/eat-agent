# 🍜 今天吃什么 Agent PRD（v2.0 - 经过深度评审）

## 一、产品概述

### 1.1 产品名称
今天吃什么（What To Eat Today）

### 1.2 产品定位
基于微信生态的 AI 智能饮食决策 Agent，通过"用户画像 + 地理位置 + LLM 推荐 + 智能对话"，帮助用户快速解决"吃什么"的问题。

### 1.3 核心目标
- 3秒内解决吃饭决策
- 基于位置推荐附近餐厅
- 支持"输入 + 转盘随机"双模式
- 个性化学习用户口味（永久偏好）
- 支持健康目标驱动推荐（临时状态）
- 智能对话理解用户意图

---

## 二、核心概念（参考 CONTEXT.md）

### 2.1 User Profile（用户档案）
持久化存储的完整用户数据。

```javascript
UserProfile = {
  // 基础信息
  openid: String,
  nickname: String,
  avatar: String,
  
  // 永久偏好
  taste_preferences: {
    favorite_categories: [],      // 喜欢的类型（如 ["火锅", "日料"]）
    avoid_categories: [],         // 不喜欢的类型（如 ["西餐"]）
    spicy_level: "medium",        // 辣度偏好
    price_range: [30, 100],       // 价格区间
    distance_tolerance: 2000      // 愿意走的距离（米）
  },
  
  // 临时状态
  current_status: {
    health_goal: "减肥",          // 健康目标（减肥/增肌/养生）
    diet_restriction: ["低油"],   // 饮食限制
    expires_at: "2025-06-30",     // 过期时间
    note: ""                      // 用户备注
  },
  
  // 偏好冲突追踪（用于延迟确认）
  preference_conflicts: [
    {
      field: "spicy_level",
      original_value: "none",
      conflicting_requests: [],
      conflict_count: 0,
      last_conflict_at: Date
    }
  ],
  
  // 历史记录
  history: [],
  
  // 统计数据
  stats: {
    total_recommendations: 0,
    accepted_count: 0,
    acceptance_rate: 0,
    most_visited_category: ""
  },
  
  created_at: Date,
  last_active_at: Date
}
```

---

### 2.2 Conversation（对话）vs RecommendationSession（推荐会话）

#### Conversation（对话）
- **存储**：MongoDB（持久化）
- **生命周期**：长期保存
- **用途**：LLM 上下文、用户历史查看
- **内容**：完整的对话消息列表

```javascript
Conversation = {
  conversation_id: String,
  user_id: ObjectId,
  messages: [
    {
      role: "user" | "assistant",
      content: String,
      timestamp: Date,
      intent: String,          // 意图分类
      restaurant_id: String    // 如果是推荐消息
    }
  ],
  created_at: Date,
  updated_at: Date
}
```

#### RecommendationSession（推荐会话）
- **存储**：Redis（临时缓存）
- **生命周期**：1 小时（每次交互刷新）
- **用途**：推荐上下文、排除列表
- **内容**：推荐状态

```javascript
RecommendationSession = {
  session_id: String,
  user_id: String,
  conversation_id: String,     // 关联到对话
  
  last_keyword: String,        // 上次的关键词
  excluded_restaurant_ids: [], // 排除列表
  user_location: {lat, lng},
  
  created_at: Date,
  expires_at: Date             // 1小时后过期
}
```

**关键规则**：
- `excluded_restaurant_ids` 在 session 生命周期内**永不清空**
- 当 `keyword` 变化时清空排除列表（如从"火锅"改成"日料"）
- 当所有餐厅都被排除时，告知用户"没有更多推荐了"

---

## 三、功能设计

### 3.1 微信登录
- 使用 `wx.login()` 获取 code
- 后端换取 openid + session_key
- 签发 JWT token
- 后端生成并返回 `conversation_id` 和 `session_id`

### 3.2 用户画像学习

#### 首次使用：快速问卷
```
1. 你喜欢吃什么？[火锅] [日料] [川菜] ...
2. 能接受多辣？[不辣] [微辣] [中辣] [特辣]
3. 愿意走多远？[500米] [1公里] [2公里] [无所谓]

→ 初始化 taste_preferences
```

#### 运行时学习：偏好冲突处理

**显式矛盾**（立即确认）：
```
用户偏好：不吃辣
用户说："想吃辣的" 或 "想吃麻婆豆腐"

机器人："你之前说不吃辣的呀，是改变想法了吗？"
[是的，我现在能吃辣了] [只是今天想吃] [我还是不吃辣]
```

**隐式矛盾**（延迟确认）：
```
用户偏好：不吃辣
用户说："想吃川菜"（第1次冲突）
→ 推荐不辣的川菜，记录冲突

用户说："想吃火锅"（第2次冲突，30天内）
→ 触发确认对话
```

**用户自己承认的临时需求**：
```
用户说："虽然我不吃辣，但今天想试试川菜"
→ 检测到转折词
→ 直接满足，不计入冲突次数
```

---

### 3.3 智能对话系统

#### 意图分类

1. **问候寒暄**
   ```
   用户："你好"
   机器人："早上好，小明！今天想吃点什么呀？😊"
   ```

2. **状态更新**
   ```
   用户："我最近在减肥"
   机器人："收到！接下来多久呢？"
   [1周] [2周] [1个月] [长期]
   → 更新 current_status
   ```

3. **偏好设置**
   ```
   用户："我不吃辣"
   机器人："好的，已记住！以后不推荐辣的啦 👌"
   → 更新 taste_preferences
   ```

4. **明确推荐请求**
   ```
   用户："换一个" / "再推荐一个"
   → 立即推荐
   ```

5. **模糊请求**
   ```
   用户："随便" / "都行"
   → 不立即推荐，澄清意图
   
   机器人："那还是火锅吗？还是想换个口味？"
   [还是火锅] [换个口味]
   ```

6. **上下文感知**
   ```
   场景：已经推荐过火锅A
   用户："今天吃什么"
   
   机器人："刚给你推荐了【火锅A】呀 🍲
          是想换一个，还是想换个类型？"
   [换一家火锅] [换个类型] [就这家了]
   ```

7. **情绪陪伴**
   ```
   用户："今天加班好累"
   机器人："辛苦啦！要不吃点好的犒劳自己？"
   ```

---

### 3.4 推荐系统

#### 推荐流程
```
1. 用户输入 + 定位
   ↓
2. LLM 意图解析
   - 提取关键词
   - 判断是否明确请求
   - 检测偏好冲突
   ↓
3. POI 搜索（高德地图 API）
   ↓
4. 多层过滤
   - 硬约束：avoid_categories（最高优先级）
   - 软约束：health_goal
   - 加分项：favorite_categories
   ↓
5. 智能排序
   score = 0.5 * rating + 0.3 * popularity + 0.2 * distance_score + random_factor
   ↓
6. LLM 生成推荐理由（50-100字）
   - 结合用户状态
   - 口语化、有理有据
```

#### 优先级规则

```
优先级 1（硬约束）：avoid_categories
- 用户明确说不吃的，绝不推荐

优先级 2（软约束）：health_goal
- 在允许的品类中，优先推荐健康的

优先级 3（加分项）：favorite_categories
- 在满足上述条件下，优先推荐喜欢的
```

**示例**：
```
用户设置：
- avoid_categories: ["日料", "沙拉"]
- health_goal: "减肥"
- favorite_categories: ["火锅"]

推荐逻辑：
1. 排除日料、沙拉（硬约束）
2. 在剩余品类中找"相对健康"的
3. 优先考虑火锅（如清汤火锅）

推荐结果：
🍲 椰子鸡火锅
💡 你喜欢的火锅！椰子鸡清淡不油腻，减肥期间也可以吃哦 🥥
```

#### 健康过滤规则

```
减肥：
- 优先：沙拉、轻食、日料、蒸菜
- 避免：火锅、烧烤、油炸

增肌：
- 优先：牛排、鸡胸肉、高蛋白
- 避免：高糖、高油

养生：
- 优先：清淡、有机、少油盐
- 避免：重油重盐
```

---

### 3.5 转盘交互

#### 个性化转盘
```
用户点击"试试手气"

机器人："要不要根据你的口味来转？"
[按我的口味] [随机选择]

如果选"按我的口味"：
→ 转盘上只显示 favorite_categories
→ 移除 avoid_categories
```

#### 精准停止
```
1. 随机选择一个分类
2. 计算精确停止角度
3. 旋转 5-7 圈（3.5 秒）
4. 缓动函数：cubic-bezier(0.25, 0.1, 0.25, 1)
5. 精准停在选中扇形的中心
```

---

## 四、API 设计

### 4.1 认证
```
POST /api/auth/login
{
  "code": "wx_login_code",
  "userInfo": { ... }
}

Response:
{
  "token": "jwt_token",
  "user": { ... },
  "conversation_id": "conv_xxx",
  "session_id": "sess_xxx",
  "is_new_user": true
}
```

---

### 4.2 用户画像
```
GET /api/user/profile
Response:
{
  "user": { ... },
  "taste_preferences": { ... },
  "current_status": { ... },
  "stats": { ... }
}

POST /api/user/status
{
  "health_goal": "减肥",
  "diet_restriction": ["低油", "少盐"],
  "duration_days": 14
}

POST /api/user/preferences
{
  "favorite_categories": ["火锅", "日料"],
  "avoid_categories": ["西餐"],
  "spicy_level": "medium"
}
```

---

### 4.3 对话
```
POST /api/chat/message
{
  "conversation_id": "conv_xxx",
  "message": "今天吃什么",
  "location": {lat, lng}
}

Response:
{
  "type": "recommendation" | "question" | "chat" | "clarification",
  "data": {
    "message": "...",
    "restaurant": { ... },  // 如果是推荐
    "actions": [ ... ]      // 如果需要用户选择
  }
}
```

---

### 4.4 推荐
```
POST /api/recommend
{
  "session_id": "sess_xxx",
  "keyword": "火锅",
  "lat": 39.9042,
  "lng": 116.4074,
  "exclude_ids": []  // 可选，覆盖 session 中的
}

Response:
{
  "restaurant": {
    "id": "xxx",
    "name": "...",
    "distance": "500m",
    "rating": 4.5,
    "address": "...",
    "reason": "...",  // LLM 生成的推荐理由
    "location": {lat, lng},
    "map_url": "..."
  }
}

Error (404):
{
  "detail": "附近的火锅都推荐过啦，要不换个类型试试？"
}
```

---

### 4.5 反馈
```
POST /api/feedback
{
  "restaurant_id": "xxx",
  "rating": 5,
  "feedback": "很好吃",
  "visited": true
}
```

---

## 五、LLM Prompt 设计

### 5.1 意图识别
```
你是一个美食推荐助手。分析用户消息的意图。

用户画像：
- 名字：{nickname}
- 口味偏好：{favorite_categories}
- 避免：{avoid_categories}
- 当前状态：{current_status}
- 最近推荐：{last_recommendation}

用户消息："{message}"

返回 JSON：
{
  "intent": "recommendation|change|chat|status_update|preference_update|clarification",
  "keyword": "火锅|null",
  "is_explicit_request": true|false,  // 是否明确请求
  "conflict_detected": {
    "has_conflict": true|false,
    "conflict_type": "explicit|implicit",
    "conflicting_field": "spicy_level|avoid_categories",
    "original_value": "...",
    "requested_value": "..."
  },
  "emotion": "happy|tired|neutral",
  "response_tone": "encouraging|casual|empathetic"
}
```

---

### 5.2 推荐理由生成
```
你是一个美食推荐助手，为用户生成推荐理由。

餐厅信息：
- 名称：{restaurant_name}
- 评分：{rating}分
- 距离：{distance}

用户画像：
- 口味偏好：{favorite_categories}
- 当前状态：{health_goal}

要求：
1. 50-100字
2. 说明为什么推荐（从距离、评分、口味、环境、健康等角度）
3. 结合用户当前状态（如减肥）
4. 口语化、真诚，像朋友推荐
5. 带 emoji

生成推荐理由：
```

---

### 5.3 判断必然辣的菜品
```
用户说想吃"{dish_name}"。
用户偏好：不吃辣。

这道菜是否必然是辣的（无法做成不辣版本）？

返回 JSON：
{
  "is_inevitably_spicy": true|false,
  "reason": "麻婆豆腐的灵魂就是麻辣，不辣就不是这道菜了"
}
```

---

## 六、数据库设计

### 6.1 MongoDB Schema

#### users 集合
```javascript
{
  _id: ObjectId,
  openid: String (unique),
  nickname: String,
  avatar: String,
  
  taste_preferences: {
    favorite_categories: [String],
    avoid_categories: [String],
    spicy_level: String,
    price_range: [Number, Number],
    distance_tolerance: Number
  },
  
  current_status: {
    health_goal: String,
    diet_restriction: [String],
    expires_at: Date,
    note: String
  },
  
  preference_conflicts: [
    {
      field: String,
      original_value: Mixed,
      conflicting_requests: [
        {
          requested_value: Mixed,
          timestamp: Date,
          context: String
        }
      ],
      conflict_count: Number,
      last_conflict_at: Date
    }
  ],
  
  stats: {
    total_recommendations: Number,
    accepted_count: Number,
    acceptance_rate: Number,
    most_visited_category: String
  },
  
  created_at: Date,
  last_active_at: Date
}
```

#### conversations 集合
```javascript
{
  _id: ObjectId,
  conversation_id: String (unique),
  user_id: ObjectId,
  messages: [
    {
      role: "user" | "assistant",
      content: String,
      timestamp: Date,
      intent: String,
      restaurant_id: String  // 如果是推荐消息
    }
  ],
  created_at: Date,
  updated_at: Date
}
```

#### recommendation_history 集合
```javascript
{
  _id: ObjectId,
  user_id: ObjectId,
  restaurant_id: String,
  restaurant_name: String,
  category: String,
  location: {lat: Number, lng: Number},
  rating_given: Number,
  feedback: String,
  visited: Boolean,
  recommended_at: Date,
  occasion: String
}
```

---

### 6.2 Redis Schema

```javascript
// key: session:{session_id}
// ttl: 3600 (1小时)
{
  session_id: String,
  user_id: String,
  conversation_id: String,
  
  last_keyword: String,
  excluded_restaurant_ids: [String],
  user_location: {lat: Number, lng: Number},
  
  created_at: String (ISO),
  expires_at: String (ISO)
}
```

---

## 七、交互流程设计

### 7.1 首次使用流程
```
1. 打开小程序
   ↓
2. 微信一键登录
   ↓
3. 后端返回 conversation_id + session_id
   ↓
4. 快速问卷（3个问题）
   ↓
5. 初始化 taste_preferences
   ↓
6. 进入主界面
   机器人："小明，今天想吃点什么呀？"
```

---

### 7.2 日常推荐流程

#### 场景 1：首次推荐
```
用户："今天吃什么"
  ↓
LLM 意图识别：intent = "recommendation", keyword = null
  ↓
机器人："根据你的口味，推荐【火锅】还是【日料】？"
  ↓
用户：[选择火锅]
  ↓
推荐流程 → 推荐火锅A
```

#### 场景 2：换一个
```
用户："换一个"
  ↓
保持 last_keyword = "火锅"
excluded_ids = ["火锅A"]
  ↓
推荐流程 → 推荐火锅B
```

#### 场景 3：换品类
```
用户："推荐日料"
  ↓
检测到 keyword 变化（"火锅" → "日料"）
清空 excluded_ids
  ↓
推荐流程 → 推荐日料C
```

#### 场景 4：模糊请求
```
已推荐过火锅A
用户："今天吃什么"
  ↓
机器人："刚给你推荐了【火锅A】呀
       是想换一个，还是想换个类型？"
[换一家火锅] [换个类型]
```

---

### 7.3 偏好冲突处理

#### 显式冲突（立即确认）
```
用户偏好：spicy_level = "none"
用户说："想吃麻婆豆腐"
  ↓
LLM 判断：is_inevitably_spicy = true
  ↓
机器人："你之前说不吃辣的呀，是改变想法了吗？"
[是的，我现在能吃辣了]  → 更新 spicy_level = "medium"
[只是今天想吃]          → 本次满足，不更新偏好
[我还是不吃辣]          → 推荐不辣的替代品
```

#### 隐式冲突（延迟确认）
```
第1次冲突：
用户："想吃川菜"
  ↓
conflict_count = 1
  ↓
推荐不辣的川菜 + 提示"这家不会很辣哦"

第2次冲突（30天内）：
用户："想吃火锅"
  ↓
conflict_count = 2，触发确认
  ↓
机器人："我发现你最近常提辣的餐厅，
       但你之前说过不吃辣 🤔
       是改变想法了吗？"
```

---

### 7.4 状态过期处理

#### 7天内过期
```
用户设置：expires_at = "2025-06-30"
当前：2025-07-02

用户打开小程序：
机器人："你设置的减肥目标到期了 💪
       这段时间坚持得怎么样？"
[已经达成目标了 🎉]  → 清空状态
[继续坚持减肥]        → 延长 expires_at
[不减了，随便吃]      → 清空状态
```

#### 30天内过期
```
静默清空，但保留历史记录到 recommendation_history
```

#### 30天后
```
完全清空，不再询问
```

---

## 八、UI/UX 设计

### 8.1 主界面
```
┌─────────────────────────┐
│ 👤 小明  ⚙️              │
├─────────────────────────┤
│ 💬 早上好，小明！        │
│    减肥加油！💪          │
│    今天想吃日料吗？      │
├─────────────────────────┤
│                         │
│  [对话消息列表...]       │
│                         │
├─────────────────────────┤
│  [输入框]         [发送] │
│                         │
│  🎰 试试手气  📍 附近探索│
└─────────────────────────┘
```

---

### 8.2 个人中心
```
┌─────────────────────────┐
│  👤 小明                │
│  已使用 42 天           │
├─────────────────────────┤
│  🎯 当前状态            │
│  减肥中 💪 (还剩 12 天) │
│  [修改状态]             │
├─────────────────────────┤
│  ❤️ 我的口味            │
│  最爱：火锅、日料、川菜  │
│  不吃：西餐             │
│  [管理口味]             │
├─────────────────────────┤
│  📊 数据统计            │
│  • 推荐成功 28 次       │
│  • 接受率 67%           │
└─────────────────────────┘
```

---

## 九、4 周开发计划

### Week 1：基础架构
- [x] 微信登录功能
- [x] MongoDB + Redis 集成
- [x] JWT 认证中间件
- [x] Conversation + RecommendationSession 数据模型
- [ ] 基础 UI 改造（登录页、主界面）

### Week 2：用户画像
- [ ] 口味偏好记录（taste_preferences）
- [ ] 临时状态管理（current_status + 过期逻辑）
- [ ] 偏好冲突追踪（preference_conflicts）
- [ ] 个人中心页面
- [ ] 状态设置页面

### Week 3：智能对话
- [ ] LLM 意图识别（区分显式/隐式冲突）
- [ ] 判断必然辣的菜品（LLM）
- [ ] 偏好冲突处理（立即确认 vs 延迟确认）
- [ ] 上下文感知对话（已推荐后的澄清）
- [ ] 对话历史存储

### Week 4：个性化推荐
- [ ] 优先级排序算法（硬约束 > 软约束 > 加分项）
- [ ] 健康过滤逻辑
- [ ] LLM 生成推荐理由（结合用户状态）
- [ ] 排除列表管理（keyword 变化时清空）
- [ ] 转盘个性化（按口味过滤）
- [ ] 测试和优化

---

## 十、成本估算

### DeepSeek API
```
对话意图识别：
- 每次对话 ~500 tokens
- 0.14元/百万 tokens
- 月活 1000 人 × 10次/人 = 10000 次
- 成本：0.7 元/月

推荐理由生成：
- 每次推荐 ~300 tokens
- 月活 1000 人 × 20次/人 = 20000 次
- 成本：0.84 元/月

总计：~2 元/月
```

### 高德地图 API
```
每日配额：免费 10000 次
月配额：300000 次
成本：0 元（在免费额度内）
```

### MongoDB
```
免费版：512MB（够用）
付费版：9$/月（1GB）
```

### Redis
```
免费版：30MB（够用）
付费版：15$/月
```

**总成本**：≈ 10-20 元/月

---

## 十一、核心指标

### 用户留存
- D1 留存 > 40%（目标 vs 当前 ~20%）
- D7 留存 > 20%（目标 vs 当前 ~5%）

### 用户粘性
- 日均使用次数 > 2 次
- 对话轮数 > 5 轮/session

### 个性化效果
- 推荐接受率 > 60%
- 用户满意度 > 4.0/5.0
- 偏好冲突解决率 > 80%

### 数据质量
- 口味偏好完整度 > 70%
- 健康目标设置率 > 30%
- 反馈收集率 > 50%

---

## 十二、产品愿景

让"吃什么"变成一个**懂你、陪你、帮你决策**的 AI 体验。

不仅仅是推荐餐厅，更是：
- 理解你的口味和偏好
- 支持你的健康目标
- 陪伴你的每一餐决策
- 随着使用越来越懂你
