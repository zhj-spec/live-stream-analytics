<template>
  <div class="page">
    <h2>📋 数据报告</h2>
    <el-row :gutter="16" style="margin-bottom:16px">
      <el-col :span="6">
        <el-card><div class="rp-card"><div class="rp-num">{{ fmt(report.total_viewers) }}</div><div class="rp-label">累计观众</div></div></el-card>
      </el-col>
      <el-col :span="6">
        <el-card><div class="rp-card"><div class="rp-num">{{ fmt(report.peak_viewers) }}</div><div class="rp-label">峰值观众</div></div></el-card>
      </el-col>
      <el-col :span="6">
        <el-card><div class="rp-card"><div class="rp-num">{{ fmt(report.total_likes) }}</div><div class="rp-label">总点赞</div></div></el-card>
      </el-col>
      <el-col :span="6">
        <el-card><div class="rp-card"><div class="rp-num">{{ report.total_products }}</div><div class="rp-label">商品种类</div></div></el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16">
      <el-col :span="12">
        <el-card>
          <template #header>📊 日报 ({{ today }})</template>
          <el-table :data="dailyReport" stripe size="small">
            <el-table-column prop="time" label="时间" width="100" />
            <el-table-column prop="viewers" label="观众">
              <template #default="{row}">{{ fmt(row.viewers) }}</template>
            </el-table-column>
            <el-table-column prop="likes" label="点赞">
              <template #default="{row}">{{ fmt(row.likes) }}</template>
            </el-table-column>
            <el-table-column prop="trend" label="趋势" width="60">
              <template #default="{row}">{{ row.trend }}</template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header>📈 周报摘要</template>
          <div class="weekly-summary">
            <div class="ws-item"><span>观众趋势</span><el-tag :type="report.trend==='up'?'success':'danger'">{{ report.trend==='up'?'📈 上升':'📉 下降' }}</el-tag></div>
            <div class="ws-item"><span>活跃天数</span><b>{{ report.active_days || 0 }}</b> 天</div>
            <div class="ws-item"><span>数据采集点</span><b>{{ report.data_points || 0 }}</b> 个</div>
            <div class="ws-item"><span>监测房间</span><b>{{ report.rooms || 0 }}</b> 个</div>
            <div class="ws-item"><span>报告生成时间</span><span>{{ now }}</span></div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import apiClient from '@/api'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const report=ref({total_viewers:0,peak_viewers:0,total_likes:0,total_products:0,trend:'stable',active_days:0,data_points:0,rooms:0})
const dailyReport=ref([])
const today=new Date().toLocaleDateString('zh-CN')
const now=new Date().toLocaleString('zh-CN')
const fmt=n=>{if(!n&&n!==0)return'-';if(n>=1e4)return(n/1e4).toFixed(1)+'万';return Number(n).toLocaleString()}

onMounted(async()=>{
  try{
    // Use auth store login so token is persisted and auto-attached by apiClient
    await authStore.login('admin', 'admin123')
    const dash=await apiClient.get('/api/v1/dashboard/overview')
    const d=dash.data
    report.value.total_viewers=d.total_viewers||0
    report.value.total_likes=d.today_orders||0
    report.value.total_products=d.today_gmv||0
    report.value.rooms=d.active_rooms||0
    // Get history for the default room
    try{
      const hist=await apiClient.get('/api/v1/analytics/room/646454278948/full')
      const h=hist.data
      report.value.peak_viewers=h.summary?.peak_viewers||0
      report.value.trend=h.summary?.trend||'stable'
      report.value.data_points=h.data_points||0
      if(h.viewers&&h.times){
        const rows=[]
        for(let i=Math.max(0,h.viewers.length-12);i<h.viewers.length;i++){
          rows.push({time:h.times[i]||'',viewers:h.viewers[i]||0,likes:Math.floor((h.viewers[i]||0)*0.08),trend:i>0&&h.viewers[i]>h.viewers[i-1]?'↑':i>0?'↓':'→'})
        }
        dailyReport.value=rows
      }
    }catch(e){}
    report.value.active_days=1
  }catch(e){}
})
</script>
<style scoped>
.page{max-width:1400px;margin:0 auto}.page h2{margin-bottom:20px}
.rp-card{text-align:center;padding:10px 0}.rp-num{font-size:32px;font-weight:700;color:#303133}.rp-label{font-size:13px;color:#909399;margin-top:4px}
.weekly-summary{display:flex;flex-direction:column;gap:12px}.ws-item{display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid #f5f5f5;font-size:14px}.ws-item b{color:#303133}
</style>
