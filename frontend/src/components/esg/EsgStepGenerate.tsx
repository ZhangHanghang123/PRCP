/** ESG 场景工厂 · 步骤 3 · 情景生成
 *
 * 曲线库 / 中债曲线 → 16 期限历史 CSV → citideepalm HJM → market.pt 落库
 * 本步产出「情景包」，可查看包详情（PCA 因子 / 利率情景 / metadata）
 */
import React, { useEffect, useState } from 'react'
import {
  Card, Form, Button, Table, Space, Tag, Modal, message, Row, Col, Statistic,
  Select, InputNumber, Input, Empty, Tooltip,
} from 'antd'
import {
  ReloadOutlined, LinkOutlined, EyeOutlined, DatabaseOutlined,
} from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import { esgBridgeApi, EsgBridgePackage } from '../../api/esg'
import EsgPackageDetailModal from './EsgPackageDetailModal'
import { fmtNum, fmtMs, fmtBytes, STATUS_TAG } from './esgShared'

const EsgStepGenerate: React.FC = () => {
  const [packages, setPackages] = useState<EsgBridgePackage[]>([])
  const [loading, setLoading] = useState(false)
  const [genOpen, setGenOpen] = useState(false)
  const [genLoading, setGenLoading] = useState(false)
  const [detailId, setDetailId] = useState<number | null>(null)
  const [form] = Form.useForm()

  const load = async () => {
    setLoading(true)
    try {
      const r = await esgBridgeApi.listPackages({ limit: 100 })
      setPackages(r.items || [])
    } catch (e) {
      message.error('情景包加载失败')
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
      message.success(
        `情景包生成成功：${out.package_code}（${out.n_scenarios} 情景 × ${out.horizon_months} 月，${fmtMs(out.duration_ms)}）`)
      setGenOpen(false)
      load()
    } catch (e) {
      // 拦截器已提示
    } finally {
      setGenLoading(false)
    }
  }

  const successPkgs = packages.filter((p) => p.status === 'SUCCESS').length

  const pkgCols: ColumnsType<EsgBridgePackage> = [
    { title: '包编码', dataIndex: 'package_code', width: 170,
      render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
    { title: '状态', dataIndex: 'status', width: 80,
      render: (v: string) => <Tag color={STATUS_TAG[v]?.c}>{STATUS_TAG[v]?.t || v}</Tag> },
    { title: '情景×月', width: 100,
      render: (_: any, r: EsgBridgePackage) => `${r.n_scenarios ?? '-'} × ${r.horizon_months ?? '-'}` },
    { title: '因子', dataIndex: 'n_factors', width: 60 },
    { title: 'seed', dataIndex: 'seed', width: 80 },
    { title: '1M 均值', width: 100, render: (_: any, r: EsgBridgePackage) => fmtNum(r.y1m_mean) },
    { title: '30Y 均值', width: 100, render: (_: any, r: EsgBridgePackage) => fmtNum(r.y30y_mean) },
    { title: '文件', dataIndex: 'file_bytes', width: 90, render: fmtBytes },
    { title: '耗时', dataIndex: 'duration_ms', width: 80, render: fmtMs },
    { title: '生成时间', dataIndex: 'created_at', width: 160,
      render: (v?: string) => v?.substring(0, 19)?.replace('T', ' ') },
    { title: '操作', width: 80, fixed: 'right',
      render: (_: any, r: EsgBridgePackage) => (
        <Tooltip title="查看包详情（PCA 因子 / 利率情景 / metadata）">
          <Button size="small" icon={<EyeOutlined />} onClick={() => setDetailId(r.package_id)} />
        </Tooltip>
      ) },
  ]

  return (
    <div>
      <Card size="small" style={{ marginBottom: 12 }}>
        <Row gutter={12} align="middle">
          <Col flex="auto">
            <Space size={16}>
              <Statistic title="情景包" value={packages.length} valueStyle={{ fontSize: 16 }} />
              <Statistic title="可推理" value={successPkgs}
                valueStyle={{ fontSize: 16, color: '#00a870' }} />
            </Space>
          </Col>
          <Col>
            <Space>
              <Button icon={<ReloadOutlined />} onClick={load} loading={loading}>刷新</Button>
              <Button type="primary" icon={<LinkOutlined />} onClick={() => {
                form.setFieldsValue({
                  source: 'CNYBOND', scenario_count: 50, seed: 20261012,
                  start_date: '2015-01-04', end_date: '2025-12-31',
                })
                setGenOpen(true)
              }}>生成情景包</Button>
            </Space>
          </Col>
        </Row>
      </Card>

      <Card size="small"
        title={<Space><DatabaseOutlined />生成链路：真实中债曲线 / PRCP 曲线库 → 16 期限 CSV → citideepalm HJM → market.pt 落库</Space>}>
        <Table size="small" rowKey="package_id" columns={pkgCols} dataSource={packages}
          loading={loading} pagination={{ pageSize: 12, showSizeChanger: false }}
          scroll={{ x: 1150 }}
          locale={{ emptyText: <Empty description="暂无情景包，点右上角「生成情景包」" /> }} />
      </Card>

      <Modal title={<Space><LinkOutlined />生成 citideepalm 情景包</Space>} open={genOpen}
        onCancel={() => setGenOpen(false)} onOk={onGenerate} confirmLoading={genLoading}
        okText="生成（约 2~10 秒）" width={520}>
        <Form form={form} labelCol={{ span: 7 }} wrapperCol={{ span: 14 }} size="small">
          <Form.Item label="曲线数据源" name="source" rules={[{ required: true }]}
            extra="CNYBOND = 真实中债国债即期曲线（推荐）；其余从曲线库 Svensson 参数取数">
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

      <EsgPackageDetailModal
        packageId={detailId}
        open={detailId != null}
        onClose={() => setDetailId(null)}
      />
    </div>
  )
}

export default EsgStepGenerate
