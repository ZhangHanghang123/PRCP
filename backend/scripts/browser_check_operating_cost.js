const { chromium } = require('playwright')
const BASE = 'https://wxfzhh.online/prcp'
const OUT = 'C:/银行经营/PRCP/docs/_shots'

;(async () => {
  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 1500, height: 950 } })
  const errors = []
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
  page.on('pageerror', (e) => errors.push('PAGEERROR: ' + e.message))
  page.on('response', (r) => {
    if (r.url().includes('/operating-cost') && r.status() >= 400) {
      errors.push(`HTTP ${r.status()} ${r.url()}`)
    }
  })

  // 登录
  await page.goto(BASE + '/login', { waitUntil: 'networkidle' })
  await page.fill('input[type="text"], input[name="username"]', 'admin')
  await page.fill('input[type="password"]', 'admin123')
  await page.click('button[type="submit"], button:has-text("登录")')
  await page.waitForTimeout(2500)

  // 菜单：展开「计量参数补录」
  const menuItems = await page.locator('.ant-menu-submenu-title, .ant-menu-item').allInnerTexts()
  const top = menuItems.map(t => t.trim().replace(/\s+/g, '')).filter(Boolean)
  console.log('=== 顶级菜单 ===')
  top.forEach((t, i) => console.log(`  ${i + 1}. ${t}`))
  const iParam = top.findIndex(t => t.includes('计量参数补录'))
  console.log('计量参数补录位置:', iParam + 1)

  await page.locator('.ant-menu-submenu-title:has-text("计量参数补录")').first().click()
  await page.waitForTimeout(900)
  const subs = await page.locator('.ant-menu-item').allInnerTexts()
  const paramSubs = subs.map(t => t.trim().replace(/\s+/g, '')).filter(t =>
    /参数补录|运营成本/.test(t))
  console.log('分组下子项:', paramSubs.join(' | '))

  // 进入运营成本补录
  await page.locator('.ant-menu-item:has-text("运营成本补录")').first().click()
  await page.waitForTimeout(2500)
  console.log('URL:', page.url())
  const body = await page.locator('body').innerText()
  console.log('页面标题「运营成本补录」:', body.includes('运营成本补录') ? '✓' : '✗')
  console.log('含「计量参数补录」标签:', body.includes('计量参数补录') ? '✓' : '✗')
  await page.screenshot({ path: OUT + '/98_opcost_empty.png', fullPage: true })

  // 新增一条（与引擎当前 monthly_total 对齐：107.33 亿/月）
  await page.locator('button:has-text("新增记录")').first().click()
  await page.waitForTimeout(1200)
  await page.locator('.ant-modal .ant-picker').first().click()
  await page.waitForTimeout(600)
  await page.locator('.ant-picker-cell:has-text("1")').first().click()
  await page.waitForTimeout(400)
  await page.locator('.ant-picker-cell:has-text("1")').first().click()
  await page.waitForTimeout(600)

  const costInput = page.locator('.ant-modal input#operating_cost_wan')
    .or(page.locator('.ant-modal .ant-input-number-input').first())
  await costInput.fill('1073300')
  await page.waitForTimeout(300)

  const ratioInput = page.locator('.ant-modal .ant-input-number-input').nth(1)
  await ratioInput.fill('0.02')
  await page.waitForTimeout(300)

  await page.locator('.ant-modal input[placeholder*="含网点"]').fill('基线：与引擎 accounts.json monthly_total 对齐')
  await page.waitForTimeout(300)
  await page.screenshot({ path: OUT + '/99_opcost_form.png' })

  await page.locator('.ant-modal button:has-text("保存")').click()
  await page.waitForTimeout(2500)

  const rows = await page.locator('.ant-table-tbody tr.ant-table-row').count()
  console.log('新增后表格行数:', rows)
  const body2 = await page.locator('body').innerText()
  console.log('含「107.33 亿」:', body2.includes('107.33') ? '✓' : '✗')
  console.log('含「2%」比例:', body2.includes('2%') ? '✓' : '✗')
  await page.screenshot({ path: OUT + '/100_opcost_list.png', fullPage: true })

  // 重复新增应报 400
  await page.locator('button:has-text("新增记录")').first().click()
  await page.waitForTimeout(1000)
  await page.locator('.ant-modal .ant-picker').first().click()
  await page.waitForTimeout(500)
  await page.locator('.ant-picker-cell:has-text("1")').first().click()
  await page.waitForTimeout(400)
  await page.locator('.ant-picker-cell:has-text("1")').first().click()
  await page.waitForTimeout(500)
  await page.locator('.ant-modal .ant-input-number-input').first().fill('1073300')
  await page.waitForTimeout(300)
  await page.locator('.ant-modal button:has-text("保存")').click()
  await page.waitForTimeout(1800)
  const msg = await page.locator('.ant-message').allInnerTexts().catch(() => [])
  console.log('重复新增提示:', msg.length ? msg.join(' ') : '（无提示）')
  await page.screenshot({ path: OUT + '/101_opcost_dup.png' })
  await page.keyboard.press('Escape')
  await page.waitForTimeout(600)

  console.log('控制台/HTTP 错误:', errors.length ? errors.slice(0, 6) : '无')
  await browser.close()
})().catch(e => { console.error('FAIL:', e.message); process.exit(1) })
