<template>
  <el-card class="sales-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span class="card-title">💰 销售概览</span>
      </div>
    </template>
    <div class="sales-metrics">
      <div class="metric-item">
        <div class="metric-label">今日GMV</div>
        <div class="metric-value gmv">{{ formatCurrency(data?.today_gmv || 0) }}</div>
      </div>
      <div class="metric-item">
        <div class="metric-label">订单数</div>
        <div class="metric-value">{{ formatNumber(data?.today_orders || 0) }}</div>
      </div>
      <div class="metric-item">
        <div class="metric-label">转化率</div>
        <div class="metric-value">{{ formatPercent(data?.avg_conversion || 0) }}</div>
      </div>
    </div>
    <LineChart :options="chartOptions" v-if="chartOptions" style="height: 200px" />
  </el-card>
</template>

<script setup>
import { computed } from 'vue'
import { formatCurrency, formatNumber, formatPercent } from '@/utils/format'
import { createLineChartOptions } from '@/utils/echarts-options'
import LineChart from '@/components/charts/LineChart.vue'

const props = defineProps({
  data: { type: Object, default: () => ({}) },
  history: { type: Array, default: () => [] },
})

const chartOptions = computed(() => {
  if (!props.history?.length) return null
  return createLineChartOptions({
    title: 'GMV趋势',
    xData: props.history.map(h => h.hour_slot?.slice(-5) || ''),
    series: [
      { name: 'GMV', data: props.history.map(h => h.gmv || 0), areaStyle: {} },
    ],
  })
})
</script>

<style scoped>
.sales-card {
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

.sales-metrics {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  margin-bottom: 16px;
}

.metric-label {
  font-size: 12px;
  color: #909399;
}

.metric-value {
  font-size: 20px;
  font-weight: 600;
  color: #303133;
  margin-top: 4px;
}

.metric-value.gmv {
  color: #e6a23c;
}
</style>
