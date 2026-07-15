<template>
  <div class="header-inner">
    <div class="header-left">
      <el-breadcrumb separator="/">
        <el-breadcrumb-item :to="{ path: '/dashboard' }">首页</el-breadcrumb-item>
        <el-breadcrumb-item v-if="route.meta.title">{{ route.meta.title }}</el-breadcrumb-item>
      </el-breadcrumb>
    </div>

    <div class="header-right">
      <!-- WebSocket status indicator -->
      <el-tooltip :content="wsStatusText" placement="bottom">
        <span class="ws-indicator" :class="wsStore.connectionStatus">
          <span class="ws-dot"></span>
        </span>
      </el-tooltip>

      <!-- Alert badge -->
      <el-popover placement="bottom" :width="300" trigger="click">
        <template #reference>
          <el-badge :value="dashboardStore.criticalAlerts.length" :hidden="!dashboardStore.criticalAlerts.length" class="header-badge" style="cursor:pointer">
            <el-icon :size="20"><Bell /></el-icon>
          </el-badge>
        </template>
        <div v-if="alerts.length">
          <div v-for="a in alerts" :key="a.alert_id" class="alert-item">
            <el-icon :color="a.severity==='critical'?'#f56c6c':'#e6a23c'"><WarningFilled /></el-icon>
            <span>{{ a.description || a.alert_type }}</span>
          </div>
        </div>
        <div v-else style="text-align:center;color:#c0c4cc;padding:20px">暂无通知</div>
      </el-popover>

      <!-- User dropdown -->
      <el-dropdown trigger="click" @command="handleCommand">
        <div class="user-info">
          <el-avatar :size="32" icon="UserFilled" />
          <span class="username">{{ authStore.username }}</span>
        </div>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="profile">
              <el-icon><User /></el-icon>个人中心
            </el-dropdown-item>
            <el-dropdown-item command="password">
              <el-icon><Lock /></el-icon>修改密码
            </el-dropdown-item>
            <el-dropdown-item divided command="logout">
              <el-icon><SwitchButton /></el-icon>退出登录
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useWebSocketStore } from '@/stores/websocket'
import { useDashboardStore } from '@/stores/dashboard'
import { ElMessage } from 'element-plus'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const wsStore = useWebSocketStore()
const dashboardStore = useDashboardStore()
const alerts = ref([])

onMounted(async () => {
  try {
    const { dashboardApi } = await import('@/api/dashboard')
    const r = await dashboardApi.getAlerts(5)
    alerts.value = r.data || []
  } catch(e) {}
})

const wsStatusText = computed(() => {
  const map = {
    connected: '实时连接已建立',
    connecting: '正在连接...',
    disconnected: '连接已断开',
  }
  return map[wsStore.connectionStatus] || '未知'
})

function handleCommand(command) {
  switch (command) {
    case 'profile':
      router.push({ name: 'Profile' })
      break
    case 'password':
      ElMessage.info('修改密码功能')
      break
    case 'logout':
      authStore.logout()
      wsStore.disconnect()
      router.push({ name: 'Login' })
      ElMessage.success('已退出登录')
      break
  }
}
</script>

<style scoped>
.header-inner {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.header-left {
  flex: 1;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 20px;
}

.ws-indicator {
  display: flex;
  align-items: center;
}

.ws-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

.ws-indicator.connected .ws-dot {
  background: #67c23a;
  box-shadow: 0 0 6px rgba(103, 194, 58, 0.5);
}

.ws-indicator.connecting .ws-dot {
  background: #e6a23c;
  animation: pulse 1s infinite;
}

.ws-indicator.disconnected .ws-dot {
  background: #f56c6c;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
}

.username {
  font-size: 14px;
  color: #303133;
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.alert-item { display:flex; align-items:center; gap:8px; padding:6px 0; font-size:13px; border-bottom:1px solid #f0f0f0 }
.alert-item:last-child { border-bottom:none }
</style>
