import apiClient from './index'

export const dashboardApi = {
  getPlatformOverview: () => apiClient.get('/api/v1/dashboard/overview'),
  getRoomRealtime: (roomId) => apiClient.get(`/api/v1/dashboard/rooms/${roomId}/realtime`),
  getHotProducts: (limit = 20) => apiClient.get('/api/v1/dashboard/hot-products', { params: { limit } }),
  getAlerts: (limit = 50) => apiClient.get('/api/v1/dashboard/alerts', { params: { limit } }),
}
