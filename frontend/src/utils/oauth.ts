/** 统一认证登录的前端共享常量与错误文案。 */

export const OAUTH_STATE_KEY = 'flowform.oauth.state'

const MESSAGES: Record<string, string> = {
  state_mismatch: '登录状态校验失败，请重新登录',
  missing_code: '统一认证未返回授权码，请重新登录',
  oauth_denied: '你已取消统一认证登录',
  OAUTH_DISABLED: '统一认证登录未启用',
  INVALID_REDIRECT: '登录后跳转地址不合法',
  OAUTH_STATE_INVALID: '登录状态已失效，请重新登录',
  OAUTH_STATE_EXPIRED: '登录状态已过期，请重新登录',
  OAUTH_PROVIDER_UNAVAILABLE: '统一认证服务暂时不可用，请稍后重试',
  OAUTH_PROVIDER_REJECTED: '统一认证返回失败，请重试',
  OAUTH_TOKEN_MISSING: '统一认证未返回有效凭证，请联系管理员',
  OAUTH_USERINFO_INVALID: '统一认证未返回用户信息，请联系管理员',
  OAUTH_USERNAME_MISSING: '统一认证未返回账号信息，请联系管理员',
  OAUTH_USER_NOT_FOUND: '统一认证账号未开通本系统权限，请联系管理员',
  ACCOUNT_DISABLED: '账号已停用，请联系管理员',
  OAUTH_LOGIN_FAILED: '统一认证登录失败，请重试',
}

export function oauthErrorMessage(code: unknown): string {
  return typeof code === 'string' ? (MESSAGES[code] ?? MESSAGES.OAUTH_LOGIN_FAILED) : MESSAGES.OAUTH_LOGIN_FAILED
}
