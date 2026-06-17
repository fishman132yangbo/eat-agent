// app.js
App({
  globalData: {
    apiUrl: 'http://192.168.8.135:8000', // 开发环境，生产环境需要 HTTPS
    token: '',
    userInfo: null,
    conversationId: '',
    sessionId: '',
    userLocation: null
  },

  onLaunch() {
    this.restoreLogin()
  },

  // 尝试从本地恢复登录状态
  restoreLogin() {
    const token = wx.getStorageSync('token')
    const userInfo = wx.getStorageSync('userInfo')

    if (token && userInfo) {
      this.globalData.token = token
      this.globalData.userInfo = userInfo
      console.log('已恢复登录状态:', userInfo.nickname || '微信用户')
      return true
    }

    this.globalData.token = ''
    this.globalData.userInfo = null
    return false
  },

  // 检查登录状态
  checkLogin() {
    return !!(this.globalData.token && this.globalData.userInfo)
  },

  // 退出登录
  logout() {
    this.globalData.token = ''
    this.globalData.userInfo = null
    this.globalData.conversationId = ''
    this.globalData.sessionId = ''
    wx.removeStorageSync('token')
    wx.removeStorageSync('userInfo')

    // 跳转到登录页
    wx.redirectTo({
      url: '/pages/login/login'
    })
  }
})
