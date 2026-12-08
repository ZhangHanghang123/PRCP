/** ESG 桥接 · PCA 因子与利率情景图形化组件
 *
 * ① PcaPanel     —— 解释方差柱状图 + 主成分载荷曲线 + 平均收益率曲线
 * ② ScenarioPanel —— 分位数带 + 曲线族（条数可控）+ 期限结构 + 因子时间序列
 */
import React, { useEffect, useMemo, useState } from 'react'
import {
  Card, Row, Col, Statistic, Tag, Select, Slider, Space, Empty, Spin,
  Alert, Tooltip, Segmented, Descriptions,
} from 'antd'
import {
  AreaChartOutlined, LineChartOutlined, SlidersOutlined, InfoCircleOutlined,
} from '@ant-design/icons'
import ReactECharts from 'echarts-for-react'
import {
  esgBridgeApi, EsgBridgePca, EsgBridgeScenarioAnalysis,
} from '../../api/esg'

const PCT = (v?: number | null, d = 3) =>
  v == null ? '-' : `${(v * 100).toFixed(d)}%`

/** 期限（月）→ 可读标签 */
const tenorLabel = (m: number) => {
  if (m < 12) return `${m}M`
  const y = m / 12
  return Number.isInteger(y) ? `${y}Y` : `${y.toFixed(1)}Y`
}

// ============================================================
// ① PCA 因子面板
// ============================================================
export const PcaPanel: React.FC<{ packageId: number }> = ({ packageId }) => {
  const [data, setData] = useState<EsgBridgePca | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!packageId) return
    setLoading(true)
    esgBridgeApi.getPca(packageId)
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false))
  }, [packageId])

  // 解释方差柱状图
  const evrOpt = useMemo(() => {
    if (!data?.factors?.length) return null
    const colors = ['#534AB7', '#1D9E75', '#BA7517']
    return {
      grid: { left: 60, right: 24, top: 24, bottom: 30 },
      tooltip: {
        trigger: 'axis',
        formatter: (p: any) => {
          const it = data.factors[p[0].dataIndex]
          return `${it.label}<br/>解释方差：${(it.ratio * 100).toFixed(2)}%`
        },
      },
      xAxis: { type: 'category', data: data.factors.map((f) => `F${f.index}`) },
      yAxis: { type: 'value', name: '解释方差(%)', axisLabel: { formatter: (v: number) => v.toFixed(0) } },
      series: [{
        type: 'bar',
        barWidth: '46%',
        data: data.factors.map((f, i) => ({
          value: Number(((f.ratio ?? 0) * 100).toFixed(2)),
          itemStyle: { color: colors[i % colors.length], borderRadius: [4, 4, 0, 0] },
        })),
        label: {
          show: true, position: 'top',
          formatter: (p: any) => `${p.value}%`,
        },
      }],
    }
  }, [data])

  // 主成分载荷曲线
  const loadingOpt = useMemo(() => {
    if (!data?.factors?.length) return null
    const colors = ['#534AB7', '#1D9E75', '#BA7517']
    return {
      grid: { left: 70, right: 24, top: 40, bottom: 40 },
      tooltip: { trigger: 'axis' },
      legend: { top: 4, data: data.factors.map((f) => `F${f.index} ${f.label}`) },
      xAxis: {
        type: 'category', data: data.tenors.map(tenorLabel),
        axisLabel: { interval: 29 },
        name: '期限', nameLocation: 'end', nameGap: 8,
      },
      yAxis: { type: 'value', name: '载荷', scale: true, nameGap: 12 },
      series: data.factors.map((f, i) => ({
        name: `F${f.index} ${f.label}`,
        type: 'line', smooth: true, showSymbol: false,
        data: f.loadings,
        itemStyle: { color: colors[i % colors.length] },
        lineStyle: { width: i === 0 ? 2.4 : 1.6 },
      })),
    }
  }, [data])

  // 平均收益率曲线
  const meanOpt = useMemo(() => {
    if (!data?.mean_curve?.length) return null
    return {
      grid: { left: 70, right: 24, top: 24, bottom: 40 },
      tooltip: {
        trigger: 'axis',
        formatter: (p: any) => `${p[0].axisValue}<br/>平均收益率：${(p[0].value * 100).toFixed(3)}%`,
      },
      xAxis: {
        type: 'category', data: data.tenors.map(tenorLabel),
        axisLabel: { interval: 29 }, name: '期限', nameLocation: 'end', nameGap: 8,
      },
      yAxis: { type: 'value', name: '收益率(%)', scale: true, axisLabel: { formatter: (v: number) => v.toFixed(2) } },
      series: [{
        type: 'line', smooth: true, showSymbol: false,
        data: data.mean_curve.map((v) => Number((v * 100).toFixed(4))),
        areaStyle: { opacity: 0.1 },
        itemStyle: { color: '#165dff' },
      }],
    }
  }, [data])

  if (loading) return <Spin tip="加载 PCA 因子中..." spinning style={{ display: 'block', padding: 40 }} />
  if (!data?.factors?.length) {
    return <Empty description="该情景包无 PCA 数据（生成包时未解析 policy_pca）" />
  }

  return (
    <div>
      <Row gutter={12} style={{ marginBottom: 10 }}>
        {data.factors.map((f, i) => (
          <Col span={6} key={f.index}>
            <Card size="small">
              <Statistic
                title={<Space><Tag color={['purple', 'green', 'orange'][i % 3]}>F{f.index}</Tag>{f.label}</Space>}
                value={PCT(f.ratio, 2)}
                valueStyle={{ fontSize: 20 }}
              />
            </Card>
          </Col>
        ))}
        <Col span={6}>
          <Card size="small">
            <Statistic title="平均曲线 1M" value={PCT(data.mean_curve?.[0], 3)} valueStyle={{ fontSize: 20 }} />
          </Card>
        </Col>
      </Row>

      <Alert
        type="info" showIcon style={{ marginBottom: 10 }}
        message={
          <span style={{ fontSize: 12 }}>
            PCA 由 citideepalm 在策略特征空间（3 因子 / 180 期限）标定。
            F1 解释方差占比最高（水平因子），对应收益率曲线的平行移动；
            F2/F3 分别对应斜率与曲率形态。载荷符号由 PCA 自行决定，以曲线形态为准。
          </span>
        }
      />

      <Row gutter={12}>
        <Col span={8}>
          <Card size="small" title="主成分解释方差">
            <ReactECharts option={evrOpt!} style={{ height: 260 }} />
          </Card>
        </Col>
        <Col span={16}>
          <Card size="small" title="主成分载荷曲线（横轴期限）">
            <ReactECharts option={loadingOpt!} style={{ height: 260 }} />
          </Card>
        </Col>
      </Row>

      <Card size="small" title="平均收益率曲线（PCA 中心路径，横轴期限）" style={{ marginTop: 12 }}>
        <ReactECharts option={meanOpt!} style={{ height: 280 }} />
      </Card>
    </div>
  )
}

// ============================================================
// ② 利率情景面板
// ============================================================
const CURVE_LIMITS = [5, 10, 20, 50]

export const ScenarioPanel: React.FC<{ packageId: number }> = ({ packageId }) => {
  const [data, setData] = useState<EsgBridgeScenarioAnalysis | null>(null)
  const [loading, setLoading] = useState(false)
  const [curveLimit, setCurveLimit] = useState(10)
  // 默认取末期（M36）：M0 是初始日，所有情景曲线完全重合，看不出分散度
  const [month, setMonth] = useState(36)
  const [scenario, setScenario] = useState(0)
  const [qt, setQt] = useState<string[]>(['1', '12', '60', '120', '360'])
  const [bandTenor, setBandTenor] = useState('12')
  const [view, setView] = useState<string>('family')

  const load = async () => {
    if (!packageId) return
    setLoading(true)
    try {
      const r = await esgBridgeApi.getScenarios(packageId, {
        curve_limit: curveLimit, month, scenario, quantiles: qt.join(','),
      })
      setData(r)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [packageId, curveLimit, month, scenario, qt.join(',')])

  // ── 分位数带：多期限 P50 线 + 选中期限的 P10-P90 阴影带 ──
  const bandOpt = useMemo(() => {
    if (!data?.quantile_band) return null
    const band = data.quantile_band
    const colors = ['#165dff', '#1D9E75', '#BA7517', '#D32029', '#7F77DD', '#00A2AE']
    const series: any[] = []

    // 选中期限的阴影带（custom series 绘制真实上下界多边形）
    const sel = band.series[bandTenor]
    if (sel) {
      const p10 = sel.p10, p90 = sel.p90
      const n = band.months.length
      series.push({
        type: 'custom',
        name: `${tenorLabel(Number(bandTenor))} P10-P90`,
        data: [[0, 0]],
        z: 1,
        renderItem: (params: any, api: any) => {
          const pts: any[] = []
          for (let i = 0; i < n; i++) pts.push(api.coord([i, p90[i]]))
          for (let i = n - 1; i >= 0; i--) pts.push(api.coord([i, p10[i]]))
          return {
            type: 'polygon',
            shape: { points: pts },
            style: api.style({ fill: '#165dff', opacity: 0.16 }),
          }
        },
      })
    }

    // 各期限 P50 折线
    qt.forEach((t, i) => {
      const s = band.series[t]
      if (!s) return
      series.push({
        name: `${tenorLabel(Number(t))} P50`, type: 'line',
        data: s.p50, symbol: 'none', smooth: true,
        itemStyle: { color: colors[i % colors.length] },
        lineStyle: { width: t === bandTenor ? 2.4 : 1.3 },
        z: t === bandTenor ? 3 : 2,
      })
    })

    return {
      grid: { left: 70, right: 24, top: 44, bottom: 34 },
      tooltip: {
        trigger: 'axis',
        valueFormatter: (v: number) => `${(v * 100).toFixed(3)}%`,
      },
      legend: {
        top: 4,
        data: qt.map((t) => `${tenorLabel(Number(t))} P50`),
      },
      xAxis: {
        type: 'category', data: band.months.map((m) => `M${m}`),
        name: '月份', axisLabel: { interval: 3 }, nameGap: 8,
      },
      yAxis: {
        type: 'value', name: '收益率(%)', scale: true, nameGap: 12,
        axisLabel: { formatter: (v: number) => (v * 100).toFixed(2) },
      },
      series,
    }
  }, [data, qt, bandTenor])

  // ── 曲线族：N 条情景曲线（横轴期限）──
  const familyOpt = useMemo(() => {
    if (!data?.curve_family) return null
    const fam = data.curve_family
    const colors = ['#165dff', '#00A870', '#ff8f1f', '#d32029', '#7F77DD', '#00A2AE',
      '#f7ba1e', '#8759d7', '#00b42a', '#f5319d']
    return {
      grid: { left: 70, right: 24, top: 24, bottom: 40 },
      tooltip: {
        trigger: 'axis',
        valueFormatter: (v: number) => `${(v * 100).toFixed(3)}%`,
      },
      legend: { show: false },
      xAxis: {
        type: 'category', data: fam.tenors.map(tenorLabel),
        axisLabel: { interval: 29 }, name: '期限',
      },
      yAxis: {
        type: 'value', name: '收益率(%)', scale: true, nameGap: 12,
        axisLabel: { formatter: (v: number) => (v * 100).toFixed(2) },
      },
      series: fam.curves.map((c, i) => ({
        name: `情景 ${fam.scenario_ids[i]}`,
        type: 'line', smooth: true, showSymbol: false,
        data: c,
        itemStyle: { color: colors[i % colors.length] },
        lineStyle: { width: 1.5, opacity: 0.85 },
      })),
    }
  }, [data])

  // ── 期限结构：同一情景多月份曲线对比 ──
  const structureOpt = useMemo(() => {
    if (!data?.term_structure) return null
    const ts = data.term_structure
    const colors = ['#165dff', '#00A870', '#ff8f1f', '#d32029', '#7F77DD']
    return {
      grid: { left: 70, right: 24, top: 40, bottom: 40 },
      tooltip: {
        trigger: 'axis',
        valueFormatter: (v: number) => `${(v * 100).toFixed(3)}%`,
      },
      legend: { top: 4 },
      xAxis: {
        type: 'category', data: ts.tenors.map(tenorLabel),
        axisLabel: { interval: 29 }, name: '期限',
      },
      yAxis: {
        type: 'value', name: '收益率(%)', scale: true, nameGap: 12,
        axisLabel: { formatter: (v: number) => (v * 100).toFixed(2) },
      },
      series: ts.months.map((m, i) => ({
        name: `M${m}`, type: 'line', smooth: true, showSymbol: false,
        data: ts.curves[String(m)],
        itemStyle: { color: colors[i % colors.length] },
        lineStyle: { width: i === ts.months.length - 1 ? 2.4 : 1.5 },
      })),
    }
  }, [data])

  // ── 因子时间序列 ──
  const factorOpt = useMemo(() => {
    if (!data?.factor_series) return null
    const fs = data.factor_series
    const colors = ['#534AB7', '#1D9E75', '#BA7517']
    return {
      grid: { left: 70, right: 24, top: 40, bottom: 34 },
      tooltip: { trigger: 'axis' },
      legend: { top: 4 },
      xAxis: {
        type: 'category', data: fs.months.map((m) => `M${m}`),
        name: '月份', axisLabel: { interval: 3 },
      },
      yAxis: { type: 'value', name: '因子值', scale: true },
      series: fs.values.map((v, i) => ({
        name: fs.names[i], type: 'line', smooth: true,
        data: v, itemStyle: { color: colors[i % colors.length] },
      })),
    }
  }, [data])

  if (loading && !data) {
    return <Spin tip="解析 market.pt 情景中..." spinning style={{ display: 'block', padding: 40 }} />
  }
  if (!data) return <Empty description="情景数据加载失败" />

  const tenorOptions = [1, 3, 6, 12, 24, 36, 60, 84, 120, 180, 240, 360]
    .map((t) => ({ value: String(t), label: tenorLabel(t) }))

  return (
    <div>
      {/* 控制区 */}
      <Card size="small" style={{ marginBottom: 10 }}
            title={<Space><SlidersOutlined />情景分析控制</Space>}>
        <Row gutter={16} align="middle">
          <Col span={7}>
            <div style={{ fontSize: 12, color: '#666', marginBottom: 4 }}>图形展示曲线条数</div>
            <Segmented
              value={curveLimit}
              onChange={(v) => setCurveLimit(Number(v))}
              options={CURVE_LIMITS.map((n) => ({ value: n, label: `${n} 条` }))}
            />
          </Col>
          <Col span={6}>
            <div style={{ fontSize: 12, color: '#666', marginBottom: 4 }}>
              曲线族月份：M{month}
            </div>
            <Slider
              min={0} max={Math.max(0, data.n_months - 1)} value={month}
              onChange={(v) => setMonth(Number(v))} tooltip={{ formatter: (v) => `M${v}` }}
            />
          </Col>
          <Col span={5}>
            <div style={{ fontSize: 12, color: '#666', marginBottom: 4 }}>
              期限结构 / 因子情景
            </div>
            <Select
              value={scenario} onChange={setScenario} style={{ width: '100%' }}
              options={Array.from({ length: data.n_scenarios }, (_, i) => ({
                value: i, label: `情景 ${i}`,
              }))}
            />
          </Col>
          <Col span={6}>
            <div style={{ fontSize: 12, color: '#666', marginBottom: 4 }}>
              分位数带期限
            </div>
            <Select
              mode="multiple" value={qt} onChange={setQt} style={{ width: '100%' }}
              options={tenorOptions} maxTagCount={5} placeholder="选择期限"
            />
          </Col>
        </Row>
        <Row gutter={16} align="middle" style={{ marginTop: 6 }}>
          <Col span={8}>
            <div style={{ fontSize: 12, color: '#666', marginBottom: 4 }}>
              阴影带展示期限（P10-P90）
            </div>
            <Select
              value={bandTenor} onChange={setBandTenor} style={{ width: '100%' }}
              options={qt.map((t) => ({ value: t, label: tenorLabel(Number(t)) }))}
            />
          </Col>
          <Col span={16}>
            <div style={{ fontSize: 11, color: '#999' }}>
              提示：M0 为初始日，所有情景曲线在起点重合（HJM 模型的固有特性），
              查看分散度请把月份滑到 M6 以后。
            </div>
          </Col>
        </Row>
      </Card>

      <Row gutter={12} style={{ marginBottom: 8 }}>
        <Col span={6}><Statistic title="情景总数" value={data.n_scenarios} /></Col>
        <Col span={6}><Statistic title="月份数" value={data.n_months} /></Col>
        <Col span={6}><Statistic title="期限点数" value={data.n_tenors} /></Col>
        <Col span={6}>
          <Statistic title="当前展示曲线" value={data.curve_family?.curves?.length || 0}
            suffix={`/ ${data.n_scenarios}`} />
        </Col>
      </Row>

      <Segmented
        style={{ marginBottom: 10 }}
        value={view}
        onChange={(v) => setView(String(v))}
        options={[
          { value: 'family', label: '曲线族', icon: <LineChartOutlined /> },
          { value: 'band', label: '分位数带', icon: <AreaChartOutlined /> },
          { value: 'structure', label: '期限结构', icon: <LineChartOutlined /> },
          { value: 'factor', label: '因子序列', icon: <AreaChartOutlined /> },
        ]}
      />

      {view === 'family' && (
        <Card size="small"
          title={`情景曲线族 · M${month}（${data.curve_family?.curves?.length || 0} 条 / 共 ${data.n_scenarios} 情景）`}
          extra={
            <Tooltip title="曲线条数可在上方控制区切换；超出条数的情景仍参与分位数带统计">
              <InfoCircleOutlined style={{ color: '#999' }} />
            </Tooltip>
          }>
          <ReactECharts option={familyOpt!} style={{ height: 400 }} />
        </Card>
      )}

      {view === 'band' && (
        <Card size="small" title="利率分位数带（P10 / P50 / P90，随月份演进）">
          <ReactECharts option={bandOpt!} style={{ height: 400 }} />
        </Card>
      )}

      {view === 'structure' && (
        <Card size="small" title={`期限结构演进 · 情景 ${scenario}`}>
          <ReactECharts option={structureOpt!} style={{ height: 400 }} />
        </Card>
      )}

      {view === 'factor' && (
        <Card size="small" title={`策略因子时间序列 · 情景 ${scenario}`}>
          {factorOpt
            ? <ReactECharts option={factorOpt} style={{ height: 400 }} />
            : <Empty description="该情景包无因子数据" />}
        </Card>
      )}
    </div>
  )
}
