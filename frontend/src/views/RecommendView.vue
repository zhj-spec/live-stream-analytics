<template>
  <div class="page"><h2>🤖 智能推荐 & AB测试</h2>
    <div class="bar"><el-input v-model="rid" placeholder="抖音房间号" style="width:200px" @keyup.enter="load" /><el-button type="primary" @click="load" :loading="loading">分析</el-button></div>

    <el-row :gutter="16" v-if="loaded">
      <el-col :span="12"><el-card><template #header>🛒 商品推荐(协同过滤)</template>
        <el-table :data="recs" stripe size="small" max-height="400">
          <el-table-column type="index" label="排名" width="55" />
          <el-table-column prop="name" label="商品名" min-width="180" show-overflow-tooltip />
          <el-table-column prop="score" label="推荐分" width="80" sortable><template #default="{row}"><el-progress :percentage="row.score" :stroke-width="8" :color="row.score>70?'#67c23a':'#409eff'" /></template></el-table-column>
          <el-table-column prop="reason" label="推荐理由" width="110" />
          <el-table-column prop="platform" label="来源" width="70" />
        </el-table>
      </el-card></el-col>
      <el-col :span="12"><el-card><template #header>🧪 AB测试模拟</template>
        <div v-if="ab">
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="对照组转化">{{ (ab.group_a?.conversion*100).toFixed(2) }}%</el-descriptions-item>
            <el-descriptions-item label="实验组转化">{{ (ab.group_b?.conversion*100).toFixed(2) }}%</el-descriptions-item>
            <el-descriptions-item label="提升幅度"><el-tag :type="ab.lift>0?'success':'danger'">{{ ab.lift }}%</el-tag></el-descriptions-item>
            <el-descriptions-item label="置信度">{{ ab.confidence }}%</el-descriptions-item>
            <el-descriptions-item label="统计显著性"><el-tag :type="ab.significant?'success':'info'">{{ ab.significant?'显著':'不显著' }}</el-tag></el-descriptions-item>
            <el-descriptions-item label="A组样本">{{ ab.group_a?.sample }}</el-descriptions-item>
            <el-descriptions-item label="B组GMV">¥{{ fmt(ab.group_b?.gmv) }}</el-descriptions-item>
            <el-descriptions-item label="A组GMV">¥{{ fmt(ab.group_a?.gmv) }}</el-descriptions-item>
          </el-descriptions>
          <el-alert :title="ab.conclusion" :type="ab.significant?'success':'warning'" :closable="false" style="margin-top:12px" />
        </div>
      </el-card></el-col>
    </el-row>
    <el-empty v-if="loaded && !recs.length" description="该直播间暂无商品推荐数据" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import axios from 'axios'
const API='http://localhost:8000';const rid=ref(localStorage.getItem('rec_rid')||'646454278948');const loading=ref(false)
import { watch } from 'vue';watch(rid,v=>localStorage.setItem('rec_rid',v))
const recs=ref([]);const ab=ref(null);const loaded=ref(false)
const fmt=n=>{if(!n&&n!==0)return'-';if(n>=1e4)return(n/1e4).toFixed(1)+'万';return n?.toLocaleString?.()||n}

async function load(){
  if(!rid.value.trim())return;loading.value=true
  try{const t=(await axios.post(`${API}/api/v1/auth/login`,{username:'admin',password:'admin123'})).data.access_token;const H={Authorization:`Bearer ${t}`}
    const [r1,r2]=await Promise.all([axios.get(`${API}/api/v1/analytics/room/${rid.value}/recommend`,{headers:H}),axios.get(`${API}/api/v1/analytics/abtest/design`,{headers:H})])
    recs.value=r1.data.recommendations||[];ab.value=r2.data.simulation||null;loaded.value=true
  }catch(e){loaded.value=true}finally{loading.value=false}
}
</script>
<style scoped>.page{max-width:1500px;margin:0 auto}.page h2{margin-bottom:20px}.bar{display:flex;align-items:center;gap:12px;margin-bottom:20px}</style>
