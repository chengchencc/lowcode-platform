/** 统一认证登录的前端共享常量与错误文案。 */

/**
 * 待处理 state 存 localStorage 而不是 sessionStorage：
 * - XIAM 可能在新标签页完成登录，sessionStorage 不跨标签
 * - 用户重复点登录时，后一次不应覆盖前一次
 * state 是防 CSRF 的一次性值，不是密钥；带 TTL 并在兑换后消费。
 */
const OAUTH_STATES_KEY = 'flowform.oauth.states'
const STATE_TTL_MS = 10 * 60 * 1000
const MAX_PENDING_STATES = 5

interface PendingOAuthState {
  state: string
  expiresAt: number
}

function readPendingStates(): PendingOAuthState[] {
  try {
    const raw = localStorage.getItem(OAUTH_STATES_KEY)
    if (!raw) return []
    const parsed: unknown = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return parsed.filter(
      (item): item is PendingOAuthState =>
        typeof item === 'object' &&
        item !== null &&
        typeof (item as PendingOAuthState).state === 'string' &&
        typeof (item as PendingOAuthState).expiresAt === 'number',
    )
  } catch {
    return []
  }
}

function writePendingStates(states: PendingOAuthState[]): void {
  const now = Date.now()
  const alive = states.filter((item) => item.expiresAt > now).slice(-MAX_PENDING_STATES)
  if (alive.length) {
    localStorage.setItem(OAUTH_STATES_KEY, JSON.stringify(alive))
  } else {
    localStorage.removeItem(OAUTH_STATES_KEY)
  }
}

/** 发起登录前记录 state；保留其他未过期的并行登录。 */
export function rememberOAuthState(state: string): void {
  const next = readPendingStates().filter((item) => item.state !== state)
  next.push({ state, expiresAt: Date.now() + STATE_TTL_MS })
  writePendingStates(next)
}

/** 回调时消费 state；返回 false 表示不存在、已过期或已被使用。 */
export function consumeOAuthState(state: string): boolean {
  const states = readPendingStates()
  const index = states.findIndex((item) => item.state === state)
  if (index < 0) {
    writePendingStates(states)
    return false
  }
  states.splice(index, 1)
  writePendingStates(states)
  return true
}

/** 调试用：当前仍待处理的 state（不包含完整值）。 */
export function pendingOAuthStates(): PendingOAuthState[] {
  const now = Date.now()
  return readPendingStates().filter((item) => item.expiresAt > now)
}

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
