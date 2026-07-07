/**
 * 根组件 - 配置路由和应用布局
 * 使用 React Router 管理页面导航
 */
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { ConfigProvider } from 'antd'
import zhCN from 'antd/locale/zh_CN'
import AppLayout from './components/Layout'
import ChatPage from './pages/ChatPage'
import ReportPage from './pages/ReportPage'
import KnowledgePage from './pages/KnowledgePage'
import EvaluatePage from './pages/EvaluatePage'
import SettingsPage from './pages/SettingsPage'

// Ant Design 主题配置 - 中医风格（深绿 + 暗金）
const themeConfig = {
  token: {
    colorPrimary: '#2d6a4f',       // 主色：深绿色
    colorSecondary: '#b08d57',     // 辅色：暗金色
    borderRadius: 8,
    colorBgContainer: '#fafaf7',   // 背景色：温暖米白
  },
}

function App() {
  return (
    <ConfigProvider locale={zhCN} theme={themeConfig}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<AppLayout />}>
            {/* 默认跳转到对话页 */}
            <Route index element={<Navigate to="/chat" replace />} />
            {/* 对话主页面 */}
            <Route path="chat" element={<ChatPage />} />
            {/* 分析报告展示页 */}
            <Route path="report/:id?" element={<ReportPage />} />
            {/* 知识库管理页 */}
            <Route path="knowledge" element={<KnowledgePage />} />
            {/* 评估数据页 */}
            <Route path="evaluate" element={<EvaluatePage />} />
            {/* 设置页 */}
            <Route path="settings" element={<SettingsPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ConfigProvider>
  )
}

export default App
