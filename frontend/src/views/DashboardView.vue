<template>
  <div class="dashboard">
    <!-- Top: Room Input -->
    <el-card class="input-card" shadow="hover">
      <div class="input-row">
        <el-tag type="danger" size="large" style="margin-right:8px">抖音</el-tag>
        <el-input v-model="roomId" placeholder="输入直播间号" @keyup.enter="addRoom" style="width:260px" />
        <el-button type="primary" @click="addRoom">加入监控</el-button>
        <span class="tip">回车或点击加入</span>
      </div>
    </el-card>

    <!-- Stats Row -->
    <el-row :gutter="16" class="stats-row">
      <el-col :span="6">
        <div class="stat-card rooms">
          <div class="stat-num">{{ data.active_rooms }}</div>
          <div class="stat-label">活跃房间</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card viewers">
          <div class="stat-num">{{ fmt(data.total_viewers) }}</div>
          <div class="stat-label">实时观众</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card gmv">
          <div class="stat-num">{{ data.today_gmv || 0 }}</div>
          <div class="stat-label">购物车商品</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card orders">
          <div class="stat-num">{{ fmt(data.today_orders) }}</div>
          <div class="stat-label">点赞数</div>
        </div>
      </el-col>
    </el-row>

    <!-- Room Table + Charts -->
    <el-row :gutter="16">
      <el-col :span="14">
        <el-card shadow="hover">
          <template #header>
            <span>📺 直播间实时监控</span>
            <el-tag size="small" type="success" style="margin-left:8px">每5秒刷新</el-tag>
            <span style="float:right;color:#909399;font-size:12px">{{ data.note }}</span>
          </template>
          <el-table :data="data.top_rooms" stripe style="width:100%" :default-sort="{prop:'viewers',order:'descending'}">
            <el-table-column label="平台" width="70">
              <template #default>
                <el-tag type="danger" size="small">抖音</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="room_name" label="直播间" min-width="200" show-overflow-tooltip />
            <el-table-column prop="viewers" label="观众" width="130" sortable>
              <template #default="{row}">{{ fmt(row.viewers) }}</template>
            </el-table-column>
            <el-table-column label="状态" width="80">
              <template #default="{row}">
                <span class="live-dot" :class="row.status"></span>
                {{ row.status === 'live' ? '直播' : '离线' }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="70">
              <template #default="{row}">
                <el-button size="small" type="danger" text @click="removeRoom(row)">
                  移除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>

      <!-- Right: Charts -->
      <el-col :span="10">
        <el-card shadow="hover" class="mb-16">
          <template #header>👥 观众分布</template>
          <div ref="pieChart" style="height:280px"></div>
        </el-card>
        <el-card shadow="hover">
          <template #header>📈 监控日志</template>
          <div class="log-box">
            <div v-for="(log, i) in logs" :key="i" class="log-line">
              <span class="log-time">{{ log.time }}</span>
              <span :class="'log-tag ' + log.platform">{{ log.platform }}</span>
              <span>{{ log.msg }}</span>
            </div>
            <div v-if="!logs.length" class="log-empty">等待数据...</div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, nextTick, watch } from 'vue'
import axios from 'axios'
import * as echarts from 'echarts'

const API = 'http://localhost:8000'
const token = ref('')
const platform = ref('douyin')
const roomId = ref('')
const data = reactive({ active_rooms:0, total_viewers:0, today_gmv:0, today_orders:0, top_rooms:[], note:'' })
const logs = ref([])
const pieChart = ref(null)
let chart = null
let timer = null
const addedRooms = ref([]) // Custom rooms

// Format large numbers
function fmt(n) {
  if (!n) return '0'
  if (n >= 100000000) return (n / 100000000).toFixed(1) + '亿'
  if (n >= 10000) return (n / 10000).toFixed(1) + '万'
  return n.toLocaleString()
}

// Login and fetch
async function init() {
  try {
    const r = await axios.post(`${API}/api/v1/auth/login`, { username: 'admin', password: 'admin123' })
    token.value = r.data.access_token
    fetchData()
  } catch(e) {
    // Try auto-register then login
    try {
      await axios.post(`${API}/api/v1/auth/register`, { username:'admin', email:'admin@live.com', password:'admin123', full_name:'Admin' })
    } catch {}
    const r = await axios.post(`${API}/api/v1/auth/login`, { username: 'admin', password: 'admin123' })
    token.value = r.data.access_token
    fetchData()
  }
}

async function fetchData() {
  if (!token.value) return
  try {
    const r = await axios.get(`${API}/api/v1/dashboard/overview`, {
      headers: { Authorization: `Bearer ${token.value}` }
    })
    Object.assign(data, r.data)
    updateChart()
    addLog('数据刷新', `${data.active_rooms}房间 ${fmt(data.total_viewers)}观众`)
  } catch(e) {
    addLog('错误', '获取数据失败')
  }
}

function addLog(tag, msg) {
  const now = new Date()
  const time = `${now.getHours().toString().padStart(2,'0')}:${now.getMinutes().toString().padStart(2,'0')}:${now.getSeconds().toString().padStart(2,'0')}`
  logs.value.unshift({ time, platform: tag, msg })
  if (logs.value.length > 50) logs.value.pop()
}

async function addRoom() {
  const rid = roomId.value.trim()
  if (!rid) return
  try {
    const p = platform.value
    await axios.post(`${API}/api/v1/rooms/monitor?url=${rid}&platform=${p}`, null, {
      headers: { Authorization: `Bearer ${token.value}` }
    })
    addedRooms.value.push({ platform: p, room_id: rid })
    addLog(p, `加入房间 ${rid}`)
    roomId.value = ''
    fetchData()
  } catch(e) {
    addLog('错误', `加入失败: ${e.response?.data?.detail || e.message}`)
  }
}

async function removeRoom(row) {
  try {
    const key = `${row.platform || 'bilibili'}:${row.room_id}`
    await axios.delete(`${API}/api/v1/rooms/monitor/${encodeURIComponent(key)}`, {
      headers: { Authorization: `Bearer ${token.value}` }
    })
    addLog('移除', row.room_name?.slice(0,20) || key)
    fetchData()
  } catch(e) {
    addLog('错误', '移除失败')
  }
}

function updateChart() {
  if (!pieChart.value) return
  if (!chart) {
    chart = echarts.init(pieChart.value)
  }
  const rooms = data.top_rooms || []
  chart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    series: [{
      type: 'pie',
      radius: ['45%', '75%'],
      center: ['50%', '50%'],
      data: rooms.map(r => ({ name: (r.room_name||'?').slice(0,20), value: r.viewers || 0 })),
      label: { formatter: '{b}\n{d}%', fontSize: 11 },
      emphasis: { itemStyle: { shadowBlur: 10, shadowOffsetX: 0, shadowColor: 'rgba(0,0,0,0.5)' } }
    }]
  })
}

onMounted(() => {
  init()
  timer = setInterval(fetchData, 5000)
})

onUnmounted(() => {
  clearInterval(timer)
  if (chart) chart.dispose()
})
</script>

<style scoped>
.dashboard { max-width: 1500px; margin: 0 auto; }
.input-card { margin-bottom: 16px; }
.input-row { display: flex; gap: 8px; align-items: center; }
.tip { color: #c0c4cc; font-size: 12px; margin-left: 8px; }

.stats-row { margin-bottom: 16px; }
.stat-card { text-align: center; padding: 20px 0; border-radius: 10px; color: #fff; }
.stat-card.rooms { background: linear-gradient(135deg, #667eea, #764ba2); }
.stat-card.viewers { background: linear-gradient(135deg, #f093fb, #f5576c); }
.stat-card.gmv { background: linear-gradient(135deg, #4facfe, #00f2fe); }
.stat-card.orders { background: linear-gradient(135deg, #43e97b, #38f9d7); }
.stat-num { font-size: 36px; font-weight: 700; }
.stat-label { font-size: 13px; opacity: 0.85; margin-top: 4px; }

.live-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-right: 4px; }
.live-dot.live { background: #67c23a; box-shadow: 0 0 6px #67c23a; animation: pulse 1.5s infinite; }
.live-dot.offline { background: #c0c4cc; }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }

.mb-16 { margin-bottom: 16px; }

.log-box { max-height: 280px; overflow-y: auto; font-family: monospace; font-size: 12px; }
.log-line { padding: 3px 0; border-bottom: 1px solid #f5f5f5; display: flex; gap: 8px; }
.log-time { color: #909399; flex-shrink: 0; }
.log-tag { flex-shrink: 0; padding: 0 4px; border-radius: 3px; font-size: 11px; }
.log-tag.douyin { background: #fef0f0; color: #f56c6c; }
.log-tag.bilibili { background: #ecf5ff; color: #409eff; }
.log-tag.数据刷新 { background: #f0f9eb; color: #67c23a; }
.log-tag.错误 { background: #fdf6ec; color: #e6a23c; }
.log-empty { color: #c0c4cc; text-align: center; padding: 40px 0; }
</style>
