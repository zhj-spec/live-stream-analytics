<template>
  <div class="sidebar-container">
    <div class="sidebar-logo">
      <span v-if="!collapsed" class="logo-text">直播数据分析</span>
      <span v-else class="logo-text-short">直播</span>
    </div>

    <el-menu
      :default-active="activeMenu"
      :collapse="collapsed"
      :router="true"
      background-color="#1d1e2c"
      text-color="#a6a7b3"
      active-text-color="#fff"
      class="sidebar-menu"
    >
      <el-menu-item index="/dashboard">
        <el-icon><DataAnalysis /></el-icon>
        <template #title>实时大屏</template>
      </el-menu-item>

      <el-menu-item index="/products">
        <el-icon><Goods /></el-icon>
        <template #title>商品分析</template>
      </el-menu-item>

      <el-menu-item index="/room-analytics">
        <el-icon><Monitor /></el-icon>
        <template #title>直播间分析</template>
      </el-menu-item>

      <el-menu-item index="/live-insight">
        <el-icon><TrendCharts /></el-icon>
        <template #title>直播洞察</template>
      </el-menu-item>


      <el-menu-item index="/sentiment">
        <el-icon><ChatDotRound /></el-icon>
        <template #title>情感分析</template>
      </el-menu-item>

      <el-menu-item index="/rfm">
        <el-icon><UserFilled /></el-icon>
        <template #title>用户分析</template>
      </el-menu-item>

      <el-menu-item index="/recommend">
        <el-icon><MagicStick /></el-icon>
        <template #title>智能推荐</template>
      </el-menu-item>

      <el-menu-item index="/report">
        <el-icon><Document /></el-icon>
        <template #title>数据报告</template>
      </el-menu-item>

      <el-menu-item index="/export">
        <el-icon><Download /></el-icon>
        <template #title>数据导出</template>
      </el-menu-item>

      <el-sub-menu index="admin" v-if="authStore.isAdmin">
        <template #title>
          <el-icon><Setting /></el-icon>
          <span>后台管理</span>
        </template>
        <el-menu-item index="/admin/users">
          <el-icon><User /></el-icon>
          <span>用户管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/system">
          <el-icon><Monitor /></el-icon>
          <span>系统监控</span>
        </el-menu-item>
        <el-menu-item index="/admin/data">
          <el-icon><Document /></el-icon>
          <span>数据管理</span>
        </el-menu-item>
      </el-sub-menu>
    </el-menu>

    <div class="sidebar-toggle" @click="$emit('toggle')">
      <el-icon><Fold v-if="!collapsed" /><Expand v-else /></el-icon>
    </div>

    <div class="sidebar-footer" v-if="!collapsed">
      <div class="footer-line">直播大数据分析平台 v1.0</div>
      <div class="footer-line">开发者: zhj</div>
      <div class="footer-line">开发日期: 2026年7月</div>
    </div>
    <div class="sidebar-footer collapsed" v-else>
      <div class="footer-line">v1.0</div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

defineProps({
  collapsed: Boolean,
})
defineEmits(['toggle'])

const route = useRoute()
const authStore = useAuthStore()

const activeMenu = computed(() => route.path)
</script>

<style scoped>
.sidebar-container {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.sidebar-logo {
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.logo-text {
  color: #fff;
  font-size: 16px;
  font-weight: 600;
  white-space: nowrap;
}

.logo-text-short {
  color: #fff;
  font-size: 14px;
  font-weight: 600;
}

.sidebar-menu {
  flex: 1;
  border-right: none;
  overflow-y: auto;
}

.sidebar-toggle {
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #a6a7b3;
  cursor: pointer;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  transition: color 0.2s;
}

.sidebar-toggle:hover {
  color: #fff;
}

.sidebar-footer {
  padding: 12px 16px;
  border-top: 1px solid rgba(255,255,255,0.06);
}
.sidebar-footer.collapsed {
  padding: 8px;
  text-align: center;
}
.footer-line {
  font-size: 11px;
  color: rgba(255,255,255,0.3);
  line-height: 1.6;
}
.collapsed .footer-line {
  font-size: 10px;
}
</style>
