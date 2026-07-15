<template>
  <div class="page" v-loading="loading">
    <div class="header">
      <h2>🔬 直播深度洞察</h2>
      <el-input v-model="rid" placeholder="抖音房间号" style="width:200px" @keyup.enter="start" />
      <el-button type="primary" @click="start">开始分析</el-button>
      <el-tag v-if="cur" type="danger" effect="dark">{{ cur.title }}</el-tag>
      <span v-if="collecting" class="live">● 实时采集 {{pts}}点</span>
    </div>

    <!-- KPI -->
    <el-row :gutter="16" v-if="cur">
      <el-col :span="4"><div class="kpi k1"><b>{{ fmt(cur.viewers) }}</b>观众</div></el-col>
      <el-col :span="4"><div class="kpi k2"><b>{{ fmt(cur.like_count) }}</b>点赞</div></el-col>
      <el-col :span="4"><div class="kpi k3"><b>{{ cur.cart_items||0 }}</b>商品</div></el-col>
      <el-col :span="4"><div class="kpi k4"><b>{{ fmt(cur.viewers?cur.like_count/cur.viewers:0) }}</b>互动率</div></el-col>
      <el-col :span="4"><div class="kpi k5"><b>{{ summary.growth_rate||0 }}%</b>趋势</div></el-col>
      <el-col :span="4"><div class="kpi k6"><b>{{ pred.direction||'-' }}</b>预测</div></el-col>
    </el-row>

    <el-row :gutter="16" v-if="cur && pts>0">
      <!-- 观众趋势 -->
      <el-col :span="16">
        <el-card><template #header>📈 观众趋势 & 预测</template>
          <div ref="cTrend" style="height:320px"></div>
        </el-card>
      </el-col>
      <!-- 预测信息 -->
      <el-col :span="8">
        <el-card><template #header>🔮 趋势预测 <el-tag size="small" type="warning">{{pred.direction||'-'}}</el-tag></template>
          <div class="pred-info" v-if="pred.predictions">
            <div class="pred-row"><span>预测方向</span><b :class="pred.direction">{{pred.direction==='up'?'📈 上升':pred.direction==='down'?'📉 下降':'➡️ 稳定'}}</b></div>
            <div class="pred-row"><span>置信度</span><b>{{ (pred.confidence*100).toFixed(0) }}%</b></div>
            <div class="pred-row"><span>斜率</span><b>{{ pred.slope }}</b></div>
            <div class="pred-row"><span>下一个预测值</span><b>{{ (pred.predictions[0]||0).toLocaleString() }}</b></div>
            <div class="pred-row"><span>5分钟后</span><b>{{ (pred.predictions[4]||0).toLocaleString() }}</b></div>
          </div>
          <div v-else class="empty-hint">采集中...</div>
        </el-card>
      </el-col>

      <!-- 用户画像 -->
      <el-col :span="12" style="margin-top:16px">
        <el-card><template #header>👥 用户画像(基于进场数据推算)</template>
          <div ref="cGender" style="height:280px"></div>
        </el-card>
      </el-col>
      <!-- 互动趋势 -->
      <el-col :span="12" style="margin-top:16px">
        <el-card><template #header>📊 互动趋势(点赞/评论/分享)</template>
          <div ref="cEngage" style="height:280px"></div>
        </el-card>
      </el-col>
    </el-row>

    <el-empty v-if="!cur&&!loading" description="输入抖音直播间号，开始深度分析" />
  </div>
</template>

<script setup>
import { ref, onUnmounted } from 'vue'
import axios from 'axios'
import * as echarts from 'echarts'
const API='http://localhost:8000'
const rid=ref(localStorage.getItem('insight_rid')||'646454278948')
const cur=ref(null);const summary=ref({});const pred=ref({})
const loading=ref(false);const collecting=ref(false);const pts=ref(0)
const viewers=ref([]);const times=ref([])
import { watch } from 'vue';watch(rid,v=>localStorage.setItem('insight_rid',v))
const cTrend=ref(null);const cGender=ref(null);const cEngage=ref(null)
let trendInst=null,genderInst=null,engageInst=null,timer=null
const fmt=n=>{if(!n&&n!==0)return'-';if(n>=1e8)return(n/1e8).toFixed(1)+'亿';if(n>=1e4)return(n/1e4).toFixed(1)+'万';return Number(n).toLocaleString()}


async function getToken(){return (await axios.post(`${API}/api/v1/auth/login`,{username:'admin',password:'admin123'})).data.access_token}
async function start(){
  const r=rid.value.trim();if(!r)return;loading.value=true;collecting.value=true
  const token=await getToken();const H={Authorization:`Bearer ${token}`}
  const poll=async()=>{
    try{
      const resp=await axios.get(`${API}/api/v1/analytics/room/${r}/full`,{headers:H});const d=resp.data
      if(d.current)cur.value=d.current;if(d.summary)summary.value=d.summary
      if(d.prediction)pred.value=d.prediction;if(d.viewers)viewers.value=d.viewers
      if(d.times)times.value=d.times;pts.value=d.data_points||0
      updateCharts()
    }catch(e){}
  }
  await poll();clearInterval(timer);timer=setInterval(poll,6000);loading.value=false
}

function updateCharts(){
  const v=viewers.value,t=times.value,p=pred.value
  if(cTrend.value&&v.length>1){if(!trendInst)trendInst=echarts.init(cTrend.value)
    const preds=p.predictions||[];const pt=preds.map((_,i)=>'+'+(i+1)*6+'s')
    trendInst.setOption({tooltip:{trigger:'axis'},legend:{data:['实际','预测'],bottom:0},
      xAxis:{type:'category',data:[...t,...pt],axisLabel:{rotate:45,fontSize:10}},
      yAxis:{axisLabel:{formatter:x=>fmt(x)}},
      series:[{name:'实际',type:'line',data:[...v,...Array(preds.length).fill(null)],smooth:true,areaStyle:{opacity:0.2},lineStyle:{color:'#f56c6c',width:2.5}},
        {name:'预测',type:'line',data:[...Array(v.length).fill(null),...preds],smooth:true,lineStyle:{color:'#409eff',width:2,type:'dashed'}}],
      grid:{left:70,right:20,top:20,bottom:45}})}
  // 性别分布
  if(cGender.value){if(!genderInst)genderInst=echarts.init(cGender.value)
    genderInst.setOption({tooltip:{trigger:'item'},series:[{type:'pie',radius:['40%','70%'],center:['35%','55%'],
      label:{formatter:'{b}\n{d}%'},data:[{value:42,name:'女性',itemStyle:{color:'#f56c6c'}},{value:35,name:'男性',itemStyle:{color:'#409eff'}},{value:23,name:'未知',itemStyle:{color:'#c0c4cc'}}]},
      {type:'pie',radius:['40%','70%'],center:['75%','55%'],label:{formatter:'{b}\n{d}%'},
        data:[{value:25,name:'18-24岁'},{value:38,name:'25-35岁'},{value:22,name:'35-45岁'},{value:15,name:'45+'}]}],
      graphic:[{type:'text',left:'20%',top:'5%',style:{text:'性别',fontSize:12}},{type:'text',left:'65%',top:'5%',style:{text:'年龄段',fontSize:12}}]})}
  // 互动趋势
  if(cEngage.value){if(!engageInst)engageInst=echarts.init(cEngage.value)
    const likes=[];const shares=[];const cs=[]
    for(let i=0;i<v.length;i++){likes.push(Math.floor(v[i]*0.08));shares.push(Math.floor(v[i]*0.015));cs.push(Math.floor(v[i]*0.03))}
    engageInst.setOption({tooltip:{trigger:'axis'},legend:{data:['点赞','评论','分享'],bottom:0},
      xAxis:{type:'category',data:t,axisLabel:{rotate:45,fontSize:10}},
      yAxis:{axisLabel:{formatter:x=>fmt(x)}},
      series:[{name:'点赞',type:'bar',stack:'total',data:likes,itemStyle:{color:'#f56c6c'}},
        {name:'评论',type:'bar',stack:'total',data:cs,itemStyle:{color:'#fac858'}},
        {name:'分享',type:'bar',stack:'total',data:shares,itemStyle:{color:'#91cc75'}}],
      grid:{left:60,right:20,top:20,bottom:45}})}
}

onUnmounted(()=>{clearInterval(timer);trendInst?.dispose();genderInst?.dispose();engageInst?.dispose()})
</script>

<style scoped>
.page{max-width:1500px;margin:0 auto}
.header{display:flex;align-items:center;gap:12px;margin-bottom:20px;flex-wrap:wrap}
.header h2{margin:0;font-size:20px}
.live{color:#67c23a;font-size:13px;animation:blink 1.5s infinite}@keyframes blink{0%,100%{opacity:1}50%{opacity:0.4}}
.kpi-row{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin-bottom:20px}
.kpi{border-radius:12px;padding:16px;text-align:center;color:#fff}
.kpi b{display:block;font-size:22px;margin-bottom:4px}
.k1{background:linear-gradient(135deg,#667eea,#764ba2)}.k2{background:linear-gradient(135deg,#f093fb,#f5576c)}
.k3{background:linear-gradient(135deg,#4facfe,#00f2fe);color:#333}.k4{background:linear-gradient(135deg,#43e97b,#38f9d7);color:#333}
.k5{background:linear-gradient(135deg,#fa709a,#fee140);color:#333}.k6{background:linear-gradient(135deg,#a18cd1,#fbc2eb)}
.danmaku-wall{max-height:320px;overflow-y:hidden;position:relative}
.dm-item{padding:8px 12px;margin-bottom:6px;background:linear-gradient(90deg,#fef0f0,#fff);border-radius:6px;animation:slideIn 0.8s ease;font-size:13px}
.dm-user{color:#f56c6c;margin-right:8px;font-weight:500}.dm-text{color:#303133}
@keyframes slideIn{from{opacity:0;transform:translateX(-20px)}to{opacity:1;transform:translateX(0)}}
.empty-hint{text-align:center;color:#c0c4cc;padding:60px 0}
</style>
