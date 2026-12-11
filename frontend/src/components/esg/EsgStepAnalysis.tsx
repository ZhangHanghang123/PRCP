/** ESG 场景工厂 · 步骤 4 · 结果分析
 *
 * ESG 工厂当前不调用策略推理，结果分析直接基于**情景包**呈现两部分：
 *   · PCA 因子 —— 主成分解释方差 / 载荷曲线 / 平均收益率曲线
 *   · 利率情景 —— 曲线族（条数可控）/ 分位数带 / 期限结构 / 因子序列
 *
 * 数据源全部为数据库：
 *   prcp_esg_bridge_package（情景包）
 *   prcp_esg_bridge_pca     （PCA 因子，生成时落库）
 *   market.pt               （利率情景，按需实时解析并缓存）
 */
import React, { useEffect, useState } from 'react'
import {
  Card, Table, Tag, Row, Col, Statistic, Empty, Button, Space, Select, Alert,
  message,
} from 'antd'
import {
  ReloadOutlined, FolderOutlined, AreaChartOutlined, DatabaseOutlined,
} from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import {
  esgApi, esgBridgeApi, yieldCurveApi, EsgBridgePackage, SourceStat,
} from '../../api/esg'
import { PcaPanel, ScenarioPanel } from './EsgAnalysisPanels'
import { fmtMs, fmtBytes, STATUS_TAG } from './esgShared'

const EsgStepAnalysis: React.FC = () => {
  const [packages, setPackages] = useState<EsgBridgePackage[]>([])
  const [schemeCount, setSchemeCount] = useState(0)
  const [curveRows, setCurveRows] = useState(0)
  const [pkgBytes, setPkgBytes] = useState(0)
  const [loading, setLoading] = useState(false)
  const [pkgId, setPkgId] = useState<number | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      const [pk, s, srcs] = await Promise.all([
        esgBridgeApi.listPackages({ limit: 100 }),
        esgApi.listSchemes({ page_size: 100 }).catch(() => ({ items: [] })),
        yieldCurveApi.sources().catch(() => ({ items: [] as SourceStat[] })),
      ])
      const list = pk.items || []
      setPackages(list)
      setSchemeCount((s.items || []).length)
      setCurveRows((srcs.items || []).reduce(
        (a: number, x: SourceStat) => a + x.count, 0))
      setPkgBytes(list.reduce(
        (a: number, p: EsgBridgePackage) => a + (p.file_bytes || 0), 0))
      // 默认选中最近生成的成功包
      const ok = list.filter((p) => p.status === 'SUCCESS')
      if (ok.length && !ok.some((p) => p.package_id === pkgId)) {
        setPkgId(ok[0].package_id)
      }
    } catch (e) {
      message.error('加载失败')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  const cols: ColumnsType<EsgBridgePackage> = [
    { title: '包编码', dataIndex: 'package_code', width: 180,
      render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
    { title: '状态', dataIndex: 'status', width: 80,
      render: (v: string) => <Tag color={STATUS_TAG[v]?.c}>{STATUS_TAG[v]?.t || v}</Tag> },
    { title: '情景×月', width: 100,
      render: (_: any, r: EsgBridgePackage) =>
        `${r.n_scenarios ?? '-'} × ${r.horizon_months ?? '-'}` },
    { title: '因子', dataIndex: 'n_factors', width: 60 },
    { title: '1M 均值', width: 100,
      render: (_: any, r: EsgBridgePackage) =>
        r.y1m_mean == null ? '-' : `${(r.y1m_mean * 100).toFixed(3)}%` },
    { title: '30Y 均值', width: 100,
      render: (_: any, r: EsgBridgePackage) =>
        r.y30y_mean == null ? '-' : `${(r.y30y_mean * 100).toFixed(3)}%` },
    { title: '文件', dataIndex: 'file_bytes', width: 100, render: fmtBytes },
    { title: '耗时', dataIndex: 'duration_ms', width: 80, render: fmtMs },
    { title: '生成时间', dataIndex: 'created_at', width: 160,
      render: (v?: string) => v?.substring(0, 19)?.replace('T', ' ') },
  ]

  const okPackages = packages.filter((p) => p.status === 'SUCCESS')

  return (
    <div>
      <Card size="small" style={{ marginBottom: 12,
        background: 'linear-gradient(135deg, #f9f0ff 0%, #fff7e6 100%)' }}>
        <Row gutter={16} align="middle">
          <Col span={16}>
            <Space size={24}>
              <Statistic title="方案总数" value={schemeCount}
                prefix={<FolderOutlined style={{ color: '#722ed1' }} />} />
              <Statistic title="情景包" value={packages.length}
                prefix={<DatabaseOutlined style={{ color: '#fa8c16' }} />} />
              <Statistic title="曲线数据行" value={curveRows}
                prefix={<AreaChartOutlined style={{ color: '#52c41a' }} />} />
              <Statistic title=".pt 总大小"
                value={`${(pkgBytes / 1024 / 1024).toFixed(2)} MB`} />
            </Space>
          </Col>
          <Col span={8} style={{ textAlign: 'right' }}>
            <Space>
              <Select
                style={{ width: 300 }} value={pkgId ?? undefined}
                onChange={setPkgId} placeholder="选择情景包"
                options={okPackages.map((p) => ({
                  value: p.package_id,
                  label: `${p.package_code} · ${p.n_scenarios}×${p.horizon_months}M`,
                }))}
              />
              <Button icon={<ReloadOutlined />} onClick={load} loading={loading}>刷新</Button>
            </Space>
          </Col>
        </Row>
      </Card>

      <Alert type="info" showIcon style={{ marginBottom: 12 }}
        message={<span style={{ fontSize: 12 }}>
          当前 ESG 工厂只做<strong>市场情景侧</strong>：方案定义 → 曲线准备 → 情景生成 → 结果分析，
          <strong>暂不调用策略推理</strong>（BMD / neural 账户账本推演）。
          结果分析基于情景包呈现两部分：<strong>PCA 因子</strong>（主成分分解）与
          <strong>利率情景</strong>（曲线族 / 分位数带 / 期限结构 / 因子序列）。
        </span>} />

      {pkgId == null ? (
        <Card size="small">
          <Empty description="请先生成情景包，再回来做结果分析" />
        </Card>
      ) : (
        <>
          <Card size="small" title="情景包清单" style={{ marginBottom: 12 }}>
            <Table size="small" rowKey="package_id" columns={cols}
              dataSource={packages} loading={loading}
              pagination={{ pageSize: 6, showSizeChanger: false }}
              onRow={(r) => ({
                onClick: () => r.status === 'SUCCESS' && setPkgId(r.package_id),
                style: { cursor: r.status === 'SUCCESS' ? 'pointer' : 'default' },
              })}
              rowClassName={(r) =>
                (r.package_id === pkgId ? 'ant-table-row-selected' : '')}
              locale={{ emptyText: <Empty description="暂无情景包，请先在「情景生成」步生成" /> }} />
          </Card>

          <Card size="small" title={
            <Space>
              <AreaChartOutlined />结果分析 · PCA 因子
              <Tag color="blue" style={{ fontSize: 11 }}>来源 prcp_esg_bridge_pca</Tag>
            </Space>}>
            <PcaPanel packageId={pkgId} />
          </Card>

          <Card size="small" style={{ marginTop: 12 }} title={
            <Space>
              <AreaChartOutlined />结果分析 · 利率情景
              <Tag color="cyan" style={{ fontSize: 11 }}>来源 market.pt（按需实时解析）</Tag>
            </Space>}>
            <ScenarioPanel packageId={pkgId} />
          </Card>
        </>
      )}
    </div>
  )
}

export default EsgStepAnalysis
