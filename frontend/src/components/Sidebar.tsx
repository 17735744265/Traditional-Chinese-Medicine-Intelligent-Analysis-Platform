/**
 * 侧边导航栏组件
 * 提供应用的主要导航入口，包含中医药主题的 logo 和菜单
 */
import { Layout, Menu, Button, Tooltip } from 'antd';
import {
  MessageOutlined,
  FileTextOutlined,
  DatabaseOutlined,
  BarChartOutlined,
  SettingOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
} from '@ant-design/icons';
import { useNavigate, useLocation } from 'react-router-dom';

const { Sider } = Layout;

/** 导航菜单配置 */
const menuItems = [
  {
    key: '/chat',
    icon: <MessageOutlined />,
    label: '智能对话',
  },
  {
    key: '/report',
    icon: <FileTextOutlined />,
    label: '分析报告',
  },
  {
    key: '/knowledge',
    icon: <DatabaseOutlined />,
    label: '知识库',
  },
  {
    key: '/evaluate',
    icon: <BarChartOutlined />,
    label: '评估数据',
  },
  {
    key: '/settings',
    icon: <SettingOutlined />,
    label: '系统设置',
  },
];

interface SidebarProps {
  collapsed: boolean;         // 是否折叠
  onToggle: () => void;       // 折叠切换回调
}

/**
 * 侧边栏组件
 * - 展示应用 Logo 和名称
 * - 提供导航菜单
 * - 支持折叠/展开
 */
export default function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const navigate = useNavigate();
  const location = useLocation();

  // 根据当前路径匹配选中的菜单项
  const selectedKey = '/' + location.pathname.split('/')[1];

  /** 菜单点击跳转 */
  const handleMenuClick = ({ key }: { key: string }) => {
    navigate(key);
  };

  return (
    <Sider
      trigger={null}
      collapsible
      collapsed={collapsed}
      width={240}
      collapsedWidth={80}
      style={{
        position: 'fixed',
        left: 0,
        top: 0,
        bottom: 0,
        overflow: 'auto',
        background: '#1b4332',  // 深绿色背景
        boxShadow: '2px 0 8px rgba(0,0,0,0.15)',
        zIndex: 100,
      }}
    >
      {/* Logo 区域 */}
      <div
        style={{
          height: 64,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          borderBottom: '1px solid rgba(255,255,255,0.1)',
        }}
      >
        <img
          src="/logo.svg"
          alt="Logo"
          style={{
            height: 32,
            width: 32,
            filter: 'brightness(1.2)',
          }}
        />
        {!collapsed && (
          <span
            style={{
              marginLeft: 10,
              fontSize: 16,
              fontWeight: 600,
              color: '#d4a96a',  // 暗金色
              whiteSpace: 'nowrap',
            }}
          >
            中医药智能分析
          </span>
        )}
      </div>

      {/* 导航菜单 */}
      <Menu
        theme="dark"
        mode="inline"
        selectedKeys={[selectedKey]}
        items={menuItems}
        onClick={handleMenuClick}
        style={{
          background: 'transparent',
          borderRight: 'none',
          marginTop: 8,
        }}
      />

      {/* 折叠按钮 */}
      <div
        style={{
          position: 'absolute',
          bottom: 20,
          width: '100%',
          textAlign: 'center',
        }}
      >
        <Tooltip title={collapsed ? '展开菜单' : '收起菜单'} placement="right">
          <Button
            type="text"
            icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
            onClick={onToggle}
            style={{
              color: 'rgba(255,255,255,0.65)',
              fontSize: 16,
            }}
          />
        </Tooltip>
      </div>
    </Sider>
  );
}
