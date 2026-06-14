# 🍜 今天吃什么 Agent PRD（微信小程序增强版｜清洗修复版）

## 一、产品概述

### 1.1 产品名称
今天吃什么（What To Eat Today）

### 1.2 产品定位
基于微信生态的 AI 智能饮食决策 Agent，通过“用户画像 + 地理位置 + LLM推荐”，帮助用户快速解决“吃什么”的问题。

### 1.3 核心目标
- 3秒内解决吃饭决策
- 基于位置推荐附近餐厅
- 支持“输入 + 转盘随机”双模式
- 支持个性化学习用户口味
- 支持健康目标驱动推荐

---

## 二、功能设计

## 2.1 微信登录系统

### 用户场景
- 首次进入：微信一键登录
- 二次进入：自动登录 + 欢迎语

### 技术方案
- wx.login() 获取 code
- 后端换取 openid + session_key
- 签发 JWT token
- 用户信息存 MongoDB / PostgreSQL

---

## 2.2 用户画像系统

UserProfile = {
  openid,
  nickname,
  avatar,

  taste_preferences: {
    favorite_categories: [],
    avoid_categories: [],
    spicy_level: "medium",
    price_range: [30, 100],
    distance_tolerance: 2000
  },

  current_status: {
    health_goal: "减脂",
    diet_restriction: [],
    expires_at: "2025-06-30",
    note: ""
  },

  history: [],
  stats: {}
}

---

## 2.3 智能对话系统

1. 问候类：你好 → 今天想吃点什么呀 😊
2. 状态更新：我在减肥 → 更新 current_status
3. 偏好学习：我不吃辣 → 更新 taste_preferences
4. 情绪陪伴：今天好累 → 放松建议
5. 核心推荐：今天吃什么 → 推荐流程

---

## 三、推荐系统设计

### 流程
1. 输入 + 定位
2. LLM意图解析
3. POI搜索
4. 健康过滤
5. 排序
6. 生成推荐理由

---

### 排序公式

score = 0.5 * rating + 0.3 * popularity + 0.2 * distance_score + random_factor

---

### 健康过滤
- 减脂：沙拉 / 日料 / 清淡
- 增肌：牛排 / 鸡胸
- 养生：少油少盐

---

## 四、API设计

POST /api/auth/login  
GET /api/user/profile  
POST /api/user/status  
POST /api/chat/message  
POST /api/recommend  

---

## 五、LLM Prompt

### 意图识别
输出：
{
  intent,
  emotion,
  category
}

### 推荐生成
- 口语化
- ≤100字
- 带emoji
- 结合用户状态

---

## 六、交互流程

### 首次使用
微信登录 → 问卷 → 首页

### 日常使用
输入/转盘 → 推荐 → 反馈 → 学习

---

## 七、数据结构

users:
- openid
- preferences
- status
- stats

history:
- restaurant
- rating
- time

conversations:
- session
- messages

---

## 八、4周计划

W1 登录 + UI  
W2 画像系统  
W3 LLM对话  
W4 推荐优化  

---

## 九、核心指标

- D1留存 > 40%
- D7留存 > 20%
- 推荐接受率 > 60%
- 日均2次使用

---

## 十、产品愿景

让“吃什么”变成一个轻松有趣的AI体验。
