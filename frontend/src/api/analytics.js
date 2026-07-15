import apiClient from './index'

export const analyticsApi = {
  getViewerHistory: (params) => apiClient.get('/api/v1/analytics/viewers', { params }),
  getSalesHistory: (params) => apiClient.get('/api/v1/analytics/sales', { params }),
  getSentimentHistory: (params) => apiClient.get('/api/v1/analytics/sentiment', { params }),
  getProductRankings: (params) => apiClient.get('/api/v1/analytics/products', { params }),
  getRoomPerformance: (params) => apiClient.get('/api/v1/analytics/rooms', { params }),
  getFunnel: (params) => apiClient.get('/api/v1/analytics/funnel', { params }),
}
