# 统一认证（OAuth 2.0 授权码）接入说明

> 适用：公司统一认证平台（XIAM）生产环境；接口文档由管理员另行提供，不随仓库提交。
> 目标：登录页在保留本地账号密码登录的同时，增加「统一认证登录」；OAuth 只负责身份认证，
> 角色、部门、启停用仍由本系统管理员维护。
>
> **安全约定**：授权入口、换 token、用户信息等真实地址只放在部署环境的
> `backend/.env`（已被 gitignore），不写进代码、`.env.example` 或文档。

## 1. 登录流程

```
登录页「统一认证登录」
  → GET /api/v1/auth/oauth/authorize-url?redirect=/xxx
      后端校验 redirect 为站内路径，签发带过期时间的 state，返回 {url, state}
  → 前端把 state 记入 localStorage 的待处理列表（10 分钟 TTL，支持多标签页），跳转 XIAM 授权页
  → XIAM 回跳 https://<前端域名>/oauth/callback?code=...&state=...
  → 前端比对 state，立即 history.replaceState 清掉 URL 参数
  → POST /api/v1/auth/oauth/exchange {code, state}
      后端验签 state → POST XIAM code2Token（client_secret 只在后端）
      → GET XIAM getSysUserByToken（Bearer）
      → 按 userName 精确匹配本地 users.username（仅启用账号）
      → 更新 last_login_at，签发本系统 JWT
  → 前端保存 JWT、拉取 /auth/me、跳回 redirect
```

本地账号密码登录不受影响。统一认证失败会回到登录页显示友好提示，不暴露授权码、
token 或上游错误细节。

## 2. XIAM 后台登记

| 项 | 值 |
|---|---|
| `redirect_uri` | `https://<前端域名>/oauth/callback` |
| 客户端 | 向认证平台管理员申请，取得 `client_id` / `client_secret` |
| 授权范围 | 文档要求传 `all` |

> 本系统前端使用 history 路由，`redirect_uri` **不要带 `#`**。
> 若 XIAM 只能登记带 hash 的地址，请先与对接方确认，因为 `/oauth/callback` 页面不会在
> hash 路由下挂载。

## 3. 配置项（后端环境变量 / `backend/.env`）

启用时以下 URL 必须为合法 http(s)；生产环境要求 HTTPS（loopback 地址用于本地测试例外）。

| 变量 | 默认值 | 说明 |
|---|---|---|
| `OAUTH_ENABLED` | `false` | 总开关；关闭时登录页不显示按钮 |
| `OAUTH_PROVIDER` | `xiam` | Provider 适配器，当前内置 `xiam` |
| `OAUTH_LOGIN_LABEL` | `统一认证登录` | 登录页按钮文案 |
| `OAUTH_CLIENT_ID` | — | XIAM 客户端 id |
| `OAUTH_CLIENT_SECRET` | — | XIAM 客户端 secret；**只放后端** |
| `OAUTH_AUTHORIZE_URL` | —（部署环境注入） | 授权入口 |
| `OAUTH_TOKEN_URL` | —（部署环境注入） | 授权码换 token |
| `OAUTH_USERINFO_URL` | —（部署环境注入） | 用户信息 |
| `OAUTH_SCOPE` | `all` | 授权范围 |
| `OAUTH_REDIRECT_URI` | — | 前端回调绝对地址 |
| `OAUTH_STATE_TTL_SECONDS` | `600` | state 有效期 |
| `OAUTH_HTTP_TIMEOUT_SECONDS` | `10` | 调 XIAM 的超时 |
| `OAUTH_VERIFY_TLS` | `true` | 生产不要关闭 |
| `OAUTH_TOKEN_REQUEST_FORMAT` | `form` | `form` 或 `json` |
| `OAUTH_TOKEN_AUTH_METHOD` | `client_secret_post` | 或 `client_secret_basic` |
| `OAUTH_SUCCESS_PATH` | `resp_code` | 成功码字段路径；留空表示只按 HTTP 2xx 判断 |
| `OAUTH_SUCCESS_VALUE` | `0` | 成功码（按字符串比较） |
| `OAUTH_TOKEN_PATH` | `datas.access_token` | access_token 路径 |
| `OAUTH_TOKEN_TYPE_PATH` | `datas.token_type` | 可留空 |
| `OAUTH_EXPIRES_IN_PATH` | `datas.expires_in` | 可留空 |
| `OAUTH_REFRESH_TOKEN_PATH` | `datas.refresh_token` | 可留空 |
| `OAUTH_USERINFO_ROOT` | `datas` | 用户信息根节点；留空表示整个响应体 |
| `OAUTH_USER_ID_FIELD` | `userId` | 外部用户 id |
| `OAUTH_USERNAME_FIELD` | `userName` | **用于匹配本地 `users.username`** |
| `OAUTH_REAL_NAME_FIELD` | `realName` | 仅记录，不覆盖本地资料 |
| `OAUTH_PHONE_FIELD` | `phoneNumber` | 仅记录，不覆盖本地资料 |
| `OAUTH_USERINFO_TOKEN_LOCATION` | `header` | `header` / `query` / `both` |
| `OAUTH_AUTHORIZE_EXTRA_PARAMS` | `{}` | JSON，附加到授权地址 |
| `OAUTH_TOKEN_EXTRA_PARAMS` | `{}` | JSON，附加到换 token 请求 |
| `OAUTH_TOKEN_HEADERS` | `{}` | JSON，附加请求头 |
| `OAUTH_USERINFO_EXTRA_PARAMS` | `{}` | JSON，附加到用户信息请求 |
| `OAUTH_USERINFO_HEADERS` | `{}` | JSON，附加请求头 |

示例（生产值请通过部署环境注入，不要提交到仓库）：

```dotenv
OAUTH_ENABLED=true
OAUTH_CLIENT_ID=your-client-id
OAUTH_CLIENT_SECRET=your-client-secret
OAUTH_REDIRECT_URI=https://flowform.example.com/oauth/callback
# 非标准返回/参数可直接用配置适配：
# OAUTH_AUTHORIZE_EXTRA_PARAMS={"tenant_id":"gjrd"}
# OAUTH_TOKEN_EXTRA_PARAMS={"channel":"pc"}
```

## 4. 账号与权限

- XIAM 的 `userName` 必须与本系统 `users.username` **完全一致**（区分大小写）。
- 匹配不到：返回 `OAUTH_USER_NOT_FOUND`，提示联系管理员开通，不自动建号。
- 本地账号已停用：返回 `ACCOUNT_DISABLED`。
- 登录成功只更新 `last_login_at`；不覆盖 `real_name`、`phone`、部门、角色。
- 登出只失效本系统 JWT（`token_version + 1`），不退出 XIAM 单点登录；如需单点登出，
  后续可增加 `OAUTH_LOGOUT_URL` 并调用 XIAM 的 `remove/token` / `logoutToLogin.json`。

## 5. 安全设计

| 风险 | 措施 |
|---|---|
| 登录 CSRF | 后端签名 state（独立 `purpose`、10 分钟过期、含跳转路径）；前端 localStorage 待处理列表（TTL + 一次性消费）比对，后端二次验签 |
| 开放重定向 | `redirect` 只允许站内路径；拒绝绝对 URL、`//`、反斜杠与百分号编码绕过 |
| 授权码泄露 | code 只在前端 URL 短暂出现，读取后立即 `replaceState` 清除；`Referrer-Policy: no-referrer`；后端换 token，code 单次有效 |
| client_secret 泄露 | 只存在后端环境变量；`/meta` 与前端代码都不包含 |
| 账号冒用 | 只匹配已有本地账号 + 本地启停用状态；不自动建号 |
| SSRF | 所有请求地址来自配置，不接受请求参数；仅调用固定 XIAM 端点 |
| 日志泄露 | 不记录 code、access_token、refresh_token、state；HTTP 错误只记录异常类型 |
| 传输安全 | 生产强制 HTTPS；`OAUTH_VERIFY_TLS=true`；HTTP 超时 |

**未实现（后续可选）**：PKCE（XIAM 文档未提供 `code_challenge`，本系统为机密客户端）、
回调限流、XIAM 单点登出。

## 6. 扩展新的认证平台

1. 在 `backend/app/services/oauth/` 新增一个类，实现 `OAuthProvider` 的
   `build_authorize_url` / `exchange_code` / `fetch_user`。
2. 在 `factory.py` 的 `PROVIDERS` 注册，例如 `"standard": StandardProvider`。
3. 配置 `OAUTH_PROVIDER=standard` 与相应 URL/字段路径。

如果只是字段名或返回层级不同，优先改 `OAUTH_*_PATH` / `OAUTH_*_FIELD` /
`OAUTH_*_EXTRA_PARAMS`，不需要写代码。

## 7. 错误码

| code | 含义 |
|---|---|
| `OAUTH_DISABLED` | 未启用统一认证 |
| `INVALID_REDIRECT` | 登录后跳转地址不是站内路径 |
| `OAUTH_STATE_INVALID` / `OAUTH_STATE_EXPIRED` | state 被篡改或过期 |
| `OAUTH_PROVIDER_UNAVAILABLE` | XIAM 不可达/超时/非 2xx |
| `OAUTH_PROVIDER_REJECTED` | XIAM 返回业务失败（`resp_code != 0`） |
| `OAUTH_TOKEN_MISSING` / `OAUTH_USERINFO_INVALID` / `OAUTH_USERNAME_MISSING` | 上游返回缺少必要字段 |
| `OAUTH_USER_NOT_FOUND` | 本地没有同名账号 |
| `ACCOUNT_DISABLED` | 本地账号已停用 |

## 8. 验证

```bash
# 后端单测（Provider 解析 / state / 账号映射 / 公开接口）
bash scripts/check.sh backend tests/test_oauth.py

# API 黑盒（自带本地 mock XIAM；OAUTH_* 测试配置由 api.sh 注入）
bash scripts/api.sh testing/api/test_oauth.py

# 前端单测 + 构建
bash scripts/check.sh frontend

# 浏览器旅程（本地 mock XIAM，不依赖外网）
bash scripts/e2e.sh specs/oauth.spec.ts
```

联调前先用 `GET /api/v1/meta` 确认 `oauth_enabled=true` 且按钮文案正确；再用测试账号
走一遍“登录页 → XIAM → 回调 → 首页”，确认本地账号、角色与停用状态符合预期。
