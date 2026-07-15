<template>
  <div class="admin-system">
    <div class="page-header">
      <h2>系统监控</h2>
      <el-tag :type="healthStatus === 'healthy' ? 'success' : healthStatus === 'degraded' ? 'warning' : 'danger'">
        {{ healthStatusText }}
      </el-tag>
    </div>

    <!-- Service status -->
    <el-row :gutter="16">
      <el-col :span="6" v-for="svc in services" :key="svc.name">
        <el-card shadow="hover" class="service-card">
          <div class="service-status" :class="svc.status">
            <div class="status-dot"></div>
            <span class="status-text">{{ svc.status === 'healthy' ? '正常' : svc.status === 'degraded' ? '降级' : '异常' }}</span>
          </div>
          <div class="service-name">{{ svc.name }}</div>
          <div class="service-type">{{ svc.type }}</div>
          <div class="service-detail">{{ svc.detail }}</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Server metrics -->
    <el-row :gutter="16" style="margin-top: 20px">
      <el-col :span="8">
        <el-card shadow="hover">
          <template #header>CPU 使用率</template>
          <div style="text-align: center; padding: 20px">
            <el-progress type="dashboard" :percentage="metrics.cpu?.percent || 0" :color="cpuColor" />
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover">
          <template #header>内存使用率</template>
          <div style="text-align: center; padding: 20px">
            <el-progress type="dashboard" :percentage="metrics.memory?.percent || 0" :color="memColor" />
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover">
          <template #header>磁盘使用率</template>
          <div style="text-align: center; padding: 20px">
            <el-progress type="dashboard" :percentage="metrics.disk?.percent || 0" :color="diskColor" />
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Uptime info -->
    <el-card shadow="hover" style="margin-top: 20px">
      <template #header>服务信息</template>
      <el-descriptions :column="3" border>
        <el-descriptions-item label="进程ID">{{ metrics.process?.pid || '-' }}</el-descriptions-item>
        <el-descriptions-item label="运行时间">{{ uptimeText }}</el-descriptions-item>
        <el-descriptions-item label="CPU核数">{{ metrics.cpu?.cores || '-' }}</el-descriptions-item>
        <el-descriptions-item label="内存总量">{{ metrics.memory?.total_gb || 0 }} GB</el-descriptions-item>
        <el-descriptions-item label="已用内存">{{ metrics.memory?.used_gb || 0 }} GB</el-descriptions-item>
        <el-descriptions-item label="磁盘总量">{{ metrics.disk?.total_gb || 0 }} GB</el-descriptions-item>
      </el-descriptions>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { adminApi } from '@/api/admin'

const healthData = ref(null)
const metrics = ref({ cpu: {}, memory: {}, disk: {}, process: {} })

const healthStatus = computed(() => healthData.value?.overall_status || 'healthy')
const healthStatusText = computed(() => {
  const map = { healthy: '系统正常', degraded: '部分降级', unhealthy: '系统异常' }
  return map[healthStatus.value] || '未知'
})
const services = computed(() => healthData.value?.services || [])

const cpuColor = computed(() => {
  const v = metrics.value.cpu?.percent || 0
  return v > 80 ? '#f56c6c' : v > 50 ? '#e6a23c' : '#67c23a'
})
const memColor = computed(() => {
  const v = metrics.value.memory?.percent || 0
  return v > 80 ? '#f56c6c' : v > 50 ? '#e6a23c' : '#67c23a'
})
const diskColor = computed(() => {
  const v = metrics.value.disk?.percent || 0
  return v > 80 ? '#f56c6c' : v > 50 ? '#e6a23c' : '#67c23a'
})

const uptimeText = computed(() => {
  const s = metrics.value.process?.uptime_seconds || 0
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  return `${h}小时${m}分钟`
})

async function loadData() {
  try {
    const [health, sysMetrics] = await Promise.all([
      adminApi.getSystemHealth(),
      adminApi.getSystemMetrics(),
    ])
    healthData.value = health.data
    metrics.value = sysMetrics.data
  } catch (e) {
    console.error('Failed to load system data:', e)
  }
}

onMounted(loadData)
</script>

<style scoped>
.admin-system {
  max-width: 1400px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0;
  font-size: 20px;
}

.service-card {
  text-align: center;
  border-radius: 8px;
}

.service-status {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-bottom: 8px;
}

.status-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.service-status.healthy .status-dot { background: #67c23a; }
.service-status.healthy .status-text { color: #67c23a; }
.service-status.degraded .status-dot { background: #e6a23c; }
.service-status.degraded .status-text { color: #e6a23c; }
.service-status.unhealthy .status-dot { background: #f56c6c; }
.service-status.unhealthy .status-text { color: #f56c6c; }

.service-name {
  font-size: 20px;
  font-weight: 600;
  color: #303133;
  text-transform: uppercase;
}

.service-type {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.service-detail {
  font-size: 12px;
  color: #c0c4cc;
  margin-top: 4px;
}
</style>
