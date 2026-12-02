import { request } from '@/api/http'

export interface AppMeta {
  name: string
  version: string
  /** 统一认证是否启用；登录页据此显示第二个登录入口 */
  oauth_enabled?: boolean
  oauth_login_label?: string
}

export const metaApi = {
  /** 公开接口；启动即取，失败不能弹提示打断登录页。 */
  get() {
    return request.get<AppMeta>('/meta', { silent: true, timeout: 5000 })
  },
}
