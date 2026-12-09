const { chromium } = require('playwright')
const BASE = 'https://wxfzhh.online/prcp'
const OUT = 'C:/银行经营/PRCP/docs/_shots'

;(async () => {
  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } })
  const errors = []
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
  page.on('pageerror', (e) => errors.push('PAGEERROR: ' + e.message))

  await page.goto(BASE + '/login', { waitUntil: 'networkidle' })
  await page.fill('input[type="text"], input[name="username"]', 'admin')
  await page.fill('input[type="password"]', 'admin123')
  await page.click('button[type="submit"], button:has-text("登录")')
  await page.waitForTimeout(2500)

  await page.goto(BASE + '/esg', { waitUntil: 'networkidle' })
  await page.waitForTimeout(2000)
  await page.locator('.ant-steps-item-title:has-text("曲线准备")').first().click()
  await page.waitForTimeout(3000)

  // 切到「账户册 T0」页签
  const t0Tab = page.locator('.ant-tabs-tab:has-text("账户册 T0")').first()
  if (await t0Tab.count() === 0) { console.log('!! 未找到 T0 页签'); await browser.close(); return }
  await t0Tab.click()
  await page.waitForTimeout(3000)
  await page.screenshot({ path: OUT + '/30_t0_panel.png' })

  const rows = await page.locator('.ant-table-tbody tr').count()
  const canvas = await page.locator('canvas').count()
  console.log(`T0 面板：表格 ${rows} 行 / canvas ${canvas} 个`)

  // 点第一个账户看桶分布
  const viewBtn = page.locator('button:has-text("查看")').first()
  if (await viewBtn.count()) {
    await viewBtn.click()
    await page.waitForTimeout(2500)
    await page.screenshot({ path: OUT + '/31_t0_buckets.png' })
    console.log('✓ 桶分布图已加载')
  }
  console.log('\n控制台错误:', errors.length ? errors.slice(0, 5) : '无')
  await browser.close()
})().catch((e) => { console.error('FAIL:', e.message); process.exit(1) })
