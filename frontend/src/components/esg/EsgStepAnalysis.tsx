/** ESG 场景工厂 · 步骤 5 · 结果分析
 *
 * 全景 KPI（原「结果汇总」页的独有内容）+ 推理结果详情（5 页签）
 */
import React, { useEffect, useMemo, useState } from 'react'
import {
  Card, Table, Tag, Row, Col, Statistic, Empty, Button, Space, Select, Alert,
  message,
} from 'antd'
import {
  ReloadOutlined, FolderOutlined, HistoryOutlined, AreaChartOutlined,
  DatabaseOutlined, RocketOutlined, LineChartOutlined,
} from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import {
  esgApi, esgBridgeApi, yieldCurveApi, EsgBridgeResult, SourceStat,
} from '../../api/esg'
import EsgResultDetailModal from './EsgResultDetailModal'
import { fmtMs, STATUS_TAG } from './esgShared'

const EsgStepAnalysis: React.FC<{ focusResultId?: number | null }> = ({ focusResultId }) => {
  const [results, setResults] = useState<EsgBridgeResult[]>([])
  const [schemeCount, setSchemeCount] = useState(0)
  const [runCount, setRunCount] = useState(0)
  const [pkgCount, setPkgCount] = useState(0)
  const [pkgBytes, setPkgBytes] = useState(0)
  const [curveRows, setCurveRows] = useState(0)
  const [loading, setLoading] = useState(false)
  const [resultId, setResultId] = useState<number | null>(focusResultId ?? null)

  useEffect(() => {
    if (focusResultId) setResultId(focusResultId)
  }, [focusResultId])

  const load = async () => {
    setLoading(true)
    try {
      const [r, s, runRes, pkgs, srcs] = await Promise.all([
        esgBridgeApi.listResults({ limit: 100 }),
        esgApi.listSchemes({ page_size: 100 }).catch(() => ({ items: [] })),
        esgApi.listAllRuns({ page_size: 100 }).catch(() => ({ items: [] })),
        esgBridgeApi.listPackages({ limit: 100 }).catch(() => ({ items: [] })),
        yieldCurveApi.sources().catch(() => ({ items: [] as SourceStat[] })),
      ])
      setResults(r.items || [])
      setSchemeCount((s.items || []).length)
      setRunCount((runRes.items || []).length)
      const pk = pkgs.items || []
      setPkgCount(pk.length)
      setPkgBytes(pk.reduce((a: number, p: any) => a + (p.file_bytes || 0), 0))
      setCurveRows((srcs.items || []).reduce((a: number, x: SourceStat) => a + x.count, 0))
    } catch (e) {
      message.error('加载失败')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  const cols: ColumnsType<EsgBridgeResult> = [
    { title: '编码', dataIndex: 'result_code', width: 170,
      render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
    { title: '情景包', dataIndex: 'package_code', width: 170,
      render: (v?: string) => (v ? <code style={{ fontSize: 12 }}>{v}</code> : '-') },
    { title: '模式', dataIndex: 'run_mode', width: 90,
      render: (v: string) => (
        <Tag color={v === 'bmd' ? 'cyan' : 'purple'}>{v === 'bmd' ? 'BMD' : '神经网络'}</Tag>
      ) },
    { title: '状态', dataIndex: 'status', width: 80,
      render: (v: string) => <Tag color={STATUS_TAG[v]?.c}>{STATUS_TAG[v]?.t || v}</Tag> },
    { title: '月度行', dataIndex: 'n_month_rows', width: 80 },
    { title: '期末行', dataIndex: 'n_final_rows', width: 80 },
    { title: '耗时', dataIndex: 'duration_ms', width: 80, render: fmtMs },
    { title: '时间', dataIndex: 'created_at', width: 160,
      render: (v?: string) => v?.substring(0, 19)?.replace('T', ' ') },
    { title: '操作', width: 100, fixed: 'right',
      render: (_: any, r: EsgBridgeResult) => (
        r.status === 'SUCCESS' ? (
          <Button size="small" icon={<LineChartOutlined />}
            onClick={() => setResultId(r.result_id)}>分析</Button>
        ) : (
          <Tag color="red">失败</Tag>
        )
      ) },
  ]

  return (
    <div>
      <Card size="small" style={{ marginBottom: 12,
        background: 'linear-gradient(135deg, #f9f0ff 0%, #fff7e6 100%)' }}>
        <Row gutter={16}>
          <Col span={4}>
            <Statistic title="方案总数" value={schemeCount}
              prefix={<FolderOutlined style={{ color: '#722ed1' }} />} />
          </Col>
          <Col span={4}>
            <Statistic title="运行总数" value={runCount}
              prefix={<HistoryOutlined style={{ color: '#13c2c2' }} />} />
          </Col>
          <Col span={4}>
            <Statistic title="情景包" value={pkgCount}
              prefix={<DatabaseOutlined style={{ color: '#fa8c16' }} />} />
          </Col>
          <Col span={4}>
            <Statistic title="曲线数据行" value={curveRows}
              prefix={<RocketOutlined style={{ color: '#52c41a' }} />} />
          </Col>
          <Col span={4}>
            <Statistic title=".pt 总大小"
              value={`${(pkgBytes / 1024 / 1024).toFixed(2)} MB`}
              prefix={<AreaChartOutlined style={{ color: '#1890ff' }} />} />
          </Col>
          <Col span={4}>
            <Statistic title="推理结果" value={results.length}
              valueStyle={{ color: '#52c41a' }} />
          </Col>
        </Row>
      </Card>

      <Card size="small" title="推理结果分析"
        extra={
          <Space>
            <Select
              style={{ width: 260 }}
              placeholder="快速选择结果"
              value={resultId ?? undefined}
              onChange={(v) => setResultId(v)}
              options={results.filter((r) => r.status === 'SUCCESS').map((r) => ({
                value: r.result_id,
                label: `${r.result_code} · ${r.run_mode === 'bmd' ? 'BMD' : '神经'}`,
              }))}
            />
            <Button icon={<ReloadOutlined />} onClick={load} loading={loading}>刷新</Button>
          </Space>
        }>
        <Alert type="info" showIcon style={{ marginBottom: 12 }}
          message={<span style={{ fontSize: 12 }}>
            结果详情含 5 个页签：月度总余额、账户走势、PCA 因子、利率情景、期末摘要。
            PCA 与利率情景来自该结果关联的情景包。
          </span>} />
        <Table size="small" rowKey="result_id" columns={cols} dataSource={results}
          loading={loading}
          pagination={{ pageSize: 10, showSizeChanger: false }}
          scroll={{ x: 1000 }}
          locale={{ emptyText: <Empty description="暂无推理结果，请先在「策略推理」步发起推理" /> }} />
      </Card>

      <EsgResultDetailModal
        resultId={resultId}
        open={resultId != null}
        onClose={() => setResultId(null)}
      />
    </div>
  )
}

export default EsgStepAnalysis
