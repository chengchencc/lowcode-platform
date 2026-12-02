import { expect, test } from '@playwright/test'
import { createServer, type Server } from 'node:http'

import { buttonName } from '../fixtures/ui'

/**
 * 统一认证 E2E：用本地 mock XIAM 走完整授权码流程，不依赖外网。
 *
 * backend 的 OAUTH_* 测试配置由 testing/scripts/e2e-env.sh 注入，
 * 端口 8899 必须与那里一致。mock 只实现本次用到的三个端点。
 */

const PORT = 8899

let server: Server | undefined

function json(response: import('node:http').ServerResponse, payload: unknown): void {
  const body = JSON.stringify(payload)
  response.writeHead(200, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(body),
  })
  response.end(body)
}

test.beforeAll(async () => {
  server = createServer((request, response) => {
    const url = new URL(request.url ?? '/', `http://127.0.0.1:${PORT}`)

    if (request.method === 'GET' && url.pathname === '/authorize') {
      const redirectUri = url.searchParams.get('redirect_uri') ?? ''
      const state = url.searchParams.get('state') ?? ''
      const target = new URL(redirectUri)
      target.searchParams.set('code', 'e2e-code')
      target.searchParams.set('state', state)
      response.writeHead(302, { Location: target.toString() })
      response.end()
      return
    }

    if (request.method === 'POST' && url.pathname === '/code2Token') {
      // 请求体是 form-urlencoded；本用例不校验 code，直接返回 XIAM 包装
      request.resume()
      json(response, {
        resp_code: 0,
        resp_msg: 'ok',
        datas: {
          access_token: 'e2e-token',
          token_type: 'bearer',
          expires_in: 3600,
          refresh_token: 'e2e-refresh',
          id_token: null,
        },
      })
      return
    }

    if (request.method === 'GET' && url.pathname === '/userinfo') {
      json(response, {
        resp_code: 0,
        resp_msg: 'ok',
        datas: {
          userId: 'u-1',
          userName: 'zhangsan',
          realName: '张三',
          phoneNumber: '13800000000',
        },
      })
      return
    }

    response.writeHead(404)
    response.end()
  })

  await new Promise<void>((resolve, reject) => {
    server!.once('error', reject)
    server!.listen(PORT, '127.0.0.1', resolve)
  })
})

test.afterAll(async () => {
  if (!server) return
  await new Promise<void>((resolve) => server!.close(() => resolve()))
})

test.describe('@p1 统一认证登录', () => {
  test('@p1 从登录页经 XIAM 授权码登录本地账号', async ({ browser }) => {
    const context = await browser.newContext()
    const page = await context.newPage()
    try {
      await page.goto('/login')
      await expect(page.getByRole('button', { name: buttonName('统一认证登录') })).toBeVisible()

      await page.getByRole('button', { name: buttonName('统一认证登录') }).click()

      // mock XIAM → 前端 /oauth/callback → 后端换 token → 首页
      await expect(page).toHaveURL(/\/dashboard/)
      await expect(page.getByText('张三').first()).toBeVisible()
    } finally {
      await context.close()
    }
  })
})
