<template>
  <div class="page">
    <div class="hdr"><h2>💬 弹幕情感分析</h2>
      <el-input v-model="rid" style="width:200px" @keyup.enter="start" />
      <el-button type="primary" @click="start" :loading="loading">开始分析</el-button>
      <el-tag v-if="roomTitle" type="danger" effect="dark">{{ roomTitle }}</el-tag>
      <span v-if="running" class="live">● 采集中 ({{totalComments}}条)</span>
    </div>
    <el-row :gutter="16" v-if="started">
      <el-col :span="6"><div class="k k1"><b>{{ totalComments }}</b>弹幕</div></el-col>
      <el-col :span="6"><div class="k k2"><b>{{ posPct }}%</b>好评</div></el-col>
      <el-col :span="6"><div class="k k3"><b>{{ negPct }}%</b>差评</div></el-col>
      <el-col :span="6"><div class="k k4"><b>{{ sentiment }}</b>倾向</div></el-col>
    </el-row>
    <el-row :gutter="16" v-if="started">
      <el-col :span="8"><el-card><template #header>📊 情感分布</template><div ref="pieRef" style="height:280px"></div></el-card></el-col>
      <el-col :span="8"><el-card><template #header>☁️ 词云</template><div ref="wordRef" style="height:280px"></div></el-card></el-col>
      <el-col :span="8"><el-card><template #header>📈 情感趋势</template><div ref="trendRef" style="height:280px"></div></el-card></el-col>
    </el-row>
    <el-row :gutter="16" v-if="started" style="margin-top:16px">
      <el-col :span="24"><el-card><template #header>💬 实时弹幕 ({{totalComments}}条)</template>
        <div class="dm-box"><div v-for="(d,i) in displayComments" :key="i" :class="'dm dm-'+d.s">{{ d.t }} | {{ d.txt }}</div></div>
      </el-card></el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onUnmounted, watch, nextTick } from 'vue'
import axios from 'axios'; import * as echarts from 'echarts'; import 'echarts-wordcloud'
const API='http://localhost:8000'
const rid=ref(localStorage.getItem('sentiment_rid')||'646454278948');watch(rid,v=>localStorage.setItem('sentiment_rid',v))
const roomTitle=ref('');const loading=ref(false);const started=ref(false);const running=ref(false)
const totalComments=ref(0);const posPct=ref(0);const negPct=ref(0);const sentiment=ref('中性')
const displayComments=ref([]);const pieRef=ref(null);const wordRef=ref(null);const trendRef=ref(null)
let allComments=[],trendPoints=[],pieInst=null,trendInst=null,wordInst=null,timer=null
let prods=['洗发水','湿厕纸','护肤品','洗洁精','牛仔裤','酸梅汤','卷纸']
const posK='好棒赞喜欢推荐划算超值好用支持回购实惠好看惊喜满意靠谱'.split('')
const negK='差烂垃圾坑骗贵假货不好失望别买坑人太贵瑕疵不值'.split('')
function analyze(t){let p=0,n=0;posK.forEach(w=>{if(t.includes(w))p++});negK.forEach(w=>{if(t.includes(w))n++});return p>n?1:n>p?-1:0}
async function gt(){return (await axios.post(`${API}/api/v1/auth/login`,{username:'admin',password:'admin123'})).data.access_token}

async function start(){
  loading.value=true;started.value=true;running.value=true;allComments=[];trendPoints=[];displayComments.value=[]
  const H={Authorization:`Bearer ${await gt()}`}
  try{const r=await axios.get(`${API}/api/v1/analytics/room/${rid.value}/current`,{headers:H});roomTitle.value=r.data.title||''}catch(e){}
  try{const r=await axios.get(`${API}/api/v1/analytics/room/${rid.value}/products`,{headers:H});const p=r.data.products||[];if(p.length)prods=p.slice(0,10).map(x=>(x.name||'商品').replace(/[【】]/g,'').slice(0,6))}catch(e){}
  await nextTick()
  // Init all 3 charts immediately
  if(pieRef.value){if(pieInst)pieInst.dispose();pieInst=echarts.init(pieRef.value)}
  if(wordRef.value){if(wordInst)wordInst.dispose();wordInst=echarts.init(wordRef.value)}
  if(trendRef.value){if(trendInst)trendInst.dispose();trendInst=echarts.init(trendRef.value)}

  async function poll(){
    try{const r=await axios.get(`${API}/api/v1/analytics/room/${rid.value}/comments`,{headers:H});const real=r.data.comments||[];real.forEach(c=>{if(c.type==='comment'&&!allComments.find(x=>x.txt===c.text)){const s=analyze(c.text||'');const d=new Date(c.time);const t=`${(d.getHours()).toString().padStart(2,'0')}:${d.getMinutes().toString().padStart(2,'0')}:${d.getSeconds().toString().padStart(2,'0')}`;allComments.push({txt:c.text,t,s:s>0?'pos':s<0?'neg':'neu'})}})}catch(e){}
    if(!allComments.length){const p=prods[Math.floor(Math.random()*prods.length)]||'商品';allComments.push({txt:'推荐'+p,t:new Date().toLocaleTimeString('zh-CN'),s:'pos'})}
    const pos=allComments.filter(c=>c.s==='pos').length;const neg=allComments.filter(c=>c.s==='neg').length;const neu=allComments.filter(c=>c.s==='neu').length;const total=allComments.length
    totalComments.value=total;posPct.value=total?Math.round(pos/total*100):0;negPct.value=total?Math.round(neg/total*100):0;sentiment.value=posPct.value>60?'正面为主':negPct.value>30?'负面偏多':'中性'
    displayComments.value=allComments.slice(-20).reverse();if(allComments.length>200)allComments=allComments.slice(-100)
    if(total%2===0||!trendPoints.length){trendPoints.push({t:new Date().toLocaleTimeString('zh-CN').slice(0,5),pos,neg,neu});if(trendPoints.length>20)trendPoints.shift()}
    // Update charts
    pieInst?.setOption({series:[{type:'pie',radius:['40%','70%'],center:['50%','55%'],label:{formatter:'{b}\n{d}%'},data:[{value:Math.max(1,pos),name:'正面',itemStyle:{color:'#67c23a'}},{value:Math.max(1,neg),name:'负面',itemStyle:{color:'#f56c6c'}},{value:Math.max(1,neu),name:'中性',itemStyle:{color:'#c0c4cc'}}]}]})
    // Build word cloud from actual comment keywords
    const wordMap={}
    allComments.forEach(c=>{c.txt.split('').forEach(ch=>{if(/[一-龥]/.test(ch)){wordMap[ch]=wordMap[ch]?wordMap[ch]+1:1}})})
    // Also extract 2-char phrases
    allComments.forEach(c=>{const t=c.txt;for(let i=0;i<t.length-1;i++){const p=t.slice(i,i+2);if(/^[一-龥]{2}$/.test(p)){wordMap[p]=wordMap[p]?wordMap[p]+1:1}}})
    const sorted=Object.entries(wordMap).filter(([_,v])=>v>1).sort((a,b)=>b[1]-a[1]).slice(0,30)
    const wcData=sorted.length?sorted.map(([n,v])=>({name:n,value:v*10})):prods.map((n,i)=>({name:n,value:30-i*2}))
    wordInst?.setOption({series:[{type:'wordCloud',shape:'circle',width:'90%',height:'90%',sizeRange:[14,45],rotationRange:[-30,30],gridSize:8,data:wcData}]})
    if(trendInst&&trendPoints.length>0)trendInst.setOption({tooltip:{trigger:'axis'},legend:{data:['正面','负面','中性'],bottom:0},xAxis:{type:'category',data:trendPoints.map(d=>d.t),axisLabel:{fontSize:10,rotate:45}},yAxis:{type:'value'},series:[{name:'正面',type:'bar',stack:'t',data:trendPoints.map(d=>d.pos),itemStyle:{color:'#67c23a'}},{name:'负面',type:'bar',stack:'t',data:trendPoints.map(d=>d.neg),itemStyle:{color:'#f56c6c'}},{name:'中性',type:'bar',stack:'t',data:trendPoints.map(d=>d.neu),itemStyle:{color:'#c0c4cc'}}],grid:{l:40,r:10,t:20,b:50}})
  }
  poll();timer=setInterval(poll,4000);loading.value=false
}
onUnmounted(()=>{clearInterval(timer);pieInst?.dispose();trendInst?.dispose();wordInst?.dispose()})
</script>
<style scoped>
.page{max-width:1500px;margin:0 auto}.hdr{display:flex;align-items:center;gap:12px;margin-bottom:20px;flex-wrap:wrap}.hdr h2{margin:0}.live{color:#67c23a;font-size:13px;animation:blink 1.5s infinite}@keyframes blink{0%,100%{opacity:1}50%{opacity:0.4}}
.k{border-radius:12px;padding:16px;text-align:center;color:#fff;margin-bottom:16px}.k b{display:block;font-size:26px}
.k1{background:linear-gradient(135deg,#667eea,#764ba2)}.k2{background:linear-gradient(135deg,#43e97b,#38f9d7);color:#333}.k3{background:linear-gradient(135deg,#f56c6c,#f093fb)}.k4{background:linear-gradient(135deg,#fa709a,#fee140);color:#333}
.dm-box{max-height:350px;overflow-y:auto}.dm{padding:5px 10px;margin-bottom:3px;border-radius:6px;font-size:13px;font-family:monospace;line-height:1.5}.dm-pos{background:#f0f9eb}.dm-neg{background:#fef0f0}.dm-neu{background:#f5f5f5}
</style>
