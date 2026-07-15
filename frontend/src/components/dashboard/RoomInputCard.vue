<template>
  <el-card class="room-input-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span class="card-title">🔍 监控直播间</span>
        <el-button size="small" text type="primary" @click="showTips = !showTips">
          {{ showTips ? '收起' : '帮助' }}
        </el-button>
      </div>
    </template>

    <!-- Input form -->
    <div class="input-row">
      <el-input
        v-model="inputUrl"
        placeholder="粘贴直播间链接（从浏览器地址栏复制），或直接输入房间号"
        clearable
        size="default"
        @keyup.enter="startMonitor"
      >
        <template #prepend>
          <el-select
            v-model="inputPlatform"
            placeholder="自动识别"
            clearable
            style="width: 120px"
          >
            <el-option
              v-for="p in platforms"
              :key="p.id"
              :label="p.name"
              :value="p.id"
            />
          </el-select>
        </template>
      </el-input>
      <el-button
        type="primary"
        :loading="monitoring"
        :icon="VideoCamera"
        @click="startMonitor"
      >
        开始监控
      </el-button>
      <el-button :icon="Search" @click="lookupRoom">查询信息</el-button>
    </div>

    <!-- Cookie input for Douyin -->
    <div v-if="inputPlatform === 'douyin' || showCookieInput" class="cookie-row">
      <el-input
        v-model="douyinCookie"
        placeholder="抖音Cookie (可选，粘贴浏览器Cookie获得完整数据)"
        size="small"
        clearable
        type="textarea"
        :rows="1"
      />
    </div>

    <!-- Help tips -->
    <el-collapse-transition>
      <div v-if="showTips" class="tips-section">
        <el-alert type="info" :closable="false" show-icon>
          <template #title>
            怎么获取直播间链接？
          </template>
          <div class="platform-examples">
            <div v-for="p in platforms" :key="p.id" class="platform-item">
              <el-tag :type="p.requires_auth ? 'warning' : 'success'" size="small">
                {{ p.name }}
              </el-tag>
              <span class="platform-desc">
                <template v-if="p.id === 'bilibili'">
                  打开B站直播间 → 复制浏览器地址栏链接 → 粘贴到这里<br>
                  <code>https://live.bilibili.com/30549634</code> 或直接输入房间号 <code>30549634</code>
                </template>
                <template v-else-if="p.id === 'douyin'">
                  打开抖音APP → 进入直播间 → 点击分享 → 复制链接 → 粘贴到这里<br>
                  <code>https://live.douyin.com/123456789012</code>
                </template>
                <template v-else>
                  {{ p.description }}<br><code>{{ p.example }}</code>
                </template>
              </span>
            </div>
          </div>
        </el-alert>
      </div>
    </el-collapse-transition>

    <!-- Lookup result -->
    <div v-if="lookupResult" class="lookup-result">
      <el-descriptions :column="3" border size="small" :title="lookupResult.found ? '直播间信息' : '查询结果'">
        <template v-if="lookupResult.found">
          <el-descriptions-item label="房间名">{{ lookupResult.room_name }}</el-descriptions-item>
          <el-descriptions-item label="主播">{{ lookupResult.host_name }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="lookupResult.status === 'live' ? 'success' : 'info'" size="small">
              {{ lookupResult.status === 'live' ? '直播中' : lookupResult.status }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="观看人数">{{ formatLargeNum(lookupResult.viewer_count) }}</el-descriptions-item>
          <el-descriptions-item label="平台">{{ lookupResult.platform }}</el-descriptions-item>
          <el-descriptions-item label="分类">{{ lookupResult.category }}</el-descriptions-item>
        </template>
        <template v-else>
          <el-descriptions-item label="结果">{{ lookupResult.message }}</el-descriptions-item>
        </template>
      </el-descriptions>
    </div>
  </el-card>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { VideoCamera, Search } from '@element-plus/icons-vue'
import { roomsApi } from '@/api/rooms'
import { formatLargeNum } from '@/utils/format'

const emit = defineEmits(['room-started', 'room-info'])

const inputUrl = ref('')
const inputPlatform = ref('')
const douyinCookie = ref('')
const monitoring = ref(false)
const showCookieInput = ref(false)
const showTips = ref(false)
const lookupResult = ref(null)
const platforms = ref([
  { id: 'bilibili', name: 'B站', requires_auth: false, description: '免登录', example: 'https://live.bilibili.com/30549634' },
  { id: 'douyin', name: '抖音', requires_auth: false, description: '公开数据有限', example: 'https://live.douyin.com/123456789' },
  { id: 'kuaishou', name: '快手', requires_auth: true, description: '需要登录', example: 'https://live.kuaishou.com/u/userId' },
  { id: 'taobao', name: '淘宝', requires_auth: true, description: '需要登录', example: '淘宝直播分享链接' },
])

async function startMonitor() {
  const url = inputUrl.value.trim()
  if (!url) {
    ElMessage.warning('请输入直播间链接或ID')
    return
  }

  monitoring.value = true
  try {
    const res = await roomsApi.startMonitor(
      url,
      inputPlatform.value || undefined,
      douyinCookie.value || undefined,
    )

    ElMessage.success(res.data.message || '监控已启动')
    emit('room-started', res.data)
    inputUrl.value = ''
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '启动监控失败')
  } finally {
    monitoring.value = false
  }
}

async function lookupRoom() {
  const url = inputUrl.value.trim()
  if (!url) {
    ElMessage.warning('请输入直播间链接或ID')
    return
  }

  try {
    const res = await roomsApi.getRoomInfo(url, inputPlatform.value || undefined)
    lookupResult.value = res.data
    emit('room-info', res.data)
    if (res.data.found) {
      ElMessage.success(`获取成功: ${res.data.room_name}`)
    } else {
      ElMessage.warning(res.data.message)
    }
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '查询失败')
  }
}

onMounted(async () => {
  try {
    const res = await roomsApi.getPlatforms()
    if (res.data?.platforms) {
      platforms.value = res.data.platforms
    }
  } catch {}
})
</script>

<style scoped>
.room-input-card {
  border-radius: 8px;
  margin-bottom: 16px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  font-size: 14px;
  color: #606266;
}

.input-row {
  display: flex;
  gap: 8px;
  align-items: center;
}

.input-row .el-input {
  flex: 1;
}

.cookie-row {
  margin-top: 10px;
}

.tips-section {
  margin-top: 12px;
}

.platform-examples {
  margin-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.platform-item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.example-url {
  font-size: 12px;
  color: #409eff;
  background: #f0f5ff;
  padding: 2px 6px;
  border-radius: 3px;
}

.platform-desc {
  color: #909399;
  font-size: 12px;
}

.lookup-result {
  margin-top: 12px;
}
</style>
