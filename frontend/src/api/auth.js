import apiClient from './index'

export const authApi = {
  login: (data) => apiClient.post('/api/v1/auth/login', data),
  register: (data) => apiClient.post('/api/v1/auth/register', data),
  refresh: (data) => apiClient.post('/api/v1/auth/refresh', data),
  logout: () => apiClient.post('/api/v1/auth/logout'),
  getMe: () => apiClient.get('/api/v1/auth/me'),
  changePassword: (data) => apiClient.post('/api/v1/auth/change-password', data),
}
