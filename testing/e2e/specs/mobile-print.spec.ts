import { expect, test, type Page } from '@playwright/test'

import { openAs } from '../fixtures/auth'
import { uniqueReason } from '../fixtures/data'
import {
  createFlowAndPublish,
  createFormAndPublish,
  seedUsers,
  sequentialDefinition,
  simpleFormSchema,
  submitFor,
} from '../fixtures/factories'
import { buttonName, openTodoByCode } from '../fixtures/ui'

const MOBILE = { width: 390, height: 844 }

async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  )
  expect(overflow).toBeLessThanOrEqual(1)
}

test.describe('@p0 移动端与打印', () => {
  test('@p0 390px 发起中心与填写页无横向溢出', async ({ browser }) => {
    const { context, page } = await openAs(browser, 'zhangsan')
    try {
      await page.setViewportSize(MOBILE)
      await page.goto('/start-center')
      await expect(page.getByText('发起新流程')).toBeVisible()
      await expectNoHorizontalOverflow(page)

      await page.getByTestId('flow-card').filter({ hasText: '请假申请' }).click()
      await expect(page).toHaveURL(/\/start\/\d+/)
      await expect(page.getByPlaceholder('请输入事由')).toBeVisible()
      await expectNoHorizontalOverflow(page)
    } finally {
      await context.close()
    }
  })

  test('@p0 390px 审批详情可读且打印调用浏览器打印', async ({ browser }) => {
    const users = await seedUsers()
    const form = await createFormAndPublish('E2E 移动打印表单')
    const flow = await createFlowAndPublish(
      form.id,
      'E2E 移动打印流程',
      sequentialDefinition([{ id: 'a1', name: '初审', userId: users.lisi.id }]),
    )
    const instance = await submitFor('zhangsan', flow.id, {
      reason: uniqueReason('E2E 移动打印'),
      amount: 100,
    })

    const { context, page } = await openAs(browser, 'lisi')
    try {
      await page.setViewportSize(MOBILE)
      // 替换 window.print，验证按钮真的触发了打印入口
      await context.addInitScript(() => {
        ;(window as unknown as { __printed?: number }).__printed = 0
        window.print = () => {
          const holder = window as unknown as { __printed?: number }
          holder.__printed = (holder.__printed ?? 0) + 1
        }
      })
      await openTodoByCode(page, instance.code, instance.id)
      await expect(page.getByText('初审').first()).toBeVisible()
      await expectNoHorizontalOverflow(page)

      await page.getByRole('button', { name: buttonName('打印') }).click()
      const printed = await page.evaluate(
        () => (window as unknown as { __printed?: number }).__printed ?? 0,
      )
      expect(printed).toBe(1)
    } finally {
      await context.close()
    }
  })
})

test.describe('@p1 打印排版', () => {
  test('@p1 打印时还原设计列数且标签与值同行', async ({ browser }) => {
    const users = await seedUsers()
    const schema = simpleFormSchema([
      {
        key: 'leaveType',
        label: '假别',
        type: 'select',
        options: [
          { label: '事假', value: 'personal' },
          { label: '年假', value: 'annual' },
        ],
      },
    ])
    // 设计器配置：2 列；短字段各占半行，多行文本独占整行
    const layout = schema.layout as { label_position: string; columns: number }
    layout.columns = 2
    const section = (schema.sections as Array<{ fields: Array<Record<string, unknown>> }>)[0]
    section.fields.push({
      key: 'note',
      label: '备注',
      type: 'textarea',
      sort: 99,
      required: false,
      visible_at_start: true,
    })

    const form = await createFormAndPublish('E2E 打印排版表单', schema)
    const flow = await createFlowAndPublish(
      form.id,
      'E2E 打印排版流程',
      sequentialDefinition([{ id: 'a1', name: '初审', userId: users.lisi.id }]),
    )
    const instance = await submitFor('zhangsan', flow.id, {
      reason: uniqueReason('E2E 打印排版'),
      amount: 100,
      leaveType: 'annual',
      note: '打印备注',
    })

    const { context, page } = await openAs(browser, 'zhangsan')
    try {
      // 703px ≈ A4 去掉 12mm 页边距后的可打印宽度，用来复现打印时 md 断点失效
      await page.setViewportSize({ width: 703, height: 1000 })
      await page.emulateMedia({ media: 'print' })
      await page.goto(`/instance/${instance.id}`)

      const print = page.locator('.print-document')
      await expect(print).toBeVisible()

      const reasonCol = print.locator('.section-block .ant-col').filter({ hasText: '事由' }).first()
      const amountCol = print.locator('.section-block .ant-col').filter({ hasText: '金额' }).first()
      const noteCol = print.locator('.section-block .ant-col').filter({ hasText: '备注' }).first()
      const [reasonBox, amountBox, noteBox] = await Promise.all([
        reasonCol.boundingBox(),
        amountCol.boundingBox(),
        noteCol.boundingBox(),
      ])
      expect(reasonBox).not.toBeNull()
      expect(amountBox).not.toBeNull()
      expect(noteBox).not.toBeNull()

      // 两个半行字段同排，多行文本字段另起一行并占满整行
      expect(Math.abs(reasonBox!.y - amountBox!.y)).toBeLessThanOrEqual(1)
      expect(noteBox!.y).toBeGreaterThan(reasonBox!.y)
      expect(noteBox!.width).toBeGreaterThan(reasonBox!.width * 1.8)

      // 标签左置：标签与值同一行，值在标签右侧
      const item = print.locator('.ant-form-item').filter({ hasText: '事由' }).first()
      await expect(item.locator('.ant-form-item-row')).toHaveCSS('flex-direction', 'row')
      const labelBox = await item.locator('.ant-form-item-label').boundingBox()
      const controlBox = await item.locator('.ant-form-item-control').boundingBox()
      expect(labelBox).not.toBeNull()
      expect(controlBox).not.toBeNull()
      expect(labelBox!.x + labelBox!.width).toBeLessThanOrEqual(controlBox!.x + 1)
    } finally {
      await context.close()
    }
  })
})
