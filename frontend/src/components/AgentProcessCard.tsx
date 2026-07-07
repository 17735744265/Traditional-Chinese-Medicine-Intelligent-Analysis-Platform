/**
 * Agent 执行过程卡片组件
 * 可折叠展示每个 Agent 的工作状态和输出内容
 * 展示协作流程：研究员 → 分析师 → 撰写员 → 核查员
 */
import { useState } from 'react';
import { Collapse, Tag, Spin, Typography, Progress, Steps, Space } from 'antd';
import {
  SearchOutlined,
  BarChartOutlined,
  EditOutlined,
  CheckCircleOutlined,
  LoadingOutlined,
  ClockCircleOutlined,
  ExclamationCircleOutlined,
} from '@ant-design/icons';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { AgentStep, AgentStatus } from '../types';
import { formatDuration } from '../utils/format';

const { Text } = Typography;
const { Panel } = Collapse;

/** Agent 类型对应的显示信息 */
const agentConfig: Record<string, { label: string; icon: React.ReactNode; color: string; desc: string }> = {
  researcher: {
    label: '研究员',
    icon: <SearchOutlined />,
    color: '#2d6a4f',
    desc: '检索知识库，收集相关资料',
  },
  analyst: {
    label: '分析师',
    icon: <BarChartOutlined />,
    color: '#b08d57',
    desc: '分析整理检索到的资料',
  },
  writer: {
    label: '撰写员',
    icon: <EditOutlined />,
    color: '#52b788',
    desc: '撰写分析报告',
  },
  reviewer: {
    label: '核查员',
    icon: <CheckCircleOutlined />,
    color: '#d4a96a',
    desc: '核查报告准确性和完整性',
  },
};

/** 根据状态获取图标和颜色 */
const statusConfig: Record<AgentStatus, { icon: React.ReactNode; color: string; text: string }> = {
  pending: { icon: <ClockCircleOutlined />, color: '#999', text: '等待中' },
  running: { icon: <LoadingOutlined spin />, color: '#2d6a4f', text: '执行中' },
  completed: { icon: <CheckCircleOutlined />, color: '#52b788', text: '已完成' },
  error: { icon: <ExclamationCircleOutlined />, color: '#ff4d4f', text: '异常' },
};

interface AgentProcessCardProps {
  steps: AgentStep[];  // Agent 执行步骤列表
}

/**
 * Agent 过程卡片
 * - 以步骤条形式展示 Agent 协作流程
 * - 每个 Agent 可展开查看详细输出
 * - 实时展示执行状态
 */
export default function AgentProcessCard({ steps }: AgentProcessCardProps) {
  const [expandedKeys, setExpandedKeys] = useState<string[]>([]);

  // 计算整体进度
  const completedCount = steps.filter((s) => s.status === 'completed').length;
  const progressPercent = Math.round((completedCount / steps.length) * 100);

  return (
    <div
      className="agent-card-enter"
      style={{
        background: '#f8f5ef',
        border: '1px solid #e8e4dc',
        borderRadius: 12,
        padding: 16,
        marginBottom: 8,
      }}
    >
      {/* 标题和进度 */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <Text strong style={{ color: '#1b4332', fontSize: 14 }}>
          🔬 多 Agent 协作分析
        </Text>
        <Progress
          percent={progressPercent}
          size="small"
          strokeColor="#2d6a4f"
          style={{ width: 120, marginBottom: 0 }}
        />
      </div>

      {/* Agent 步骤条 - 展示流程概览 */}
      <Steps
        size="small"
        current={steps.findIndex((s) => s.status === 'running')}
        style={{ marginBottom: 16 }}
        items={steps.map((step) => {
          const config = agentConfig[step.agent] || { label: step.agentName, icon: null, color: '#999' };
          const status = statusConfig[step.status];
          return {
            title: config.label,
            description: status.text,
            status: step.status === 'completed' ? 'finish' as const
              : step.status === 'running' ? 'process' as const
              : step.status === 'error' ? 'error' as const
              : 'wait' as const,
            icon: step.status === 'running' ? <Spin indicator={<LoadingOutlined spin />} size="small" /> : undefined,
          };
        })}
      />

      {/* 可折叠的详细输出 */}
      <Collapse
        size="small"
        activeKey={expandedKeys}
        onChange={(keys) => setExpandedKeys(keys as string[])}
        ghost
        style={{ background: 'transparent' }}
      >
        {steps.map((step, index) => {
          const config = agentConfig[step.agent] || { label: step.agentName, icon: null, color: '#999', desc: '' };
          const status = statusConfig[step.status];

          return (
            <Panel
              key={String(index)}
              header={
                <Space>
                  <span style={{ color: config.color }}>{config.icon}</span>
                  <Text strong>{config.label}</Text>
                  <Tag
                    icon={status.icon}
                    color={status.color}
                    style={{ marginRight: 0 }}
                  >
                    {status.text}
                  </Tag>
                  {step.duration && (
                    <Text type="secondary" style={{ fontSize: 12 }}>
                      {formatDuration(step.duration)}
                    </Text>
                  )}
                </Space>
              }
            >
              {step.content ? (
                <div
                  style={{
                    background: '#fff',
                    padding: 12,
                    borderRadius: 8,
                    maxHeight: 300,
                    overflow: 'auto',
                  }}
                  className="markdown-body"
                >
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {step.content}
                  </ReactMarkdown>
                </div>
              ) : step.status === 'running' ? (
                <div style={{ textAlign: 'center', padding: 16, color: '#999' }}>
                  <Spin size="small" /> <span style={{ marginLeft: 8 }}>正在分析中...</span>
                </div>
              ) : (
                <Text type="secondary">暂无输出</Text>
              )}
            </Panel>
          );
        })}
      </Collapse>
    </div>
  );
}
