<template>
  <el-card class="monitored-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span class="card-title">📡 监控中的直播间</span>
        <el-tag v-if="rooms.length" size="small" type="success">{{ rooms.length }} 个</el-tag>
        <el-button size="small" text @click="refresh">刷新</el-button>
      </div>
    </template>

    <!-- Active monitored rooms -->
    <div v-if="rooms.length" class="room-list">
      <div v-for="room in rooms" :key="room.room_key" class="room-item">
        <div class="room-status">
          <span class="status-dot" :class="room.status === 'active' ? 'live' : 'offline'"></span>
        </div>
        <div class="room-info">
          <div class="room-name-line">
            <el-tag size="small" :type="platformColor(room.platform)">
              {{ room.platform_name || room.platform }}
            </el-tag>
            <span class="room-id">{{ room.room_id }}</span>
          </div>
          <div class="room-stats">
            <span>已监控 {{ formatDuration(room.started_at) }}</span>
            <span>采集 {{ room.polls }} 次</span>
            <span>{{ room.events }} 事件</span>
            <span v-if="room.errors" class="error-count">错误 {{ room.errors }}</span>
          </div>
        </div>
        <div class="room-actions">
          <el-button size="small" type="primary" text @click="$emit('view-detail', room)">
            查看详情
          </el-button>
          <el-button size="small" type="danger" text @click="stopMonitor(room.room_key)">
            停止
          </el-button>
        </div>
      </div>
    </div>

    <!-- Demo rooms (shown when no monitored rooms) -->
    <div v-else>
      <el-empty description="暂无监控中的直播间" :image-size="50">
        <template #default>
          <p class="demo-hint">或查看以下推荐直播间：</p>
          <div class="demo-rooms">
            <div v-for="demo in demoRooms" :key="demo.room_id" class="demo-item">
              <el-tag size="small">{{ demo.platform }}</el-tag>
              <span class="demo-name">{{ demo.room_name }}</span>
              <span class="demo-viewers">{{ formatLargeNum(demo.viewers) }} 观看</span>
              <el-button size="small" type="primary" link @click="$emit('quick-monitor', demo.url)">
                监控
              </el-button>
            </div>
          </div>
        </template>
      </el-empty>
    </div>
  </el-card>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { roomsApi } from '@/api/rooms'
import { formatLargeNum } from '@/utils/format'

const props = defineProps({
  rooms: { type: Array, default: () => [] },
  demoRooms: { type: Array, default: () => [] },
})

const emit = defineEmits(['refresh', 'view-detail', 'quick-monitor'])

function platformColor(platform) {
  const colors = {
    bilibili: '', douyin: 'danger', kuaishou: 'warning', taobao: ''
  }
  return colors[platform] || 'info'
}

function formatDuration(startTimestamp) {
  if (!startTimestamp) return '0秒'
  const elapsed = Math.floor(Date.now() / 1000 - startTimestamp)
  if (elapsed < 60) return `${elapsed}秒`
  if (elapsed < 3600) return `${Math.floor(elapsed / 60)}分钟`
  return `${Math.floor(elapsed / 3600)}小时${Math.floor((elapsed % 3600) / 60)}分`
}

async function stopMonitor(roomKey) {
  try {
    await ElMessageBox.confirm(`确定要停止监控 ${roomKey} 吗？`, '确认', { type: 'warning' })
    await roomsApi.stopMonitor(roomKey)
    ElMessage.success('已停止监控')
    emit('refresh')
  } catch { /* cancelled */ }
}

async function refresh() {
  emit('refresh')
}
</script>

<style scoped>
.monitored-card {
  border-radius: 8px;
  margin-bottom: 16px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.card-title {
  font-size: 14px;
  color: #606266;
  flex: 1;
}

.room-list {
  max-height: 400px;
  overflow-y: auto;
}

.room-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid #f2f3f5;
}

.room-item:last-child {
  border-bottom: none;
}

.status-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  display: inline-block;
}

.status-dot.live {
  background: #67c23a;
  box-shadow: 0 0 6px rgba(103, 194, 58, 0.5);
  animation: pulse 1.5s infinite;
}

.status-dot.offline {
  background: #909399;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

.room-info {
  flex: 1;
  min-width: 0;
}

.room-name-line {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
}

.room-id {
  font-size: 13px;
  font-weight: 500;
  color: #303133;
  font-family: monospace;
}

.room-stats {
  display: flex;
  gap: 16px;
  font-size: 11px;
  color: #909399;
}

.error-count {
  color: #f56c6c;
}

.room-actions {
  display: flex;
  gap: 4px;
  flex-shrink: 0;
}

.demo-hint {
  font-size: 13px;
  color: #909399;
  text-align: center;
  margin: 8px 0;
}

.demo-rooms {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.demo-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  background: #f5f7fa;
  border-radius: 6px;
  font-size: 13px;
}

.demo-name {
  flex: 1;
  color: #303133;
}

.demo-viewers {
  color: #909399;
  font-size: 12px;
}
</style>
