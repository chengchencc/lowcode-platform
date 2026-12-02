import { request } from '@/api/http'
import type {
  LoginResponse,
  MeResponse,
  OAuthAuthorizeResponse,
  OAuthLoginResponse,
  RefreshResponse,
} from '@/types/auth'
import type { OkResp } from '@/types/api'

export const authApi = {
  login(username: string, password: string) {
    // silent：登录失败要在表单里就地提示，不用全局 toast
    return request.post<LoginResponse>(
      '/auth/login',
      { username, password },
      { silent: true },
    )
  },

  refresh(refreshToken: string) {
    return request.post<RefreshResponse>('/auth/refresh', { refresh_token: refreshToken })
  },

  logout() {
    return request.post<OkResp>('/auth/logout')
  },

  me() {
    return request.get<MeResponse>('/auth/me')
  },

  /** 公开接口：取统一认证授权地址与 state。失败在登录页就地提示。 */
  oauthAuthorizeUrl(redirect: string) {
    return request.get<OAuthAuthorizeResponse>('/auth/oauth/authorize-url', {
      params: { redirect },
      silent: true,
    })
  },

  /** 公开接口：授权码 + state 换本系统 JWT。 */
  oauthExchange(payload: { code: string; state: string }) {
    return request.post<OAuthLoginResponse>('/auth/oauth/exchange', payload, { silent: true })
  },

  changePassword(oldPassword: string, newPassword: string) {
    return request.post<OkResp>('/auth/change-password', {
      old_password: oldPassword,
      new_password: newPassword,
    })
  },
}
