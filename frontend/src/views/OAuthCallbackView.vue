<script setup lang="ts">
/**
 * 统一认证回调页（公开路由）。
 *
 * 只做三件事：校验 state、把 code+state 交给后端、保存本地 JWT 后跳回目标页。
 * 授权码读取后立即从地址栏清除，减少浏览器历史/Referer 泄露窗口。
 */
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { ApiError } from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import { appInitial, appName } from '@/utils/appMeta'
import { consumeOAuthState, oauthErrorMessage, pendingOAuthStates } from '@/utils/oauth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const status = ref('正在完成统一认证登录…')
const errorText = ref('')
let settled = false

function readParam(key: string): string {
  const value = route.query[key]
  if (typeof value === 'string' && value) return value
  // 兼容 XIAM 把参数拼在 hash 后的形态（如 /#/?code=...）
  const hash = window.location.hash
  if (hash.includes('?')) {
    const params = new URLSearchParams(hash.slice(hash.indexOf('?') + 1))
    const fromHash = params.get(key)
    if (fromHash) return fromHash
  }
  return ''
}

function stripQuery(): void {
  // 保留 path（含部署子路径），去掉 code/state/error
  window.history.replaceState(null, '', window.location.pathname)
}

async function fail(code: string): Promise<void> {
  if (settled) return
  settled = true
  errorText.value = oauthErrorMessage(code)
  status.value = ''
  await router.replace({ name: 'login', query: { oauth_error: code } })
}

async function complete(): Promise<void> {
  const code = readParam('code')
  const state = readParam('state')
  const providerError = readParam('error')
  stripQuery()

  if (providerError) return fail('oauth_denied')
  if (!code || !state) return fail('missing_code')
  if (!consumeOAuthState(state)) {
    if (import.meta.env.DEV) {
      console.warn('[oauth] state mismatch', {
        received: state.slice(0, 12),
        pending: pendingOAuthStates().map((item) => item.state.slice(0, 12)),
      })
    }
    return fail('state_mismatch')
  }

  try {
    const redirect = await auth.loginWithOAuth(code, state)
    settled = true
    await router.replace(redirect)
  } catch (error) {
    await fail(error instanceof ApiError ? error.code : 'OAUTH_LOGIN_FAILED')
  }
}

onMounted(() => {
  void complete()
})
</script>

<template>
  <div class="oauth-callback">
    <div class="oauth-card">
      <span class="brand-mark">{{ appInitial }}</span>
      <h1>{{ appName }}</h1>
      <a-spin v-if="!errorText" />
      <p v-if="status" class="status">{{ status }}</p>
      <p v-if="errorText" class="error">{{ errorText }}</p>
    </div>
  </div>
</template>

<style scoped lang="scss">
.oauth-callback {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #e8f0fe 0%, #f5f6f8 55%, #eef2f7 100%);
  padding: 24px;
}

.oauth-card {
  width: 100%;
  max-width: 380px;
  padding: 32px 28px;
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 8px 32px rgb(15 34 67 / 10%);
  text-align: center;

  h1 {
    margin: 12px 0 20px;
    font-size: 20px;
    font-weight: 600;
  }
}

.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 10px;
  background: #1677ff;
  color: #fff;
  font-weight: 700;
  font-size: 17px;
}

.status {
  margin: 14px 0 0;
  color: rgba(0, 0, 0, 0.6);
}

.error {
  margin: 14px 0 0;
  color: #cf1322;
}
</style>
