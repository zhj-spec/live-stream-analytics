import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { dashboardApi } from '@/api/dashboard'

export const useDashboardStore = defineStore('dashboard', () => {
  // Platform overview
  const platformOverview = ref({
    active_rooms: 0,
    total_viewers: 0,
    today_gmv: 0,
    today_orders: 0,
    avg_conversion: 0,
    platform_sentiment: 0,
    top_rooms: [],
    recent_alerts: [],
    timestamp: '',
  })

  // Hot products
  const hotProducts = ref([])

  // Active alerts
  const alerts = ref([])

  // Room detail cache
  const roomCache = ref({})

  // Chart series data (time-series)
  const viewerHistory = ref([])
  const salesHistory = ref([])
  const sentimentHistory = ref([])

  // Loading state
  const loading = ref(false)
  const error = ref(null)

  // Update timestamp (for last refresh display)
  const lastUpdate = ref('')

  // Getters
  const criticalAlerts = computed(() =>
    alerts.value.filter(a => a.severity === 'critical')
  )
  const warningAlerts = computed(() =>
    alerts.value.filter(a => a.severity === 'warning')
  )

  // Actions
  async function fetchPlatformOverview() {
    try {
      const res = await dashboardApi.getPlatformOverview()
      platformOverview.value = res.data
      lastUpdate.value = res.data.timestamp || new Date().toISOString()
      return res.data
    } catch (e) {
      error.value = e.message
      return null
    }
  }

  async function fetchRoomRealtime(roomId) {
    try {
      const res = await dashboardApi.getRoomRealtime(roomId)
      roomCache.value[roomId] = res.data
      return res.data
    } catch (e) {
      error.value = e.message
      return null
    }
  }

  async function fetchHotProducts(limit = 20) {
    try {
      const res = await dashboardApi.getHotProducts(limit)
      hotProducts.value = res.data
      return res.data
    } catch (e) {
      error.value = e.message
      return []
    }
  }

  async function fetchAlerts(limit = 50) {
    try {
      const res = await dashboardApi.getAlerts(limit)
      alerts.value = res.data
      return res.data
    } catch (e) {
      error.value = e.message
      return []
    }
  }

  // Apply WebSocket metric update to store
  function applyWSUpdate(type, data) {
    if (type === 'metric_update') {
      if (data.channel === 'platform') {
        Object.assign(platformOverview.value, data.data)
      } else if (data.channel?.startsWith('room:')) {
        const roomId = data.channel.replace('room:', '')
        roomCache.value[roomId] = data.data
      }
      lastUpdate.value = data.timestamp || new Date().toISOString()
    } else if (type === 'alert') {
      alerts.value.unshift(data.data)
      if (alerts.value.length > 100) {
        alerts.value = alerts.value.slice(0, 100)
      }
    }
  }

  return {
    platformOverview, hotProducts, alerts, roomCache,
    viewerHistory, salesHistory, sentimentHistory,
    loading, error, lastUpdate,
    criticalAlerts, warningAlerts,
    fetchPlatformOverview, fetchRoomRealtime, fetchHotProducts, fetchAlerts,
    applyWSUpdate,
  }
})
