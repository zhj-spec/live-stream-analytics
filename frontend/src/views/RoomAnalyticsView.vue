<template>
  <div class="page" v-loading="loading">
    <div class="header">
      <h2>📺 直播间分析</h2>
      <el-input v-model="rid" placeholder="抖音直播间号" style="width:200px" @keyup.enter="start" />
      <el-button type="primary" @click="start">开始分析</el-button>
      <el-tag v-if="cur" type="danger" effect="dark" size="large">{{ cur.title }}</el-tag>
      <span v-if="collecting" class="live">● 实时采集 ({{pts}}点)</span>
      <el-tag v-if="pred.direction">{{ pred.direction==='up'?'📈 上升':'📉 下降' }}</el-tag>
      <el-tag type="info">置信度 {{ (pred.confidence||0)*100 | 0 }}%</el-tag>
    </div>

    <!-- KPI -->
    <div class="kpi-row" v-if="cur">
      <div class="kpi k1"><b>{{ fmt(cur.viewers) }}</b>实时观众</div>
      <div class="kpi k2"><b>{{ summary.peak_viewers ? fmt(summary.peak_viewers) : '-' }}</b>峰值</div>
      <div class="kpi k3"><b>{{ summary.avg_viewers ? fmt(summary.avg_viewers) : '-' }}</b>均值</div>
      <div class="kpi k4"><b>{{ fmt(summary.viewer_range) }}</b>波动</div>
      <div class="kpi k5"><b>{{ fmt(cur.like_count) }}</b>点赞</div>
      <div class="kpi k6"><b>{{ summary.growth_rate || 0 }}%</b>变化率</div>
    </div>

    <div class="grid" v-if="cur && pts > 0">
      <!-- 趋势 + 预测 -->
      <div class="panel wide">
        <div class="pt">📈 观众趋势 & 智能预测 (虚线为预测)</div>
        <div ref="c1" style="height:360px"></div>
      </div>

      <!-- 雷达评分 -->
      <div class="panel">
        <div class="pt">🎯 综合评分</div>
        <div ref="c2" style="height:340px"></div>
      </div>

      <!-- 指标详情 -->
      <div class="panel">
        <div class="pt">📋 指标评估</div>
        <div class="score-list" v-if="scores.length">
          <div v-for="s in scores" :key="s.name" class="sr">
            <div class="sr-h"><span>{{ s.name }}</span><span :class="'badge '+s.status">{{ s.score }}分</span></div>
            <el-progress :percentage="s.score" :color="clr(s.status)" :stroke-width="10" />
            <div class="sr-d">{{ s.detail }}</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onUnmounted } from 'vue'
import axios from 'axios'
import * as echarts from 'echarts'

const API='http://localhost:8000'
const rid=ref(localStorage.getItem('room_rid')||'646454278948');const cur=ref(null);const summary=ref({});const pred=ref({})
import { watch } from 'vue';watch(rid,v=>localStorage.setItem('room_rid',v))
const scores=ref([]);const viewers=ref([]);const times=ref([]);const anomalies=ref([])
const loading=ref(false);const collecting=ref(false);const pts=ref(0)
const c1=ref(null);const c2=ref(null)
let i1=null,i2=null,timer=null
const fmt=n=>{if(!n&&n!==0)return'-';if(n>=1e8)return(n/1e8).toFixed(1)+'亿';if(n>=1e4)return(n/1e4).toFixed(1)+'万';return Number(n).toLocaleString()}
const clr=s=>s==='excellent'?'#67c23a':s==='good'?'#409eff':'#e6a23c'

async function getToken(){return (await axios.post(`${API}/api/v1/auth/login`,{username:'admin',password:'admin123'})).data.access_token}

async function start(){
  const r=rid.value.trim();if(!r)return
  loading.value=true;collecting.value=true
  const token=await getToken();const H={Authorization:`Bearer ${token}`}
  const poll=async()=>{
    try{
      const resp=await axios.get(`${API}/api/v1/analytics/room/${r}/full`,{headers:H});const d=resp.data
      if(d.current)cur.value=d.current;if(d.summary)summary.value=d.summary
      if(d.scores)scores.value=d.scores;if(d.prediction)pred.value=d.prediction
      if(d.viewers)viewers.value=d.viewers;if(d.times)times.value=d.times
      if(d.anomalies)anomalies.value=d.anomalies||[];pts.value=d.data_points||0
      updateCharts()
    }catch(e){}
  }
  await poll()
  clearInterval(timer);timer=setInterval(poll,6000)
  loading.value=false
}

function updateCharts(){
  const v=viewers.value,t=times.value,p=pred.value
  if(!c1.value||v.length<2)return
  if(!i1)i1=echarts.init(c1.value)
  const preds=p.predictions||[];const pt=preds.map((_,i)=>`+${(i+1)*6}s`)
  i1.setOption({
    tooltip:{trigger:'axis'},legend:{data:['实际','预测','异常'],bottom:0},
    xAxis:{type:'category',data:[...t,...pt],axisLabel:{rotate:45,fontSize:10}},
    yAxis:{type:'value',axisLabel:{formatter:x=>fmt(x)}},
    series:[
      {name:'实际',type:'line',data:[...v,...Array(preds.length).fill(null)],
        smooth:true,areaStyle:{opacity:0.2},lineStyle:{color:'#f56c6c',width:2.5},
        markLine:{data:[{type:'average',name:'均值',label:{formatter:p=>fmt(p.value)}}]}},
      {name:'预测',type:'line',data:[...Array(v.length).fill(null),...preds],
        smooth:true,lineStyle:{color:'#409eff',width:2,type:'dashed'},areaStyle:{color:'rgba(64,158,255,0.06)'}},
      {name:'异常',type:'scatter',data:(anomalies.value||[]).map(a=>[a.index,a.value]),
        symbolSize:14,itemStyle:{color:'#f56c6c',borderColor:'#fff',borderWidth:2}}
    ],grid:{left:70,right:30,top:20,bottom:45}
  })
  if(!c2.value||!scores.value.length)return
  if(!i2)i2=echarts.init(c2.value)
  i2.setOption({
    tooltip:{},radar:{indicator:scores.value.map(s=>({name:s.name,max:100})),center:['50%','55%'],radius:'65%'},
    series:[{type:'radar',data:[{value:scores.value.map(s=>s.score),name:'评分',areaStyle:{color:'rgba(245,108,108,0.3)'}}]}]})
}

onUnmounted(()=>{clearInterval(timer);i1?.dispose();i2?.dispose()})
</script>

<style scoped>
.page{max-width:1500px;margin:0 auto}
.header{display:flex;align-items:center;gap:12px;margin-bottom:20px;flex-wrap:wrap}
.header h2{margin:0;font-size:20px}
.live{color:#67c23a;font-size:13px;animation:blink 1.5s infinite}@keyframes blink{0%,100%{opacity:1}50%{opacity:0.4}}
.kpi-row{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin-bottom:20px}
.kpi{border-radius:12px;padding:18px 12px;text-align:center;color:#fff}
.kpi b{display:block;font-size:24px;margin-bottom:4px}
.k1{background:linear-gradient(135deg,#667eea,#764ba2)}.k2{background:linear-gradient(135deg,#f093fb,#f5576c)}
.k3{background:linear-gradient(135deg,#4facfe,#00f2fe);color:#333}.k4{background:linear-gradient(135deg,#43e97b,#38f9d7);color:#333}
.k5{background:linear-gradient(135deg,#fa709a,#fee140);color:#333}.k6{background:linear-gradient(135deg,#a18cd1,#fbc2eb)}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.panel{background:#fff;border-radius:12px;padding:20px;box-shadow:0 2px 12px rgba(0,0,0,0.06)}.panel.wide{grid-column:1/-1}
.pt{font-size:15px;font-weight:600;color:#303133;margin-bottom:12px}
.score-list{max-height:340px;overflow-y:auto}.sr{margin-bottom:14px}.sr-h{display:flex;justify-content:space-between;font-size:13px;margin-bottom:2px}.sr-d{font-size:12px;color:#909399;margin-top:2px}
.badge{padding:1px 8px;border-radius:10px;font-size:11px;font-weight:600}
.badge.excellent{background:#f0f9eb;color:#67c23a}.badge.good{background:#ecf5ff;color:#409eff}.badge.normal{background:#fdf6ec;color:#e6a23c}
</style>
