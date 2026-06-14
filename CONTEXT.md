# Context: 今天吃什么 Agent

## 术语表

### User Profile（用户档案）
用户的完整个人资料，包含所有偏好、状态和历史数据。持久化存储在数据库中。

包含：
- 基础信息（openid, nickname, avatar）
- 口味偏好（taste_preferences）
- 当前状态（current_status）
- 历史记录（history）
- 统计数据（stats）

### Taste Preferences（口味偏好）
用户的**永久性**饮食偏好，除非用户主动修改，否则永不过期。

包含：
- `favorite_categories`: 喜欢的餐饮类型（如"火锅"、"日料"）
- `avoid_categories`: 不喜欢的餐饮类型（如"西餐"）
- `spicy_level`: 辣度偏好（"none", "low", "medium", "high"）
- `price_range`: 价格区间（如 [30, 100]）
- `distance_tolerance`: 愿意移动的距离（米）

与 Current Status 的区别：Taste Preferences 是长期的、稳定的偏好；Current Status 是临时的、有过期时间的状态。

### Current Status（当前状态）
用户的**临时性**饮食状态，有明确的过期时间（`expires_at`）。

包含：
- `health_goal`: 健康目标（"减肥", "增肌", "养生"）
- `diet_restriction`: 饮食限制（如 ["低油", "少盐"]）
- `expires_at`: 状态过期时间
- `note`: 用户备注

过期后的行为：
- 7天内：主动询问用户是否继续
- 30天内：静默清空但保留历史记录
- 30天后：完全清空

### Preference Conflicts（偏好冲突）
用户当前请求与已保存偏好之间的矛盾。

分类：
- **显式矛盾**：用户明确提到偏好关键词的冲突（如偏好"不吃辣"，却说"想吃辣的"）
- **隐式矛盾**：没提关键词但有潜在冲突（如偏好"不吃辣"，却说"想吃川菜"）

处理机制：
- 显式矛盾：立即询问用户确认
- 隐式矛盾：延迟确认机制（累积2次冲突后询问）

### Conversation（对话）
用户与 AI 助手之间的完整对话历史，持久化存储在 MongoDB 中。

包含：
- `conversation_id`: 对话唯一标识
- `user_id`: 关联的用户
- `messages`: 消息列表（role, content, timestamp）
- 长期保存，用于 LLM 上下文理解和用户查看历史

一个用户同时只有一个活跃的 Conversation。

### RecommendationSession（推荐会话）
短期缓存的推荐状态，存储在 Redis 中，生命周期为 1 小时。

包含：
- `session_id`: 会话唯一标识
- `conversation_id`: 关联的对话
- `last_keyword`: 上次推荐的关键词
- `excluded_restaurant_ids`: 已推荐过的餐厅 ID 列表
- `user_location`: 用户位置

与 Conversation 的区别：
- Conversation 是对话历史（持久化）
- RecommendationSession 是推荐上下文（临时缓存）

生命周期：
- 每次交互刷新 TTL
- 1 小时后自动过期
- 过期后自动创建新 session

### Excluded Restaurant IDs（排除列表）
在一次 RecommendationSession 中已经推荐过的餐厅 ID。

行为规则：
- 在 session 生命周期内**永不清空**
- 当用户更换关键词（如从"火锅"改成"日料"）时清空
- 当所有候选餐厅都被排除时，不推荐，明确告知用户

### Recommendation Context（推荐上下文）
推荐算法的输入参数，包含所有影响推荐结果的因素。

包含：
- User Profile（用户档案）
- 当前位置
- 当前时间
- 搜索关键词
- 排除列表
- 天气（可选）

### 推荐优先级
多个约束条件发生冲突时的优先级规则：

1. **avoid_categories**（最高优先级）- 硬约束
   - 用户明确说不吃的，绝不推荐
   
2. **health_goal**（次优先级）- 软约束
   - 在允许的品类中，优先推荐健康的
   
3. **favorite_categories**（最低优先级）- 加分项
   - 在满足上述条件下，优先推荐喜欢的

示例：如果用户设置了 `avoid_categories: ["日料"]` 和 `health_goal: "减肥"`，即使日料很健康，也不会推荐。

### 显式矛盾 vs 隐式矛盾

**显式矛盾**：
- 用户明确提到偏好关键词
- 例如：偏好"不吃辣"，用户说"想吃辣的" 或 "想吃麻婆豆腐"（必然辣的菜品）
- 处理：立即询问用户确认

**隐式矛盾**：
- 用户没提关键词但有潜在冲突
- 例如：偏好"不吃辣"，用户说"想吃川菜"（川菜可辣可不辣）
- 处理：延迟确认（累积 2 次冲突后询问，30 天时间窗口）

**特殊情况**：
- 用户说"虽然我不吃辣，但今天想试试川菜"（包含转折词）
- 处理：直接满足需求，不计入冲突次数

### 必然辣的菜品
只能做成辣味的菜品，无法做成不辣版本。

判断方式：
- 通过 LLM 实时判断（推荐方案）
- 或维护预定义列表（备选方案）

示例：麻婆豆腐、水煮鱼、辣子鸡、毛血旺、重庆小面

### 换一个
用户请求更换推荐结果的行为。

行为规则：
- 保持当前 `last_keyword`
- 不清空 `excluded_restaurant_ids`
- 将上次推荐的餐厅加入排除列表
- 推荐同品类的下一家餐厅

与"换个类型"的区别：
- "换一个"：在同品类中换（如火锅 A → 火锅 B）
- "换个类型"：换品类（如火锅 → 日料，清空排除列表）

### 明确请求
用户明确表达需要推荐的表述。

包括：
- "换一个"
- "再推荐一个"
- "还有别的吗"
- "不想要这家"

不包括：
- "随便"
- "都行"
- "你看着办"

处理：只有明确请求才触发推荐，模糊表述需要澄清用户意图。
