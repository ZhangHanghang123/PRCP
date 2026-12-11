/** PRCP ESG 场景工厂 · 流程页（单菜单 · 四步流程）
 *
 * 把原先四个菜单（方案管理 / 曲线还原 / 结果汇总 / citideepalm 桥接）
 * 整合为一条端到端流程：
 *
 *   ① 方案定义 → ② 曲线准备 → ③ 情景生成 → ④ 结果分析
 *
 * 当前定位：**只做市场情景侧**，暂不调用策略推理（BMD / neural 账户账本推演）。
 * 结果分析直接基于情景包呈现两部分：PCA 因子 + 利率情景。
 */
import React, { useState } from 'react'
import { Card, Steps, Alert, Space, Tag } from 'antd'
import {
  FolderOutlined, LineChartOutlined, DatabaseOutlined, AreaChartOutlined,
} from '@ant-design/icons'
import EsgStepScheme from '../components/esg/EsgStepScheme'
import EsgStepCurve from '../components/esg/EsgStepCurve'
import EsgStepGenerate from '../components/esg/EsgStepGenerate'
import EsgStepAnalysis from '../components/esg/EsgStepAnalysis'

const STEP_ITEMS = [
  { title: '方案定义', icon: <FolderOutlined />, desc: '参数配置' },
  { title: '曲线准备', icon: <LineChartOutlined />, desc: '曲线校对' },
  { title: '情景生成', icon: <DatabaseOutlined />, desc: 'HJM 生成' },
  { title: '结果分析', icon: <AreaChartOutlined />, desc: 'PCA + 利率情景' },
]

const EsgWorkflow: React.FC = () => {
  const [step, setStep] = useState(0)

  return (
    <div className="page-container">
      <Card size="small" style={{ marginBottom: 12 }}>
        <Steps
          current={step}
          onChange={(v) => setStep(v)}
          items={STEP_ITEMS.map((s) => ({
            title: s.title,
            description: <span style={{ fontSize: 11 }}>{s.desc}</span>,
            icon: s.icon,
          }))}
        />
        <Alert
          type="info"
          showIcon
          style={{ marginTop: 12 }}
          message={
            <Space size={16} wrap>
              <span style={{ fontSize: 12 }}>
                方案定义 → 曲线准备（Svensson 还原 / 中债真实曲线 / 账户册 T0）→
                情景生成（16 期限 CSV → citideepalm HJM → market.pt）→
                结果分析（PCA 因子 / 利率情景）
              </span>
              <Tag color="orange" style={{ fontSize: 11 }}>
                研究用途，非生产口径
              </Tag>
              <Tag color="blue" style={{ fontSize: 11 }}>
                当前不含策略推理
              </Tag>
              <span style={{ fontSize: 11, color: '#999' }}>
                情景包 metadata 保留原始声明：production_approved=false / real_bank_accepted=false
              </span>
            </Space>
          }
        />
      </Card>

      {step === 0 && <EsgStepScheme onGoGenerate={() => setStep(2)} />}
      {step === 1 && <EsgStepCurve />}
      {step === 2 && <EsgStepGenerate />}
      {step === 3 && <EsgStepAnalysis />}
    </div>
  )
}

export default EsgWorkflow
