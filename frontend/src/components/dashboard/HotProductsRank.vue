<template>
  <el-card class="hot-products-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span class="card-title">🔥 热卖商品排行</span>
        <el-button size="small" text @click="refresh">刷新</el-button>
      </div>
    </template>
    <div class="product-list">
      <div
        v-for="(item, idx) in products"
        :key="item.product_id"
        class="product-item"
      >
        <div class="product-rank" :class="'rank-' + (idx + 1)">
          {{ idx + 1 }}
        </div>
        <div class="product-info">
          <div class="product-name">{{ item.product_name || item.product_id }}</div>
          <div class="product-score">
            <el-progress
              :percentage="(item.composite_score || 0) * 100"
              :stroke-width="6"
              :show-text="false"
            />
          </div>
        </div>
        <div class="product-value">
          {{ formatCurrency(item.gmv) }}
        </div>
      </div>
      <el-empty v-if="!products.length" description="暂无数据" :image-size="60" />
    </div>
  </el-card>
</template>

<script setup>
import { formatCurrency } from '@/utils/format'

defineProps({
  products: { type: Array, default: () => [] },
})

const emit = defineEmits(['refresh'])
function refresh() {
  emit('refresh')
}
</script>

<style scoped>
.hot-products-card {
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

.product-list {
  max-height: 400px;
  overflow-y: auto;
}

.product-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid #f2f3f5;
}

.product-item:last-child {
  border-bottom: none;
}

.product-rank {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  color: #fff;
  background: #909399;
  flex-shrink: 0;
}

.product-rank.rank-1 { background: #f56c6c; }
.product-rank.rank-2 { background: #e6a23c; }
.product-rank.rank-3 { background: #67c23a; }

.product-info {
  flex: 1;
  min-width: 0;
}

.product-name {
  font-size: 13px;
  color: #303133;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin-bottom: 4px;
}

.product-value {
  font-size: 13px;
  font-weight: 600;
  color: #e6a23c;
  flex-shrink: 0;
}
</style>
