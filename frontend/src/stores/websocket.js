import { defineStore } from 'pinia'
import { ref } from 'vue'
import { useDashboardStore } from './dashboard'
import { useAuthStore } from './auth'

export const useWebSocketStore = defineStore('websocket', () => {
  const connectionStatus = ref('disconnected') // disconnected | connecting | connected
  const reconnectAttempts = ref(0)
  const maxReconnectAttempts = 10

  let ws = null
  let reconnectTimer = null
  let heartbeatTimer = null

  const BASE_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000'

  function connect(channel = 'platform') {
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
      return
    }

    connectionStatus.value = 'connecting'
    const authStore = useAuthStore()
    const token = authStore.accessToken || 'anonymous'
    const url = `${BASE_URL}/ws/realtime/${channel}?token=${token}`

    try {
      ws = new WebSocket(url)

      ws.onopen = () => {
        connectionStatus.value = 'connected'
        reconnectAttempts.value = 0
        startHeartbeat()
        console.log('[WS] Connected to', channel)
      }

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          handleMessage(msg)
        } catch (e) {
          console.error('[WS] Parse error:', e)
        }
      }

      ws.onclose = (event) => {
        connectionStatus.value = 'disconnected'
        stopHeartbeat()
        console.log('[WS] Closed:', event.code, event.reason)

        // Auto-reconnect with exponential backoff
        if (reconnectAttempts.value < maxReconnectAttempts) {
          const delay = Math.min(1000 * Math.pow(2, reconnectAttempts.value), 30000)
          reconnectAttempts.value++
          console.log(`[WS] Reconnecting in ${delay}ms (attempt ${reconnectAttempts.value})`)
          reconnectTimer = setTimeout(() => connect(channel), delay)
        }
      }

      ws.onerror = (error) => {
        console.error('[WS] Error:', error)
      }
    } catch (e) {
      console.error('[WS] Connection error:', e)
      connectionStatus.value = 'disconnected'
    }
  }

  function disconnect() {
    stopHeartbeat()
    clearTimeout(reconnectTimer)
    reconnectAttempts.value = maxReconnectAttempts // Prevent reconnect
    if (ws) {
      ws.close()
      ws = null
    }
    connectionStatus.value = 'disconnected'
  }

  function startHeartbeat() {
    heartbeatTimer = setInterval(() => {
      if (ws?.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ action: 'ping' }))
      }
    }, 30000)
  }

  function stopHeartbeat() {
    clearInterval(heartbeatTimer)
  }

  function handleMessage(msg) {
    const dashboardStore = useDashboardStore()
    switch (msg.type) {
      case 'metric_update':
        dashboardStore.applyWSUpdate('metric_update', msg)
        break
      case 'alert':
        dashboardStore.applyWSUpdate('alert', msg)
        break
      case 'heartbeat':
        // ignore
        break
      case 'connected':
        console.log('[WS] Welcome:', msg.data?.message)
        break
      default:
        console.log('[WS] Unknown message type:', msg.type)
    }
  }

  return {
    connectionStatus,
    reconnectAttempts,
    connect,
    disconnect,
  }
})
