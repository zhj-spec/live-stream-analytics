<template>
  <el-card class="metric-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span class="card-title">👥 观看人数</span>
        <el-tag size="small" type="success">实时</el-tag>
      </div>
    </template>
    <div class="card-body">
      <div class="metric-value">{{ formatLargeNum(data?.total_viewers || 0) }}</div>
      <div class="metric-sub">
        <span>活跃直播间: <b>{{ data?.active_rooms || 0 }}</b></span>
        <span :class="growthClass">{{ growthText }}</span>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { computed } from 'vue'
import { formatLargeNum } from '@/utils/format'

const props = defineProps({
  data: { type: Object, default: () => ({}) },
})

const growthText = computed(() => {
  return '' // Computed from data if available
})

const growthClass = computed(() => '')
</script>

<style scoped>
.metric-card {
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

.metric-value {
  font-size: 36px;
  font-weight: 700;
  color: #303133;
  margin: 8px 0;
}

.metric-sub {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: #909399;
}
</style>
