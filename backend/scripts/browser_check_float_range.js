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
  await page.waitForTimeout(3000)

  // 点一个已配置节点
  const node = page.locator('.ant-tree-treenode:has-text("已配置")').first()
  await node.click()
  await page.waitForTimeout(2500)

  const body = await page.locator('body').innerText()
  console.log('含「浮动范围」:', body.includes('浮动范围') ? '✓' : '✗')

  await page.screenshot({ path: OUT + '/80_float_range_ui.png' })

  // 找「浮动范围」下拉（字典 PRCP_SIM_FLOAT_TYPE）
  const sels = page.locator('.ant-select')
  const n = await sels.count()
  let found = false
  for (let i = 0; i < n; i++) {
    const s = sels.nth(i)
    const t = await s.innerText().catch(() => '')
    if (t.includes('浮动比例') || t.includes('绝对金额')) {
      await s.click(); await page.waitForTimeout(700)
      const opts = await page.locator('.ant-select-item-option-content').allInnerTexts()
      console.log(`浮动范围下拉（当前="${t.trim()}"）→ 选项: ${opts.map(o=>o.trim()).join(' | ')}`)
      // 切到「绝对金额」看单位是否联动
      await page.locator('.ant-select-item-option:has-text("绝对金额")').first().click()
      await page.waitForTimeout(1200)
      const body2 = await page.locator('body').innerText()
      console.log('切绝对金额后出现单位选择:', body2.includes('浮动范围') && (await page.locator('.ant-select:has-text("万")').count()) > 0 ? '✓' : '?')
      await page.screenshot({ path: OUT + '/81_float_range_abs.png' })
      found = true
      break
    }
  }
  if (!found) console.log('!! 未找到浮动范围下拉')

  console.log('\n控制台错误:', errors.length ? errors.slice(0, 5) : '无')
  await browser.close()
})().catch((e) => { console.error('FAIL:', e.message); process.exit(1) })
