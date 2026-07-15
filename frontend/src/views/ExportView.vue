<template>
  <div class="page">
    <h2>📥 数据导出</h2>
    <el-row :gutter="20">
      <el-col :span="12">
        <el-card>
          <template #header>导出直播间数据</template>
          <el-input v-model="rid" placeholder="抖音房间号" style="margin-bottom:12px" />
          <el-button type="primary" @click="exportData" :loading="loading">导出 JSON</el-button>
          <el-button @click="exportCSV" :loading="loading">导出 CSV</el-button>
          <div v-if="exportResult" style="margin-top:16px">
            <el-alert type="success" :title="'导出成功: '+exportResult.room_id" :closable="false" />
            <el-input :model-value="JSON.stringify(exportResult,null,2)" type="textarea" :rows="15" readonly style="margin-top:8px;font-family:monospace;font-size:12px" />
            <el-button style="margin-top:8px" @click="copyResult">复制到剪贴板</el-button>
          </div>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header>导出说明</template>
          <div class="info-text">
            <p><b>JSON格式</b>：包含完整历史数据、商品列表，适合程序处理</p>
            <p><b>CSV格式</b>：观众趋势表格，可用Excel/WPS打开</p>
            <p><b>数据内容</b>：</p>
            <ul>
              <li>观众趋势图（时间序列）</li>
              <li>实时商品列表（商品名、标签）</li>
              <li>点赞趋势</li>
              <li>购物车变化</li>
            </ul>
            <p style="color:#909399">导出时长取决于数据采集量</p>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
const API='http://localhost:8000'
const rid=ref(localStorage.getItem('export_rid')||'646454278948');const loading=ref(false);const exportResult=ref(null)
import { watch } from 'vue';watch(rid,v=>localStorage.setItem('export_rid',v))

async function getToken(){return (await axios.post(`${API}/api/v1/auth/login`,{username:'admin',password:'admin123'})).data.access_token}
async function exportData(){
  if(!rid.value.trim())return;loading.value=true
  try{
    const H={Authorization:`Bearer ${await getToken()}`}
    const r=await axios.get(`${API}/api/v1/analytics/room/${rid.value}/export`,{headers:H})
    exportResult.value=r.data;ElMessage.success('导出成功')
  }catch(e){ElMessage.error('导出失败')}
  loading.value=false
}
async function exportCSV(){
  if(!rid.value.trim())return;loading.value=true
  try{
    const H={Authorization:`Bearer ${await getToken()}`}
    // First, poll current data a few times to build history
    for(let i=0;i<3;i++){
      await axios.get(`${API}/api/v1/analytics/room/${rid.value}/current`,{headers:H})
      await new Promise(r=>setTimeout(r,2000))
    }
    // Then export
    const r=await axios.get(`${API}/api/v1/analytics/room/${rid.value}/export`,{headers:H})
    const data=r.data;let csv='﻿时间,观众,点赞,商品\n'
    const h=data.history;const s=h.series||[]
    const v=s.find(x=>x.name==='观众');const l=s.find(x=>x.name==='点赞');const c=s.find(x=>x.name==='购物车')
    const t=v?.timestamps||[];const vd=v?.data||[];const ld=l?.data||[];const cd=c?.data||[]
    if(t.length){
      for(let i=0;i<t.length;i++){csv+=`${t[i]},${vd[i]||0},${ld[i]||0},${cd[i]||0}\n`}
    } else {
      // Fallback: add current data
      const cur=r.data.products?.length?`房间有${r.data.products.length}件商品`:'';const now=new Date().toLocaleTimeString()
      csv+=`${now},0,0,${cur}\n`
    }
    const blob=new Blob([csv],{type:'text/csv;charset=utf-8'})
    const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=`room_${rid.value}_${new Date().toISOString().slice(0,10)}.csv`;a.click()
    ElMessage.success(t.length?`导出 ${t.length} 条记录`:'CSV已下载（需先采集数据）')
  }catch(e){ElMessage.error('导出失败: '+e.message)}
  loading.value=false
}
function copyResult(){
  navigator.clipboard.writeText(JSON.stringify(exportResult.value,null,2))
  ElMessage.success('已复制')
}
</script>
<style scoped>
.page{max-width:1200px;margin:0 auto}.page h2{margin-bottom:20px}
.info-text{line-height:1.8;color:#606266}.info-text ul{padding-left:20px}
</style>
