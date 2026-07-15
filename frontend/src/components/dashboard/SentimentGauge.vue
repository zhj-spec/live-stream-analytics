<template>
  <el-card class="sentiment-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span class="card-title">😊 评论情感分析</span>
      </div>
    </template>
    <div class="sentiment-body">
      <div class="sentiment-score" :class="sentimentClass">
        {{ sentimentPercent }}%
      </div>
      <div class="sentiment-label">正面评价占比</div>
      <div class="sentiment-bars">
        <div class="bar-row">
          <span class="bar-label positive">正面</span>
          <el-progress
            :percentage="(data?.positive_ratio || 0) * 100"
            color="#67c23a"
            :stroke-width="8"
          />
        </div>
        <div class="bar-row">
          <span class="bar-label neutral">中性</span>
          <el-progress
            :percentage="(data?.neutral_ratio || 0) * 100"
            color="#909399"
            :stroke-width="8"
          />
        </div>
        <div class="bar-row">
          <span class="bar-label negative">负面</span>
          <el-progress
            :percentage="(data?.negative_ratio || 0) * 100"
            color="#f56c6c"
            :stroke-width="8"
          />
        </div>
      </div>
      <div class="total-comments">
        总评论数: {{ formatNumber(data?.total_comments || 0) }}
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { computed } from 'vue'
import { formatNumber } from '@/utils/format'

const props = defineProps({
  data: { type: Object, default: () => ({}) },
})

const sentimentPercent = computed(() => {
  return Math.round((props.data?.positive_ratio || 0) * 100)
})

const sentimentClass = computed(() => {
  const v = sentimentPercent.value
  if (v >= 70) return 'good'
  if (v >= 40) return 'neutral'
  return 'bad'
})
</script>

<style scoped>
.sentiment-card {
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

.sentiment-score {
  font-size: 42px;
  font-weight: 700;
  text-align: center;
  margin: 8px 0;
}

.sentiment-score.good { color: #67c23a; }
.sentiment-score.neutral { color: #e6a23c; }
.sentiment-score.bad { color: #f56c6c; }

.sentiment-label {
  text-align: center;
  font-size: 13px;
  color: #909399;
  margin-bottom: 12px;
}

.sentiment-bars {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.bar-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.bar-label {
  width: 32px;
  font-size: 12px;
  color: #606266;
  flex-shrink: 0;
}

.total-comments {
  text-align: center;
  font-size: 12px;
  color: #909399;
  margin-top: 12px;
}
</style>
