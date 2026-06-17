# 小程序开发实施说明

## 已完成功能

### 1. 登录页面（pages/login/）

#### 文件列表
- `login.js` - 逻辑层
- `login.wxml` - 视图层
- `login.wxss` - 样式层
- `login.json` - 配置文件

#### 核心功能
- **微信一键登录**
  - `wx.login()` 获取 code
  - `wx.getUserProfile()` 获取用户信息
  - 发送到后端 `/api/auth/login` 换取 token

- **登录状态检查**
  - 页面加载时检查本地 token
  - 已登录自动跳转主页

- **数据存储**
  ```javascript
  wx.setStorageSync('token', data.token)
  wx.setStorageSync('userInfo', data.user)
  app.globalData.token = data.token
  app.globalData.userInfo = data.user
  app.globalData.conversationId = data.conversation_id
  app.globalData.sessionId = data.session_id
  ```

- **新用户处理**
  - 检测 `is_new_user` 字段
  - 暂时直接跳转主页（待开发问卷页面）

### 2. 主界面升级（pages/index/）

#### 新增功能
- **顶部用户信息栏**
  - 用户头像和昵称
  - 健康目标状态（如"减肥中 💪 (还剩12天)"）
  - 设置按钮

- **登录状态管理**
  - 页面加载时检查登录状态
  - 未登录自动跳转登录页

- **用户画像加载**
  - 调用 `/api/user/profile` 获取用户信息
  - 自动计算健康目标剩余天数

- **API 认证**
  - 所有请求添加 Authorization header
  - 401 状态码自动跳转登录页

### 3. 全局应用升级（app.js）

#### 新增功能
- **登录状态恢复**
  ```javascript
  onLaunch() {
    const token = wx.getStorageSync('token')
    const userInfo = wx.getStorageSync('userInfo')
    if (token && userInfo) {
      this.globalData.token = token
      this.globalData.userInfo = userInfo
    }
  }
  ```

- **登录检查方法**
  ```javascript
  checkLogin() {
    return !!this.globalData.token
  }
  ```

- **退出登录方法**
  ```javascript
  logout() {
    // 清空全局数据
    // 清除本地存储
    // 跳转登录页
  }
  ```

#### 新增全局数据
```javascript
globalData: {
  apiUrl: 'http://192.168.8.199:8000',
  token: '',
  userInfo: null,
  conversationId: '',
  sessionId: '',
  userLocation: null
}
```

### 4. 应用配置升级（app.json）

#### 页面顺序调整
```json
{
  "pages": [
    "pages/login/login",    // 登录页为首页
    "pages/index/index"     // 主界面
  ]
}
```

## API 对接规范

### 1. 登录接口
```
POST /api/auth/login
Content-Type: application/json

Request:
{
  "code": "wx_login_code",
  "userInfo": {
    "nickname": "用户昵称",
    "avatar": "头像URL",
    "gender": 1,
    "country": "中国",
    "province": "广东",
    "city": "深圳"
  }
}

Response (200):
{
  "token": "jwt_token",
  "user": {
    "openid": "xxx",
    "nickname": "用户昵称",
    "avatar": "头像URL"
  },
  "conversation_id": "conv_xxx",
  "session_id": "sess_xxx",
  "is_new_user": true
}
```

### 2. 用户画像接口
```
GET /api/user/profile
Authorization: Bearer {token}

Response (200):
{
  "user": {
    "openid": "xxx",
    "nickname": "用户昵称",
    "avatar": "头像URL"
  },
  "taste_preferences": {
    "favorite_categories": ["火锅", "日料"],
    "avoid_categories": ["西餐"],
    "spicy_level": "medium"
  },
  "current_status": {
    "health_goal": "减肥",
    "diet_restriction": ["低油"],
    "expires_at": "2025-06-30",
    "note": ""
  },
  "stats": {
    "total_recommendations": 0,
    "accepted_count": 0,
    "acceptance_rate": 0
  }
}
```

### 3. 聊天接口
```
POST /api/chat
Authorization: Bearer {token}
Content-Type: application/json

Request:
{
  "message": "今天吃什么",
  "conversation_id": "conv_xxx",
  "session_id": "sess_xxx",
  "lat": 39.9042,
  "lng": 116.4074
}

Response (200):
{
  "type": "recommendation" | "question" | "chat",
  "data": {
    "message": "...",
    "restaurant": { ... },  // type=recommendation时存在
    "actions": [ ... ]      // type=question时存在
  }
}
```

### 4. 推荐接口
```
POST /api/recommend
Authorization: Bearer {token}
Content-Type: application/json

Request:
{
  "keyword": "火锅",
  "session_id": "sess_xxx",
  "lat": 39.9042,
  "lng": 116.4074
}

Response (200):
{
  "restaurant": {
    "id": "xxx",
    "name": "海底捞火锅",
    "distance": "500m",
    "rating": 4.5,
    "address": "...",
    "reason": "...",
    "location": { "lat": 39.9042, "lng": 116.4074 }
  }
}
```

## 待开发功能

### 1. 快速问卷页面（pages/survey/）
- 新用户首次使用时的口味问卷
- 3个问题：喜欢吃什么、能接受多辣、愿意走多远
- 保存到 taste_preferences

### 2. 设置页面（pages/settings/）
- 个人信息展示
- 口味偏好管理
- 健康目标设置
- 退出登录

### 3. 个人中心页面（pages/profile/）
- 用户统计数据
- 历史推荐记录
- 反馈管理

## 测试要点

### 1. 登录流程
- [ ] 首次打开小程序自动跳转登录页
- [ ] 点击登录按钮触发微信授权
- [ ] 授权成功后跳转主页
- [ ] token 保存到本地
- [ ] 再次打开小程序自动恢复登录状态

### 2. 主界面
- [ ] 顶部显示用户头像和昵称
- [ ] 健康目标状态正确显示
- [ ] 消息列表正常滚动
- [ ] 发送消息正常
- [ ] 推荐卡片正常显示
- [ ] "换一个"功能正常
- [ ] 转盘功能正常

### 3. 认证机制
- [ ] 所有需要认证的接口都带 token
- [ ] token 过期自动跳转登录页
- [ ] 退出登录清空本地数据

## 部署注意事项

### 1. API 地址配置
开发环境和生产环境需要配置不同的 API 地址：

```javascript
// app.js
globalData: {
  apiUrl: process.env.NODE_ENV === 'production' 
    ? 'https://api.yourdomain.com'  // 生产环境（HTTPS）
    : 'http://192.168.8.199:8000'    // 开发环境
}
```

### 2. 小程序配置
- 在微信公众平台配置服务器域名（request 合法域名）
- 生产环境必须使用 HTTPS
- 配置位置权限说明

### 3. 微信开放平台配置
- 获取 AppID 和 AppSecret
- 配置 OAuth2.0 回调域名（后端需要）
