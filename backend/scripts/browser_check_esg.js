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

  // 2. 进桥接页
  await page.goto(BASE + '/esg/bridge', { waitUntil: 'networkidle' })
  await page.waitForTimeout(2000)
  await page.screenshot({ path: OUT + '/01_bridge_page.png' })

  // 3. 切到「推理结果」Tab 再点「走势」按钮
  const resTab = page.locator('.ant-tabs-tab:has-text("推理结果")').first()
  if (await resTab.count()) {
    await resTab.click()
    await page.waitForTimeout(1800)
    await page.screenshot({ path: OUT + '/01b_results_tab.png' })
    console.log('✓ 已切到推理结果 Tab')
  }
  const btn = page.locator('button:has-text("走势")').first()
  if (await btn.count() === 0) {
    console.log('!! 未找到走势按钮')
    await browser.close()
    return
  }
  await btn.click()
  await page.waitForTimeout(1800)
  await page.screenshot({ path: OUT + '/02_result_modal.png' })

  // 4. PCA 因子 Tab
  const pcaTab = page.locator('.ant-tabs-tab:has-text("PCA 因子")').first()
  if (await pcaTab.count()) {
    await pcaTab.click()
    await page.waitForTimeout(2500)
    await page.screenshot({ path: OUT + '/03_pca_tab.png' })
    console.log('✓ PCA 因子 Tab 已渲染')
  } else {
    console.log('!! 未找到 PCA Tab')
  }

  // 5. 利率情景 Tab
  const scnTab = page.locator('.ant-tabs-tab:has-text("利率情景")').first()
  if (await scnTab.count()) {
    await scnTab.click()
    await page.waitForTimeout(3500)
    await page.screenshot({ path: OUT + '/04_scenario_family.png' })
    console.log('✓ 利率情景 Tab 已渲染')

    // 6. 切换曲线条数 50
    const seg50 = page.locator('.ant-segmented-item-label:has-text("50 条")').first()
    if (await seg50.count()) {
      await seg50.click()
      await page.waitForTimeout(3000)
      await page.screenshot({ path: OUT + '/05_curve_limit_50.png' })
      console.log('✓ 曲线条数 50 切换成功')
    }

    // 7. 切到分位数带
    const band = page.locator('.ant-segmented-item-label:has-text("分位数带")').first()
    if (await band.count()) {
      await band.click()
      await page.waitForTimeout(2500)
      await page.screenshot({ path: OUT + '/06_quantile_band.png' })
      console.log('✓ 分位数带视图已渲染')
    }

    // 8. 切到期限结构
    const ts = page.locator('.ant-segmented-item-label:has-text("期限结构")').first()
    if (await ts.count()) {
      await ts.click()
      await page.waitForTimeout(2500)
      await page.screenshot({ path: OUT + '/07_term_structure.png' })
      console.log('✓ 期限结构视图已渲染')
    }

    // 9. 切到因子序列
    const fs = page.locator('.ant-segmented-item-label:has-text("因子序列")').first()
    if (await fs.count()) {
      await fs.click()
      await page.waitForTimeout(2500)
      await page.screenshot({ path: OUT + '/08_factor_series.png' })
      console.log('✓ 因子序列视图已渲染')
    }
  } else {
    console.log('!! 未找到利率情景 Tab')
  }

  console.log('\n控制台错误:', errors.length ? errors.slice(0, 8) : '无')
  await browser.close()
})().catch((e) => { console.error('FAIL:', e.message); process.exit(1) })
