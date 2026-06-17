# 今天吃什么 - 微信小程序

基于微信小程序的 AI 餐厅推荐应用。

## 功能特性

- 🤖 AI 对话式推荐
- 🎰 趣味转盘随机决策
- 📍 基于地理位置推荐附近餐厅
- 🔄 智能"换一个"功能
- 🗺️ 一键导航到餐厅

## 技术栈

- **框架**: 微信小程序原生开发
- **语言**: JavaScript + WXML + WXSS
- **API**: 对接后端 FastAPI 服务
- **定位**: 微信小程序 getLocation API

## 项目结构

```
miniprogram/
├── pages/
│   └── index/
│       ├── index.js      # 主页面逻辑
│       ├── index.wxml    # 主页面结构
│       └── index.wxss    # 主页面样式
├── app.js                # 小程序入口
├── app.json              # 小程序配置
├── app.wxss              # 全局样式
├── project.config.json   # 项目配置
└── sitemap.json          # 索引配置
```

## 快速开始

### 1. 安装微信开发者工具

下载地址：https://developers.weixin.qq.com/miniprogram/dev/devtools/download.html

### 2. 导入项目

1. 打开微信开发者工具
2. 选择"导入项目"
3. 选择 `miniprogram` 目录
4. AppID 选择"测试号"（或使用你自己的 AppID）
5. 点击"导入"

### 3. 配置后端地址

编辑 `app.js`，修改 `apiUrl`：

```javascript
globalData: {
  apiUrl: 'http://192.168.8.199:8000', // 改为你的后端地址
  // 生产环境必须使用 HTTPS
}
```

**注意**：
- 开发环境可以使用 HTTP
- 生产环境必须使用 HTTPS
- 需要在微信公众平台配置服务器域名

### 4. 启动后端服务

确保后端服务运行在配置的地址：

```bash
cd ../backend
source .venv/bin/activate
python main.py
```

### 5. 开启调试模式

在微信开发者工具中：
1. 点击右上角"详情"
2. 勾选"不校验合法域名..."（仅开发环境）
3. 点击"编译"

### 6. 预览

- **开发者工具预览**：直接在模拟器中查看
- **真机预览**：点击"预览" → 扫码在手机上测试

## 配置说明

### 定位权限配置

在 `app.json` 中已配置：

```json
{
  "permission": {
    "scope.userLocation": {
      "desc": "你的位置信息将用于推荐附近餐厅"
    }
  },
  "requiredPrivateInfos": [
    "getLocation"
  ]
}
```

首次使用时会弹出授权请求。

### 服务器域名配置（生产环境）

1. 登录 [微信公众平台](https://mp.weixin.qq.com/)
2. 设置 → 开发设置 → 服务器域名
3. 添加你的后端域名（必须 HTTPS）：
   - request 合法域名：`https://your-api-domain.com`

## 功能说明

### 聊天推荐

1. 输入想吃的类型（如"火锅"）
2. AI 自动推荐附近餐厅
3. 点击"导航"跳转到微信地图
4. 点击"换一个"获取新推荐

### 转盘抽奖

1. 点击"🎰 试试手气"
2. 点击"开始抽取"
3. 转盘旋转 3 秒
4. 自动推荐对应类型餐厅

### 导航功能

使用微信小程序 `wx.openLocation` API，打开微信内置地图导航。

## 开发调试

### 查看控制台

微信开发者工具 → 调试器 → Console

### 查看网络请求

微信开发者工具 → 调试器 → Network

### 真机调试

1. 点击"真机调试"
2. 扫码
3. 在手机上查看 vConsole 日志

## 常见问题

### 1. 网络请求失败

**原因**：
- 后端服务未启动
- 后端地址配置错误
- 未开启"不校验合法域名"

**解决**：
- 检查后端是否运行：`curl http://192.168.8.199:8000/health`
- 检查 `app.js` 中的 `apiUrl` 配置
- 开发者工具 → 详情 → 勾选"不校验合法域名..."

### 2. 定位失败

**原因**：
- 用户拒绝授权
- 手机定位服务未开启

**解决**：
- 删除小程序重新打开
- 小程序右上角 → 设置 → 位置信息 → 允许
- 手机系统设置 → 隐私 → 位置服务 → 开启

### 3. 转盘显示不正确

**原因**：
- 样式问题
- 设备兼容性

**解决**：
- 检查 `index.wxss` 样式
- 在真机上测试

### 4. 生产环境部署失败

**原因**：
- 后端未使用 HTTPS
- 服务器域名未配置

**解决**：
- 后端必须配置 SSL 证书
- 在微信公众平台配置合法域名

## 后端要求

### CORS 配置

后端需要允许小程序域名跨域：

```python
# backend/.env
CORS_ORIGINS=https://servicewechat.com
```

### HTTPS（生产环境）

微信小程序生产环境**必须使用 HTTPS**。

推荐部署方案：
- Vercel / Railway + 自动 SSL
- Nginx + Let's Encrypt
- 云服务商（腾讯云、阿里云）

## 发布上线

### 1. 申请小程序

1. 注册 [微信公众平台](https://mp.weixin.qq.com/)
2. 创建小程序
3. 获取 AppID

### 2. 配置项目

修改 `project.config.json`：

```json
{
  "appid": "你的AppID"
}
```

### 3. 配置后端

修改 `app.js`：

```javascript
apiUrl: 'https://your-api-domain.com' // 使用 HTTPS
```

### 4. 上传代码

1. 微信开发者工具 → 上传
2. 填写版本号和备注
3. 上传成功

### 5. 提交审核

1. 登录微信公众平台
2. 版本管理 → 开发版本 → 提交审核
3. 填写审核信息
4. 等待审核（1-7 天）

### 6. 发布上线

审核通过后 → 版本管理 → 审核版本 → 发布

## License

MIT

---

## 联系方式

如有问题，请提交 Issue。
