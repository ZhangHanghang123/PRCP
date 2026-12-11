/** ESG 场景工厂 · 账户册 T0 面板（数据全部来自 prcp_data_basic）
 *
 * ⚠ 当前未挂载到任何页面：
 *   ESG 工厂已定位为「市场情景侧」四步流程（方案定义 → 曲线准备 → 情景生成 → 结果分析），
 *   暂不调用策略推理；而 T0 账户册是策略推理的输入，无下游消费，故从「曲线准备」移出。
 *
 *   保留本组件与后端端点（GET /esg/accounts/t0、/esg/accounts/t0/{node_code}），
 *   便于以下两种情形直接复用：
 *     ① 重新启用策略推理时，在结果分析里附带账户册输入视图
 *     ② 将账户册视图下沉到「数据维护 / 账户册维护」模块
 *
 *   展示内容：
 *   · T0 账户清单（双口径余额、利率、风险权重、桶覆盖数、溯源指纹）
 *   · 选中账户的 66 期限桶分布（原始本金 / 剩余本金 / 原始利率）
 */
import React, { useEffect, useMemo, useState } from 'react'
import {
  Card, Table, Tag, Space, Row, Col, Statistic, Empty, Spin, Select, Alert,
  Button, Tooltip, message,
} from 'antd'
import { ReloadOutlined, DatabaseOutlined, InfoCircleOutlined } from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import ReactECharts from 'echarts-for-react'
import { esgBridgeApi } from '../../api/esg'

interface T0Account {
  node_code: string
  node_name: string
  category: string
  is_leaf: number
  node_level: number
  current_balance: number | null
  t0_current_balance: number | null
  t0_weighted_rate: number | null
  t0_risk_weight: number | null
  t0_asf_rsf: number | null
  t0_hqla_factor: number | null
  currency_code: string
  paper_role: string | null
  business_growth_rate_annual: number | null
  t0_source_file: string
  t0_source_sha256: string
  data_date: string
  n_orig_buckets: number
  n_rem_buckets: number
  n_rate_buckets: number
}

const bucketLabel = (b: string) => {
  if (b === 'other') return '其他'
  if (b.startsWith('y')) return `${b.slice(1)}Y`
  return `${b.slice(1)}M`
}

const EsgT0Panel: React.FC = () => {
  const [data, setData] = useState<{
    items: T0Account[]; total: number; data_date: string | null
    source_file: string | null; source_sha256: string | null
  } | null>(null)
  const [loading, setLoading] = useState(false)
  const [sel, setSel] = useState<string | null>(null)
  const [detail, setDetail] = useState<any>(null)
  const [detailLoading, setDetailLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const r = await esgBridgeApi.listT0Accounts({ limit: 200 })
      setData(r)
      if (!sel && r.items?.length) setSel(r.items[0].node_code)
    } catch (e) {
      message.error('T0 账户册加载失败')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  useEffect(() => {
    if (!sel) return
    setDetailLoading(true)
    esgBridgeApi.getT0AccountDetail(sel)
      .then(setDetail)
      .catch(() => setDetail(null))
      .finally(() => setDetailLoading(false))
  }, [sel])

  // 桶分布图：原始本金 / 剩余本金（柱）+ 原始利率（线）
  const bucketOpt = useMemo(() => {
    if (!detail) return null
    const buckets: string[] = detail.buckets
    const orig: number[] = detail.original_principal
    const rem: number[] = detail.remaining_principal
    const rate: number[] = detail.original_rates
    const labels = buckets.map(bucketLabel)
    const hasOrig = orig.some((v) => v != null && v !== 0)
    const hasRem = rem.some((v) => v != null && v !== 0)
    const hasRate = rate.some((v) => v != null && v !== 0)
    const series: any[] = []
    if (hasOrig) {
      series.push({
        name: '原始期限本金（亿元）', type: 'bar', yAxisIndex: 0,
        data: orig.map((v) => (v == null ? null : Number((v / 1e8).toFixed(4)))),
        itemStyle: { color: '#165dff' },
      })
    }
    if (hasRem) {
      series.push({
        name: '剩余期限本金（亿元）', type: 'bar', yAxisIndex: 0,
        data: rem.map((v) => (v == null ? null : Number((v / 1e8).toFixed(4)))),
        itemStyle: { color: '#00a870' },
      })
    }
    if (hasRate) {
      series.push({
        name: '原始期限利率（%）', type: 'line', yAxisIndex: 1,
        data: rate.map((v) => (v == null ? null : Number((v * 100).toFixed(4)))),
        itemStyle: { color: '#d32029' }, lineStyle: { width: 1.8 },
        smooth: true,
      })
    }
    return {
      grid: { left: 70, right: 60, top: 44, bottom: 40 },
      tooltip: { trigger: 'axis' },
      legend: { top: 4 },
      xAxis: {
        type: 'category', data: labels,
        axisLabel: { interval: 4 }, name: '期限',
      },
      yAxis: [
        { type: 'value', name: '本金（亿元）', scale: true },
        { type: 'value', name: '利率(%)', scale: true, position: 'right' },
      ],
      series,
    }
  }, [detail])

  const cols: ColumnsType<T0Account> = [
    { title: '账户码', dataIndex: 'node_code', width: 150,
      render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
    { title: '账户名称', dataIndex: 'node_name', width: 190 },
    { title: '类别', dataIndex: 'category', width: 70,
      render: (v: string) => (
        <Tag color={v === 'A' ? 'blue' : v === 'L' ? 'orange' : 'default'}>{v}</Tag>
      ) },
    { title: '叶子', dataIndex: 'is_leaf', width: 60,
      render: (v: number) => (v ? <Tag color="green">是</Tag> : '-') },
    { title: '主数据余额（亿元）', dataIndex: 'current_balance', width: 150,
      render: (v?: number) => (v == null ? '-' : (v / 1e8).toFixed(2)),
      sorter: (a, b) => (a.current_balance || 0) - (b.current_balance || 0) },
    { title: 'T0 余额（亿元）', dataIndex: 't0_current_balance', width: 140,
      render: (v?: number) => (v == null ? '-' : (v / 1e8).toFixed(2)) },
    { title: 'T0 加权利率', dataIndex: 't0_weighted_rate', width: 110,
      render: (v?: number) => (v == null ? '-' : `${(v * 100).toFixed(3)}%`) },
    { title: '风险权重', dataIndex: 't0_risk_weight', width: 90,
      render: (v?: number) => (v == null ? '-' : v.toFixed(3)) },
    { title: '桶覆盖', width: 150,
      render: (_: any, r: T0Account) => (
        <Space size={2}>
          <Tag color="blue">原 {r.n_orig_buckets}</Tag>
          <Tag color="green">剩 {r.n_rem_buckets}</Tag>
          <Tag color="purple">息 {r.n_rate_buckets}</Tag>
        </Space>
      ) },
    { title: '策略角色', dataIndex: 'paper_role', width: 110,
      render: (v?: string) => (v ? <Tag>{v}</Tag> : '-') },
    { title: '操作', width: 80, fixed: 'right',
      render: (_: any, r: T0Account) => (
        <Button size="small" type={sel === r.node_code ? 'primary' : 'default'}
          onClick={(e) => { e.stopPropagation(); setSel(r.node_code) }}>
          查看
        </Button>
      ) },
  ]

  const leafCount = data?.items.filter((x) => x.is_leaf).length || 0
  // 只统计叶子账户：汇总行的余额是子节点之和，全量相加会重复计算
  const leafItems = data?.items.filter((x) => x.is_leaf) || []
  const t0Sum = leafItems.reduce((a, x) => a + (x.t0_current_balance || 0), 0)
  const mdSum = leafItems.reduce((a, x) => a + (x.current_balance || 0), 0)

  return (
    <div>
      <Card size="small" style={{ marginBottom: 12 }}>
        <Row gutter={16} align="middle">
          <Col span={16}>
            <Space size={24}>
              <Statistic title="账户总数" value={data?.total || 0}
                prefix={<DatabaseOutlined style={{ color: '#165dff' }} />} />
              <Statistic title="叶子账户" value={leafCount} />
              <Statistic title={<Tooltip title="仅叶子账户（排除汇总行，避免重复计算）">
                <span>T0 余额合计（亿元）</span></Tooltip>}
                value={(t0Sum / 1e8).toFixed(0)} />
              <Statistic title={<Tooltip title="仅叶子账户（排除汇总行，避免重复计算）">
                <span>主数据余额合计（亿元）</span></Tooltip>}
                value={(mdSum / 1e8).toFixed(0)} />
            </Space>
          </Col>
          <Col span={8} style={{ textAlign: 'right' }}>
            <Space>
              <Select
                style={{ width: 300 }} showSearch value={sel ?? undefined}
                onChange={setSel} placeholder="选择账户查看桶分布"
                optionFilterProp="label"
                options={(data?.items || []).map((x) => ({
                  value: x.node_code,
                  label: `${x.node_code} ${x.node_name}`,
                }))}
              />
              <Button icon={<ReloadOutlined />} onClick={load} loading={loading} />
            </Space>
          </Col>
        </Row>
      </Card>

      {data?.source_file && (
        <Alert type="info" showIcon style={{ marginBottom: 10 }}
          message={<span style={{ fontSize: 12 }}>
            数据源：<code>{data.source_file}</code>
            {data.source_sha256 && <> · 指纹 <code>{data.source_sha256.slice(0, 16)}…</code></>}
            {data.data_date && <> · 快照日 <code>{data.data_date}</code></>}
            　（已落库 prcp_data_basic，页面不再直接读文件）
          </span>} />
      )}

      <Card size="small" title="T0 账户清单">
        <Table size="small" rowKey="node_code" columns={cols}
          dataSource={data?.items || []} loading={loading}
          scroll={{ x: 1500 }}
          pagination={{ pageSize: 12, showSizeChanger: false }}
          rowClassName={(r) => (r.node_code === sel ? 'ant-table-row-selected' : '')}
          onRow={(r) => ({ onClick: () => setSel(r.node_code) })}
          locale={{ emptyText: <Empty description="prcp_data_basic 无账户数据" /> }} />
      </Card>

      <Card size="small" style={{ marginTop: 12 }}
        title={detail
          ? `期限桶分布 · ${detail.node_code} ${detail.node_name}`
          : '期限桶分布'}
        extra={detail && (
          <Space size={16}>
            <Statistic title="T0 余额（亿元）" value={((detail.t0_current_balance || 0) / 1e8).toFixed(2)}
              valueStyle={{ fontSize: 14 }} />
            <Statistic title="加权利率"
              value={detail.t0_weighted_rate == null ? '-'
                : `${(detail.t0_weighted_rate * 100).toFixed(3)}%`}
              valueStyle={{ fontSize: 14 }} />
            <Statistic title="币种" value={detail.currency_code || '-'}
              valueStyle={{ fontSize: 14 }} />
          </Space>
        )}>
        {detailLoading ? <Spin style={{ display: 'block', padding: 30 }} />
          : bucketOpt ? <ReactECharts option={bucketOpt} style={{ height: 340 }} />
            : <Empty description="请选择账户" />}
      </Card>
    </div>
  )
}

export default EsgT0Panel
