/** ESG 场景工厂 · 步骤 4 · 策略推理
 *
 * 选情景包 + 推理模式（BMD / neural）→ citideepalm 推理 → 结果落库
 * 同时展示运行历史（原 EsgSchemeDetail 的运行历史表并入本步）
 */
import React, { useEffect, useMemo, useState } from 'react'
import {
  Card, Form, Button, Table, Space, Tag, Modal, message, Row, Col, Statistic,
  Select, InputNumber, Empty, Tooltip, Tabs,
} from 'antd'
import {
  ReloadOutlined, RocketOutlined, LineChartOutlined, HistoryOutlined,
  AreaChartOutlined,
} from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import {
  esgApi, esgBridgeApi, EsgBridgePackage, EsgBridgeResult, EsgRun,
  ESG_RUN_TYPE_OPTIONS, ESG_RUN_STATUS_OPTIONS,
} from '../../api/esg'
import EsgResultDetailModal from './EsgResultDetailModal'
import { fmtMs, STATUS_TAG } from './esgShared'

const EsgStepInfer: React.FC<{ onGoAnalysis: (resultId: number) => void }> = ({ onGoAnalysis }) => {
  const [packages, setPackages] = useState<EsgBridgePackage[]>([])
  const [results, setResults] = useState<EsgBridgeResult[]>([])
  const [runs, setRuns] = useState<EsgRun[]>([])
  const [loading, setLoading] = useState(false)
  const [inferOpen, setInferOpen] = useState(false)
  const [inferLoading, setInferLoading] = useState(false)
  const [inferPkg, setInferPkg] = useState<EsgBridgePackage | null>(null)
  const [resultId, setResultId] = useState<number | null>(null)
  const [form] = Form.useForm()
  const [inferForm] = Form.useForm()

  const load = async () => {
    setLoading(true)
    try {
      const [p, r, runRes] = await Promise.all([
        esgBridgeApi.listPackages({ limit: 100 }),
        esgBridgeApi.listResults({ limit: 100 }),
        esgApi.listAllRuns({ page_size: 50 }).catch(() => ({ items: [] })),
      ])
      setPackages(p.items || [])
      setResults(r.items || [])
      setRuns(runRes.items || [])
    } catch (e) {
      message.error('加载失败')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  const onInfer = async () => {
    if (!inferPkg) return
    const v = await inferForm.validateFields()
    setInferLoading(true)
    try {
      const out = await esgBridgeApi.infer(inferPkg.package_id, {
        mode: v.mode, scenario_index: v.scenario_index,
      })
      message.success(
        `推理完成：${out.result_code}（${out.month_rows} 月度行 / ${out.final_rows} 期末行）`)
      setInferOpen(false)
      load()
    } catch (e) {
      // 拦截器已提示
    } finally {
      setInferLoading(false)
    }
  }

  const successPkgs = packages.filter((p) => p.status === 'SUCCESS')
  const okResults = results.filter((r) => r.status === 'SUCCESS').length

  const resCols: ColumnsType<EsgBridgeResult> = [
    { title: '编码', dataIndex: 'result_code', width: 170,
      render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
    { title: '情景包', dataIndex: 'package_code', width: 160,
      render: (v?: string) => (v ? <code style={{ fontSize: 12 }}>{v}</code> : '-') },
    { title: '模式', dataIndex: 'run_mode', width: 90,
      render: (v: string) => (
        <Tag color={v === 'bmd' ? 'cyan' : 'purple'}>{v === 'bmd' ? 'BMD' : '神经网络'}</Tag>
      ) },
    { title: '情景', dataIndex: 'scenario_index', width: 60 },
    { title: '状态', dataIndex: 'status', width: 80,
      render: (v: string) => <Tag color={STATUS_TAG[v]?.c}>{STATUS_TAG[v]?.t || v}</Tag> },
    { title: '月度行', dataIndex: 'n_month_rows', width: 80 },
    { title: '期末行', dataIndex: 'n_final_rows', width: 80 },
    { title: '耗时', dataIndex: 'duration_ms', width: 80, render: fmtMs },
    { title: '时间', dataIndex: 'created_at', width: 160,
      render: (v?: string) => v?.substring(0, 19)?.replace('T', ' ') },
    { title: '操作', width: 170, fixed: 'right',
      render: (_: any, r: EsgBridgeResult) => (
        <Space size={8}>
          {r.status === 'SUCCESS' ? (
            <>
              <Button size="small" icon={<LineChartOutlined />}
                onClick={() => setResultId(r.result_id)}>详情</Button>
              <Tooltip title="去结果分析">
                <Button size="small" icon={<AreaChartOutlined />}
                  onClick={() => onGoAnalysis(r.result_id)} />
              </Tooltip>
            </>
          ) : (
            <Tooltip title={r.error_message?.slice(0, 200)}>
              <Tag color="red">失败</Tag>
            </Tooltip>
          )}
        </Space>
      ) },
  ]

  const runCols: ColumnsType<EsgRun> = [
    { title: '#', dataIndex: 'id', width: 60 },
    { title: '方案', dataIndex: 'scheme_code', width: 180,
      render: (v?: string) => (v ? <code style={{ fontSize: 12 }}>{v}</code> : '-') },
    { title: '类型', dataIndex: 'run_type', width: 160,
      render: (v: string) => {
        const c = ESG_RUN_TYPE_OPTIONS.find((x) => x.value === v)
        return <Tag color={c?.color}>{c?.label || v}</Tag>
      } },
    { title: '状态', dataIndex: 'status', width: 90,
      render: (v: string) => {
        const c = ESG_RUN_STATUS_OPTIONS.find((x) => x.value === v)
        return <Tag color={c?.color}>{c?.label || v}</Tag>
      } },
    { title: '耗时', dataIndex: 'duration_ms', width: 90, render: fmtMs },
    { title: '时间', dataIndex: 'created_at', width: 170,
      render: (v?: string) => (v ? v.replace('T', ' ').slice(0, 19) : '-') },
  ]

  return (
    <div>
      <Card size="small" style={{ marginBottom: 12 }}>
        <Row gutter={12} align="middle">
          <Col flex="auto">
            <Space size={16}>
              <Statistic title="可推理包" value={successPkgs.length}
                valueStyle={{ fontSize: 16 }} />
              <Statistic title="推理结果" value={results.length}
                valueStyle={{ fontSize: 16 }} />
              <Statistic title="成功" value={okResults}
                valueStyle={{ fontSize: 16, color: '#00a870' }} />
              <Statistic title="运行记录" value={runs.length}
                prefix={<HistoryOutlined />} valueStyle={{ fontSize: 16 }} />
            </Space>
          </Col>
          <Col>
            <Space>
              <Button icon={<ReloadOutlined />} onClick={load} loading={loading}>刷新</Button>
              <Select
                style={{ width: 240 }}
                placeholder="选择情景包"
                value={undefined}
                onChange={(v) => {
                  const pkg = packages.find((p) => p.package_id === v)
                  if (pkg) {
                    setInferPkg(pkg)
                    inferForm.setFieldsValue({ mode: 'bmd', scenario_index: 0 })
                    setInferOpen(true)
                  }
                }}
                options={successPkgs.map((p) => ({
                  value: p.package_id,
                  label: `${p.package_code}（${p.n_scenarios}×${p.horizon_months}M）`,
                }))}
              />
              <Button type="primary" icon={<RocketOutlined />}
                disabled={successPkgs.length === 0}
                onClick={() => {
                  if (!successPkgs.length) return
                  setInferPkg(successPkgs[0])
                  inferForm.setFieldsValue({ mode: 'bmd', scenario_index: 0 })
                  setInferOpen(true)
                }}>发起推理</Button>
            </Space>
          </Col>
        </Row>
      </Card>

      <Card size="small">
        <Tabs items={[
          {
            key: 'results',
            label: `推理结果 (${results.length})`,
            children: (
              <Table size="small" rowKey="result_id" columns={resCols} dataSource={results}
                loading={loading}
                pagination={{ pageSize: 12, showSizeChanger: false }}
                scroll={{ x: 1080 }}
                locale={{ emptyText: <Empty description="暂无推理结果。推理需 citideepalm 侧有 checkpoint 与 T0 工作簿" /> }} />
            ),
          },
          {
            key: 'runs',
            label: `运行历史 (${runs.length})`,
            children: (
              <Table size="small" rowKey="id" columns={runCols} dataSource={runs}
                loading={loading}
                pagination={{ pageSize: 12, showSizeChanger: false }}
                locale={{ emptyText: <Empty description="暂无运行记录" /> }} />
            ),
          },
        ]} />
      </Card>

      <Modal title={<Space><RocketOutlined />调 citideepalm 推理（包 {inferPkg?.package_code}）</Space>}
        open={inferOpen} onCancel={() => setInferOpen(false)} onOk={onInfer}
        confirmLoading={inferLoading} okText="推理" width={480}>
        <Form form={inferForm} labelCol={{ span: 7 }} wrapperCol={{ span: 14 }} size="small">
          <Form.Item label="推理模式" name="mode"
            extra="BMD=期限分配策略；neural=神经网络（需对应 checkpoint）">
            <Select options={[
              { value: 'bmd', label: 'BMD（期限分配策略）' },
              { value: 'neural', label: 'neural（MM 神经网络）' },
            ]} />
          </Form.Item>
          <Form.Item label="情景序号" name="scenario_index"
            extra="market 包内的情景下标（0 起）">
            <InputNumber min={0} max={4999} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      <EsgResultDetailModal
        resultId={resultId}
        open={resultId != null}
        onClose={() => setResultId(null)}
      />
    </div>
  )
}

export default EsgStepInfer
