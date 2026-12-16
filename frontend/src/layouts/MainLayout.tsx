import React from 'react'
import { Layout, Menu, Dropdown, Avatar } from 'antd'
import {
  DashboardOutlined,
  PartitionOutlined,
  FileDoneOutlined,
  FunctionOutlined,
  UserOutlined,
  LogoutOutlined,
  SettingOutlined,
  ThunderboltOutlined,
  ExperimentOutlined,
  AimOutlined,
  LineChartOutlined,
  PlayCircleOutlined,
  AreaChartOutlined,
  ToolOutlined,
} from '@ant-design/icons'
import { Outlet, useNavigate, useLocation } from 'react-router-dom'
import { clearToken } from '../api'

const { Header, Sider, Content, Footer } = Layout

const MainLayout: React.FC = () => {
  const navigate = useNavigate()
  const location = useLocation()
  const selectedKey = location.pathname

  const menuItems = [
    { key: '/dashboard', icon: <DashboardOutlined />, label: '结果驾驶舱' },
    { key: '/coa', icon: <PartitionOutlined />, label: '账户册维护' },
    {
      key: '/sim',
      icon: <PlayCircleOutlined />,
      label: '新业务模拟',
      children: [
        { key: '/sim/list', label: '① 模拟方案' },
        { key: '/sim/results-table', label: '② 结果查询' },
      ],
    },
    {
      key: '/esg',
      icon: <AreaChartOutlined />,
      label: 'ESG 场景工厂',
    },
    { key: '/reports', icon: <FileDoneOutlined />, label: '报表表项管理' },
    { key: '/kpi', icon: <FunctionOutlined />, label: '指标管理' },
    {
      key: '/data-maint',
      icon: <ThunderboltOutlined />,
      label: '数据维护',
      children: [
        { key: '/data-maint/FINANCIAL', label: '1. 账务结果指标' },
        { key: '/data-maint/PARAM',     label: '2. 关键参数指标' },
        { key: '/data-maint/SCALE',     label: '3. 规模指标' },
        { key: '/data-maint/PRICE',     label: '4. 价格指标' },
        { key: '/data-maint/FEE',       label: '5. 中收指标' },
        { key: '/data-maint/RWA',       label: '6. 资本与RWA指标' },
        { key: '/data-maint/BALANCE',   label: '7. 资产负债表' },
        { key: '/data-maint/BASIC',     label: '8. 基础数据表' },
        { key: '/data-maint/REVERSE',   label: '9. 反算结果查询' },
        { key: '/metric-coefficient', label: '10. 指标计量系数维护' },
        { key: '/reverse-metric-table', label: '11. 反算指标结果表' },
      ],
    },
    { key: '/model', icon: <ExperimentOutlined />, label: '模型管理' },
    {
      key: '/param-group',
      icon: <ToolOutlined />,
      label: '计量参数补录',
      children: [
        { key: '/cet1-param', label: 'CET1 参数补录' },
        { key: '/lcr-param', label: 'LCR 参数补录' },
        { key: '/nim-param', label: 'NIM 参数补录' },
        { key: '/nsfr-param', label: 'NSFR 参数补录' },
        { key: '/roe-param', label: 'ROE 参数补录' },
        { key: '/eve-param', label: 'EVE 参数补录' },
        { key: '/operating-cost', label: '运营成本补录' },
      ],
    },
    { key: '/reverse', icon: <AimOutlined />, label: '组合反算' },
    { key: '/rate', icon: <LineChartOutlined />, label: '利率管理' },
    { key: '/system', icon: <SettingOutlined />, label: '系统管理' },
  ]

  const handleLogout = () => {
    clearToken()
    window.location.href = '/prcp/login'
  }

  const userMenu = {
    items: [
      { key: 'logout', icon: <LogoutOutlined />, label: '退出登录', onClick: handleLogout },
    ],
  }

  return (
    <Layout className="app-layout">
      <Sider className="app-sider" theme="light" breakpoint="lg" collapsedWidth="0" width={220}>
        <div className="app-sider-logo">PRCP · 组算平台</div>
        <Menu
          mode="inline"
          selectedKeys={[selectedKey]}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
        />
      </Sider>
      <Layout className="app-main-col">
        <Header className="app-header">
          <h2>组算平台 · Portfolio Resource Coordination</h2>
          <Dropdown menu={userMenu} placement="bottomRight">
            <div className="app-header-right" style={{ cursor: 'pointer' }}>
              <Avatar size="small" icon={<UserOutlined />} style={{ background: 'rgba(255,255,255,0.2)' }} />
              <span>管理员</span>
            </div>
          </Dropdown>
        </Header>
        <Content className="app-content">
          <Outlet />
        </Content>
        <Footer className="app-footer">
          <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
            <span>
              <svg viewBox="0 0 16 16" width="12" height="12" style={{ verticalAlign: '-2px', marginRight: 4 }} fill="currentColor">
                <path d="M8 1l6 2v4c0 4.418-2.866 8.418-6 9-3.134-.582-6-4.582-6-9V3l6-2zm0 2.236L4 4.618V7c0 3.314 2.068 6.34 4 7.022 1.932-.682 4-3.708 4-7.022V4.618L8 3.236zM7 9V7h2v2H7zm0 3v-1h2v1H7z"/>
              </svg>
              <a href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">京ICP备2026054150号-1</a>
            </span>
            <span style={{ color: '#ddd' }}>|</span>
            <a href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">京ICP备2026054150号</a>
          </div>
        </Footer>
      </Layout>
    </Layout>
  )
}

export default MainLayout