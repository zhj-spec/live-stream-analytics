<template>
  <div class="profile">
    <h2>个人中心</h2>
    <el-row :gutter="20">
      <el-col :span="8">
        <el-card>
          <div class="avatar-section">
            <el-avatar :size="80" icon="UserFilled" />
            <h3>{{ user?.username || '-' }}</h3>
            <el-tag>{{ roleLabel }}</el-tag>
          </div>
          <el-descriptions :column="1" border style="margin-top:20px">
            <el-descriptions-item label="用户名">{{ user?.username }}</el-descriptions-item>
            <el-descriptions-item label="邮箱">{{ user?.email }}</el-descriptions-item>
            <el-descriptions-item label="角色">{{ roleLabel }}</el-descriptions-item>
            <el-descriptions-item label="注册时间">{{ user?.created_at?.slice(0,10) }}</el-descriptions-item>
            <el-descriptions-item label="最后登录">{{ user?.last_login_at?.slice(0,19) || '首次' }}</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
      <el-col :span="16">
        <el-card style="margin-bottom:16px">
          <template #header>修改密码</template>
          <el-form :model="pwdForm" label-width="100px" style="max-width:400px">
            <el-form-item label="旧密码"><el-input v-model="pwdForm.old" type="password" show-password /></el-form-item>
            <el-form-item label="新密码"><el-input v-model="pwdForm.new1" type="password" show-password /></el-form-item>
            <el-form-item label="确认密码"><el-input v-model="pwdForm.new2" type="password" show-password /></el-form-item>
            <el-form-item><el-button type="primary" @click="changePwd">修改密码</el-button></el-form-item>
          </el-form>
        </el-card>
        <el-card>
          <template #header>平台信息</template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="平台版本">v1.0</el-descriptions-item>
            <el-descriptions-item label="开发者">zhj</el-descriptions-item>
            <el-descriptions-item label="开发日期">2026年7月</el-descriptions-item>
            <el-descriptions-item label="技术栈">Vue3 + FastAPI + Kafka + Flink + Hadoop</el-descriptions-item>
            <el-descriptions-item label="数据来源">抖音直播API</el-descriptions-item>
            <el-descriptions-item label="集群节点">hadoop01/02/03</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'

const API = 'http://localhost:8000'
const user = ref(null)
const pwdForm = ref({ old: '', new1: '', new2: '' })

const roleLabel = computed(() => {
  const map = { admin: '管理员', analyst: '分析师', viewer: '观察者' }
  return map[user.value?.role] || user.value?.role || '-'
})

import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()

onMounted(async () => {
  user.value = authStore.user || {}
})

async function changePwd() {
  const { old, new1, new2 } = pwdForm.value
  if (!old || !new1) return ElMessage.warning('请填写完整')
  if (new1 !== new2) return ElMessage.warning('两次密码不一致')
  if (new1.length < 8) return ElMessage.warning('密码至少8位')
  try {
    await axios.post(`${API}/api/v1/auth/change-password`,
      { old_password: old, new_password: new1 },
      { headers: { Authorization: `Bearer ${authStore.accessToken}` } })
    ElMessage.success('密码修改成功')
    pwdForm.value = { old: '', new1: '', new2: '' }
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '修改失败')
  }
}
</script>

<style scoped>
.profile { max-width: 1200px; margin: 0 auto; }
.profile h2 { margin-bottom: 20px; }
.avatar-section { text-align: center; padding: 20px 0; }
.avatar-section h3 { margin: 12px 0 8px; }
</style>
