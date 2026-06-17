# 主界面升级总结

## 已完成的功能

### 1. 顶部用户信息栏
- 显示用户头像和昵称
- 显示用户状态（如"减肥中 💪 (还剩12天)"）
- 设置按钮（点击提示功能开发中）

### 2. 用户信息加载
- 页面加载时检查登录状态
- 从 globalData 获取用户信息并显示
- 调用 `/api/user/profile` 获取用户画像
- 自动计算健康目标剩余天数

### 3. 聊天功能优化
- 添加 Authorization header（Bearer token）
- 支持 401 状态码处理（token 过期自动跳转登录）
- 支持 conversation_id 传递
- 支持 chat 类型消息（纯文本对话）

### 4. 推荐功能优化
- 添加 Authorization header
- 401 状态码处理
- 保持原有转盘和"换一个"功能

### 5. 欢迎消息个性化
- 显示用户昵称："你好，{nickname}！我来帮你决定今天吃什么 🍜"

## 技术细节

### API 调用规范
```javascript
// 所有需要认证的请求都添加 header
header: {
  'Authorization': `Bearer ${app.globalData.token}`,
  'Content-Type': 'application/json'
}

// 401 处理
if (res.statusCode === 401) {
  wx.showToast({ title: '登录已过期，请重新登录', icon: 'none' })
  setTimeout(() => { app.logout() }, 1500)
}
```

### 状态显示逻辑
```javascript
// 从用户画像获取 current_status
if (profile.current_status && profile.current_status.health_goal) {
  const goal = profile.current_status.health_goal
  const expiresAt = profile.current_status.expires_at
  
  // 计算剩余天数
  const daysLeft = Math.ceil((expireDate - now) / (1000 * 60 * 60 * 24))
  
  if (daysLeft > 0) {
    userStatus = `${goal}中 💪 (还剩${daysLeft}天)`
  }
}
```

## UI 改进

### 顶部信息栏样式
- 渐变背景：`linear-gradient(135deg, #FF6B6B 0%, #FF8E8E 100%)`
- 圆形头像，白色边框
- 状态标签：半透明背景，圆角
- 设置按钮：圆形，半透明背景

## 后续可以优化的点

1. **设置页面开发**
   - 口味偏好管理
   - 健康目标设置
   - 账号信息修改

2. **消息展示优化**
   - 时间戳显示
   - 消息分组（按日期）
   - 消息历史加载

3. **转盘个性化**
   - 根据用户口味过滤品类
   - 移除避免的品类
   - 优先显示喜欢的品类

4. **推荐理由展示优化**
   - 更丰富的卡片样式
   - 餐厅图片展示
   - 营业时间显示

5. **交互优化**
   - 下拉刷新对话历史
   - 长按消息复制
   - 快捷回复按钮
