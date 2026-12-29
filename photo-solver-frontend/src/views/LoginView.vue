<template>
  <div>
    <h2>{{ mode === 'login' ? '登录' : '注册' }}</h2>

    <form @submit.prevent="handleSubmit">
      <div>
        <label>用户名</label>
        <input v-model="form.username" type="text" maxlength="20" autocomplete="username" />
      </div>

      <div>
        <label>密码</label>
        <input
          v-model="form.password"
          type="password"
          maxlength="32"
          :autocomplete="mode === 'login' ? 'current-password' : 'new-password'"
        />
      </div>

      <div v-if="mode === 'register'">
        <label>确认密码</label>
        <input v-model="form.confirmPassword" type="password" maxlength="32" autocomplete="new-password" />
      </div>

      <div>
        <button type="submit" :disabled="submitting">
          {{ submitting ? '提交中…' : mode === 'login' ? '登录' : '注册' }}
        </button>
      </div>
    </form>

    <p v-if="mode === 'login'">
      没有账号点这里
      <button type="button" @click="switchMode('register')">立即注册</button>
    </p>
    <p v-else>
      已经有账号点这里
      <button type="button" @click="switchMode('login')">返回登录</button>
    </p>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { getErrorMessage } from '@/api/http'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const mode = ref('login')
const submitting = ref(false)

const form = reactive({
  username: '',
  password: '',
  confirmPassword: '',
})

function switchMode(nextMode) {
  if (submitting.value) return
  mode.value = nextMode
  form.password = ''
  form.confirmPassword = ''
}

async function handleSubmit() {
  if (submitting.value) return

  const username = form.username.trim()
  const password = form.password

  if (!username || username.length < 3 || username.length > 20) {
    ElMessage.error('用户名长度需在 3 到 20 位之间')
    return
  }
  if (!password || password.length < 6 || password.length > 32) {
    ElMessage.error('密码长度需在 6 到 32 位之间')
    return
  }
  if (mode.value === 'register' && password !== form.confirmPassword) {
    ElMessage.error('两次输入的密码不一致')
    return
  }

  submitting.value = true
  try {
    if (mode.value === 'register') {
      await authStore.register({ username, password })
      ElMessage.success('注册成功，请登录')
      mode.value = 'login'
      form.username = username
      form.password = ''
      form.confirmPassword = ''
      return
    }

    await authStore.login({ username, password })
    ElMessage.success('登录成功')
    const redirect =
      typeof route.query.redirect === 'string' &&
      route.query.redirect.startsWith('/') &&
      !route.query.redirect.startsWith('//')
        ? route.query.redirect
        : '/chat'
    await router.replace(redirect)
  } catch (error) {
    ElMessage.error(
      getErrorMessage(error, mode.value === 'login' ? '登录失败，请检查用户名或密码' : '注册失败，请稍后重试'),
    )
  } finally {
    submitting.value = false
  }
}
</script>
