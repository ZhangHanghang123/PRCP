/** PRCP ESG 场景工厂 · 方案详情页（citideepalm 执行链）

 * 入口：/esg/detail/:scheme_id
 * 功能：citideepalm 一键生成（取代原 PCA/HJM/Scenario 三步）+ 桥接包列表 + 运行历史
 */
import React, { useEffect, useState } from 'react'
import {
  Card, Tabs, Button, Space, Tag, Alert, Row, Col, Statistic,
  Spin, Empty, Table, message, Tooltip,
} from 'antd'
import {
  ArrowLeftOutlined, RocketOutlined, ReloadOutlined, HistoryOutlined,
  ClusterOutlined, DatabaseOutlined, LinkOutlined,
} from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import { useParams, useNavigate } from 'react-router-dom'
import {
  esgApi, esgBridgeApi,
  ESG_STATUS_OPTIONS, ESG_RUN_TYPE_OPTIONS, ESG_RUN_STATUS_OPTIONS,
  EsgScheme, EsgRun, EsgBridgePackage,
} from '../api/esg'

const EsgSchemeDetail: React.FC = () => {
  const { scheme_id } = useParams()
  const navigate = useNavigate()
  const schemeId = Number(scheme_id)

  const [scheme, setScheme] = useState<EsgScheme | null>(null)
  const [runs, setRuns] = useState<EsgRun[]>([])
  const [packages, setPackages] = useState<EsgBridgePackage[]>([])
  const [loading, setLoading] = useState(false)
  const [actionLoading, setActionLoading] = useState(false)

  const loadScheme = async () => {
    if (!schemeId) return
    setLoading(true)
    try {
      const r = await esgApi.getScheme(schemeId)
      setScheme(r)
    } catch (e: any) {
      message.error('方案加载失败')
    } finally {
      setLoading(false)
    }
  }

  const loadRuns = async () => {
    if (!schemeId) return
    try {
      const r = await esgApi.listSchemeRuns(schemeId)
      setRuns(r.items || [])
    } catch { /* 静默 */ }
  }

  const loadPackages = async () => {
    if (!schemeId) return
    try {
      const r = await esgBridgeApi.listPackages({ scheme_id: schemeId, limit: 100 })
      setPackages(r.items || [])
    } catch { /* 静默 */ }
  }

  useEffect(() => { loadScheme(); loadRuns(); loadPackages() }, [schemeId])

  // ============== 操作 ==============

  const handleGenerateCda = async (params: { scenario_count?: number; seed?: number } = {}) => {
    setActionLoading(true)
    try {
      const r = await esgApi.generateCda(schemeId, params)
      message.success(
        `生成成功：${r.package_code}（${r.n_scenarios} 情景 × ${r.horizon_months} 月，` +
        `1M 均值 ${(r.y1m_mean * 100).toFixed(2)}% / 30Y 均值 ${(r.y30y_mean * 100).toFixed(2)}%）`
      )
      await Promise.all([loadRuns(), loadPackages()])
    } catch (e: any) {
      message.error(e?.response?.data?.detail || 'citideepalm 生成失败')
    } finally {
      setActionLoading(false)
    }
  }

  const handleRunAll = async () => {
    setActionLoading(true)
    try {
      const r = await esgApi.runAll(schemeId)
      message.success(`一键生成完成：${r.package_code}`)
      await Promise.all([loadRuns(), loadPackages()])
    } catch (e: any) {
      message.error(e?.response?.data?.detail || '一键生成失败')
    } finally {
      setActionLoading(false)
    }
  }

  // ============== 表格列 ==============

  const runColumns: ColumnsType<EsgRun> = [
    { title: '#', dataIndex: 'id', width: 60 },
    { title: '类型', dataIndex: 'run_type', width: 150,
      render: (v: string) => {
        const c = ESG_RUN_TYPE_OPTIONS.find((x) => x.value === v)
        return <Tag color={c?.color}>{c?.label || v}</Tag>
      },
    },
    { title: '状态', dataIndex: 'status', width: 80,
      render: (v: string) => {
        const c = ESG_RUN_STATUS_OPTIONS.find((x) => x.value === v)
        return <Tag color={c?.color}>{c?.label || v}</Tag>
      },
    },
    { title: '耗时', dataIndex: 'duration_ms', width: 80,
      render: (v?: number) => v ? `${v}ms` : '-',
    },
    { title: '时间', dataIndex: 'created_at', width: 160,
      render: (v?: string) => v ? v.replace('T', ' ').slice(0, 19) : '-',
    },
    { title: '结果摘要', dataIndex: 'output',
      render: (v: any, row: EsgRun) => {
        if (!v) return '-'
        if (row.run_type === 'CDA_GENERATE') {
          return `${v.package_code} / ${v.n_scenarios}S × ${v.horizon_months}M / 1M=${(v.y1m_mean * 100).toFixed(2)}%`
        }
        if (row.run_type === 'PCA_FIT') {
          return `累计方差 ${(v.cumulative_variance_3f_pct * 100).toFixed(2)}% / 样本 ${v.n_samples}（旧链）`
        }
        if (row.run_type === 'HJM_GENERATE') {
          return `paths=${v.paths_shape}（旧链）`
        }
        if (row.run_type === 'SCENARIO_GENERATE') {
          return `scenario=${v.scenario_code}（旧链）`
        }
        return '-'
      },
    },
  ]

  const pkgColumns: ColumnsType<EsgBridgePackage> = [
    { title: '#', dataIndex: 'package_id', width: 60 },
    { title: '包编码', dataIndex: 'package_code', width: 180,
      render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
    { title: '状态', dataIndex: 'status', width: 90,
      render: (v: string, row: EsgBridgePackage) => (
        <Tooltip title={row.error_message}>
          <Tag color={v === 'SUCCESS' ? 'green' : v === 'FAILED' ? 'red' : 'blue'}>{v}</Tag>
        </Tooltip>
      ) },
    { title: '情景×月', width: 110,
      render: (_: any, row: EsgBridgePackage) => `${row.n_scenarios ?? '-'} × ${row.horizon_months ?? '-'}` },
    { title: '因子', dataIndex: 'n_factors', width: 70 },
    { title: 'seed', dataIndex: 'seed', width: 70 },
    { title: '1M 均值', dataIndex: 'y1m_mean', width: 100,
      render: (v?: number) => v != null ? `${(v * 100).toFixed(2)}%` : '-' },
    { title: '30Y 均值', dataIndex: 'y30y_mean', width: 100,
      render: (v?: number) => v != null ? `${(v * 100).toFixed(2)}%` : '-' },
    { title: '大小', dataIndex: 'file_bytes', width: 100,
      render: (v?: number) => v ? `${(v / 1024).toFixed(1)} KB` : '-' },
    { title: '耗时', dataIndex: 'duration_ms', width: 80,
      render: (v?: number) => v ? `${v}ms` : '-' },
    { title: '时间', dataIndex: 'created_at', width: 160,
      render: (v?: string) => v ? v.replace('T', ' ').slice(0, 19) : '-' },
    { title: '操作', width: 100,
      render: (_: any, row: EsgBridgePackage) => (
        <Button size="small" icon={<LinkOutlined />}
                onClick={() => navigate('/esg/bridge')}>推理</Button>
      ),
    },
  ]

  // ============== 渲染 ==============

  if (loading || !scheme) {
    return (
      <div style={{ padding: 24 }}>
        <Spin tip="加载方案中..." spinning={true}>
          <div style={{ minHeight: 200 }} />
        </Spin>
      </div>
    )
  }

  const statusColor = ESG_STATUS_OPTIONS.find((x) => x.value === scheme.status)?.color || 'default'
  const lastPkg = packages.find((p) => p.status === 'SUCCESS')

  return (
    <div className="page-container">
      {/* 顶部信息条 */}
      <Card size="small" style={{ marginBottom: 12 }}>
        <Space style={{ marginBottom: 8 }}>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/esg')}>
            返回方案列表
          </Button>
          <Button icon={<ReloadOutlined />} onClick={() => { loadScheme(); loadRuns(); loadPackages() }}>
            刷新
          </Button>
        </Space>
        <Alert
          message={
            <Space>
              <Tag color="purple">{scheme.scheme_code}</Tag>
              <strong style={{ fontSize: 16 }}>{scheme.scheme_name}</strong>
              <Tag color={statusColor}>{scheme.status}</Tag>
              {scheme.scheme_code === 'PRCP_ESG_DEMO_001' && <Tag color="cyan">演示方案</Tag>}
            </Space>
          }
          description={
            <Row gutter={16} style={{ marginTop: 8 }}>
              <Col span={5}><Statistic title="数据源" value={scheme.data_source} valueStyle={{ fontSize: 14 }} /></Col>
              <Col span={7}>
                <Statistic title="起止日期" valueStyle={{ fontSize: 14 }}
                  value={scheme.start_date && scheme.end_date ? `${scheme.start_date} ~ ${scheme.end_date}` : '未设'} />
              </Col>
              <Col span={4}><Statistic title="生成情景数" value={scheme.n_scenarios} valueStyle={{ fontSize: 14 }} /></Col>
              <Col span={3}><Statistic title="seed" value={scheme.seed} valueStyle={{ fontSize: 14 }} /></Col>
              <Col span={3}><Statistic title="运行数" value={runs.length} valueStyle={{ fontSize: 14 }} /></Col>
              <Col span={2}><Statistic title="桥接包" value={packages.length} valueStyle={{ fontSize: 14 }} /></Col>
            </Row>
          }
          type="info"
        />
        {scheme.description && <div style={{ marginTop: 8, color: '#666' }}>📝 {scheme.description}</div>}
      </Card>

      {/* citideepalm 一键生成卡片 */}
      <Card size="small" style={{ marginBottom: 12 }}
        title={<Space><ClusterOutlined />citideepalm 情景生成（唯一执行链）</Space>}
        extra={
          <Space>
            <Button type="primary" icon={<RocketOutlined />}
                    loading={actionLoading} onClick={handleRunAll}>
              一键生成
            </Button>
            <Button icon={<RocketOutlined />}
                    loading={actionLoading}
                    onClick={() => handleGenerateCda({})}>
              默认参数生成
            </Button>
          </Space>
        }
      >
        <Alert
          type="info" showIcon style={{ marginBottom: 12 }}
          message="执行链说明"
          description="本方案执行已切换为 citideepalm 引擎：曲线库（Svensson 参数）→ 16 期限历史 CSV → HJM+PCA（5 因子，引擎内部完成）→ market.pt 桥接包。因子数/期限网格/期数由 citideepalm config 决定，方案中同名参数不再生效。"
        />
        {lastPkg && (
          <Row gutter={16}>
            <Col span={6}>
              <Statistic title="最新桥接包" value={lastPkg.package_code} valueStyle={{ fontSize: 13 }} />
            </Col>
            <Col span={4}><Statistic title="情景数" value={lastPkg.n_scenarios} /></Col>
            <Col span={4}><Statistic title="月数" value={lastPkg.horizon_months} suffix="月" /></Col>
            <Col span={4}>
              <Statistic title="1M 均值" value={lastPkg.y1m_mean != null ? (lastPkg.y1m_mean * 100).toFixed(2) : '-'} suffix="%" />
            </Col>
            <Col span={6}>
              <Statistic title="30Y 均值" value={lastPkg.y30y_mean != null ? (lastPkg.y30y_mean * 100).toFixed(2) : '-'} suffix="%" />
            </Col>
          </Row>
        )}
      </Card>

      {/* Tabs: 桥接包列表 + 运行历史 */}
      <Card size="small">
        <Tabs
          items={[
            {
              key: 'packages',
              label: <Space><DatabaseOutlined />桥接包 ({packages.length})</Space>,
              children: (
                <Table
                  rowKey="package_id"
                  dataSource={packages}
                  columns={pkgColumns}
                  size="small"
                  pagination={{ pageSize: 10 }}
                  scroll={{ x: 1100 }}
                  locale={{ emptyText: <Empty description="暂无桥接包，点击「一键生成」" /> }}
                />
              ),
            },
            {
              key: 'runs',
              label: <Space><HistoryOutlined />运行历史 ({runs.length})</Space>,
              children: (
                <Table
                  rowKey="id"
                  dataSource={runs}
                  columns={runColumns}
                  size="small"
                  pagination={{ pageSize: 10 }}
                  scroll={{ x: 800 }}
                  locale={{ emptyText: <Empty description="暂无运行记录" /> }}
                />
              ),
            },
          ]}
        />
      </Card>
    </div>
  )
}

export default EsgSchemeDetail
