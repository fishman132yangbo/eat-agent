// pages/index/index.js
const app = getApp()

Page({
  data: {
    userInfo: {},
    userStatus: '',
    messages: [],
    inputValue: '',
    loading: false,
    hasShownWheelHint: false,
    isWheelOpen: false,
    wheelRotation: 0,
    wheelResult: null,
    categories: [
      { label: '火锅', emoji: '🍲', color: '#FF6B6B' },
      { label: '烧烤', emoji: '🍖', color: '#4ECDC4' },
      { label: '日料', emoji: '🍣', color: '#FFE66D' },
      { label: '快餐', emoji: '🍔', color: '#95E1D3' },
      { label: '西餐', emoji: '🍝', color: '#F38181' },
      { label: '面食', emoji: '🍜', color: '#AA96DA' },
      { label: '随便', emoji: '🎲', color: '#FCBAD3' }
    ]
  },

  onLoad() {
    // 检查登录状态
    if (!app.checkLogin() && !app.restoreLogin()) {
      wx.redirectTo({
        url: '/pages/login/login'
      })
      return
    }

    // 加载用户信息
    this.loadUserInfo()

    // 欢迎消息
    const nickname = (app.globalData.userInfo && app.globalData.userInfo.nickname) || '微信用户'
    this.addBotMessage(`你好，${nickname}！我来帮你决定今天吃什么 🍜`)

    // 请求定位
    this.requestLocation()
  },

  onShow() {
    // 页面显示时绘制转盘
    if (this.data.isWheelOpen) {
      setTimeout(() => {
        this.initWheelCanvas(() => {
          this.drawWheel(this.currentWheelRotation || 0)
        })
      }, 100)
    }
  },

  // 加载用户信息
  loadUserInfo() {
    const userInfo = app.globalData.userInfo || {}
    this.setData({ userInfo })

    // 获取用户状态（如果有）
    this.getUserProfile()
  },

  // 获取用户画像
  getUserProfile() {
    wx.request({
      url: `${app.globalData.apiUrl}/api/user/profile`,
      method: 'GET',
      header: {
        'Authorization': `Bearer ${app.globalData.token}`
      },
      success: (res) => {
        if (res.statusCode === 200) {
          const profile = res.data

          // 更新用户状态显示
          if (profile.current_status && profile.current_status.health_goal) {
            const goal = profile.current_status.health_goal
            const expiresAt = profile.current_status.expires_at

            // 计算剩余天数
            if (expiresAt) {
              const now = new Date()
              const expireDate = new Date(expiresAt)
              const daysLeft = Math.ceil((expireDate - now) / (1000 * 60 * 60 * 24))

              if (daysLeft > 0) {
                this.setData({
                  userStatus: `${goal}中 💪 (还剩${daysLeft}天)`
                })
              } else {
                this.setData({
                  userStatus: `${goal}目标已到期`
                })
              }
            } else {
              this.setData({
                userStatus: `${goal}中 💪`
              })
            }
          }
        }
      },
      fail: (err) => {
        console.error('获取用户画像失败:', err)
      }
    })
  },

  // 打开设置
  onOpenSettings() {
    wx.showToast({
      title: '设置功能开发中',
      icon: 'none'
    })
    // TODO: 跳转到设置页面
    // wx.navigateTo({ url: '/pages/settings/settings' })
  },

  // 请求定位
  requestLocation() {
    const that = this
    wx.getLocation({
      type: 'gcj02',
      success(res) {
        app.globalData.userLocation = {
          lat: res.latitude,
          lng: res.longitude
        }
        if (!that.data.hasShownWheelHint) {
          that.addBotMessage('已获取你的位置！直接告诉我想吃什么，比如火锅、日料；拿不定主意的话，也可以试试手气。', [{
            label: '🎰 试试手气',
            action: 'random_wheel'
          }])
          that.setData({ hasShownWheelHint: true })
        }
      },
      fail() {
        wx.showModal({
          title: '需要定位权限',
          content: '请允许小程序获取你的位置，以便推荐附近餐厅',
          confirmText: '去设置',
          success(res) {
            if (res.confirm) {
              wx.openSetting()
            }
          }
        })
      }
    })
  },

  // 获取真机上 canvas 的实际显示尺寸，避免 rpx 缩放后绘制区域被裁剪。
  initWheelCanvas(callback) {
    wx.createSelectorQuery()
      .in(this)
      .select('#wheelCanvas')
      .boundingClientRect((rect) => {
        if (rect && rect.width && rect.height) {
          this.wheelCanvasSize = {
            width: Math.floor(rect.width),
            height: Math.floor(rect.height)
          }
        }

        if (callback) {
          callback()
        }
      })
      .exec()
  },

  // 绘制转盘
  drawWheel(rotationDeg = 0) {
    const ctx = wx.createCanvasContext('wheelCanvas', this)
    const canvasSize = this.wheelCanvasSize || { width: 250, height: 215 }
    const width = canvasSize.width
    const height = canvasSize.height
    const scale = Math.min(width / 250, height / 215)
    const padding = 8 * scale
    const pointerWidth = 34 * scale
    const pointerGap = 8 * scale
    const pointerBaseX = width - padding
    const pointerTipX = pointerBaseX - pointerWidth
    const wheelLeft = padding
    const wheelRight = pointerTipX - pointerGap
    const centerX = (wheelLeft + wheelRight) / 2
    const centerY = height / 2
    const radius = Math.min((wheelRight - wheelLeft) / 2, centerY - padding)
    const rotationRad = rotationDeg * Math.PI / 180

    const categories = this.data.categories
    const anglePerSection = (2 * Math.PI) / categories.length

    ctx.clearRect(0, 0, width, height)
    ctx.save()
    ctx.translate(centerX, centerY)
    ctx.rotate(rotationRad)
    ctx.translate(-centerX, -centerY)

    // 绘制扇形
    categories.forEach((category, index) => {
      const startAngle = index * anglePerSection - Math.PI / 2
      const endAngle = startAngle + anglePerSection

      ctx.beginPath()
      ctx.moveTo(centerX, centerY)
      ctx.arc(centerX, centerY, radius, startAngle, endAngle)
      ctx.closePath()
      ctx.setFillStyle(category.color)
      ctx.fill()

      // 绘制边框
      ctx.setStrokeStyle('#fff')
      ctx.setLineWidth(Math.max(1, 2 * scale))
      ctx.stroke()

      // 绘制 Emoji 和文字
      const textAngle = startAngle + anglePerSection / 2
      const textRadius = radius * 0.65
      const textX = centerX + Math.cos(textAngle) * textRadius
      const textY = centerY + Math.sin(textAngle) * textRadius

      // 绘制 Emoji（加大字号）
      ctx.setFillStyle('#fff')
      ctx.setFontSize(Math.max(18, 24 * scale))
      ctx.setTextAlign('center')
      ctx.setTextBaseline('middle')
      ctx.fillText(category.emoji, textX, textY - 12 * scale)

      // 绘制文字标签
      ctx.setFontSize(Math.max(11, 14 * scale))
      ctx.fillText(category.label, textX, textY + 12 * scale)
    })

    // 绘制中心圆
    ctx.beginPath()
    ctx.arc(centerX, centerY, Math.max(16, 20 * scale), 0, 2 * Math.PI)
    ctx.setFillStyle('#FFD700')
    ctx.fill()
    ctx.setStrokeStyle('#fff')
    ctx.setLineWidth(Math.max(2, 3 * scale))
    ctx.stroke()

    // 绘制中心文字
    ctx.setFillStyle('#fff')
    ctx.setFontSize(Math.max(13, 16 * scale))
    ctx.setTextAlign('center')
    ctx.setTextBaseline('middle')
    ctx.fillText('转', centerX, centerY)

    ctx.restore()

    // 指针画在 canvas 内的右侧留白区，避免盖住转盘圆面。
    const pointerHalfHeight = 18 * scale

    ctx.beginPath()
    ctx.moveTo(pointerTipX, centerY)
    ctx.lineTo(pointerBaseX, centerY - pointerHalfHeight)
    ctx.lineTo(pointerBaseX, centerY + pointerHalfHeight)
    ctx.closePath()
    ctx.setFillStyle('#FF6B6B')
    ctx.fill()
    ctx.setStrokeStyle('#fff')
    ctx.setLineWidth(Math.max(1, 2 * scale))
    ctx.stroke()

    ctx.draw()
  },

  clearWheelSpinTimer() {
    if (this.wheelSpinTimer) {
      clearTimeout(this.wheelSpinTimer)
      this.wheelSpinTimer = null
    }
  },

  easeOutCubic(progress) {
    return 1 - Math.pow(1 - progress, 3)
  },

  animateWheel(fromRotation, toRotation, onComplete) {
    const duration = 3500
    const startTime = Date.now()

    this.clearWheelSpinTimer()

    const tick = () => {
      const elapsed = Date.now() - startTime
      const progress = Math.min(elapsed / duration, 1)
      const easedProgress = this.easeOutCubic(progress)
      const rotation = fromRotation + (toRotation - fromRotation) * easedProgress

      this.currentWheelRotation = rotation
      this.drawWheel(rotation)

      if (progress < 1) {
        this.wheelSpinTimer = setTimeout(tick, 16)
        return
      }

      this.wheelSpinTimer = null
      this.currentWheelRotation = toRotation
      this.setData({ wheelRotation: toRotation })
      if (onComplete) {
        onComplete()
      }
    }

    tick()
  },

  // 添加 Bot 消息
  addBotMessage(content, actions = []) {
    this.setData({
      messages: [...this.data.messages, {
        role: 'assistant',
        content,
        actions
      }]
    })
    this.scrollToBottom()
  },

  // 添加用户消息
  addUserMessage(content) {
    this.setData({
      messages: [...this.data.messages, {
        role: 'user',
        content
      }]
    })
    this.scrollToBottom()
  },

  // 添加推荐结果
  addRestaurantMessage(restaurant) {
    this.setData({
      messages: [...this.data.messages, {
        role: 'assistant',
        restaurant
      }]
    })
    this.scrollToBottom()
  },

  // 滚动到底部
  scrollToBottom() {
    wx.createSelectorQuery().select('#messages').boundingClientRect((rect) => {
      if (rect) {
        wx.pageScrollTo({
          scrollTop: rect.bottom + 1000,
          duration: 300
        })
      }
    }).exec()
  },

  // 输入框变化
  onInputChange(e) {
    this.setData({
      inputValue: e.detail.value
    })
  },

  // 发送消息
  onSendMessage() {
    const message = this.data.inputValue.trim()
    if (!message || this.data.loading) return

    this.addUserMessage(message)
    this.setData({ inputValue: '' })

    if (!app.globalData.userLocation) {
      this.requestLocation()
      return
    }

    this.chatRequest(message)
  },

  // 调用聊天 API
  chatRequest(message) {
    this.setData({ loading: true })

    wx.request({
      url: `${app.globalData.apiUrl}/api/chat`,
      method: 'POST',
      header: {
        'Authorization': `Bearer ${app.globalData.token}`,
        'Content-Type': 'application/json'
      },
      data: {
        conversation_id: app.globalData.conversationId,
        message: message,
        location: {
          lat: app.globalData.userLocation.lat,
          lng: app.globalData.userLocation.lng
        }
      },
      success: (res) => {
        if (res.statusCode === 200) {
          const data = res.data

          // 根据返回的 type 处理不同的响应
          if (data.type === 'recommendation' && data.restaurant) {
            this.addRestaurantMessage(data.restaurant)
          } else if (data.type === 'question') {
            this.addBotMessage(data.message, data.actions)
          } else if (data.type === 'chat') {
            this.addBotMessage(data.message)
          } else if (data.type === 'clarification') {
            this.addBotMessage(data.message, data.actions)
          }
        } else if (res.statusCode === 401) {
          // token 过期，重新登录
          wx.showToast({
            title: '登录已过期，请重新登录',
            icon: 'none'
          })
          setTimeout(() => {
            app.logout()
          }, 1500)
        } else {
          this.addBotMessage('抱歉，推荐失败了，请稍后再试')
        }
      },
      fail: () => {
        this.addBotMessage('网络请求失败，请检查网络连接')
      },
      complete: () => {
        this.setData({ loading: false })
      }
    })
  },

  // 换一个
  onChangeAnother() {
    if (this.data.loading) return
    this.addUserMessage('换一个')
    this.chatRequest('换一个')
  },

  // 打开转盘
  onOpenWheel() {
    this.clearWheelSpinTimer()
    this.currentWheelRotation = 0

    this.setData({
      isWheelOpen: true,
      wheelRotation: 0,
      wheelResult: null
    }, () => {
      // 延迟绘制，确保 Canvas 已渲染
      setTimeout(() => {
        this.initWheelCanvas(() => {
          this.drawWheel(0)
        })
      }, 100)
    })
  },

  onMessageAction(e) {
    const action = e.currentTarget.dataset.action
    const value = e.currentTarget.dataset.value

    if (action === 'random_wheel') {
      this.onOpenWheel()
      return
    }

    if (action === 'change_same' && value) {
      this.addUserMessage(`换一家${value}`)
      this.chatRequest(value)
      return
    }

    if (action === 'change_category') {
      wx.showToast({
        title: '告诉我想吃的类型吧',
        icon: 'none'
      })
      return
    }

    if (action === 'request_location') {
      this.requestLocation()
    }
  },

  // 关闭转盘
  onCloseWheel() {
    this.clearWheelSpinTimer()
    this.setData({
      isWheelOpen: false,
      wheelResult: null,
      loading: false
    })
  },

  // 开始转盘
  onSpinWheel() {
    if (this.data.loading) return

    if (!app.globalData.userLocation) {
      wx.showToast({
        title: '请先授权定位',
        icon: 'none'
      })
      return
    }

    // 先随机选择一个分类
    const selectedIndex = Math.floor(Math.random() * this.data.categories.length)
    const selectedCategory = this.data.categories[selectedIndex]

    // 计算目标角度
    // 每个扇形的角度
    const anglePerSection = 360 / this.data.categories.length
    // 指针在右侧（90度位置），需要让选中的扇形转到这个位置
    // 目标角度 = 选中扇形的中心角度 - 90度（指针位置）
    const targetSectionAngle = selectedIndex * anglePerSection + anglePerSection / 2
    const targetAngle = 90 - targetSectionAngle

    // 多转几圈增加动画效果（5-7圈）
    const extraSpins = 5 + Math.floor(Math.random() * 3)
    const totalRotation = extraSpins * 360 + targetAngle

    const fromRotation = this.currentWheelRotation || 0

    const startSpin = () => {
      this.setData({
        loading: true
      })

      this.animateWheel(fromRotation, totalRotation, () => {
        this.recommendRequest(selectedCategory.label)
      })
    }

    if (!this.wheelCanvasSize) {
      this.initWheelCanvas(startSpin)
      return
    }

    startSpin()
  },

  // 调用推荐 API
  recommendRequest(keyword) {
    wx.request({
      url: `${app.globalData.apiUrl}/api/recommend`,
      method: 'POST',
      header: {
        'Authorization': `Bearer ${app.globalData.token}`,
        'Content-Type': 'application/json'
      },
      data: {
        keyword,
        lat: app.globalData.userLocation.lat,
        lng: app.globalData.userLocation.lng,
        session_id: app.globalData.sessionId
      },
      success: (res) => {
        if (res.statusCode === 200) {
          this.setData({
            wheelResult: res.data.restaurant
          })
        } else if (res.statusCode === 401) {
          wx.showToast({
            title: '登录已过期，请重新登录',
            icon: 'none'
          })
          setTimeout(() => {
            app.logout()
          }, 1500)
        } else {
          wx.showToast({
            title: '推荐失败',
            icon: 'none'
          })
          this.onCloseWheel()
        }
      },
      fail: () => {
        wx.showToast({
          title: '网络请求失败',
          icon: 'none'
        })
        this.onCloseWheel()
      },
      complete: () => {
        this.setData({ loading: false })
      }
    })
  },

  // 转盘换一个
  onWheelChangeAnother() {
    this.clearWheelSpinTimer()
    this.currentWheelRotation = 0

    this.setData({
      wheelResult: null,
      wheelRotation: 0
    }, () => {
      setTimeout(() => {
        this.initWheelCanvas(() => {
          this.drawWheel(0)
        })
      }, 100)
    })
  },

  // 导航到餐厅
  onNavigate(e) {
    const { lat, lng, name, address } = e.currentTarget.dataset
    const latitude = Number(lat)
    const longitude = Number(lng)

    if (!Number.isFinite(latitude) || !Number.isFinite(longitude) || (latitude === 0 && longitude === 0)) {
      wx.showToast({
        title: '暂无餐厅定位',
        icon: 'none'
      })
      return
    }

    wx.openLocation({
      latitude,
      longitude,
      name: name,
      address: address || '',
      scale: 18,
      fail: (err) => {
        console.error('打开地图失败:', err)
        wx.showToast({
          title: '打开地图失败',
          icon: 'none'
        })
      }
    })
  },

  // 前往个人中心
  goToProfile() {
    wx.navigateTo({
      url: '/pages/profile/profile'
    })
  },

  // 打开设置（预留）
  onOpenSettings() {
    wx.showToast({
      title: '功能开发中',
      icon: 'none'
    })
  }
})
