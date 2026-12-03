import type { RoleBrief } from './org'

export interface CurrentUser {
  id: number
  username: string
  real_name: string
  email?: string | null
  phone?: string | null
  avatar?: string | null
  position?: string | null
  dept_id?: number | null
  dept_name?: string | null
  is_superuser: boolean
  status: string
  roles: RoleBrief[]
  last_login_at?: string | null
}

export interface LoginResponse {
  access_token: string
  refresh_token: string
  expires_at: number
  user: CurrentUser
}

export interface RefreshResponse {
  access_token: string
  refresh_token: string
  expires_at: number
}

export interface OAuthAuthorizeResponse {
  url: string
  /** 后端签名的 state，前端存 sessionStorage，回调时带回校验 */
  state: string
}

export interface OAuthLoginResponse extends LoginResponse {
  /** 从签名 state 中取出的站内跳转路径 */
  redirect: string
}

export interface MeResponse {
  user: CurrentUser
  is_admin: boolean
  is_designer: boolean
}
