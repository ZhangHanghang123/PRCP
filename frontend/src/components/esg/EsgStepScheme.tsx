/** ESG 场景工厂 · 步骤 1 · 方案定义
 *
 * 方案 CRUD + 克隆 + 状态管理（原 EsgSchemes 页，去掉「一键演示」——
 * 与步骤 3 的情景生成重复；改为「去生成」跳转到步骤 3）
 */
import React, { useEffect, useMemo, useState } from 'react'
import {
  Card, Form, Input, Select, Button, Table, Space, Tag, Modal, message,
  Popconfirm, Row, Col, Statistic, DatePicker, Tooltip, Empty, InputNumber,
} from 'antd'
import {
  PlusOutlined, ReloadOutlined, EditOutlined, DeleteOutlined, CopyOutlined,
  RocketOutlined, FolderOutlined, HistoryOutlined,
} from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import dayjs, { Dayjs } from 'dayjs'
import { esgApi, ESG_SOURCE_OPTIONS, ESG_STATUS_OPTIONS, EsgScheme } from '../../api/esg'

const EsgStepScheme: React.FC<{ onGoGenerate: () => void }> = ({ onGoGenerate }) => {
  const [schemes, setSchemes] = useState<EsgScheme[]>([])
  const [loading, setLoading] = useState(false)
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<EsgScheme | null>(null)
  const [form] = Form.useForm()

  const load = async () => {
    setLoading(true)
    try {
      const r = await esgApi.listSchemes({ page_size: 100 })
      setSchemes(r.items || [])
    } catch (e) {
      message.error('方案加载失败')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  const statusCounts = useMemo(() => {
    const counts: Record<string, number> = { DRAFT: 0, READY: 0, ARCHIVED: 0 }
    for (const s of schemes) counts[s.status] = (counts[s.status] || 0) + 1
    return counts
  }, [schemes])

  const totalRuns = useMemo(
    () => schemes.reduce((a, s) => a + (s.run_count || 0), 0), [schemes])

  const openCreate = () => {
    setEditing(null)
    form.resetFields()
    form.setFieldsValue({
      data_source: 'CNYBOND', n_factors: 5, n_scenarios: 50, n_steps: 120,
      seed: 20261012, status: 'DRAFT',
      start_date: dayjs('2015-01-04'), end_date: dayjs('2025-12-31'),
    })
    setModalOpen(true)
  }

  const openEdit = (row: EsgScheme) => {
    setEditing(row)
    form.setFieldsValue({
      scheme_name: row.scheme_name,
      description: row.description,
      data_source: row.data_source,
      start_date: row.start_date ? dayjs(row.start_date) : undefined,
      end_date: row.end_date ? dayjs(row.end_date) : undefined,
      n_factors: row.n_factors,
      n_scenarios: row.n_scenarios,
      n_steps: row.n_steps,
      seed: row.seed,
      status: row.status,
    })
    setModalOpen(true)
  }

  const handleSave = async () => {
    const v = await form.validateFields()
    const payload = {
      ...v,
      start_date: v.start_date ? (v.start_date as Dayjs).format('YYYY-MM-DD') : null,
      end_date: v.end_date ? (v.end_date as Dayjs).format('YYYY-MM-DD') : null,
    }
    try {
      if (editing) {
        await esgApi.updateScheme(editing.id, payload)
        message.success('方案已更新')
      } else {
        await esgApi.createScheme(payload)
        message.success('方案已创建')
      }
      setModalOpen(false)
      load()
    } catch (e: any) {
      message.error(e?.response?.data?.detail || '保存失败')
    }
  }

  const handleDelete = async (row: EsgScheme) => {
    try {
      await esgApi.deleteScheme(row.id)
      message.success(`已删除 ${row.scheme_code}`)
      load()
    } catch (e: any) {
      message.error(e?.response?.data?.detail || '删除失败')
    }
  }

  const handleClone = async (row: EsgScheme) => {
    const newCode = prompt(`克隆为新方案 code（建议 ${row.scheme_code}_COPY）：`)
    if (!newCode) return
    try {
      await esgApi.cloneScheme(row.id, newCode, `${row.scheme_name} (副本)`)
      message.success(`已克隆为 ${newCode}`)
      load()
    } catch (e: any) {
      message.error(e?.response?.data?.detail || '克隆失败')
    }
  }

  const columns: ColumnsType<EsgScheme> = [
    { title: 'Scheme Code', dataIndex: 'scheme_code', width: 190,
      render: (v: string, row: EsgScheme) => (
        <Space>
          <code style={{ fontSize: 12 }}>{v}</code>
          {row.scheme_code === 'PRCP_ESG_DEMO_001' && (
            <Tag color="cyan" style={{ marginLeft: 0 }}>演示</Tag>
          )}
        </Space>
      ) },
    { title: '方案名', dataIndex: 'scheme_name', width: 200 },
    { title: '数据源', dataIndex: 'data_source', width: 100,
      render: (v: string) => {
        const c = ESG_SOURCE_OPTIONS.find((x) => x.value === v)
        return <Tag color={c?.color}>{c?.label || v}</Tag>
      } },
    { title: '起止日期', width: 190,
      render: (_: any, row: EsgScheme) => (row.start_date && row.end_date
        ? `${row.start_date} ~ ${row.end_date}`
        : <span style={{ color: '#999' }}>未设</span>) },
    { title: '生成参数', width: 160,
      render: (_: any, row: EsgScheme) => (
        <Space size={4}>
          <Tag color="purple">{row.n_scenarios}S</Tag>
          <Tag color="gold">seed {row.seed}</Tag>
        </Space>
      ) },
    { title: '状态', dataIndex: 'status', width: 80,
      render: (v: string) => {
        const c = ESG_STATUS_OPTIONS.find((x) => x.value === v)
        return <Tag color={c?.color}>{c?.label || v}</Tag>
      } },
    { title: '生成次数', dataIndex: 'run_count', width: 90,
      render: (v?: number) => v || 0 },
    { title: '操作', width: 210, fixed: 'right',
      render: (_: any, row: EsgScheme) => (
        <Space size={2}>
          <Tooltip title="编辑">
            <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(row)} />
          </Tooltip>
          <Tooltip title="克隆">
            <Button size="small" icon={<CopyOutlined />} onClick={() => handleClone(row)} />
          </Tooltip>
          <Tooltip title="删除">
            <Popconfirm title={`确认删除 ${row.scheme_code}？`} onConfirm={() => handleDelete(row)}>
              <Button size="small" icon={<DeleteOutlined />} danger />
            </Popconfirm>
          </Tooltip>
          <Tooltip title="去生成情景包">
            <Button size="small" type="primary" ghost icon={<RocketOutlined />}
              onClick={onGoGenerate} />
          </Tooltip>
        </Space>
      ) },
  ]

  return (
    <div>
      <Card size="small" style={{ marginBottom: 12 }}>
        <Row gutter={16} align="middle">
          <Col span={12}>
            <Space size={24}>
              <Statistic title="方案总数" value={schemes.length} prefix={<FolderOutlined />} />
              <Statistic title="就绪" value={statusCounts.READY || 0}
                valueStyle={{ color: '#13c2c2' }} />
              <Statistic title="草稿" value={statusCounts.DRAFT || 0} />
              <Statistic title="累计生成" value={totalRuns} prefix={<HistoryOutlined />} />
            </Space>
          </Col>
          <Col span={12} style={{ textAlign: 'right' }}>
            <Space>
              <Button icon={<ReloadOutlined />} onClick={load} loading={loading}>刷新</Button>
              <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建方案</Button>
            </Space>
          </Col>
        </Row>
      </Card>

      <Card size="small" title="方案清单">
        <Table rowKey="id" size="small" loading={loading} dataSource={schemes}
          columns={columns}
          pagination={{ pageSize: 10, showSizeChanger: false }}
          scroll={{ x: 1150 }}
          locale={{ emptyText: <Empty description="暂无方案，点右上角「新建方案」" /> }} />
      </Card>

      <Modal title={editing ? `编辑方案 ${editing.scheme_code}` : '新建 ESG 方案'}
        open={modalOpen} onCancel={() => setModalOpen(false)} onOk={handleSave}
        okText="保存" width={560}>
        <Form form={form} labelCol={{ span: 8 }} wrapperCol={{ span: 14 }} size="small">
          {!editing && (
            <Form.Item label="方案 Code" name="scheme_code" rules={[
              { required: true, message: '必填' },
              { min: 3, max: 32, message: '3~32 字符' },
              { pattern: /^[A-Za-z0-9_]+$/, message: '仅字母数字下划线' },
            ]}>
              <Input placeholder="如 PRCP_ESG_CNY_001" />
            </Form.Item>
          )}
          <Form.Item label="方案名称" name="scheme_name" rules={[{ required: true, message: '必填' }]}>
            <Input placeholder="如 中债曲线 36 个月情景" />
          </Form.Item>
          <Form.Item label="数据源" name="data_source" rules={[{ required: true }]}
            extra="决定步骤 3 生成时取哪条曲线">
            <Select options={ESG_SOURCE_OPTIONS.map((x) => ({
              value: x.value, label: x.label,
            }))} />
          </Form.Item>
          <Form.Item label="起始日期" name="start_date">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="结束日期" name="end_date">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="情景数" name="n_scenarios">
            <InputNumber min={10} max={5000} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="随机种子" name="seed" extra="同种子可复现同一批情景">
            <InputNumber min={0} max={999999999} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="状态" name="status">
            <Select options={ESG_STATUS_OPTIONS.map((x) => ({
              value: x.value, label: x.label,
            }))} />
          </Form.Item>
          <Form.Item label="描述" name="description">
            <Input.TextArea rows={2} placeholder="用途说明" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}

export default EsgStepScheme
