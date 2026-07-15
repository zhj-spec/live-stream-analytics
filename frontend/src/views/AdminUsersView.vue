<template>
  <div class="admin-users">
    <div class="page-header">
      <h2>用户管理</h2>
      <el-button type="primary" @click="showCreateDialog = true">
        <el-icon><Plus /></el-icon>新增用户
      </el-button>
    </div>

    <!-- Search bar -->
    <el-form :inline="true" class="search-bar">
      <el-form-item>
        <el-input v-model="search" placeholder="搜索用户名/邮箱" clearable @clear="loadUsers" @keyup.enter="loadUsers" />
      </el-form-item>
      <el-form-item>
        <el-select v-model="roleFilter" placeholder="角色筛选" clearable @change="loadUsers" style="width: 140px">
          <el-option label="管理员" value="admin" />
          <el-option label="分析师" value="analyst" />
          <el-option label="观察者" value="viewer" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" @click="loadUsers">查询</el-button>
      </el-form-item>
    </el-form>

    <!-- User table -->
    <el-card shadow="hover">
      <el-table :data="users" stripe style="width: 100%" v-loading="loading">
        <el-table-column prop="username" label="用户名" width="140" />
        <el-table-column prop="email" label="邮箱" min-width="200" />
        <el-table-column prop="full_name" label="姓名" width="120" />
        <el-table-column prop="role" label="角色" width="100">
          <template #default="{ row }">
            <el-tag :type="row.role === 'admin' ? 'danger' : row.role === 'analyst' ? 'warning' : 'info'" size="small">
              {{ roleLabel(row.role) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="is_active" label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
              {{ row.is_active ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">{{ row.created_at?.slice(0, 10) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openEdit(row)">编辑</el-button>
            <el-button size="small" type="danger" @click="handleDelete(row)">禁用</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-model:current-page="page"
        :total="total"
        :page-size="size"
        layout="total, prev, pager, next"
        style="margin-top: 16px; justify-content: center"
        @current-change="loadUsers"
      />
    </el-card>

    <!-- Create/Edit dialog -->
    <el-dialog v-model="showCreateDialog" :title="editingUser ? '编辑用户' : '新增用户'" width="480px">
      <el-form ref="userFormRef" :model="userForm" :rules="userRules" label-width="80px">
        <el-form-item label="用户名" prop="username" v-if="!editingUser">
          <el-input v-model="userForm.username" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="userForm.email" />
        </el-form-item>
        <el-form-item label="姓名">
          <el-input v-model="userForm.full_name" />
        </el-form-item>
        <el-form-item label="密码" prop="password" v-if="!editingUser">
          <el-input v-model="userForm.password" type="password" show-password />
        </el-form-item>
        <el-form-item label="角色" prop="role">
          <el-select v-model="userForm.role" style="width: 100%">
            <el-option label="管理员" value="admin" />
            <el-option label="分析师" value="analyst" />
            <el-option label="观察者" value="viewer" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="submitUser" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { adminApi } from '@/api/admin'
import { ElMessage, ElMessageBox } from 'element-plus'

const users = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(20)
const search = ref('')
const roleFilter = ref('')
const loading = ref(false)

const showCreateDialog = ref(false)
const editingUser = ref(null)
const submitting = ref(false)
const userFormRef = ref(null)

const userForm = reactive({
  username: '', email: '', full_name: '', password: '', role: 'viewer',
})

const userRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  email: [{ required: true, message: '请输入邮箱', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
  role: [{ required: true, message: '请选择角色', trigger: 'change' }],
}

function roleLabel(role) {
  const map = { admin: '管理员', analyst: '分析师', viewer: '观察者' }
  return map[role] || role
}

async function loadUsers() {
  loading.value = true
  try {
    const res = await adminApi.getUsers({
      page: page.value, size: size.value,
      search: search.value, role: roleFilter.value || undefined,
    })
    users.value = res.data.items || []
    total.value = res.data.total || 0
  } catch (e) {
    ElMessage.error('加载用户列表失败')
  } finally {
    loading.value = false
  }
}

function openEdit(row) {
  editingUser.value = row
  Object.assign(userForm, {
    email: row.email,
    full_name: row.full_name,
    role: row.role,
  })
  showCreateDialog.value = true
}

async function submitUser() {
  submitting.value = true
  try {
    if (editingUser.value) {
      await adminApi.updateUser(editingUser.value.id, {
        email: userForm.email,
        full_name: userForm.full_name,
        role: userForm.role,
      })
      ElMessage.success('更新成功')
    } else {
      await adminApi.createUser(userForm)
      ElMessage.success('创建成功')
    }
    showCreateDialog.value = false
    editingUser.value = null
    Object.assign(userForm, { username: '', email: '', full_name: '', password: '', role: 'viewer' })
    loadUsers()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '操作失败')
  } finally {
    submitting.value = false
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(`确定要禁用用户 "${row.username}" 吗？`, '确认操作', { type: 'warning' })
    await adminApi.deleteUser(row.id)
    ElMessage.success('用户已禁用')
    loadUsers()
  } catch { /* cancelled */ }
}

onMounted(loadUsers)
</script>

<style scoped>
.admin-users {
  max-width: 1400px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0;
  font-size: 20px;
}

.search-bar {
  margin-bottom: 16px;
}
</style>
