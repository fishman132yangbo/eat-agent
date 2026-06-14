// pages/index/index.js
const app = getApp()

Page({
  data: {
    messages: [],
    inputValue: '',
    loading: false,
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
    this.addBotMessage('你好！我来帮你决定今天吃什么 🍜')
    this.requestLocation()
  },

  onShow() {
    // 页面显示时绘制转盘
    if (this.data.isWheelOpen) {
      setTimeout(() => {
        this.drawWheel()
      }, 100)
    }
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
        that.addBotMessage('已获取你的位置！你可以：\n1️⃣ 直接告诉我想吃什么（如"火锅"）\n2️⃣ 点击下方 🎰 试试手气 随机决定', [{
          type: 'wheel',
          label: '🎰 试试手气'
        }])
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

  // 绘制转盘
  drawWheel() {
    const ctx = wx.createCanvasContext('wheelCanvas', this)
    const centerX = 125
    const centerY = 125
    const radius = 120

    const categories = this.data.categories
    const anglePerSection = (2 * Math.PI) / categories.length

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
      ctx.setLineWidth(2)
      ctx.stroke()

      // 绘制 Emoji 和文字
      const textAngle = startAngle + anglePerSection / 2
      const textRadius = radius * 0.65
      const textX = centerX + Math.cos(textAngle) * textRadius
      const textY = centerY + Math.sin(textAngle) * textRadius

      // 绘制 Emoji（加大字号）
      ctx.setFillStyle('#fff')
      ctx.setFontSize(24)
      ctx.setTextAlign('center')
      ctx.setTextBaseline('middle')
      ctx.fillText(category.emoji, textX, textY - 12)

      // 绘制文字标签
      ctx.setFontSize(14)
      ctx.fillText(category.label, textX, textY + 12)
    })

    // 绘制中心圆
    ctx.beginPath()
    ctx.arc(centerX, centerY, 20, 0, 2 * Math.PI)
    ctx.setFillStyle('#FFD700')
    ctx.fill()
    ctx.setStrokeStyle('#fff')
    ctx.setLineWidth(3)
    ctx.stroke()

    // 绘制中心文字
    ctx.setFillStyle('#fff')
    ctx.setFontSize(16)
    ctx.setTextAlign('center')
    ctx.setTextBaseline('middle')
    ctx.fillText('转', centerX, centerY)

    ctx.draw()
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
      data: {
        message,
        session_id: app.globalData.sessionId,
        lat: app.globalData.userLocation.lat,
        lng: app.globalData.userLocation.lng
      },
      success: (res) => {
        if (res.statusCode === 200) {
          const data = res.data
          if (data.type === 'recommendation' && data.data.restaurant) {
            this.addRestaurantMessage(data.data.restaurant)
          } else if (data.type === 'question') {
            this.addBotMessage(data.data.message, data.data.actions)
          }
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
    this.setData({
      isWheelOpen: true,
      wheelRotation: 0,
      wheelResult: null
    }, () => {
      // 延迟绘制，确保 Canvas 已渲染
      setTimeout(() => {
        this.drawWheel()
      }, 100)
    })
  },

  // 关闭转盘
  onCloseWheel() {
    this.setData({
      isWheelOpen: false,
      wheelResult: null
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

    this.setData({
      loading: true,
      wheelRotation: totalRotation
    })

    // 播放旋转音效（如果有）
    // wx.playBackgroundAudio({ dataUrl: 'sound.mp3' })

    // 3.5秒后停止
    setTimeout(() => {
      // 调用推荐 API
      this.recommendRequest(selectedCategory.label)
    }, 3500)
  },

  // 调用推荐 API
  recommendRequest(keyword) {
    wx.request({
      url: `${app.globalData.apiUrl}/api/recommend`,
      method: 'POST',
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
    // 重置旋转角度为0
    this.setData({
      wheelResult: null,
      wheelRotation: 0
    }, () => {
      setTimeout(() => {
        this.drawWheel()
      }, 100)
    })
  },

  // 导航到餐厅
  onNavigate(e) {
    const { lat, lng, name } = e.currentTarget.dataset
    wx.openLocation({
      latitude: parseFloat(lat),
      longitude: parseFloat(lng),
      name: name,
      scale: 15
    })
  }
})
