const { chromium } = require('playwright')

const BASE = 'https://wxfzhh.online/prcp'
const OUT = 'C:/银行经营/PRCP/docs/_shots'

;(async () => {
  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } })
  const errors = []
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
  page.on('pageerror', (e) => errors.push('PAGEERROR: ' + e.message))

  // 1. 登录
  await page.goto(BASE + '/login', { waitUntil: 'networkidle' })
  await page.fill('input[type="text"], input[name="username"]', 'admin')
  await page.fill('input[type="password"]', 'admin123')
  await page.click('button[type="submit"], button:has-text("登录")')
  await page.waitForTimeout(2500)
  console.log('登录后 URL:', page.url())

  // 2. 进 ESG 流程页
  await page.goto(BASE + '/esg', { waitUntil: 'networkidle' })
  await page.waitForTimeout(2500)
  await page.screenshot({ path: OUT + '/10_esg_workflow_step1.png' })

  // 3. 检查菜单：ESG 场景工厂下不应有子菜单
  const menuTexts = await page.locator('.ant-menu-submenu-title, .ant-menu-item').allInnerTexts()
  console.log('菜单项:', menuTexts.filter((t) => t.trim()).slice(0, 20).join(' | '))

  // 4. 检查旧路由已失效（应重定向到 dashboard 或 404）
  for (const p of ['/esg/curve', '/esg/results', '/esg/bridge', '/esg/detail/1']) {
    await page.goto(BASE + p, { waitUntil: 'networkidle' })
    await page.waitForTimeout(800)
    console.log(`旧路由 ${p} → ${new URL(page.url()).pathname}`)
  }

  // 5. 回流程页，逐步切换
  await page.goto(BASE + '/esg', { waitUntil: 'networkidle' })
  await page.waitForTimeout(2000)

  const steps = ['方案定义', '曲线准备', '情景生成', '策略推理', '结果分析']
  for (let i = 0; i < steps.length; i++) {
    const tab = page.locator(`.ant-steps-item-title:has-text("${steps[i]}")`).first()
    if (await tab.count() === 0) {
      console.log(`!! 步骤「${steps[i]}」未找到`)
      continue
    }
    await tab.click()
    await page.waitForTimeout(3000)
    await page.screenshot({ path: OUT + `/1${i}_step_${i + 1}.png` })
    console.log(`✓ 步骤 ${i + 1}「${steps[i]}」渲染完成`)
  }

  // 6. 结果分析步：打开一个推理结果详情
  const analyzeBtn = page.locator('button:has-text("分析")').first()
  if (await analyzeBtn.count()) {
    await analyzeBtn.click()
    await page.waitForTimeout(2500)
    await page.screenshot({ path: OUT + '/15_result_detail.png' })
    console.log('✓ 结果详情弹窗已打开')
    const tabs = await page.locator('.ant-modal .ant-tabs-tab').allInnerTexts()
    console.log('  结果详情页签:', tabs.map((t) => t.trim()).join(' | '))
    await page.keyboard.press('Escape')
    await page.waitForTimeout(800)
  }

  console.log('\n控制台错误:', errors.length ? errors.slice(0, 6) : '无')
  await browser.close()
})().catch((e) => { console.error('FAIL:', e.message); process.exit(1) })
