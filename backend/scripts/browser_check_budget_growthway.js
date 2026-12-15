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
  await page.screenshot({ path: OUT + '/90_budget_tree.png' })

  // 逐个点击已配置节点，读取「新业务增长方式」当前值
  const names = ['1.1.1对公活期存款', '2.1.2.1AC', '2.2.1.3同业存单（NCD）',
                 '2.2.2.2中期借贷便利（MLF）', '1.2.个人贷款', '3.2.1 现金', '所有者权益']
  for (const nm of names) {
    const node = page.locator(`.ant-tree-treenode:has-text("${nm}")`).last()
    if (await node.count() === 0) { console.log(`  ${nm}: 未找到`); continue }
    await node.click()
    await page.waitForTimeout(1600)
    const sel = page.locator('.ant-select').filter({ hasText: /模型决策|存量求解/ }).first()
    let val = '?'
    if (await sel.count()) {
      val = (await sel.innerText()).trim()
      await sel.click(); await page.waitForTimeout(500)
      await page.keyboard.press('Escape'); await page.waitForTimeout(300)
    }
    const expect = ['2.1.2.1AC','2.2.1.3同业存单（NCD）','2.2.2.2中期借贷便利（MLF）'].some(k => nm.includes(k))
      ? '模型决策' : '存量求解'
    const ok = val === expect ? '✓' : '✗'
    console.log(`  ${ok} ${nm} → 当前「${val}」（应为 ${expect}）`)
  }
  await page.screenshot({ path: OUT + '/91_budget_node_detail.png' })
  console.log('\n控制台错误:', errors.length ? errors.slice(0, 5) : '无')
  await browser.close()
})().catch((e) => { console.error('FAIL:', e.message); process.exit(1) })
