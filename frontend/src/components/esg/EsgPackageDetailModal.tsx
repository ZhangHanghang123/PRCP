/** ESG 场景工厂 · 情景包详情弹窗
 *
 * 内容：包元信息 + PCA 因子 / 利率情景 / citideepalm 原始 metadata
 */
import React, { useEffect, useState } from 'react'
import { Modal, Descriptions, Tabs, Tag, Spin, Empty } from 'antd'
import { ApiOutlined } from '@ant-design/icons'
import { esgBridgeApi } from '../../api/esg'
import { PcaPanel, ScenarioPanel } from './EsgAnalysisPanels'
import { fmtNum, fmtMs, STATUS_TAG } from './esgShared'

const EsgPackageDetailModal: React.FC<{
  packageId: number | null
  open: boolean
  onClose: () => void
}> = ({ packageId, open, onClose }) => {
  const [detail, setDetail] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!open || !packageId) return
    setLoading(true)
    esgBridgeApi.getPackage(packageId)
      .then(setDetail)
      .catch(() => setDetail(null))
      .finally(() => setLoading(false))
  }, [open, packageId])

  return (
    <Modal
      title={`情景包 ${detail?.package_code || ''}`}
      open={open}
      onCancel={onClose}
      footer={null}
      width={1080}
      styles={{ body: { maxHeight: '72vh', overflowY: 'auto' } }}
    >
      {loading && !detail ? (
        <Spin style={{ display: 'block', padding: 40 }} />
      ) : detail ? (
        <>
          <Descriptions size="small" column={3} bordered>
            <Descriptions.Item label="状态">
              <Tag color={STATUS_TAG[detail.status]?.c}>{STATUS_TAG[detail.status]?.t || detail.status}</Tag>
            </Descriptions.Item>
            <Descriptions.Item label="生成器" span={2}>
              <code style={{ fontSize: 11 }}>{detail.generator}</code>
            </Descriptions.Item>
            <Descriptions.Item label="货币">{detail.currency}</Descriptions.Item>
            <Descriptions.Item label="单位">{detail.units}</Descriptions.Item>
            <Descriptions.Item label="路径形状">{JSON.stringify(detail.paths_shape)}</Descriptions.Item>
            <Descriptions.Item label="情景数">{detail.n_scenarios}</Descriptions.Item>
            <Descriptions.Item label="月数">{detail.horizon_months}</Descriptions.Item>
            <Descriptions.Item label="因子数">{detail.n_factors}</Descriptions.Item>
            <Descriptions.Item label="1M P10/P50/P90">
              {fmtNum(detail.y1m_p10)} / {fmtNum(detail.y1m_p50)} / {fmtNum(detail.y1m_p90)}
            </Descriptions.Item>
            <Descriptions.Item label="30Y 均值">{fmtNum(detail.y30y_mean)}</Descriptions.Item>
            <Descriptions.Item label="耗时">{fmtMs(detail.duration_ms)}</Descriptions.Item>
            <Descriptions.Item label="CSV 源" span={3}>
              <code style={{ fontSize: 11 }}>{detail.source_csv_path}</code>
            </Descriptions.Item>
            <Descriptions.Item label="market.pt" span={3}>
              <code style={{ fontSize: 11 }}>{detail.market_pt_path}</code>
            </Descriptions.Item>
          </Descriptions>

          {detail.error_message && (
            <div style={{ marginTop: 8, color: '#f53f3f', fontSize: 12 }}>
              {detail.error_message}
            </div>
          )}

          <Tabs
            style={{ marginTop: 10 }}
            items={[
              { key: 'pca', label: 'PCA 因子', children: <PcaPanel packageId={detail.package_id} /> },
              { key: 'scn', label: '利率情景', children: <ScenarioPanel packageId={detail.package_id} /> },
              {
                key: 'meta',
                label: 'metadata（citideepalm 原始）',
                children: (
                  <pre style={{ fontSize: 11, margin: 0, maxHeight: 320, overflow: 'auto' }}>
                    {JSON.stringify(detail.metadata, null, 2)}
                  </pre>
                ),
              },
            ]}
          />
        </>
      ) : (
        <Empty description="包详情加载失败" />
      )}
    </Modal>
  )
}

export default EsgPackageDetailModal
