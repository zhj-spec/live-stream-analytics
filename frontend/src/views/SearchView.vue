<template>
  <div class="page">
    <h2>🔍 主播搜索</h2>
    <div class="search-bar">
      <el-input v-model="query" placeholder="输入主播名或品类（服装/美妆/食品...）" style="width:400px" @keyup.enter="search" />
      <el-button type="primary" @click="search" :loading="loading">搜索</el-button>
    </div>
    <el-row :gutter="16" v-if="results.length">
      <el-col :span="8" v-for="r in results" :key="r.room_id" style="margin-bottom:16px">
        <el-card shadow="hover" :body-style="{padding:'12px'}">
          <div class="room-card">
            <img v-if="r.cover" :src="r.cover" class="room-cover" />
            <div class="room-info">
              <div class="room-title">{{ r.title?.slice(0,30) || '未命名' }}</div>
              <div class="room-meta">
                <span>👤 {{ r.owner || '未知' }}</span>
                <span>👥 {{ r.user_count || '0' }}</span>
              </div>
              <el-button size="small" type="primary" @click="monitor(r.room_id)">监控此直播间</el-button>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
    <el-empty v-if="!results.length && !loading && searched" description="未找到相关直播间" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
const API='http://localhost:8000'
const query=ref('');const results=ref([]);const loading=ref(false);const searched=ref(false)

async function search(){
  if(!query.value.trim())return;loading.value=true;searched.value=true
  try{
    const r=await axios.post(`${API}/api/v1/auth/login`,{username:'admin',password:'admin123'})
    const H={Authorization:`Bearer ${r.data.access_token}`}
    const resp=await axios.get(`${API}/api/v1/analytics/search/live?q=${encodeURIComponent(query.value)}`,{headers:H})
    results.value=resp.data.results||[]
    if(!results.value.length)ElMessage.info('未找到相关直播间')
  }catch(e){ElMessage.error('搜索失败')}
  loading.value=false
}
async function monitor(rid){
  try{
    const r=await axios.post(`${API}/api/v1/auth/login`,{username:'admin',password:'admin123'})
    const H={Authorization:`Bearer ${r.data.access_token}`}
    await axios.post(`${API}/api/v1/rooms/monitor?url=${rid}&platform=douyin`,null,{headers:H})
    ElMessage.success('已加入监控，前往实时大屏查看')
  }catch(e){ElMessage.error('加入失败')}
}
</script>
<style scoped>
.page{max-width:1200px;margin:0 auto}.page h2{margin-bottom:20px}
.search-bar{display:flex;gap:12px;margin-bottom:20px}
.room-card{display:flex;gap:12px}
.room-cover{width:100px;height:100px;object-fit:cover;border-radius:8px;flex-shrink:0;background:#f0f0f0}
.room-info{flex:1;display:flex;flex-direction:column;justify-content:space-between}
.room-title{font-size:14px;font-weight:500;margin-bottom:4px;overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.room-meta{display:flex;gap:16px;font-size:12px;color:#909399;margin-bottom:8px}
</style>
