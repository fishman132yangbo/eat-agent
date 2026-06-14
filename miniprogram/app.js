// app.js
App({
  globalData: {
    apiUrl: 'http://192.168.3.23:8000', // 开发环境，生产环境需要 HTTPS
    sessionId: '',
    userLocation: null
  },

  onLaunch() {
    // 生成 sessionId
    this.globalData.sessionId = this.generateUUID()
    console.log('Session ID:', this.globalData.sessionId)
  },

  generateUUID() {
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
      const r = Math.random() * 16 | 0
      const v = c === 'x' ? r : (r & 0x3 | 0x8)
      return v.toString(16)
    })
  }
})
