import apiClient from './index'

export const roomsApi = {
  /** Start monitoring a live room */
  startMonitor: (url, platform, cookie) => {
    const params = { url }
    if (platform) params.platform = platform
    if (cookie) params.cookie = cookie
    return apiClient.post('/api/v1/rooms/monitor', null, { params })
  },

  /** Stop monitoring a room */
  stopMonitor: (roomKey) => apiClient.delete(`/api/v1/rooms/monitor/${encodeURIComponent(roomKey)}`),

  /** Get list of currently monitored rooms */
  getMonitored: () => apiClient.get('/api/v1/rooms/monitored'),

  /** One-time room info lookup */
  getRoomInfo: (url, platform, roomId) => {
    const params = {}
    if (url) params.url = url
    if (platform) params.platform = platform
    if (roomId) params.room_id = roomId
    return apiClient.get('/api/v1/rooms/info', { params })
  },

  /** Get supported platforms */
  getPlatforms: () => apiClient.get('/api/v1/rooms/platforms'),
}
