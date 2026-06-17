// pages/profile/status/status.js
const app = getApp()

Page({
  data: {
    currentStatus: null,
    daysRemaining: 0,

    // 健康目标选项
    healthGoals: [
      { value: '减肥', label: '减肥', emoji: '🏃' },
      { value: '增肌', label: '增肌', emoji: '💪' },
      { value: '养生', label: '养生', emoji: '🍵' },
      { value: '控糖', label: '控糖', emoji: '🩺' }
    ],

    // 饮食限制选项
    dietRestrictions: ['低油', '少盐', '低糖', '高蛋白', '素食', '无辣'],

    // 持续时间选项
    durations: [
      { value: 7, label: '1 周' },
      { value: 14, label: '2 周' },
      { value: 30, label: '1 个月' },
      { value: 90, label: '3 个月' }
    ],

    // 用户选择
    selectedGoal: '',
    selectedRestrictions: [],
    selectedDuration: 14,
    note: '',

    saving: false
  },

  onLoad() {
    this.loadCurrentStatus()
  },

  // 加载当前状态
  loadCurrentStatus() {
    wx.showLoading({ title: '加载中...' })

    wx.request({
      url: `${app.globalData.apiUrl}/api/user/profile`,
      method: 'GET',
      header: {
        'Authorization': `Bearer ${app.globalData.token}`
      },
      success: (res) => {
        if (res.statusCode === 200) {
          const currentStatus = res.data.current_status

          if (currentStatus && currentStatus.health_goal) {
            // 计算剩余天数
            const expiresAt = new Date(currentStatus.expires_at)
            const now = new Date()
            const daysRemaining = Math.floor((expiresAt - now) / (1000 * 60 * 60 * 24))

            this.setData({
              currentStatus,
              daysRemaining,
              selectedGoal: currentStatus.health_goal,
              selectedRestrictions: currentStatus.diet_restriction || [],
              note: currentStatus.note || ''
            })
          }
        }
      },
      fail: () => {
        wx.showToast({
          title: '加载失败',
          icon: 'none'
        })
      },
      complete: () => {
        wx.hideLoading()
      }
    })
  },

  // 选择健康目标
  selectGoal(e) {
    const goal = e.currentTarget.dataset.goal
    this.setData({
      selectedGoal: this.data.selectedGoal === goal ? '' : goal
    })
  },

  // 切换饮食限制
  toggleRestriction(e) {
    const restriction = e.currentTarget.dataset.restriction
    const { selectedRestrictions } = this.data

    const index = selectedRestrictions.indexOf(restriction)
    if (index > -1) {
      selectedRestrictions.splice(index, 1)
    } else {
      selectedRestrictions.push(restriction)
    }

    this.setData({ selectedRestrictions })
  },

  // 选择持续时间
  selectDuration(e) {
    const duration = parseInt(e.currentTarget.dataset.duration)
    this.setData({ selectedDuration: duration })
  },

  // 备注输入
  onNoteInput(e) {
    this.setData({ note: e.detail.value })
  },

  // 保存设置
  saveStatus() {
    const { selectedGoal, selectedRestrictions, selectedDuration, note } = this.data

    if (!selectedGoal) {
      wx.showToast({
        title: '请选择健康目标',
        icon: 'none'
      })
      return
    }

    this.setData({ saving: true })

    wx.request({
      url: `${app.globalData.apiUrl}/api/user/status`,
      method: 'POST',
      header: {
        'Authorization': `Bearer ${app.globalData.token}`,
        'Content-Type': 'application/json'
      },
      data: {
        health_goal: selectedGoal,
        diet_restriction: selectedRestrictions,
        duration_days: selectedDuration,
        note: note
      },
      success: (res) => {
        if (res.statusCode === 200) {
          wx.showToast({
            title: '保存成功',
            icon: 'success'
          })

          setTimeout(() => {
            wx.navigateBack()
          }, 1500)
        } else {
          wx.showToast({
            title: res.data.detail || '保存失败',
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
        this.setData({ saving: false })
      }
    })
  },

  // 清除状态
  clearStatus() {
    wx.showModal({
      title: '清除健康目标',
      content: '确定要清除当前的健康目标吗？',
      confirmColor: '#FF6B6B',
      success: (res) => {
        if (res.confirm) {
          this.setData({ saving: true })

          wx.request({
            url: `${app.globalData.apiUrl}/api/user/status`,
            method: 'DELETE',
            header: {
              'Authorization': `Bearer ${app.globalData.token}`
            },
            success: (res) => {
              if (res.statusCode === 200) {
                wx.showToast({
                  title: '已清除',
                  icon: 'success'
                })

                this.setData({
                  currentStatus: null,
                  daysRemaining: 0,
                  selectedGoal: '',
                  selectedRestrictions: [],
                  note: ''
                })
              } else {
                wx.showToast({
                  title: '清除失败',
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
              this.setData({ saving: false })
            }
          })
        }
      }
    })
  }
})
