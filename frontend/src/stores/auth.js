import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '@/api/auth'

export const useAuthStore = defineStore('auth', () => {
  // State
  const user = ref(null)
  const accessToken = ref(localStorage.getItem('access_token') || '')
  const refreshToken = ref(localStorage.getItem('refresh_token') || '')

  // Getters
  const isAuthenticated = computed(() => !!accessToken.value && !!user.value)
  const isAdmin = computed(() =>
    user.value?.role === 'admin' || user.value?.is_superuser
  )
  const username = computed(() => user.value?.username || '')

  // Actions
  async function login(username, password) {
    const res = await authApi.login({ username, password })
    accessToken.value = res.data.access_token
    refreshToken.value = res.data.refresh_token
    localStorage.setItem('access_token', res.data.access_token)
    localStorage.setItem('refresh_token', res.data.refresh_token)
    await fetchUser()
    return res
  }

  async function register(data) {
    return await authApi.register(data)
  }

  async function fetchUser() {
    if (!accessToken.value) return
    try {
      const res = await authApi.getMe()
      user.value = res.data
    } catch (e) {
      logout()
    }
  }

  function logout() {
    user.value = null
    accessToken.value = ''
    refreshToken.value = ''
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
  }

  async function restoreSession() {
    if (accessToken.value) {
      await fetchUser()
    }
  }

  async function refreshAccessToken() {
    try {
      const res = await authApi.refresh({ refresh_token: refreshToken.value })
      accessToken.value = res.data.access_token
      refreshToken.value = res.data.refresh_token
      localStorage.setItem('access_token', res.data.access_token)
      localStorage.setItem('refresh_token', res.data.refresh_token)
      return true
    } catch {
      logout()
      return false
    }
  }

  return {
    user, accessToken, refreshToken,
    isAuthenticated, isAdmin, username,
    login, register, fetchUser, logout, restoreSession, refreshAccessToken,
  }
})
