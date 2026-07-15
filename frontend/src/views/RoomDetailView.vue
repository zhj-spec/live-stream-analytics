<template>
  <div class="room-detail">
    <!-- Room header -->
    <div class="room-header">
      <el-button text @click="$router.back()">
        <el-icon><ArrowLeft /></el-icon>返回
      </el-button>
      <h2>{{ roomData?.room_name || '直播间详情' }}</h2>
      <el-tag :type="roomData?.status === 'live' ? 'success' : 'info'">
        {{ roomData?.status === 'live' ? '直播中' : roomData?.status }}
      </el-tag>
    </div>

    <!-- Key metrics -->
    <el-row :gutter="16" class="metrics-row">
      <el-col :span="6" v-for="m in metrics" :key="m.label">
        <el-card shadow="hover" class="mini-metric">
          <div class="mini-label">{{ m.label }}</div>
          <div class="mini-value">{{ m.value }}</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Charts -->
    <el-row :gutter="16">
      <el-col :xs="24" :lg="12">
        <el-card shadow="hover" class="chart-card">
          <template #header>观看人数趋势</template>
          <LineChart :options="viewerChartOptions" v-if="viewerChartOptions" style="height: 300px" />
        </el-card>
      </el-col>
      <el-col :xs="24" :lg="12">
        <el-card shadow="hover" class="chart-card">
          <template #header>销售趋势</template>
          <LineChart :options="salesChartOptions" v-if="salesChartOptions" style="height: 300px" />
        </el-card>
      </el-col>
    </el-row>

    <!-- Hot products + sentiment -->
    <el-row :gutter="16" style="margin-top: 16px">
      <el-col :xs="24" :lg="12">
        <HotProductsRank :products="roomData?.hot_products || []" />
      </el-col>
      <el-col :xs="24" :lg="12">
        <SentimentGauge :data="roomData" />
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { useDashboardStore } from '@/stores/dashboard'
import { useWebSocketStore } from '@/stores/websocket'
import { formatCurrency, formatNumber, formatLargeNum } from '@/utils/format'
import { createLineChartOptions } from '@/utils/echarts-options'
import LineChart from '@/components/charts/LineChart.vue'
import HotProductsRank from '@/components/dashboard/HotProductsRank.vue'
import SentimentGauge from '@/components/dashboard/SentimentGauge.vue'

const route = useRoute()
const store = useDashboardStore()
const wsStore = useWebSocketStore()
const roomId = computed(() => route.params.id)

const roomData = computed(() => store.roomCache[roomId.value] || null)

let pollTimer = null

const metrics = computed(() => {
  const d = roomData.value || {}
  return [
    { label: '当前观看', value: formatLargeNum(d.viewers || 0) },
    { label: '峰值观看', value: formatLargeNum(d.peak_viewers || 0) },
    { label: '今日GMV', value: formatCurrency(d.gmv || 0) },
    { label: '订单数', value: formatNumber(d.order_count || 0) },
  ]
})

const viewerChartOptions = computed(() => {
  const history = roomData.value?.viewer_history || []
  if (!history.length) return null
  return createLineChartOptions({
    xData: history.map(h => h.timestamp?.slice(11, 19) || ''),
    series: [{ name: '观看人数', data: history.map(h => h.value || 0), areaStyle: {} }],
  })
})

const salesChartOptions = computed(() => {
  return createLineChartOptions({
    title: '',
    xData: [],
    series: [{ name: 'GMV', data: [], areaStyle: {} }],
  })
})

onMounted(async () => {
  await store.fetchRoomRealtime(roomId.value)
  // Connect to room-specific WebSocket
  wsStore.connect(`room/${roomId.value}`)

  pollTimer = setInterval(() => {
    if (wsStore.connectionStatus !== 'connected') {
      store.fetchRoomRealtime(roomId.value)
    }
  }, 10000)
})

onUnmounted(() => {
  clearInterval(pollTimer)
})
</script>

<style scoped>
.room-detail {
  max-width: 1400px;
}

.room-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 20px;
}

.room-header h2 {
  margin: 0;
  font-size: 20px;
  color: #303133;
}

.metrics-row {
  margin-bottom: 16px;
}

.mini-metric {
  text-align: center;
  border-radius: 8px;
}

.mini-label {
  font-size: 13px;
  color: #909399;
}

.mini-value {
  font-size: 24px;
  font-weight: 700;
  color: #303133;
  margin-top: 8px;
}

.chart-card {
  border-radius: 8px;
  height: 100%;
}
</style>
