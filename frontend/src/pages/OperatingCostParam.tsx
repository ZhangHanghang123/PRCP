import React, { useEffect, useMemo, useState } from 'react'
import {
  Card, Row, Col, Form, Input, InputNumber, Select, Button, Table, Space, Tag,
  Modal, message, DatePicker, Popconfirm, Tooltip, Alert, Statistic,
} from 'antd'
import {
  PlusOutlined, ReloadOutlined,
  EditOutlined, DeleteOutlined,
  ExperimentOutlined, FilterOutlined, CopyOutlined, InfoCircleOutlined,
} from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import dayjs, { Dayjs } from 'dayjs'
import { operatingCostApi } from '../api'

interface SchemeItem {
  id: number | null
  scheme_code: string
  scheme_name: string
  status: string
}

interface OperatingCostRecord {
  id: string
  scheme_id: number | null
  scheme_code: string
  period_month: string
  operating_cost: number
  operating_cost_ratio: number | null
  remark?: string | null
  status: string
  created_at?: string
  updated_at?: string
  scheme_name?: string
}

const YI = 1e8
const WAN = 1e4

const fmtYi = (v?: number | null) =>
  v == null ? '-' : `${(v / YI).toLocaleString('zh-CN', {
    minimumFractionDigits: 2, maximumFractionDigits: 2,
  })} 亿`

const fmtPct = (v?: number | null) =>
  v == null ? '-' : `${(v * 100).toFixed(4).replace(/0+$/, '').replace(/\.$/, '')}%`

const OperatingCostParam: React.FC = () => {
  const [loading, setLoading] = useState(false)
  const [records, setRecords] = useState<OperatingCostRecord[]>([])
  const [summary, setSummary] = useState<any>({})
  const [schemes, setSchemes] = useState<SchemeItem[]>([])

  // 筛选
  const [filterScheme, setFilterScheme] = useState<string | undefined>(undefined)
  const [startMonth, setStartMonth] = useState<Dayjs | null>(null)
  const [endMonth, setEndMonth] = useState<Dayjs | null>(null)
  const [keyword, setKeyword] = useState('')

  // 弹窗
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<OperatingCostRecord | null>(null)
  const [saving, setSaving] = useState(false)
  const [form] = Form.useForm()

  const loadOptions = async () => {
    try {
      const o = await operatingCostApi.options()
      setSchemes(o?.schemes || [])
    } catch (e) {
      message.error('选项加载失败')
    }
  }

  const loadList = async (extra: any = {}) => {
    setLoading(true)
    try {
      const params: any = { ...extra }
      if (filterScheme) params.scheme_code = filterScheme
      if (startMonth) params.start_month = startMonth.format('YYYY-MM')
      if (endMonth) params.end_month = endMonth.format('YYYY-MM')
      if (keyword.trim()) params.keyword = keyword.trim()
      const r = await operatingCostApi.list(params)
      setRecords(r?.items || [])
      setSummary(r?.summary || {})
    } catch (e) {
      message.error('列表加载失败')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadOptions()
    loadList()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const stats = useMemo(() => ({
    count: summary?.count || 0,
    total: summary?.total_operating_cost || 0,
    avg: summary?.avg_operating_cost || 0,
    ratio: summary?.avg_ratio ?? null,
    months: summary?.month_count || 0,
  }), [summary])

  const onAdd = () => {
    setEditing(null)
    form.resetFields()
    form.setFieldsValue({
      period_month: dayjs(),
      scheme_code: 'GLOBAL',
      operating_cost_wan: 0,
      operating_cost_ratio_pct: undefined,
      status: 'ACTIVE',
    })
    setModalOpen(true)
  }

  const onEdit = (r: OperatingCostRecord) => {
    setEditing(r)
    form.resetFields()
    form.setFieldsValue({
      period_month: dayjs(r.period_month),
      scheme_code: r.scheme_code,
      operating_cost_wan: r.operating_cost / WAN,
      operating_cost_ratio_pct: r.operating_cost_ratio != null ? r.operating_cost_ratio * 100 : undefined,
      remark: r.remark,
      status: r.status,
    })
    setModalOpen(true)
  }

  /** 复制上一条（同方案、月份最近的一条）填入表单 */
  const onCopyPrev = async () => {
    const pm = form.getFieldValue('period_month')
    const sc = form.getFieldValue('scheme_code')
    if (!pm) {
      message.warning('请先选择月份')
      return
    }
    const ym = pm.format('YYYY-MM')
    const cand = records
      .filter((r) => r.scheme_code === sc && r.period_month < ym)
      .sort((a, b) => (a.period_month < b.period_month ? 1 : -1))[0]
    if (!cand) {
      message.warning('没有可复制的历史月份')
      return
    }
    form.setFieldsValue({
      operating_cost_wan: cand.operating_cost / WAN,
      operating_cost_ratio_pct: cand.operating_cost_ratio != null ? cand.operating_cost_ratio * 100 : undefined,
      remark: cand.remark,
    })
    message.success(`已带入 ${cand.period_month} 的值`)
  }

  const onSave = async () => {
    const v = await form.validateFields()
    setSaving(true)
    try {
      const payload: any = {
        scheme_code: v.scheme_code || 'GLOBAL',
        scheme_id: schemes.find((s) => s.scheme_code === (v.scheme_code || 'GLOBAL'))?.id ?? null,
        period_month: v.period_month.format('YYYY-MM'),
        operating_cost: Number(v.operating_cost_wan || 0) * WAN,
        operating_cost_ratio:
          v.operating_cost_ratio_pct == null ? null : Number(v.operating_cost_ratio_pct) / 100,
        remark: v.remark ?? null,
        status: v.status || 'ACTIVE',
      }
      if (editing) {
        await operatingCostApi.update(editing.id, payload)
        message.success('已保存')
      } else {
        await operatingCostApi.create(payload)
        message.success('已新增')
      }
      setModalOpen(false)
      loadList()
    } catch (e: any) {
      message.error(e?.response?.data?.detail || '保存失败')
    } finally {
      setSaving(false)
    }
  }

  const onDelete = async (r: OperatingCostRecord) => {
    try {
      await operatingCostApi.remove(r.id)
      message.success('已删除')
      loadList()
    } catch (e) {
      message.error('删除失败')
    }
  }

  const columns: ColumnsType<OperatingCostRecord> = [
    {
      title: '月份',
      dataIndex: 'period_month',
      width: 130,
      fixed: 'left',
      render: (v: string) => <Tag color="blue">{v ? v.slice(0, 7) : '-'}</Tag>,
    },
    {
      title: '方案',
      dataIndex: 'scheme_code',
      width: 190,
      render: (v: string, r) => (
        <span>
          <Tag color={v === 'GLOBAL' ? 'default' : 'geekblue'}>{v}</Tag>
          {r.scheme_name && v !== 'GLOBAL' && (
            <span style={{ color: '#86909c', marginLeft: 6 }}>{r.scheme_name}</span>
          )}
        </span>
      ),
    },
    {
      title: (
        <span>
          运营成本值
          <Tooltip title="当月运营成本绝对额（元）；列表按亿元展示">
            <InfoCircleOutlined style={{ color: '#999', marginLeft: 4 }} />
          </Tooltip>
        </span>
      ),
      dataIndex: 'operating_cost',
      width: 160,
      align: 'right',
      render: (v: number) => <span style={{ fontWeight: 500 }}>{fmtYi(v)}</span>,
    },
    {
      title: (
        <span>
          运营成本比例
          <Tooltip title="运营成本占基数的比例（小数存储，0.05 = 5%）；基数字段待业务确认">
            <InfoCircleOutlined style={{ color: '#999', marginLeft: 4 }} />
          </Tooltip>
        </span>
      ),
      dataIndex: 'operating_cost_ratio',
      width: 150,
      align: 'right',
      render: (v: number | null) => (v == null ? <span style={{ color: '#c9cdd4' }}>-</span> : fmtPct(v)),
    },
    { title: '备注', dataIndex: 'remark', width: 220, ellipsis: true,
      render: (v?: string) => v || <span style={{ color: '#c9cdd4' }}>-</span> },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: string) => (
        <Tag color={v === 'ACTIVE' ? 'green' : 'default'}>{v === 'ACTIVE' ? '启用' : v}</Tag>
      ),
    },
    {
      title: '更新时间', dataIndex: 'updated_at', width: 170,
      render: (v?: string) => (v ? dayjs(v).format('YYYY-MM-DD HH:mm') : '-'),
    },
    {
      title: '操作',
      width: 130,
      fixed: 'right',
      render: (_: any, r) => (
        <Space size={4}>
          <Button size="small" icon={<EditOutlined />} onClick={() => onEdit(r)}>编辑</Button>
          <Popconfirm title="确认删除该月运营成本记录？" onConfirm={() => onDelete(r)} okText="删除" cancelText="取消">
            <Button size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ]

  return (
    <div style={{ padding: 16 }}>
      <Card
        title={
          <Space>
            <ExperimentOutlined style={{ color: '#13c2c2' }} />
            <span>运营成本补录</span>
            <Tag color="cyan">计量参数补录</Tag>
          </Space>
        }
        extra={
          <Space>
            <Button type="primary" icon={<PlusOutlined />} onClick={onAdd}>新增记录</Button>
          </Space>
        }
      >
        <Row gutter={16} style={{ marginBottom: 16 }}>
          <Col span={4}>
            <Statistic title="记录总数" value={stats.count} prefix={<ExperimentOutlined />} valueStyle={{ color: '#13c2c2' }} />
          </Col>
          <Col span={5}>
            <Statistic title="运营成本合计" value={fmtYi(stats.total)} valueStyle={{ color: '#fa8c16' }} />
          </Col>
          <Col span={5}>
            <Statistic title="月均运营成本" value={fmtYi(stats.avg)} valueStyle={{ color: '#fa8c16' }} />
          </Col>
          <Col span={5}>
            <Statistic title="平均成本比例" value={fmtPct(stats.ratio)} valueStyle={{ color: '#52c41a' }} />
          </Col>
          <Col span={5}>
            <Statistic title="覆盖月份数" value={stats.months} suffix="个月" valueStyle={{ color: '#165dff' }} />
          </Col>
        </Row>

        <Card size="small" style={{ marginBottom: 16, background: '#fafafa' }}>
          <Space size="middle" wrap>
            <span><FilterOutlined /> 筛选：</span>
            <Select
              allowClear
              placeholder="方案"
              style={{ width: 260 }}
              options={schemes.map((s) => ({ value: s.scheme_code, label: `${s.scheme_code} | ${s.scheme_name}` }))}
              value={filterScheme}
              onChange={(v) => { setFilterScheme(v); setTimeout(() => loadList(), 0) }}
            />
            <DatePicker picker="month" placeholder="起始月份" value={startMonth}
              onChange={(d) => { setStartMonth(d); setTimeout(() => loadList(), 0) }} allowClear />
            <DatePicker picker="month" placeholder="结束月份" value={endMonth}
              onChange={(d) => { setEndMonth(d); setTimeout(() => loadList(), 0) }} allowClear />
            <Input.Search placeholder="搜索方案 / 备注" style={{ width: 240 }}
              value={keyword} onChange={(e) => setKeyword(e.target.value)}
              onSearch={() => loadList()} allowClear />
            <Button icon={<ReloadOutlined />} onClick={() => {
              setFilterScheme(undefined); setStartMonth(null); setEndMonth(null); setKeyword('')
              setTimeout(() => loadList(), 0)
            }}>重置</Button>
          </Space>
        </Card>

        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
          message="字段口径与引擎消费说明"
          description={
            <div style={{ fontSize: 13, lineHeight: 1.9 }}>
              <div>
                每条记录 ID = <code>{'{scheme_code}_{YYYYMM}'}</code>，例如 <code>GLOBAL_202501</code>；
                同一方案同一月份唯一（再次新增会提示已存在，请改用编辑）。
              </div>
              <div>
                <strong>运营成本值</strong>：当月运营成本绝对额（元），页面按<strong>亿元</strong>展示，
                表内以元存储（DECIMAL(20,4)）。<strong>运营成本比例</strong>：小数存储（0.05 = 5%），
                基数口径（占营业收入 / 占资产）待业务确认后固化到字段注释。
              </div>
              <div style={{ color: '#d25f00' }}>
                <strong>引擎消费提示</strong>：citideepalm 的 <code>operating_cost()</code> 当前仅接受
                固定月额 <code>{'{"monthly_total": x}'}</code>（严格校验键集合，month 参数只做非负校验），
                尚不能直接消费本表的按月序列；现阶段本表为运营成本口径的<strong>补录与留痕</strong>，
                接入引擎需扩展其 <code>transitions.operating_cost</code> 接口。
              </div>
            </div>
          }
        />

        <Table<OperatingCostRecord>
          rowKey="id"
          columns={columns}
          dataSource={records}
          loading={loading}
          size="middle"
          scroll={{ x: 1400 }}
          pagination={{
            pageSize: 20,
            showSizeChanger: true,
            showTotal: (t) => `共 ${t} 条`,
          }}
        />
      </Card>

      <Modal
        title={editing ? `编辑运营成本补录 — ${editing.period_month}` : '新增运营成本补录'}
        open={modalOpen}
        onOk={onSave}
        onCancel={() => setModalOpen(false)}
        confirmLoading={saving}
        okText="保存"
        cancelText="取消"
        destroyOnClose
        width={620}
      >
        <Form form={form} layout="vertical" style={{ marginTop: 12 }}>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item
                label="月份" name="period_month" rules={[{ required: true, message: '请选择月份' }]}
              >
                <DatePicker picker="month" format="YYYY-MM" style={{ width: '100%' }}
                  disabled={!!editing} placeholder="选择月份" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="方案" name="scheme_code" rules={[{ required: true }]}>
                <Select
                  options={schemes.map((s) => ({ value: s.scheme_code, label: `${s.scheme_code} | ${s.scheme_name}` }))}
                  disabled={!!editing}
                />
              </Form.Item>
            </Col>
          </Row>

          <Row gutter={12}>
            <Col span={12}>
              <Form.Item
                label="运营成本值（万元）"
                name="operating_cost_wan"
                rules={[{ required: true, message: '请输入运营成本值' }]}
              >
                <InputNumber
                  min={0}
                  step={100}
                  precision={4}
                  style={{ width: '100%' }}
                  addonAfter="万元"
                  formatter={(v) => `${v}`.replace(/\B(?=(\d{3})+(?!\d))/g, ',')}
                  parser={(v) => Number((v || '').replace(/,/g, '')) as any}
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="运营成本比例（%）" name="operating_cost_ratio_pct">
                <InputNumber
                  min={0}
                  step={0.01}
                  precision={6}
                  style={{ width: '100%' }}
                  addonAfter="%"
                  placeholder="可留空"
                />
              </Form.Item>
            </Col>
          </Row>

          <Form.Item label="备注" name="remark">
            <Input placeholder="例如：含网点与科技投入的月度经营费用预算" maxLength={200} />
          </Form.Item>

          <Form.Item label="状态" name="status">
            <Select options={[
              { value: 'ACTIVE', label: '启用' },
              { value: 'INACTIVE', label: '停用' },
            ]} />
          </Form.Item>

          {!editing && (
            <Button icon={<CopyOutlined />} onClick={onCopyPrev} style={{ marginTop: -4 }}>
              带入上一月份的值
            </Button>
          )}
        </Form>
      </Modal>
    </div>
  )
}

export default OperatingCostParam
