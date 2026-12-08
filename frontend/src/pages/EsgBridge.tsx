/**
 * ESG ↔ citideepalm 桥接页
 * ① 生成情景包：PRCP 曲线库 → 16 期限 CSV → citideepalm HJM → market .pt → 落库
 * ② 推理触发：包 → citideepalm run_bmd / run_neural → 结果解析落库
 * ③ 结果展示：月度余额走势 + 期末账户摘要
 */
import React, { useEffect, useState } from 'react'
import {
  Card, Row, Col, Statistic, Table, Tag, Button, Space, InputNumber, Select,
  Modal, Descriptions, Tabs, Empty, Spin, message, Tooltip, Form, Input, Popconfirm,
} from 'antd'
import {
  ApiOutlined, RocketOutlined, EyeOutlined, ReloadOutlined, LinkOutlined, LineChartOutlined,
} from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import ReactECharts from 'echarts-for-react'
import { esgBridgeApi, EsgBridgePackage, EsgBridgeResult } from '../api/esg'
import { PcaPanel, ScenarioPanel } from '../components/esg/EsgAnalysisPanels'

const fmtNum = (v?: number, d = 4) => (v == null ? '-' : Number(v).toFixed(d))
const fmtMs = (v?: number) => (v == null ? '-' : v >= 1000 ? `${(v / 1000).toFixed(1)}s` : `${v}ms`)
const fmtBytes = (v?: number) => {
  if (v == null) return '-'
  if (v >= 1048576) return `${(v / 1048576).toFixed(2)} MB`
  if (v >= 1024) return `${(v / 1024).toFixed(1)} KB`
  return `${v} B`
}

const STATUS_TAG: Record<string, { c: string; t: string }> = {
  SUCCESS: { c: 'green', t: '成功' },
  FAILED: { c: 'red', t: '失败' },
  RUNNING: { c: 'blue', t: '运行中' },
}

const EsgBridge: React.FC = () => {
  const [packages, setPackages] = useState<EsgBridgePackage[]>([])
  const [results, setResults] = useState<EsgBridgeResult[]>([])
  const [loading, setLoading] = useState(false)
  const [genOpen, setGenOpen] = useState(false)
  const [genLoading, setGenLoading] = useState(false)
  const [detail, setDetail] = useState<any>(null)
  const [detailOpen, setDetailOpen] = useState(false)
  const [inferOpen, setInferOpen] = useState(false)
  const [inferLoading, setInferLoading] = useState(false)
  const [inferPkg, setInferPkg] = useState<EsgBridgePackage | null>(null)
  const [resultDetail, setResultDetail] = useState<any>(null)
  const [resultOpen, setResultOpen] = useState(false)
  const [form] = Form.useForm()
  const [inferForm] = Form.useForm()

  const load = async () => {
    setLoading(true)
    try {
      const [p, r] = await Promise.all([
        esgBridgeApi.listPackages({ limit: 100 }),
        esgBridgeApi.listResults({ limit: 100 }),
      ])
      setPackages(p.items || [])
      setResults(r.items || [])
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  const onGenerate = async () => {
    const v = await form.validateFields()
    setGenLoading(true)
    try {
      const out = await esgBridgeApi.generate({
        source: v.source, scenario_count: v.scenario_count, seed: v.seed,
        start_date: v.start_date, end_date: v.end_date,
      })
      message.success(`情景包生成成功：${out.package_code}（${out.n_scenarios} 情景 × ${out.horizon_months} 月，${fmtMs(out.duration_ms)}）`)
      setGenOpen(false)
      load()
    } catch (e) {
      // 拦截器已提示
    } finally {
      setGenLoading(false)
    }
  }

  const onInfer = async () => {
    if (!inferPkg) return
    const v = await inferForm.validateFields()
    setInferLoading(true)
    try {
      const out = await esgBridgeApi.infer(inferPkg.package_id, {
        mode: v.mode, scenario_index: v.scenario_index,
      })
      message.success(`推理完成：${out.result_code}（${out.month_rows} 月度行 / ${out.final_rows} 期末行）`)
      setInferOpen(false)
      load()
    } catch (e) {
      // 拦截器已提示
    } finally {
      setInferLoading(false)
    }
  }

  const openDetail = async (id: number) => {
    const d = await esgBridgeApi.getPackage(id)
    setDetail(d); setDetailOpen(true)
  }

  const openResult = async (id: number) => {
    const d = await esgBridgeApi.getResult(id)
    setResultDetail(d); setResultOpen(true)
  }

  const pkgCols: ColumnsType<EsgBridgePackage> = [
    { title: '编码', dataIndex: 'package_code', width: 160, render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
    { title: '状态', dataIndex: 'status', width: 80,
      render: (v: string) => <Tag color={STATUS_TAG[v]?.c}>{STATUS_TAG[v]?.t || v}</Tag> },
    { title: '情景×月', width: 100, render: (_: any, r: EsgBridgePackage) => `${r.n_scenarios ?? '-'} × ${r.horizon_months ?? '-'}` },
    { title: '因子', dataIndex: 'n_factors', width: 60 },
    { title: 'seed', dataIndex: 'seed', width: 70 },
    { title: '1M 均值', width: 100, render: (_: any, r: EsgBridgePackage) => fmtNum(r.y1m_mean) },
    { title: '30Y 均值', width: 100, render: (_: any, r: EsgBridgePackage) => fmtNum(r.y30y_mean) },
    { title: '文件', dataIndex: 'file_bytes', width: 90, render: fmtBytes },
    { title: '耗时', dataIndex: 'duration_ms', width: 80, render: fmtMs },
    { title: '生成时间', dataIndex: 'created_at', width: 160,
      render: (v?: string) => v?.substring(0, 19)?.replace('T', ' ') },
    { title: '操作', width: 180, fixed: 'right', render: (_: any, r: EsgBridgePackage) => (
      <Space size={4}>
        <Tooltip title="详情"><Button size="small" icon={<EyeOutlined />} onClick={() => openDetail(r.package_id)} /></Tooltip>
        {r.status === 'SUCCESS' && (
          <Tooltip title="调 citideepalm 推理（BMD/神经网络）">
            <Button size="small" type="primary" ghost icon={<RocketOutlined />}
              onClick={() => { setInferPkg(r); inferForm.setFieldsValue({ mode: 'bmd', scenario_index: 0 }); setInferOpen(true) }} />
          </Tooltip>
        )}
      </Space>
    )},
  ]

  const resCols: ColumnsType<EsgBridgeResult> = [
    { title: '编码', dataIndex: 'result_code', width: 160, render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
    { title: '情景包', dataIndex: 'package_code', width: 150, render: (v?: string) => v ? <code style={{ fontSize: 12 }}>{v}</code> : '-' },
    { title: '模式', dataIndex: 'run_mode', width: 80,
      render: (v: string) => <Tag color={v === 'bmd' ? 'cyan' : 'purple'}>{v === 'bmd' ? 'BMD' : '神经网络'}</Tag> },
    { title: '情景', dataIndex: 'scenario_index', width: 60 },
    { title: '状态', dataIndex: 'status', width: 80,
      render: (v: string) => <Tag color={STATUS_TAG[v]?.c}>{STATUS_TAG[v]?.t || v}</Tag> },
    { title: '月度行', dataIndex: 'n_month_rows', width: 80 },
    { title: '期末行', dataIndex: 'n_final_rows', width: 80 },
    { title: '耗时', dataIndex: 'duration_ms', width: 80, render: fmtMs },
    { title: '时间', dataIndex: 'created_at', width: 160, render: (v?: string) => v?.substring(0, 19)?.replace('T', ' ') },
    { title: '操作', width: 100, fixed: 'right', render: (_: any, r: EsgBridgeResult) => (
      r.status === 'SUCCESS' ? (
        <Button size="small" icon={<LineChartOutlined />} onClick={() => openResult(r.result_id)}>走势</Button>
      ) : (
        <Tooltip title={r.error_message?.slice(0, 200)}><Tag color="red">失败</Tag></Tooltip>
      )
    )},
  ]

  // 月度总余额走势图
  const monthlyOpt = resultDetail?.monthly ? {
    grid: { left: 70, right: 20, top: 30, bottom: 30 },
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: (resultDetail.monthly as any[]).map((m: any) => `M${m.month}`) },
    yAxis: { type: 'value', name: '总余额（亿元）', axisLabel: { formatter: (v: number) => (v / 1e8).toFixed(0) } },
    series: [{
      type: 'line', smooth: true, symbol: 'circle', symbolSize: 5,
      data: (resultDetail.monthly as any[]).map((m: any) => m.total_balance),
      areaStyle: { opacity: 0.08 }, itemStyle: { color: '#165dff' },
    }],
  } : null

  // 账户余额走势（前 3 账户）
  const trendOpt = resultDetail?.account_trends ? {
    grid: { left: 70, right: 20, top: 40, bottom: 30 },
    tooltip: { trigger: 'axis' },
    legend: { top: 4 },
    xAxis: { type: 'category', data: (Object.values(resultDetail.account_trends)[0] as any)?.months?.map((m: number) => `M${m}`) || [] },
    yAxis: { type: 'value', name: '余额（亿元）', axisLabel: { formatter: (v: number) => (v / 1e8).toFixed(1) } },
    series: Object.entries(resultDetail.account_trends).map(([code, t]: [string, any], i: number) => ({
      name: code, type: 'line', smooth: true,
      data: (t as any).balances,
      itemStyle: { color: ['#165dff', '#00a870', '#ff8f1f'][i % 3] },
    })),
  } : null

  const finalCols: ColumnsType<any> = [
    { title: '账户', dataIndex: 'account_code', width: 140, render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
    { title: '期末余额（亿元）', dataIndex: 'balance', width: 140,
      render: (v?: number) => v == null ? '-' : (v / 1e8).toFixed(2),
      sorter: (a: any, b: any) => (a.balance || 0) - (b.balance || 0) },
    { title: '本金合计（亿元）', dataIndex: 'principal_total', width: 140,
      render: (v?: number) => v == null ? '-' : (v / 1e8).toFixed(2) },
    { title: '利息合计（亿元）', dataIndex: 'interest_total',
      render: (v?: number) => v == null ? '-' : (v / 1e8).toFixed(4) },
  ]

  const successPkgs = packages.filter((p) => p.status === 'SUCCESS').length

  return (
    <div style={{ padding: 16 }}>
      <Card size="small" style={{ marginBottom: 12 }}>
        <Row gutter={12} align="middle">
          <Col flex="auto">
            <Space size={16}>
              <Statistic title="情景包" value={packages.length} valueStyle={{ fontSize: 16 }} />
              <Statistic title="可推理" value={successPkgs} valueStyle={{ fontSize: 16, color: '#00a870' }} />
              <Statistic title="推理结果" value={results.length} valueStyle={{ fontSize: 16 }} />
            </Space>
          </Col>
          <Col>
            <Space>
              <Button icon={<ReloadOutlined />} onClick={load} loading={loading}>刷新</Button>
              <Button type="primary" icon={<LinkOutlined />} onClick={() => {
                form.setFieldsValue({ source: 'CNYBOND', scenario_count: 50, seed: 20261012,
                  start_date: '2015-01-04', end_date: '2025-12-31' })
                setGenOpen(true)
              }}>生成情景包</Button>
            </Space>
          </Col>
        </Row>
      </Card>

      <Card size="small" title={<Space><ApiOutlined />桥接链路：真实中债曲线 / PRCP 曲线库 → 16 期限 CSV → citideepalm HJM 生成 → market.pt 落库 → BMD/neural 推理 → 结果解析</Space>}
        style={{ marginBottom: 12 }}>
        <Tabs items={[
          { key: 'pkgs', label: `情景包 (${packages.length})`, children: (
            <Table size="small" rowKey="package_id" columns={pkgCols} dataSource={packages}
              loading={loading} pagination={{ pageSize: 15, showSizeChanger: false }}
              scroll={{ x: 1180 }}
              locale={{ emptyText: <Empty description="暂无情景包，点右上角「生成情景包」" /> }} />
          )},
          { key: 'results', label: `推理结果 (${results.length})`, children: (
            <Table size="small" rowKey="result_id" columns={resCols} dataSource={results}
              pagination={{ pageSize: 15, showSizeChanger: false }} scroll={{ x: 1000 }}
              locale={{ emptyText: <Empty description="暂无推理结果。推理需 citideepalm 侧有 checkpoint 与 T0 工作簿" /> }} />
          )},
        ]} />
      </Card>

      {/* 生成弹窗 */}
      <Modal title={<Space><LinkOutlined />生成 citideepalm 情景包</Space>} open={genOpen}
        onCancel={() => setGenOpen(false)} onOk={onGenerate} confirmLoading={genLoading}
        okText="生成（约 2~10 秒）" width={520}>
        <Form form={form} labelCol={{ span: 7 }} wrapperCol={{ span: 14 }} size="small">
          <Form.Item label="曲线数据源" name="source" rules={[{ required: true }]}
            extra="CNYBOND = 真实中债国债即期曲线（推荐）；其余从曲线管理页 Svensson 参数取数">
            <Select options={[
              { value: 'CNYBOND', label: 'CNYBOND · 真实中债曲线（推荐）' },
              ...['ECB', 'FRB', 'CUSTOM', 'BANK'].map((v) => ({ value: v, label: v })),
            ]} />
          </Form.Item>
          <Form.Item label="起始日期" name="start_date"
            extra="CNYBOND 有效区间 2015-01-04 ~ 2025-12-31">
            <Input />
          </Form.Item>
          <Form.Item label="结束日期" name="end_date"><Input /></Form.Item>
          <Form.Item label="情景数" name="scenario_count" rules={[{ required: true }]}>
            <InputNumber min={1} max={5000} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="随机种子" name="seed" extra="同种子可复现同一批情景">
            <InputNumber min={0} max={999999999} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      {/* 推理弹窗 */}
      <Modal title={<Space><RocketOutlined />调 citideepalm 推理（包 {inferPkg?.package_code}）</Space>}
        open={inferOpen} onCancel={() => setInferOpen(false)} onOk={onInfer}
        confirmLoading={inferLoading} okText="推理" width={480}>
        <Form form={inferForm} labelCol={{ span: 7 }} wrapperCol={{ span: 14 }} size="small">
          <Form.Item label="推理模式" name="mode" extra="BMD=期限分配策略；neural=神经网络（需对应 checkpoint）">
            <Select options={[
              { value: 'bmd', label: 'BMD（期限分配策略）' },
              { value: 'neural', label: 'neural（MM 神经网络）' },
            ]} />
          </Form.Item>
          <Form.Item label="情景序号" name="scenario_index" extra="market 包内的情景下标（0 起）">
            <InputNumber min={0} max={4999} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      {/* 情景包详情 */}
      <Modal title={`情景包 ${detail?.package_code}`} open={detailOpen}
        onCancel={() => setDetailOpen(false)} footer={null} width={1080}
        styles={{ body: { maxHeight: '72vh', overflowY: 'auto' } }}>
        {detail && (
          <>
            <Descriptions size="small" column={3} bordered>
              <Descriptions.Item label="状态"><Tag color={STATUS_TAG[detail.status]?.c}>{STATUS_TAG[detail.status]?.t}</Tag></Descriptions.Item>
              <Descriptions.Item label="生成器" span={2}><code style={{ fontSize: 11 }}>{detail.generator}</code></Descriptions.Item>
              <Descriptions.Item label="货币">{detail.currency}</Descriptions.Item>
              <Descriptions.Item label="单位">{detail.units}</Descriptions.Item>
              <Descriptions.Item label="路径形状">{JSON.stringify(detail.paths_shape)}</Descriptions.Item>
              <Descriptions.Item label="情景数">{detail.n_scenarios}</Descriptions.Item>
              <Descriptions.Item label="月数">{detail.horizon_months}</Descriptions.Item>
              <Descriptions.Item label="因子数">{detail.n_factors}</Descriptions.Item>
              <Descriptions.Item label="1M P10/P50/P90">{fmtNum(detail.y1m_p10)} / {fmtNum(detail.y1m_p50)} / {fmtNum(detail.y1m_p90)}</Descriptions.Item>
              <Descriptions.Item label="30Y 均值">{fmtNum(detail.y30y_mean)}</Descriptions.Item>
              <Descriptions.Item label="耗时">{fmtMs(detail.duration_ms)}</Descriptions.Item>
              <Descriptions.Item label="CSV 源" span={3}><code style={{ fontSize: 11 }}>{detail.source_csv_path}</code></Descriptions.Item>
              <Descriptions.Item label="market.pt" span={3}><code style={{ fontSize: 11 }}>{detail.market_pt_path}</code></Descriptions.Item>
            </Descriptions>
            {detail.error_message && (
              <div style={{ marginTop: 8, color: '#f53f3f', fontSize: 12 }}>{detail.error_message}</div>
            )}
            <Tabs style={{ marginTop: 10 }} items={[
              { key: 'pca', label: 'PCA 因子', children: <PcaPanel packageId={detail.package_id} /> },
              { key: 'scn', label: '利率情景', children: <ScenarioPanel packageId={detail.package_id} /> },
              { key: 'meta', label: 'metadata（citideepalm 原始）', children: (
                <pre style={{ fontSize: 11, margin: 0, maxHeight: 320, overflow: 'auto' }}>
                  {JSON.stringify(detail.metadata, null, 2)}
                </pre>
              )},
            ]} />
          </>
        )}
      </Modal>

      {/* 推理结果详情 */}
      <Modal title={`推理结果 ${resultDetail?.result_code}`} open={resultOpen}
        onCancel={() => setResultOpen(false)} footer={null} width={1080}
        styles={{ body: { maxHeight: '72vh', overflowY: 'auto' } }}>
        {resultDetail ? (
          <Tabs items={[
            { key: 'm', label: '月度总余额', children: monthlyOpt ? (
              <ReactECharts option={monthlyOpt} style={{ height: 300 }} />
            ) : <Empty /> },
            { key: 't', label: '账户走势（前 3）', children: trendOpt ? (
              <ReactECharts option={trendOpt} style={{ height: 320 }} />
            ) : <Empty /> },
            { key: 'pca', label: 'PCA 因子', children: (
              resultDetail.package_id
                ? <PcaPanel packageId={resultDetail.package_id} />
                : <Empty description="无关联情景包" />
            )},
            { key: 'scn', label: '利率情景', children: (
              resultDetail.package_id
                ? <ScenarioPanel packageId={resultDetail.package_id} />
                : <Empty description="无关联情景包" />
            )},
            { key: 'f', label: `期末摘要 (${resultDetail.finals?.length || 0})`, children: (
              <Table size="small" rowKey="account_code" columns={finalCols}
                dataSource={resultDetail.finals || []}
                pagination={{ pageSize: 12, showSizeChanger: false }} />
            )},
          ]} />
        ) : <Spin />}
      </Modal>
    </div>
  )
}

export default EsgBridge
