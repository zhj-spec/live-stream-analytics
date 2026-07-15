<template>
  <div class="admin-data">
    <div class="page-header">
      <h2>数据管理</h2>
    </div>

    <!-- Storage stats -->
    <el-row :gutter="16">
      <el-col :span="8" v-for="stat in statsCards" :key="stat.label">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-label">{{ stat.label }}</div>
          <div class="stat-value">{{ stat.value }}</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Table overview -->
    <el-card shadow="hover" style="margin-top: 20px">
      <template #header>数据表概览</template>
      <el-table :data="tables" stripe style="width: 100%">
        <el-table-column prop="name" label="表名" min-width="200" />
        <el-table-column prop="rows" label="行数" width="150">
          <template #default="{ row }">{{ formatNumber(row.rows) }}</template>
        </el-table-column>
        <el-table-column prop="size_bytes" label="大小" width="150">
          <template #default="{ row }">{{ formatSize(row.size_bytes) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default>
            <el-tag type="success" size="small">正常</el-tag>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { adminApi } from '@/api/admin'
import { formatNumber } from '@/utils/format'

const dataStats = ref(null)

const tables = computed(() => dataStats.value?.tables || [])
const statsCards = computed(() => [
  { label: '总数据表', value: tables.value.length },
  { label: '总行数', value: formatNumber(dataStats.value?.total_rows || 0) },
  { label: '总大小', value: formatSize(dataStats.value?.total_size_bytes || 0) },
])

function formatSize(bytes) {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let i = 0
  let size = bytes
  while (size >= 1024 && i < units.length - 1) {
    size /= 1024
    i++
  }
  return size.toFixed(2) + ' ' + units[i]
}

async function loadData() {
  try {
    const res = await adminApi.getDataStats()
    dataStats.value = res.data
  } catch (e) {
    console.error('Failed to load data stats:', e)
  }
}

onMounted(loadData)
</script>

<style scoped>
.admin-data {
  max-width: 1400px;
}

.page-header {
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0;
  font-size: 20px;
}

.stat-card {
  text-align: center;
  border-radius: 8px;
}

.stat-label {
  font-size: 14px;
  color: #909399;
}

.stat-value {
  font-size: 32px;
  font-weight: 700;
  color: #303133;
  margin-top: 8px;
}
</style>
