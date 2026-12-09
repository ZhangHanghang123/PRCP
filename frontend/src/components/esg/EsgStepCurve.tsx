/** ESG 场景工厂 · 步骤 2 · 曲线准备
 *
 * 曲线库各源统计 + Svensson 参数还原（指定日期 / 期限）→ ECharts 画曲线
 * 这是步骤 3「导出 16 期限历史 CSV」的上游预览与校对环节
 */
import React, { useEffect, useMemo, useState } from 'react'
import {
  Card, Form, Select, Button, Row, Col, Space, Tag, DatePicker, Empty,
  Statistic, message, Spin, Table, Alert, Tooltip, Tabs,
} from 'antd'
import {
  ReloadOutlined, LineChartOutlined, FundOutlined, DatabaseOutlined,
} from '@ant-design/icons'
import ReactECharts from 'echarts-for-react'
import dayjs, { Dayjs } from 'dayjs'
import {
  yieldCurveApi, ESG_SOURCE_OPTIONS, YieldCurvePoint,
} from '../../api/esg'
import EsgT0Panel from './EsgT0Panel'

const DEFAULT_TENORS = [1, 3, 6, 12, 24, 36, 48, 60, 84, 120, 180, 240, 360]

const EsgStepCurve: React.FC = () => {
  const [sources, setSources] = useState<{ source: string; count: number; min_date?: string; max_date?: string }[]>([])
  const [source, setSource] = useState<string>('ECB')
  const [curveDate, setCurveDate] = useState<Dayjs | null>(null)
  const [tenors, setTenors] = useState<number[]>(DEFAULT_TENORS)
  const [ratesPct, setRatesPct] = useState<number[]>([])
  const [loading, setLoading] = useState(false)
  const [curvePoint, setCurvePoint] = useState<YieldCurvePoint | null>(null)

  // 该源在库里的实际日期区间
  const sourceRange = useMemo(
    () => sources.find((s) => s.source === source),
    [sources, source])

  /** 切源时把日期跳到该源最新可用日 —— 避免落在无数据的日期上 */
  const pickLatestDate = (src: string, list: typeof sources) => {
    const hit = list.find((s) => s.source === src)
    if (hit?.max_date) {
      setCurveDate(dayjs(hit.max_date))
      return true
    }
    return false
  }

  useEffect(() => {
    yieldCurveApi.sources().then((r) => {
      const items = r.items || []
      setSources(items)
      if (items.length > 0) {
        // 默认源优先 ECB（数据最全），否则取第一个可用源
        const preferred = items.some((x: any) => x.source === 'ECB')
          ? 'ECB' : items[0].source
        setSource(preferred)
        pickLatestDate(preferred, items)
      }
    }).catch(() => {})
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleSourceChange = (next: string) => {
    setSource(next)
    if (!pickLatestDate(next, sources)) {
      message.warning(`${next} 源在曲线库中无可用日期`)
    }
  }

  const handleCalculate = async () => {
    if (!curveDate) {
      message.warning('请选择日期')
      return
    }
    setLoading(true)
    try {
      const dateStr = curveDate.format('YYYY-MM-DD')
      const r = await yieldCurveApi.rates(dateStr, { tenors, source })
      if (!r.items?.length) {
        message.warning(`${dateStr} / ${source} 没有曲线数据`)
        setRatesPct([])
        return
      }
      setRatesPct(r.items[0].rates_pct)
      const pt = await yieldCurveApi.get(dateStr, source)
      setCurvePoint(pt.items?.[0] || null)
    } catch (e: any) {
      message.error(e?.response?.data?.detail || '曲线还原失败')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    // 等 sources 到位（此时 curveDate 已跳到最新可用日）再算一次
    if (!curveDate || !sources.length) return
    handleCalculate()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [curveDate?.format('YYYY-MM-DD'), source])

  const chartOption = useMemo(() => ({
    tooltip: {
      trigger: 'axis',
      formatter: (params: any) => {
        const p = params[0]
        return `${p.axisValue}<br/><b>${p.value.toFixed(3)}%</b>`
      },
    },
    grid: { left: 60, right: 30, top: 30, bottom: 40 },
    xAxis: {
      type: 'category',
      data: tenors.map((t) => `${t}M`),
      name: '期限（月）',
      nameLocation: 'middle',
      nameGap: 25,
    },
    yAxis: {
      type: 'value',
      name: '利率 (%)',
      axisLabel: { formatter: (v: number) => `${v.toFixed(2)}%` },
    },
    series: [{
      type: 'line',
      data: ratesPct,
      smooth: true,
      symbol: 'circle',
      symbolSize: 8,
      lineStyle: { width: 3, color: '#13c2c2' },
      itemStyle: { color: '#13c2c2' },
      areaStyle: { color: 'rgba(19,194,82,0.1)' },
      markPoint: {
        symbol: 'pin',
        data: [
          { type: 'max', name: '最高' },
          { type: 'min', name: '最低' },
        ],
      },
    }],
  }), [tenors, ratesPct])

  const shortRate = ratesPct[0]
  const longRate = ratesPct[ratesPct.length - 1]
  const slope = shortRate != null && longRate != null ? longRate - shortRate : null

  const curveTab = (
    <div>
      <Card size="small" style={{ marginBottom: 12 }}>
        <Row gutter={16}>
          <Col span={4}>
            <Statistic title="曲线库总数"
              value={sources.reduce((a, s) => a + s.count, 0)}
              prefix={<FundOutlined style={{ color: '#722ed1' }} />}
              valueStyle={{ fontSize: 14 }} />
          </Col>
          {sources.map((s) => {
            const c = ESG_SOURCE_OPTIONS.find((x) => x.value === s.source)
            return (
              <Col span={4} key={s.source}>
                <Statistic
                  title={<Tag color={c?.color}>{c?.label || s.source}</Tag>}
                  value={s.count}
                  valueStyle={{ fontSize: 14 }}
                />
                <div style={{ fontSize: 10, color: '#999', marginTop: 2 }}>
                  {s.min_date ? `${s.min_date} ~ ${s.max_date}` : '无数据'}
                </div>
              </Col>
            )
          })}
        </Row>
      </Card>

      <Card size="small" title={<Space><LineChartOutlined />Svensson 曲线还原</Space>}>
        <Alert type="info" showIcon style={{ marginBottom: 12 }}
          message={<span style={{ fontSize: 12 }}>
            曲线库存的是 Svensson 6 参数（θ₀/θ₁/θ₂/θ₃/λ₁/λ₂），本页按指定期限还原成收益率曲线。
            步骤 3 生成时会把选定区间的历史曲线导出为 16 期限 CSV 交给 citideepalm 标定。
            选 <b>CNYBOND</b> 时直接使用中债国债即期曲线（真实数据，不经 Svensson 还原）。
          </span>} />

        <Form layout="inline" style={{ marginBottom: 12 }}>
          <Form.Item label="数据源">
            <Select
              value={source}
              onChange={handleSourceChange}
              style={{ width: 180 }}
              options={ESG_SOURCE_OPTIONS.map((x) => ({ value: x.value, label: x.label }))}
            />
          </Form.Item>
          <Form.Item label="日期"
            extra={sourceRange
              ? `可用区间 ${sourceRange.min_date} ~ ${sourceRange.max_date}`
              : undefined}>
            <Space size={4}>
              <DatePicker
                value={curveDate}
                onChange={setCurveDate}
                format="YYYY-MM-DD"
                allowClear={false}
              />
              <Tooltip title="跳到该源最新可用日期">
                <Button onClick={() => pickLatestDate(source, sources)}>最新</Button>
              </Tooltip>
            </Space>
          </Form.Item>
          <Form.Item label="期限（自定义）">
            <Select
              mode="multiple"
              value={tenors}
              onChange={(v) => setTenors((v as number[]).sort((a, b) => a - b))}
              style={{ width: 320 }}
              options={[1, 3, 6, 12, 24, 36, 48, 60, 84, 120, 180, 240, 360].map((m) => ({
                value: m, label: `${m}M`,
              }))}
            />
          </Form.Item>
          <Form.Item>
            <Button type="primary" icon={<ReloadOutlined />} loading={loading} onClick={handleCalculate}>
              计算还原
            </Button>
          </Form.Item>
        </Form>

        <Spin spinning={loading}>
          {ratesPct.length === 0 ? (
            <Empty description="该日期没有曲线数据，请选其他日期" />
          ) : (
            <>
              <Row gutter={16} style={{ marginBottom: 12 }}>
                <Col span={6}>
                  <Statistic title="短端利率 (1M)"
                    value={shortRate != null ? (shortRate as number).toFixed(3) : '-'}
                    suffix="%" valueStyle={{ color: '#1890ff' }} />
                </Col>
                <Col span={6}>
                  <Statistic title="长端利率 (30Y)"
                    value={longRate != null ? (longRate as number).toFixed(3) : '-'}
                    suffix="%" valueStyle={{ color: '#fa541c' }} />
                </Col>
                <Col span={6}>
                  <Statistic title="期限溢价（slope）"
                    value={slope != null ? (slope as number).toFixed(3) : '-'}
                    suffix="%" valueStyle={{ color: slope && slope > 0 ? '#52c41a' : '#fa8c16' }} />
                </Col>
                <Col span={6}>
                  <Statistic title="期限点数" value={tenors.length}
                    valueStyle={{ color: '#722ed1' }} />
                </Col>
              </Row>

              <ReactECharts option={chartOption} style={{ height: 380 }} />

              {curvePoint && (
                <Card size="small" style={{ marginTop: 12 }} title="Svensson 6 参数">
                  <Row gutter={16}>
                    <Col span={4}><Statistic title="θ₀ 水平" value={curvePoint.theta0.toFixed(4)} valueStyle={{ fontSize: 13 }} /></Col>
                    <Col span={4}><Statistic title="θ₁ 斜率" value={curvePoint.theta1.toFixed(4)} valueStyle={{ fontSize: 13 }} /></Col>
                    <Col span={4}><Statistic title="θ₂ 第一曲度" value={curvePoint.theta2.toFixed(4)} valueStyle={{ fontSize: 13 }} /></Col>
                    <Col span={4}><Statistic title="θ₃ 第二曲度" value={curvePoint.theta3.toFixed(4)} valueStyle={{ fontSize: 13 }} /></Col>
                    <Col span={4}><Statistic title="λ₁ 衰减1" value={curvePoint.lambda1.toFixed(4)} valueStyle={{ fontSize: 13 }} /></Col>
                    <Col span={4}><Statistic title="λ₂ 衰减2" value={curvePoint.lambda2.toFixed(4)} valueStyle={{ fontSize: 13 }} /></Col>
                  </Row>
                </Card>
              )}

              <Card size="small" style={{ marginTop: 12 }} title={`${tenors.length} 期限利率表`}>
                <Table
                  rowKey={(_, i) => String(i)}
                  size="small"
                  pagination={false}
                  dataSource={tenors.map((t, i) => ({ key: t, rate: ratesPct[i] }))}
                  columns={[
                    { title: '期限（月）', dataIndex: 'key', width: 120 },
                    { title: '利率（%）', dataIndex: 'rate', align: 'right' as const,
                      render: (v: number) => v?.toFixed(4) },
                  ]}
                />
              </Card>
            </>
          )}
        </Spin>
      </Card>
    </div>
  )

  return (
    <div>
      <Tabs defaultActiveKey="curve" items={[
        {
          key: 'curve',
          label: <Space><LineChartOutlined />曲线还原</Space>,
          children: curveTab,
        },
        {
          key: 't0',
          label: <Space><DatabaseOutlined />账户册 T0</Space>,
          children: <EsgT0Panel />,
        },
      ]} />
    </div>
  )
}

export default EsgStepCurve
