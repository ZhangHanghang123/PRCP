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

  // 步骤2 曲线准备
  await page.locator('.ant-steps-item-title:has-text("曲线准备")').first().click()
  await page.waitForTimeout(3500)
  await page.screenshot({ path: OUT + '/20_curve_step.png' })

  // 判定有无数据：图表 canvas 存在 + 无 Empty 文案
  const hasCanvas = await page.locator('.ant-card canvas').count()
  const emptyText = await page.locator('.ant-empty-description').count()
  console.log(`步骤2 初始：图表 ${hasCanvas} 个 / 空状态 ${emptyText} 个`)

  // 逐个切源，验证每个源都有数据
  const srcSelect = page.locator('.ant-card:has-text("Svensson 曲线还原") .ant-select').first()
  for (const src of ['FRB', 'CUSTOM', 'BANK', 'ECB']) {
    await srcSelect.click()
    await page.waitForTimeout(600)
    await page.locator(`.ant-select-item-option[title*="${src}"]`).first().click()
    await page.waitForTimeout(3000)
    const canvas = await page.locator('.ant-card canvas').count()
    const empty = await page.locator('.ant-empty-description').count()
    const stat = await page.locator('.ant-statistic-content-value').allInnerTexts()
    await page.screenshot({ path: OUT + `/21_curve_${src}.png` })
    console.log(`  ${src}: 图表 ${canvas} / 空状态 ${empty} / 统计值 ${stat.slice(0, 4).join(', ')}`)
  }

  console.log('\n控制台错误:', errors.length ? errors.slice(0, 5) : '无')
  await browser.close()
})().catch((e) => { console.error('FAIL:', e.message); process.exit(1) })
