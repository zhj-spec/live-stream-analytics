import apiClient from './index'

export const adminApi = {
  // User management
  getUsers: (params) => apiClient.get('/api/v1/admin/users', { params }),
  createUser: (data) => apiClient.post('/api/v1/admin/users', data),
  updateUser: (id, data) => apiClient.put(`/api/v1/admin/users/${id}`, data),
  deleteUser: (id) => apiClient.delete(`/api/v1/admin/users/${id}`),
  resetPassword: (id, password) => apiClient.put(`/api/v1/admin/users/${id}/password`, null, { params: { password } }),

  // System monitoring
  getSystemHealth: () => apiClient.get('/api/v1/admin/system/health'),
  getSystemMetrics: () => apiClient.get('/api/v1/admin/system/metrics'),

  // Data management
  getDataStats: () => apiClient.get('/api/v1/admin/data/stats'),

  // Audit logs
  getAuditLogs: (params) => apiClient.get('/api/v1/admin/audit-logs', { params }),
}
