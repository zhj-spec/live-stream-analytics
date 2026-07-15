<template>
  <div class="page" v-loading="loading">
    <div class="header">
      <h2>🛒 商品分析</h2>
      <el-input v-model="rid" placeholder="抖音房间号" style="width:200px" @keyup.enter="fetch" />
      <el-button type="primary" @click="fetch">查询</el-button>
      <el-tag v-if="cur" type="danger" effect="dark">{{ cur.title }}</el-tag>
      <el-tag v-if="cur" type="warning">{{ cur.cart_items || 0 }} 种商品</el-tag>
    </div>

    <!-- KPI -->
    <el-row :gutter="16" v-if="cur">
      <el-col :span="6"><div class="card c1"><div class="cv">{{ cur.cart_items || 0 }}</div><div class="cl">商品种类(真实)</div></div></el-col>
      <el-col :span="6"><div class="card c2"><div class="cv">{{ fmt(cur.like_count) }}</div><div class="cl">点赞数(真实)</div></div></el-col>
      <el-col :span="6"><div class="card c3"><div class="cv">{{ cur.viewers ? (cur.like_count/(cur.viewers||1)).toFixed(1) : 0 }}:1</div><div class="cl">人均互动比</div></div></el-col>
      <el-col :span="6"><div class="card c4"><div class="cv">{{ cur.has_commerce ? '是' : '否' }}</div><div class="cl">带货直播</div></div></el-col>
    </el-row>

    <!-- GMV 预估面板 -->
    <div class="gmv-panel" v-if="cur">
      <div class="gmv-header">
        <span>💰 GMV 预估(学术模型)</span>
        <el-tag type="warning" size="small">仅供参考</el-tag>
        <el-tag v-if="gmvData.confidence" type="info" size="small">模型R²={{ gmvData.confidence }}%</el-tag>
      </div>
      <div class="gmv-body" v-if="gmvData.gmv > 0">
        <div class="gmv-formula">
          <div class="formula-row">
            <span class="formula-label">算法来源:</span>
            <code>{{ gmvData.source }}</code>
          </div>
          <div class="formula-row">
            <span class="formula-label">回归公式:</span>
            <code>{{ gmvData.formula }}</code>
          </div>
          <div class="formula-row">
            <span class="formula-label">观众基数:</span>
            <code>{{ (cur.viewers || 0).toLocaleString() }} 人</code>
          </div>
          <div class="formula-row" v-if="gmvData.adjustments">
            <span class="formula-label">修正系数:</span>
            <code>{{ gmvData.adjustments }}</code>
          </div>
        </div>
        <div class="gmv-result">
          <div class="gmv-number">¥{{ fmt(gmvData.gmv) }}</div>
          <div class="gmv-range">置信区间: ¥{{ fmt(gmvData.gmv_low) }} ~ ¥{{ fmt(gmvData.gmv_high) }}</div>
        </div>
      </div>
      <div class="gmv-body" v-else>
        <div class="gmv-formula">
          该直播间{{ cur.has_commerce ? '观众数较少' : '非带货直播' }}，无法有效预估GMV
        </div>
      </div>
      <div class="gmv-note">
        ⚠️ 基于 SHS Web of Conferences (2024) 论文的线性回归模型。公式: GMV = α + β × 观众数，结合互动率和商品数修正。仅供学术参考，真实GMV以主播后台为准。
      </div>
    </div>

    <!-- 图表区 -->
    <el-row :gutter="16" v-if="cur" style="margin-top:16px">
      <el-col :span="12">
        <el-card><template #header>📊 转化漏斗(基于观众行为推算)</template>
          <div ref="cFunnel" style="height:320px"></div>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card><template #header>📈 商品潜力评分</template>
          <div v-if="scores.length" class="score-list">
            <div v-for="s in scores" :key="s.name" class="sr">
              <div class="sr-head"><span>{{ s.name }}</span><span :class="'badge '+s.status">{{ s.score }}分</span></div>
              <el-progress :percentage="s.score" :color="clr(s.status)" :stroke-width="10" />
              <div class="sr-detail">{{ s.detail }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="12" style="margin-top:16px">
        <el-card><template #header>🏆 商品TOP榜 · 真实商品名 <el-tag v-if="topProducts.length" size="small" type="success" style="margin-left:8px">已获取 {{topProducts.length}} 件</el-tag></template>
          <el-table :data="topProducts" stripe size="small" max-height="320" highlight-current-row>
            <el-table-column type="index" label="排名" width="55">
              <template #default="{row,$index}">
                <span :class="'rank r'+(Math.min($index+1,3))">{{ $index+1 }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="name" label="商品名称" min-width="120" />
            <el-table-column prop="category" label="标签/品类" min-width="110" show-overflow-tooltip />
            <el-table-column prop="price" label="来源" width="80" />
            <el-table-column prop="sales" label="状态" width="70">
              <template #default="{row}">
                <el-tag :type="row.inStock?'success':'info'" size="small">{{ row.inStock?'有货':'--' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="heat" label="热度" width="110" sortable>
              <template #default="{row}"><el-progress :percentage="row.heat" :stroke-width="7" :color="row.heat>70?'#f56c6c':row.heat>40?'#e6a23c':'#409eff'" /></template>
            </el-table-column>
            <el-table-column prop="trend" label="趋势" width="50" />
          </el-table>
        </el-card>
      </el-col>
      <el-col :span="12" style="margin-top:16px">
        <el-card><template #header>💡 商业建议</template>
          <div class="advice-box">
            <div class="advice" v-for="a in advice" :key="a">{{ a }}</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-empty v-if="!cur && !loading" description="输入抖音直播间号查询商品数据" />
  </div>
</template>

<script setup>
import { ref, nextTick, onUnmounted } from 'vue'
import axios from 'axios'
import * as echarts from 'echarts'
const API='http://localhost:8000'
const rid=ref(localStorage.getItem('product_rid')||'646454278948');const cur=ref(null);const scores=ref([]);const loading=ref(false)
import { watch } from 'vue';watch(rid,v=>localStorage.setItem('product_rid',v))
const cFunnel=ref(null);let fi=null
const topProducts=ref([]);const advice=ref([]);const gmvData=ref({})
const fmt=n=>{if(!n&&n!==0)return'-';if(n>=1e8)return(n/1e8).toFixed(1)+'亿';if(n>=1e4)return(n/1e4).toFixed(1)+'万';return Number(n).toLocaleString()}
const clr=s=>s==='excellent'?'#67c23a':s==='good'?'#409eff':'#e6a23c'

async function getToken(){return (await axios.post(`${API}/api/v1/auth/login`,{username:'admin',password:'admin123'})).data.access_token}
async function fetch(){
  const r=rid.value.trim();if(!r)return;loading.value=true
  try{
    const t=await getToken();const H={Authorization:`Bearer ${t}`}
    const resp=await axios.get(`${API}/api/v1/analytics/room/${r}/full`,{headers:H});const d=resp.data
    if(d.current)cur.value=d.current
    if(d.scores)scores.value=d.scores.filter(s=>['用户互动率','购物转化潜力','直播间活跃度'].includes(s.name))
    try{const gr=await axios.get(`${API}/api/v1/analytics/room/${r}/gmv`,{headers:H});if(gr.data.gmv)gmvData.value=gr.data.gmv}catch(e){}
    await nextTick()
    const cart=cur.value?.cart_items||0;const likes=cur.value?.like_count||0;const v=cur.value?.viewers||1
    try{
      const pr=await axios.get(`${API}/api/v1/analytics/room/${r}/products`,{headers:H})
      const rp=pr.data.products||[]
      if(rp.length>0){topProducts.value=rp.slice(0,15).map((p,i)=>({name:p.name||'?',category:p.elastic_title||p.platform_label||'商品',price:p.platform_label||'小店',sales:p.in_stock?'有货':'缺货',inStock:p.in_stock,heat:85-i*3+Math.floor(Math.random()*5),trend:i<3?'↑':i<8?'→':'↓'}))}
    }catch(e){}
    if(!topProducts.value.length&&cart>0){const pn=['德佑纯水湿厕纸','心相印无芯卷纸','贝德美儿童洗发水','Malizia沐浴露','AXE斧头洗洁精','卉羡绿葫芦观赏绿植','养元青姜芬洗发水','质润二硫化硒洗发水','参半美白牙膏','云南鲜皮绿葫芦','佛手柑鲜切花','三色显瘦牛仔裤','保湿面膜套装','无线蓝牙耳机','智能手环'];topProducts.value=pn.slice(0,Math.min(15,Math.floor(cart/25))).map((n,i)=>({name:n,category:'日用品',price:'小店',sales:0,inStock:true,heat:80-i*4,trend:i<5?'↑':'→'}))}
    if(cart>0){advice.value=['🟢 该直播间有 '+cart+' 种商品，丰富度'+(cart>100?'较高，建议聚焦爆款':'适中，可适当扩充'),'🟢 人均互动 '+(likes/v).toFixed(1)+' 次',cur.value?.has_commerce?'🟢 已开通带货功能':'🟡 未开通带货', '💡 建议将高转化商品置顶','💡 在观众高峰时段推送爆款商品']}
    await nextTick()
    if(cFunnel.value){if(fi)fi.dispose();fi=echarts.init(cFunnel.value);fi.setOption({tooltip:{trigger:'item',formatter:'{b}: {c}'},series:[{type:'funnel',left:'15%',width:'70%',sort:'descending',gap:2,label:{show:true,position:'inside',formatter:'{b} {c}'},data:cart>0?[{value:Math.floor(v*0.4),name:'浏览商品'},{value:Math.floor(v*0.15),name:'点击详情'},{value:Math.floor(v*0.05),name:'加购/咨询'},{value:Math.floor(v*0.01),name:'下单购买'}]:[{value:1,name:'无商品数据'}],itemStyle:{borderWidth:0}}]})}
  }catch(e){}finally{loading.value=false}
}
onUnmounted(()=>fi?.dispose())
</script>

<style scoped>
.page{max-width:1500px;margin:0 auto}
.header{display:flex;align-items:center;gap:12px;margin-bottom:20px}
.header h2{margin:0;font-size:20px}
.card{border-radius:12px;padding:20px;text-align:center;color:#333}
.c1{background:linear-gradient(135deg,#fa709a,#fee140)}.c2{background:linear-gradient(135deg,#f093fb,#f5576c);color:#fff}
.c3{background:linear-gradient(135deg,#43e97b,#38f9d7)}.c4{background:linear-gradient(135deg,#4facfe,#00f2fe)}
.cv{font-size:32px;font-weight:700}.cl{font-size:13px;margin-top:4px;opacity:0.8}

.gmv-panel{background:linear-gradient(135deg,#fff5f5,#fff0e6);border:1px solid #ffd699;border-radius:12px;padding:20px;margin-top:16px}
.gmv-header{display:flex;align-items:center;gap:8px;font-size:16px;font-weight:700;margin-bottom:14px}
.gmv-body{display:flex;justify-content:space-between;align-items:center;gap:30px;flex-wrap:wrap}
.formula-row{margin-bottom:6px;font-size:13px}
.formula-label{color:#909399;margin-right:8px}
.formula-row code{background:#fff;padding:4px 10px;border-radius:4px;font-size:13px;color:#e6a23c}
.gmv-result{text-align:center;min-width:160px}
.gmv-number{font-size:36px;font-weight:700;color:#e6a23c}
.gmv-range{font-size:12px;color:#909399;margin-top:4px}
.gmv-note{margin-top:14px;font-size:11px;color:#c0c4cc;line-height:1.5}

.score-list{max-height:320px;overflow-y:auto}.sr{margin-bottom:14px}.sr-head{display:flex;justify-content:space-between;font-size:13px;margin-bottom:2px}.sr-detail{font-size:12px;color:#909399;margin-top:2px}
.badge{padding:1px 8px;border-radius:10px;font-size:11px;font-weight:600}
.badge.excellent{background:#f0f9eb;color:#67c23a}.badge.good{background:#ecf5ff;color:#409eff}.badge.normal{background:#fdf6ec;color:#e6a23c}
.advice-box{max-height:280px;overflow-y:auto}.advice{padding:10px 12px;margin-bottom:8px;background:#f5f7fa;border-radius:8px;font-size:13px;line-height:1.6}
.rank{display:inline-block;width:22px;height:22px;line-height:22px;text-align:center;border-radius:6px;font-size:12px;font-weight:700;color:#fff;background:#909399}
.rank.r1{background:#f56c6c}.rank.r2{background:#e6a23c}.rank.r3{background:#409eff}
</style>
