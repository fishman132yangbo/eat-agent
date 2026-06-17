// pages/profile/profile.js
const app = getApp()

Page({
  data: {
    userInfo: {},
    preferences: {},
    currentStatus: null,
    stats: {},
    usageDays: 0,
    daysRemaining: 0,
    acceptanceRate: 0,
    spicyLevelText: ''
  },

  onLoad() {
    this.loadUserProfile()
  },

  onShow() {
    // 每次显示页面时刷新数据
    this.loadUserProfile()
  },

  // 加载用户档案
  loadUserProfile() {
    wx.showLoading({ title: '加载中...' })

    wx.request({
      url: `${app.globalData.apiUrl}/api/user/profile`,
      method: 'GET',
      header: {
        'Authorization': `Bearer ${app.globalData.token}`
      },
      success: (res) => {
        if (res.statusCode === 200) {
          const data = res.data

          // 计算使用天数
          const createdAt = new Date(data.created_at)
          const now = new Date()
          const usageDays = Math.floor((now - createdAt) / (1000 * 60 * 60 * 24))

          // 计算剩余天数
          let daysRemaining = 0
          if (data.current_status && data.current_status.expires_at) {
            const expiresAt = new Date(data.current_status.expires_at)
            daysRemaining = Math.floor((expiresAt - now) / (1000 * 60 * 60 * 24))
          }

          // 计算接受率
          const acceptanceRate = data.stats.total_recommendations > 0
            ? Math.round((data.stats.accepted_count / data.stats.total_recommendations) * 100)
            : 0

          // 辣度文本映射
          const spicyLevelMap = {
            'none': '不吃辣',
            'mild': '微辣',
            'medium': '中辣',
            'hot': '特辣'
          }

          this.setData({
            userInfo: {
              nickname: data.nickname,
              avatar: data.avatar
            },
            preferences: data.taste_preferences || {},
            currentStatus: data.current_status,
            stats: data.stats || {},
            usageDays,
            daysRemaining,
            acceptanceRate,
            spicyLevelText: spicyLevelMap[data.taste_preferences?.spicy_level] || '未设置'
          })
        } else {
          wx.showToast({
            title: '加载失败',
            icon: 'none'
          })
        }
      },
      fail: () => {
        wx.showToast({
          title: '网络请求失败',
          icon: 'none'
        })
      },
      complete: () => {
        wx.hideLoading()
      }
    })
  },

  // 前往状态设置页
  goToStatus() {
    wx.navigateTo({
      url: '/pages/profile/status/status'
    })
  },

  // 前往偏好设置页
  goToPreferences() {
    wx.navigateTo({
      url: '/pages/profile/preferences/preferences'
    })
  },

  // 查看历史记录
  viewHistory() {
    wx.showToast({
      title: '功能开发中',
      icon: 'none'
    })
  },

  // 清除缓存
  clearCache() {
    wx.showModal({
      title: '清除缓存',
      content: '确定要清除缓存吗？这不会删除你的用户数据。',
      success: (res) => {
        if (res.confirm) {
          wx.clearStorage({
            success: () => {
              wx.showToast({
                title: '清除成功',
                icon: 'success'
              })
            }
          })
        }
      }
    })
  }
})
