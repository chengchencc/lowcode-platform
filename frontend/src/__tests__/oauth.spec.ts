/** 统一认证登录：登录页入口显隐与回调页 state/兑换逻辑。 */

import Antd from 'ant-design-vue'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createRouter, createWebHistory, type Router } from 'vue-router'

import { authApi } from '@/api/modules/auth'
import { tokenStore } from '@/api/http'
import { oauthEnabled, oauthLoginLabel } from '@/utils/appMeta'
import {
  oauthErrorMessage,
  pendingOAuthStates,
  rememberOAuthState,
} from '@/utils/oauth'
import LoginView from '@/views/LoginView.vue'
import OAuthCallbackView from '@/views/OAuthCallbackView.vue'

vi.mock('@/api/modules/auth', () => ({
  authApi: {
    login: vi.fn(),
    logout: vi.fn(),
    me: vi.fn(),
    changePassword: vi.fn(),
    oauthAuthorizeUrl: vi.fn(),
    oauthExchange: vi.fn(),
  },
}))

const STUB = { template: '<div />' }

function makeRouter(): Router {
  return createRouter({
    history: createWebHistory(),
    routes: [
      { path: '/', name: 'dashboard', component: STUB },
      { path: '/login', name: 'login', component: STUB },
      { path: '/oauth/callback', name: 'oauth-callback', component: OAuthCallbackView },
      { path: '/workbench', name: 'workbench', component: STUB },
    ],
  })
}

const USER = {
  id: 1,
  username: 'zhangsan',
  real_name: '张三',
  is_superuser: false,
  status: 'ACTIVE',
  roles: [],
}

beforeEach(() => {
  vi.clearAllMocks()
  sessionStorage.clear()
  localStorage.clear()
  tokenStore.clear()
  oauthEnabled.value = false
  oauthLoginLabel.value = ''
})

describe('登录页统一认证入口', () => {
  it('未启用时不显示', async () => {
    const wrapper = mount(LoginView, {
      global: { plugins: [createPinia(), makeRouter(), Antd] },
    })
    expect(wrapper.text()).not.toContain('统一认证登录')
    wrapper.unmount()
  })

  it('启用后显示按钮并使用配置文案', async () => {
    oauthEnabled.value = true
    oauthLoginLabel.value = '公司统一认证'
    const wrapper = mount(LoginView, {
      global: { plugins: [createPinia(), makeRouter(), Antd] },
    })
    expect(wrapper.text().replace(/\s/g, '')).toContain('公司统一认证')
    wrapper.unmount()
  })
})

describe('统一认证回调页', () => {
  async function mountCallback(url: string) {
    const router = makeRouter()
    await router.push(url)
    await router.isReady()
    const wrapper = mount(OAuthCallbackView, {
      global: { plugins: [createPinia(), router, Antd] },
    })
    await flushPromises()
    return { wrapper, router }
  }

  it('state 与待处理列表不一致时回登录页并提示', async () => {
    rememberOAuthState('expected-state')
    const { wrapper, router } = await mountCallback('/oauth/callback?code=c&state=other-state')

    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.oauth_error).toBe('state_mismatch')
    expect(authApi.oauthExchange).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('state 存 localStorage，可跨标签页完成回调', async () => {
    rememberOAuthState('s-cross-tab')
    // 新标签页的 sessionStorage 是空的，但 localStorage 共享
    expect(sessionStorage.getItem('flowform.oauth.state')).toBeNull()
    vi.mocked(authApi.oauthExchange).mockResolvedValue({
      access_token: 'access',
      refresh_token: 'refresh',
      expires_at: 1,
      user: USER,
      redirect: '/workbench',
    })
    vi.mocked(authApi.me).mockResolvedValue({ user: USER, is_admin: false, is_designer: false })

    const { wrapper, router } = await mountCallback('/oauth/callback?code=c1&state=s-cross-tab')

    expect(router.currentRoute.value.path).toBe('/workbench')
    expect(pendingOAuthStates()).toHaveLength(0)
    wrapper.unmount()
  })

  it('多个待处理 state 时只消费匹配的那个', async () => {
    rememberOAuthState('s1')
    rememberOAuthState('s2')
    vi.mocked(authApi.oauthExchange).mockResolvedValue({
      access_token: 'access',
      refresh_token: 'refresh',
      expires_at: 1,
      user: USER,
      redirect: '/workbench',
    })
    vi.mocked(authApi.me).mockResolvedValue({ user: USER, is_admin: false, is_designer: false })

    const { wrapper, router } = await mountCallback('/oauth/callback?code=c1&state=s1')

    expect(router.currentRoute.value.path).toBe('/workbench')
    expect(pendingOAuthStates().map((item) => item.state)).toEqual(['s2'])
    wrapper.unmount()
  })

  it('缺少 state 时拒绝兑换', async () => {
    const { wrapper, router } = await mountCallback('/oauth/callback?code=c')

    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.oauth_error).toBe('missing_code')
    expect(authApi.oauthExchange).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('IdP 返回 error 时提示取消登录', async () => {
    const { wrapper, router } = await mountCallback('/oauth/callback?error=access_denied')

    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.oauth_error).toBe('oauth_denied')
    expect(authApi.oauthExchange).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('state 匹配时兑换 token 并跳回目标页', async () => {
    rememberOAuthState('s1')
    vi.mocked(authApi.oauthExchange).mockResolvedValue({
      access_token: 'access',
      refresh_token: 'refresh',
      expires_at: 1,
      user: USER,
      redirect: '/workbench',
    })
    vi.mocked(authApi.me).mockResolvedValue({ user: USER, is_admin: false, is_designer: false })

    const { wrapper, router } = await mountCallback('/oauth/callback?code=c1&state=s1')

    expect(authApi.oauthExchange).toHaveBeenCalledWith({ code: 'c1', state: 's1' })
    expect(router.currentRoute.value.path).toBe('/workbench')
    expect(tokenStore.access).toBe('access')
    expect(pendingOAuthStates()).toHaveLength(0)
    wrapper.unmount()
  })
})

describe('统一认证错误文案', () => {
  it('已知 code 返回可读提示，未知 code 返回兜底文案', () => {
    expect(oauthErrorMessage('OAUTH_USER_NOT_FOUND')).toContain('未开通')
    expect(oauthErrorMessage('UNKNOWN_CODE')).toContain('登录失败')
  })
})
