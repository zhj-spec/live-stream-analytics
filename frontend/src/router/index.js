import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/LoginView.vue'),
    meta: { requiresGuest: true, title: '登录' },
  },
  {
    path: '/',
    component: () => import('@/components/layout/AppLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      {
        path: '',
        redirect: '/dashboard',
      },
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('@/views/DashboardView.vue'),
        meta: { title: '实时大屏' },
      },
      {
        path: 'rooms/:id',
        name: 'RoomDetail',
        component: () => import('@/views/RoomDetailView.vue'),
        props: true,
        meta: { title: '直播间详情' },
      },
      {
        path: 'products',
        name: 'Products',
        component: () => import('@/views/ProductAnalyticsView.vue'),
        meta: { title: '商品分析' },
      },
      {
        path: 'room-analytics',
        name: 'RoomAnalytics',
        component: () => import('@/views/RoomAnalyticsView.vue'),
        meta: { title: '直播间分析' },
      },
      {
        path: 'live-insight',
        name: 'LiveInsight',
        component: () => import('@/views/LiveInsightView.vue'),
        meta: { title: '直播洞察' },
      },
      {
        path: 'export',
        name: 'Export',
        component: () => import('@/views/ExportView.vue'),
        meta: { title: '数据导出' },
      },
      {
        path: 'rfm',
        name: 'Rfm',
        component: () => import('@/views/RfmView.vue'),
        meta: { title: '用户分析' },
      },
      {
        path: 'recommend',
        name: 'Recommend',
        component: () => import('@/views/RecommendView.vue'),
        meta: { title: '智能推荐' },
      },
      {
        path: 'sentiment',
        name: 'Sentiment',
        component: () => import('@/views/SentimentView.vue'),
        meta: { title: '情感分析' },
      },
      {
        path: 'report',
        name: 'Report',
        component: () => import('@/views/ReportView.vue'),
        meta: { title: '数据报告' },
      },
      {
        path: 'profile',
        name: 'Profile',
        component: () => import('@/views/ProfileView.vue'),
        meta: { title: '个人中心' },
      },
      {
        path: 'admin',
        meta: { requiresAdmin: true },
        children: [
          {
            path: 'users',
            name: 'AdminUsers',
            component: () => import('@/views/AdminUsersView.vue'),
            meta: { title: '用户管理' },
          },
          {
            path: 'system',
            name: 'AdminSystem',
            component: () => import('@/views/AdminSystemView.vue'),
            meta: { title: '系统监控' },
          },
          {
            path: 'data',
            name: 'AdminData',
            component: () => import('@/views/AdminDataView.vue'),
            meta: { title: '数据管理' },
          },
        ],
      },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { title: '404' },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to, from, next) => {
  const authStore = useAuthStore()

  // Set page title
  document.title = to.meta.title
    ? `${to.meta.title} - 直播带货大数据分析`
    : '直播带货大数据分析平台'

  // Auth guard
  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    return next({ name: 'Login', query: { redirect: to.fullPath } })
  }

  // Guest guard (don't show login if already authenticated)
  if (to.meta.requiresGuest && authStore.isAuthenticated) {
    return next({ name: 'Dashboard' })
  }

  // Admin guard
  if (to.meta.requiresAdmin && !authStore.isAdmin) {
    return next({ name: 'Dashboard' })
  }

  next()
})

export default router
