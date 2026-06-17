// pages/profile/preferences/preferences.js
const app = getApp()

Page({
  data: {
    // 所有类别选项
    allCategories: [
      '火锅', '烧烤', '日料', '川菜', '粤菜', '湘菜',
      '西餐', '快餐', '面食', '小吃', '甜品', '咖啡',
      '自助餐', '东南亚菜', '韩国料理', '素食', '轻食', '海鲜'
    ],

    // 辣度选项
    spicyLevels: [
      { value: 'none', label: '不吃辣', emoji: '🥛' },
      { value: 'mild', label: '微辣', emoji: '🌶️' },
      { value: 'medium', label: '中辣', emoji: '🌶️🌶️' },
      { value: 'hot', label: '特辣', emoji: '🌶️🌶️🌶️' }
    ],

    // 距离选项
    distances: [
      { value: 500, label: '500米' },
      { value: 1000, label: '1公里' },
      { value: 2000, label: '2公里' },
      { value: 5000, label: '5公里' }
    ],

    // 用户当前偏好
    favoriteCategories: [],
    avoidCategories: [],
    spicyLevel: 'none',
    priceRange: [30, 100],
    distanceTolerance: 2000,
    distanceText: '2公里',

    saving: false
  },

  onLoad() {
    this.loadPreferences()
  },

  // 加载当前偏好
  loadPreferences() {
    wx.showLoading({ title: '加载中...' })

    wx.request({
      url: `${app.globalData.apiUrl}/api/user/profile`,
      method: 'GET',
      header: {
        'Authorization': `Bearer ${app.globalData.token}`
      },
      success: (res) => {
        if (res.statusCode === 200) {
          const preferences = res.data.taste_preferences || {}

          this.setData({
            favoriteCategories: preferences.favorite_categories || [],
            avoidCategories: preferences.avoid_categories || [],
            spicyLevel: preferences.spicy_level || 'none',
            priceRange: preferences.price_range || [30, 100],
            distanceTolerance: preferences.distance_tolerance || 2000,
            distanceText: this.getDistanceText(preferences.distance_tolerance || 2000)
          })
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

  // 切换喜欢的类型
  toggleFavorite(e) {
    const category = e.currentTarget.dataset.category
    let { favoriteCategories, avoidCategories } = this.data

    // 如果在"不吃"列表中，不能加入"喜欢"
    if (avoidCategories.includes(category)) {
      wx.showToast({
        title: '请先从"不吃"中移除',
        icon: 'none'
      })
      return
    }

    const index = favoriteCategories.indexOf(category)
    if (index > -1) {
      favoriteCategories.splice(index, 1)
    } else {
      favoriteCategories.push(category)
    }

    this.setData({ favoriteCategories })
  },

  // 切换不吃的类型
  toggleAvoid(e) {
    const category = e.currentTarget.dataset.category
    let { avoidCategories, favoriteCategories } = this.data

    // 如果在"喜欢"列表中，不能加入"不吃"
    if (favoriteCategories.includes(category)) {
      return
    }

    const index = avoidCategories.indexOf(category)
    if (index > -1) {
      avoidCategories.splice(index, 1)
    } else {
      avoidCategories.push(category)
    }

    this.setData({ avoidCategories })
  },

  // 选择辣度
  selectSpicy(e) {
    const level = e.currentTarget.dataset.level
    this.setData({ spicyLevel: level })
  },

  // 最低价格变化
  onMinPriceChange(e) {
    const minPrice = e.detail.value
    let { priceRange } = this.data

    // 确保最低价格不超过最高价格
    if (minPrice > priceRange[1]) {
      priceRange[1] = minPrice
    }

    priceRange[0] = minPrice
    this.setData({ priceRange })
  },

  // 最高价格变化
  onMaxPriceChange(e) {
    const maxPrice = e.detail.value
    let { priceRange } = this.data

    // 确保最高价格不低于最低价格
    if (maxPrice < priceRange[0]) {
      priceRange[0] = maxPrice
    }

    priceRange[1] = maxPrice
    this.setData({ priceRange })
  },

  // 选择距离
  selectDistance(e) {
    const distance = parseInt(e.currentTarget.dataset.distance)
    this.setData({
      distanceTolerance: distance,
      distanceText: this.getDistanceText(distance)
    })
  },

  // 获取距离文本
  getDistanceText(distance) {
    if (distance < 1000) {
      return `${distance}米`
    } else {
      return `${distance / 1000}公里`
    }
  },

  // 保存偏好
  savePreferences() {
    const { favoriteCategories, avoidCategories, spicyLevel, priceRange, distanceTolerance } = this.data

    this.setData({ saving: true })

    wx.request({
      url: `${app.globalData.apiUrl}/api/user/preferences`,
      method: 'POST',
      header: {
        'Authorization': `Bearer ${app.globalData.token}`,
        'Content-Type': 'application/json'
      },
      data: {
        favorite_categories: favoriteCategories,
        avoid_categories: avoidCategories,
        spicy_level: spicyLevel,
        price_range: priceRange,
        distance_tolerance: distanceTolerance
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

  // 重置为默认
  resetPreferences() {
    wx.showModal({
      title: '重置偏好',
      content: '确定要重置为默认设置吗？',
      confirmColor: '#FF6B6B',
      success: (res) => {
        if (res.confirm) {
          this.setData({
            favoriteCategories: [],
            avoidCategories: [],
            spicyLevel: 'none',
            priceRange: [30, 100],
            distanceTolerance: 2000,
            distanceText: '2公里'
          })

          wx.showToast({
            title: '已重置',
            icon: 'success'
          })
        }
      }
    })
  }
})
