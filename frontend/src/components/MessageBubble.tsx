/**
 * 消息气泡组件
 * 区分用户消息、系统消息和 Agent 消息的不同样式
 * 支持 Markdown 渲染和来源引用展示
 */
import { Avatar, Typography, Space, Tag } from 'antd';
import {
  UserOutlined,
  RobotOutlined,
  MedicineBoxOutlined,
} from '@ant-design/icons';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { ChatMessage } from '../types';
import AgentProcessCard from './AgentProcessCard';
import SourceCitation from './SourceCitation';

const { Text } = Typography;

interface MessageBubbleProps {
  message: ChatMessage;  // 消息数据
}

/**
 * 消息气泡组件
 * 根据消息角色渲染不同样式：
 * - user: 用户消息（右侧，绿色背景）
 * - assistant: 系统/AI 回复（左侧，白色背景）
 * - agent: Agent 执行过程（左侧，带状态卡片）
 */
export default function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const isAgent = message.role === 'agent';

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: isUser ? 'row-reverse' : 'row',
        gap: 12,
        padding: '8px 0',
        maxWidth: '100%',
      }}
    >
      {/* 头像 */}
      <Avatar
        size={36}
        icon={
          isUser ? (
            <UserOutlined />
          ) : isAgent ? (
            <RobotOutlined />
          ) : (
            <MedicineBoxOutlined />
          )
        }
        style={{
          backgroundColor: isUser ? '#2d6a4f' : isAgent ? '#b08d57' : '#52b788',
          flexShrink: 0,
        }}
      />

      {/* 消息内容区域 */}
      <div
        style={{
          maxWidth: 'calc(100% - 60px)',
          display: 'flex',
          flexDirection: 'column',
          gap: 6,
          alignItems: isUser ? 'flex-end' : 'flex-start',
        }}
      >
        {/* 发送者标签 */}
        <Text type="secondary" style={{ fontSize: 12 }}>
          {isUser ? '你' : isAgent ? '分析 Agent' : '智能助手'}
          <span style={{ marginLeft: 8, fontSize: 11 }}>
            {new Date(message.timestamp).toLocaleTimeString('zh-CN', {
              hour: '2-digit',
              minute: '2-digit',
            })}
          </span>
        </Text>

        {/* Agent 执行过程卡片 */}
        {isAgent && message.agentSteps && message.agentSteps.length > 0 && (
          <AgentProcessCard steps={message.agentSteps} />
        )}

        {/* 消息主体内容 */}
        {message.content && (
          <div
            style={{
              background: isUser
                ? 'linear-gradient(135deg, #2d6a4f, #1b4332)'
                : '#fff',
              color: isUser ? '#fff' : 'inherit',
              padding: '12px 16px',
              borderRadius: isUser ? '16px 4px 16px 16px' : '4px 16px 16px 16px',
              boxShadow: '0 1px 4px rgba(0,0,0,0.06)',
              lineHeight: 1.7,
              wordBreak: 'break-word',
            }}
          >
            {isUser ? (
              // 用户消息直接显示文本
              <span>{message.content}</span>
            ) : (
              // AI 消息渲染 Markdown
              <div className="markdown-body">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {message.content}
                </ReactMarkdown>
                {/* 流式输出光标 */}
                {message.isStreaming && (
                  <span className="streaming-cursor" />
                )}
              </div>
            )}
          </div>
        )}

        {/* 来源引用 */}
        {message.sources && message.sources.length > 0 && (
          <Space wrap size={6} style={{ marginTop: 4 }}>
            <Tag color="#b08d57" style={{ marginRight: 0 }}>参考来源</Tag>
            {message.sources.map((source) => (
              <SourceCitation key={source.id} source={source} />
            ))}
          </Space>
        )}
      </div>
    </div>
  );
}
