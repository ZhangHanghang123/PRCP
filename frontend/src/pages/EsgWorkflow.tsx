/** PRCP ESG 场景工厂 · 流程页（单菜单 · 五步流程）
 *
 * 把原先四个菜单（方案管理 / 曲线还原 / 结果汇总 / citideepalm 桥接）
 * 整合为一条端到端流程：
 *
 *   ① 方案定义 → ② 曲线准备 → ③ 情景生成 → ④ 策略推理 → ⑤ 结果分析
 *
 * 各步骤内容来自被合并的原页面，重复功能已收敛：
 *   - 情景包表只在「情景生成」维护，「策略推理」改为下拉选包
 *   - 运行历史并入「策略推理」
 *   - 结果汇总页的 KPI 迁到「结果分析」，只读汇总表删除
 */
import React, { useState } from 'react'
import { Card, Steps, Alert, Space, Tag } from 'antd'
import {
  FolderOutlined, LineChartOutlined, DatabaseOutlined, RocketOutlined,
  AreaChartOutlined,
} from '@ant-design/icons'
import EsgStepScheme from '../components/esg/EsgStepScheme'
import EsgStepCurve from '../components/esg/EsgStepCurve'
import EsgStepGenerate from '../components/esg/EsgStepGenerate'
import EsgStepInfer from '../components/esg/EsgStepInfer'
import EsgStepAnalysis from '../components/esg/EsgStepAnalysis'

const STEP_ITEMS = [
  { title: '方案定义', icon: <FolderOutlined />,
    desc: '定义情景方案：数据源、期限、情景数、随机种子' },
  { title: '曲线准备', icon: <LineChartOutlined />,
    desc: '校对收益率曲线：Svensson 还原 / 中债真实曲线' },
  { title: '情景生成', icon: <DatabaseOutlined />,
    desc: '导出 16 期限 CSV → citideepalm HJM → market.pt 落库' },
  { title: '策略推理', icon: <RocketOutlined />,
    desc: 'BMD / neural 策略跑账户账本，产出月度结果' },
  { title: '结果分析', icon: <AreaChartOutlined />,
    desc: '余额走势、PCA 因子、利率情景、期末摘要' },
]

const EsgWorkflow: React.FC = () => {
  const [step, setStep] = useState(0)
  const [focusResultId, setFocusResultId] = useState<number | null>(null)

  const goAnalysis = (resultId: number) => {
    setFocusResultId(resultId)
    setStep(4)
  }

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
                端到端链路：方案定义 → 曲线准备 → 情景生成 → 策略推理 → 结果分析
              </span>
              <Tag color="orange" style={{ fontSize: 11 }}>
                研究用途，非生产口径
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
      {step === 3 && <EsgStepInfer onGoAnalysis={goAnalysis} />}
      {step === 4 && <EsgStepAnalysis focusResultId={focusResultId} />}
    </div>
  )
}

export default EsgWorkflow
