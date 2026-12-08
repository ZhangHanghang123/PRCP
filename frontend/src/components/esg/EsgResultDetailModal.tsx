/** ESG 场景工厂 · 推理结果详情弹窗
 *
 * 五个页签：月度总余额 / 账户走势 / PCA 因子 / 利率情景 / 期末摘要
 */
import React, { useEffect, useMemo, useState } from 'react'
import { Modal, Tabs, Table, Empty, Spin } from 'antd'
import ReactECharts from 'echarts-for-react'
import type { ColumnsType } from 'antd/es/table'
import { esgBridgeApi } from '../../api/esg'
import { PcaPanel, ScenarioPanel } from './EsgAnalysisPanels'

const finalCols: ColumnsType<any> = [
  {
    title: '账户', dataIndex: 'account_code', width: 140,
    render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code>,
  },
  {
    title: '期末余额（亿元）', dataIndex: 'balance', width: 140,
    render: (v?: number) => (v == null ? '-' : (v / 1e8).toFixed(2)),
    sorter: (a: any, b: any) => (a.balance || 0) - (b.balance || 0),
  },
  {
    title: '本金合计（亿元）', dataIndex: 'principal_total', width: 140,
    render: (v?: number) => (v == null ? '-' : (v / 1e8).toFixed(2)),
  },
  {
    title: '利息合计（亿元）', dataIndex: 'interest_total',
    render: (v?: number) => (v == null ? '-' : (v / 1e8).toFixed(4)),
  },
]

const EsgResultDetailModal: React.FC<{
  resultId: number | null
  open: boolean
  onClose: () => void
}> = ({ resultId, open, onClose }) => {
  const [resultDetail, setResultDetail] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!open || !resultId) return
    setLoading(true)
    esgBridgeApi.getResult(resultId)
      .then(setResultDetail)
      .catch(() => setResultDetail(null))
      .finally(() => setLoading(false))
  }, [open, resultId])

  // 月度总余额走势
  const monthlyOpt = useMemo(() => (resultDetail?.monthly ? {
    grid: { left: 70, right: 20, top: 30, bottom: 30 },
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'category',
      data: (resultDetail.monthly as any[]).map((m: any) => `M${m.month}`),
    },
    yAxis: {
      type: 'value', name: '总余额（亿元）',
      axisLabel: { formatter: (v: number) => (v / 1e8).toFixed(0) },
    },
    series: [{
      type: 'line', smooth: true, symbol: 'circle', symbolSize: 5,
      data: (resultDetail.monthly as any[]).map((m: any) => m.total_balance),
      areaStyle: { opacity: 0.08 }, itemStyle: { color: '#165dff' },
    }],
  } : null), [resultDetail])

  // 账户余额走势（前 3 账户）
  const trendOpt = useMemo(() => (resultDetail?.account_trends ? {
    grid: { left: 70, right: 20, top: 40, bottom: 30 },
    tooltip: { trigger: 'axis' },
    legend: { top: 4 },
    xAxis: {
      type: 'category',
      data: (Object.values(resultDetail.account_trends)[0] as any)?.months?.map((m: number) => `M${m}`) || [],
    },
    yAxis: {
      type: 'value', name: '余额（亿元）',
      axisLabel: { formatter: (v: number) => (v / 1e8).toFixed(1) },
    },
    series: Object.entries(resultDetail.account_trends).map(([code, t]: [string, any], i: number) => ({
      name: code, type: 'line', smooth: true,
      data: (t as any).balances,
      itemStyle: { color: ['#165dff', '#00a870', '#ff8f1f'][i % 3] },
    })),
  } : null), [resultDetail])

  return (
    <Modal
      title={`推理结果 ${resultDetail?.result_code || ''}`}
      open={open}
      onCancel={onClose}
      footer={null}
      width={1080}
      styles={{ body: { maxHeight: '72vh', overflowY: 'auto' } }}
    >
      {loading && !resultDetail ? (
        <Spin style={{ display: 'block', padding: 40 }} />
      ) : resultDetail ? (
        <Tabs
          items={[
            {
              key: 'm', label: '月度总余额',
              children: monthlyOpt
                ? <ReactECharts option={monthlyOpt} style={{ height: 300 }} />
                : <Empty />,
            },
            {
              key: 't', label: '账户走势（前 3）',
              children: trendOpt
                ? <ReactECharts option={trendOpt} style={{ height: 320 }} />
                : <Empty />,
            },
            {
              key: 'pca', label: 'PCA 因子',
              children: resultDetail.package_id
                ? <PcaPanel packageId={resultDetail.package_id} />
                : <Empty description="无关联情景包" />,
            },
            {
              key: 'scn', label: '利率情景',
              children: resultDetail.package_id
                ? <ScenarioPanel packageId={resultDetail.package_id} />
                : <Empty description="无关联情景包" />,
            },
            {
              key: 'f', label: `期末摘要 (${resultDetail.finals?.length || 0})`,
              children: (
                <Table size="small" rowKey="account_code" columns={finalCols}
                  dataSource={resultDetail.finals || []}
                  pagination={{ pageSize: 12, showSizeChanger: false }} />
              ),
            },
          ]}
        />
      ) : (
        <Empty description="结果详情加载失败" />
      )}
    </Modal>
  )
}

export default EsgResultDetailModal
