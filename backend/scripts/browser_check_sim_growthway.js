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

  await page.goto(BASE + '/sim/config/8', { waitUntil: 'networkidle' })
  await page.waitForTimeout(3500)
  await page.screenshot({ path: OUT + '/70_sim_config.png' })

  const body = await page.locator('body').innerText()
  console.log('含「新业务增长方式」:', body.includes('新业务增长方式') ? '✓' : '✗')
  console.log('含「是否模型测算」:', body.includes('是否模型测算') ? '✗ 仍有旧文案' : '✓ 已清除')

  // 点开下拉看选项
  const sel = page.locator('.ant-select').filter({ hasText: /模型决策|存量求解|是|否/ }).first()
  const count = await page.locator('.ant-select').count()
  console.log('页面 Select 数量:', count)

  // 找出字典下拉：value 为 1 或 2
  for (let i = 0; i < count; i++) {
    const s = page.locator('.ant-select').nth(i)
    const txt = await s.innerText().catch(() => '')
    if (txt.includes('模型决策') || txt.includes('存量求解') || txt.trim() === '是' || txt.trim() === '否') {
      await s.click()
      await page.waitForTimeout(800)
      const opts = await page.locator('.ant-select-item-option-content').allInnerTexts()
      console.log(`  第 ${i + 1} 个下拉当前值="${txt.trim()}" → 选项: ${opts.map(o=>o.trim()).join(' | ')}`)
      await page.screenshot({ path: OUT + '/71_sim_dict_options.png' })
      await page.keyboard.press('Escape')
      await page.waitForTimeout(400)
      break
    }
  }

  console.log('\n控制台错误:', errors.length ? errors.slice(0, 5) : '无')
  await browser.close()
})().catch((e) => { console.error('FAIL:', e.message); process.exit(1) })
