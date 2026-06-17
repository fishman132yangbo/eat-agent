// pages/login/login.js
const app = getApp()

Page({
  data: {
    loading: false
  },

  onLoad() {
    // 检查是否已登录
    if (app.restoreLogin()) {
      // 已登录，直接跳转到主页
      wx.redirectTo({
        url: '/pages/index/index'
      })
    }
  },

  // 登录
  onLogin() {
    if (this.data.loading) return

    this.setData({ loading: true })

    // 登录只需要微信 code，头像昵称后续可在个人资料中完善。
    wx.login({
      success: (res) => {
        if (res.code) {
          this.loginRequest(res.code)
        } else {
          console.error('wx.login 失败:', res.errMsg)
          wx.showToast({
            title: '登录失败，请重试',
            icon: 'none'
          })
          this.setData({ loading: false })
        }
      },
      fail: (err) => {
        console.error('wx.login 失败:', err)
        wx.showToast({
          title: '登录失败，请重试',
          icon: 'none'
        })
        this.setData({ loading: false })
      }
    })
  },

  // 发送登录请求到后端
  loginRequest(code, userInfo = {}) {
    wx.request({
      url: `${app.globalData.apiUrl}/api/auth/login`,
      method: 'POST',
      data: {
        code: code,
        nickname: userInfo.nickName || '微信用户',
        avatar: userInfo.avatarUrl || ''
      },
      success: (res) => {
        if (res.statusCode === 200) {
          const data = res.data

          // 保存 token 和用户信息
          wx.setStorageSync('token', data.token)
          wx.setStorageSync('userInfo', data.user)

          // 保存到全局数据
          app.globalData.token = data.token
          app.globalData.userInfo = data.user
          app.globalData.conversationId = data.conversation_id
          app.globalData.sessionId = data.session_id

          // 如果是新用户，跳转到问卷页面（后续开发）
          if (data.is_new_user) {
            // TODO: 跳转到快速问卷页面
            // wx.redirectTo({ url: '/pages/survey/survey' })

            // 暂时直接跳转到主页
            wx.redirectTo({
              url: '/pages/index/index'
            })
          } else {
            // 老用户直接进入主页
            wx.redirectTo({
              url: '/pages/index/index'
            })
          }
        } else {
          const errorDetail = res.data && (res.data.detail || res.data.message)
          const errorMessage = typeof errorDetail === 'string'
            ? errorDetail
            : JSON.stringify(errorDetail || '登录失败')
          console.error('登录失败响应:', res)
          wx.showModal({
            title: '登录失败',
            content: errorMessage,
            showCancel: false
          })
          this.setData({ loading: false })
        }
      },
      fail: (err) => {
        console.error('登录请求失败:', err)
        wx.showToast({
          title: '网络请求失败',
          icon: 'none'
        })
        this.setData({ loading: false })
      }
    })
  }
})
