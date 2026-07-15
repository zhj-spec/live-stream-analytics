<template>
  <el-card class="alert-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span class="card-title">⚠️ 异常告警</span>
        <el-badge :value="alerts.length" :hidden="!alerts.length" />
      </div>
    </template>
    <div class="alert-list">
      <div
        v-for="alert in alerts.slice(0, 5)"
        :key="alert.alert_id"
        class="alert-item"
        :class="'severity-' + (alert.severity || 'info')"
      >
        <el-icon class="alert-icon">
          <WarningFilled v-if="alert.severity === 'critical'" />
          <Warning v-else-if="alert.severity === 'warning'" />
          <InfoFilled v-else />
        </el-icon>
        <div class="alert-content">
          <div class="alert-desc">{{ alert.description || alert.alert_type }}</div>
          <div class="alert-meta">
            <span>房间: {{ alert.room_id }}</span>
            <span>{{ formatTime(alert.detected_at) }}</span>
          </div>
        </div>
      </div>
      <el-empty v-if="!alerts.length" description="暂无告警" :image-size="40" />
    </div>
  </el-card>
</template>

<script setup>
import { formatTime } from '@/utils/format'

defineProps({
  alerts: { type: Array, default: () => [] },
})
</script>

<style scoped>
.alert-card {
  border-radius: 8px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  font-size: 14px;
  color: #606266;
}

.alert-list {
  max-height: 300px;
  overflow-y: auto;
}

.alert-item {
  display: flex;
  gap: 10px;
  padding: 8px 0;
  border-bottom: 1px solid #f2f3f5;
}

.alert-item:last-child {
  border-bottom: none;
}

.alert-icon {
  font-size: 18px;
  margin-top: 2px;
  flex-shrink: 0;
}

.severity-critical .alert-icon { color: #f56c6c; }
.severity-warning .alert-icon { color: #e6a23c; }
.severity-info .alert-icon { color: #409eff; }

.alert-desc {
  font-size: 13px;
  color: #303133;
}

.alert-meta {
  font-size: 11px;
  color: #909399;
  margin-top: 2px;
  display: flex;
  gap: 12px;
}
</style>
