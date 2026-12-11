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
  await page.waitForTimeout(2500)
  await page.screenshot({ path: OUT + '/40_flow_step1.png' })

  // 步骤条应该有 4 步
  const steps = await page.locator('.ant-steps-item-title').allInnerTexts()
  console.log('步骤条:', steps.map((s) => s.trim()).filter(Boolean).join(' → '))

  const steps4 = ['方案定义', '曲线准备', '情景生成', '结果分析']
  for (let i = 0; i < steps4.length; i++) {
    const t = page.locator(`.ant-steps-item-title:has-text("${steps4[i]}")`).first()
    if (await t.count() === 0) { console.log(`!! 缺步骤 ${steps4[i]}`); continue }
    await t.click()
    await page.waitForTimeout(3200)
    await page.screenshot({ path: OUT + `/4${i}_flow_step${i + 1}.png` })
    const canvas = await page.locator('canvas').count()
    console.log(`✓ ${steps4[i]}：canvas ${canvas} 个`)
  }

  // 结果分析步：PCA + 利率情景两块
  const cards = await page.locator('.ant-card-head-title').allInnerTexts()
  console.log('结果分析页签:', cards.map((c) => c.trim()).filter(Boolean).join(' | '))

  // 确认页面上不再有推理入口
  const bodyText = await page.locator('body').innerText()
  console.log('含"推理"字样:', bodyText.includes('推理') ? '有' : '无')
  console.log('\n控制台错误:', errors.length ? errors.slice(0, 5) : '无')
  await browser.close()
})().catch((e) => { console.error('FAIL:', e.message); process.exit(1) })
