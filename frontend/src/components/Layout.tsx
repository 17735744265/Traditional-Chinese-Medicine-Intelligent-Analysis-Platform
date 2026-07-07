/**
 * 应用整体布局组件
 * 包含侧边导航栏 + 主内容区的经典后台布局
 */
import { Layout as AntLayout } from 'antd';
import { Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';
import { useState } from 'react';

const { Content } = AntLayout;

/**
 * 布局组件
 * 左侧为可折叠的导航侧边栏，右侧为主内容区
 * 使用 Outlet 渲染子路由
 */
export default function AppLayout() {
  // 控制侧边栏折叠状态
  const [collapsed, setCollapsed] = useState(false);

  return (
    <AntLayout style={{ minHeight: '100vh' }}>
      {/* 侧边导航栏 */}
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed(!collapsed)} />

      {/* 主内容区域 */}
      <AntLayout
        style={{
          marginLeft: collapsed ? 80 : 240,
          transition: 'margin-left 0.2s ease',
          background: '#fafaf7',
        }}
      >
        <Content
          style={{
            padding: '24px',
            minHeight: '100vh',
            overflow: 'auto',
          }}
        >
          {/* 子路由内容 */}
          <Outlet />
        </Content>
      </AntLayout>
    </AntLayout>
  );
}
