/**
 * 分析报告展示页
 * 展示由多 Agent 生成的分析报告
 * 支持 Markdown 渲染、来源引用、分析过程可视化、导出 PDF
 * 从 localStorage 读取报告列表，支持切换查看不同报告
 */
import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Typography, Card, Empty, Spin, Timeline, Tag, Space, message, Button, List, Popconfirm } from 'antd';
import {
  FileTextOutlined,
  SearchOutlined,
  BarChartOutlined,
  EditOutlined,
  CheckCircleOutlined,
  LoadingOutlined,
  ClockCircleOutlined,
  ArrowLeftOutlined,
  DeleteOutlined,
  EyeOutlined,
} from '@ant-design/icons';
import ReportRenderer from '../components/ReportRenderer';
import type { AgentStep, SourceCitation, SavedReport } from '../types';
import { formatDuration } from '../utils/format';

const { Title, Text } = Typography;

/** localStorage 存储 key */
const STORAGE_KEY_REPORTS = 'tcm_reports';

/** Agent 图标映射 */
const agentIcons: Record<string, React.ReactNode> = {
  researcher: <SearchOutlined />,
  analyst: <BarChartOutlined />,
  writer: <EditOutlined />,
  reviewer: <CheckCircleOutlined />,
};

/** Agent 颜色映射 */
const agentColors: Record<string, string> = {
  researcher: '#2d6a4f',
  analyst: '#b08d57',
  writer: '#52b788',
  reviewer: '#d4a96a',
};

/**
 * 从 localStorage 加载报告列表
 */
function loadReports(): SavedReport[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY_REPORTS);
    if (raw) return JSON.parse(raw) as SavedReport[];
  } catch (e) {
    console.warn('加载报告列表失败:', e);
  }
  return [];
}

/**
 * 保存报告列表到 localStorage
 */
function persistReports(reports: SavedReport[]) {
  localStorage.setItem(STORAGE_KEY_REPORTS, JSON.stringify(reports));
}

/**
 * 分析报告页面
 * - 展示报告列表
 * - 查看单份报告详情
 * - 支持删除报告
 */
export default function ReportPage() {
  const navigate = useNavigate();
  // 报告列表
  const [reports, setReports] = useState<SavedReport[]>(() => loadReports());
  // 当前选中的报告 ID（null 表示显示列表）
  const [selectedReportId, setSelectedReportId] = useState<string | null>(null);
  // 是否显示过程面板
  const [showProcess, setShowProcess] = useState(true);

  /** 当前选中的报告 */
  const selectedReport = reports.find(r => r.id === selectedReportId) || null;

  /** 返回列表 */
  const handleBackToList = () => {
    setSelectedReportId(null);
  };

  /** 删除报告 */
  const handleDeleteReport = (reportId: string) => {
    const updated = reports.filter(r => r.id !== reportId);
    setReports(updated);
    persistReports(updated);
    if (selectedReportId === reportId) {
      setSelectedReportId(null);
    }
    message.success('报告已删除');
  };

  /** 清空所有报告 */
  const handleClearAll = () => {
    setReports([]);
    persistReports([]);
    setSelectedReportId(null);
    message.success('已清空所有报告');
  };

  // ===== 报告详情页 =====
  if (selectedReport) {
    return (
      <div style={{ maxWidth: 1000, margin: '0 auto' }}>
        {/* 顶部导航 */}
        <div style={{ marginBottom: 20, display: 'flex', alignItems: 'center', gap: 12 }}>
          <Button
            icon={<ArrowLeftOutlined />}
            onClick={handleBackToList}
            size="small"
          >
            返回列表
          </Button>
          <Text type="secondary" style={{ fontSize: 13 }}>
            共 {reports.length} 份报告
          </Text>
        </div>

        {/* Agent 协作流程可视化 */}
        {selectedReport.agentSteps.length > 0 && showProcess && (
          <Card
            title="🔄 Agent 协作流程"
            bordered={false}
            size="small"
            style={{
              borderRadius: 12,
              marginBottom: 20,
              boxShadow: '0 2px 8px rgba(0,0,0,0.04)',
            }}
            extra={
              <Tag
                color={selectedReport.agentSteps.every((s) => s.status === 'completed') ? 'green' : 'processing'}
              >
                {selectedReport.agentSteps.every((s) => s.status === 'completed') ? '分析完成' : '分析中'}
              </Tag>
            }
          >
            <Timeline
              items={selectedReport.agentSteps.map((step) => ({
                color: agentColors[step.agent] || '#999',
                dot: step.status === 'running' ? <LoadingOutlined spin /> : undefined,
                children: (
                  <div>
                    <Space>
                      <span style={{ color: agentColors[step.agent] }}>
                        {agentIcons[step.agent]}
                      </span>
                      <Text strong>{step.agentName}</Text>
                      <Tag
                        color={
                          step.status === 'completed' ? 'green'
                          : step.status === 'running' ? 'blue'
                          : step.status === 'error' ? 'red'
                          : 'default'
                        }
                        style={{ marginRight: 0 }}
                      >
                        {step.status === 'completed' ? '✓ 完成'
                          : step.status === 'running' ? '执行中'
                          : step.status === 'error' ? '✗ 异常'
                          : '等待中'}
                      </Tag>
                      {step.duration && (
                        <Text type="secondary" style={{ fontSize: 12 }}>
                          <ClockCircleOutlined /> {formatDuration(step.duration)}
                        </Text>
                      )}
                    </Space>
                  </div>
                ),
              }))}
            />
          </Card>
        )}

        {/* 报告渲染 */}
        <ReportRenderer
          report={selectedReport.report}
          sources={selectedReport.sources}
          title={selectedReport.title}
          generatedAt={new Date(selectedReport.createdAt).toLocaleString('zh-CN')}
        />
      </div>
    );
  }

  // ===== 报告列表页 =====
  return (
    <div style={{ maxWidth: 1000, margin: '0 auto' }}>
      {/* 页面标题 */}
      <div style={{ marginBottom: 24, display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <Title level={4} style={{ color: '#1b4332', margin: 0 }}>
            <FileTextOutlined /> 分析报告
          </Title>
          <Text type="secondary" style={{ fontSize: 13 }}>
            查看多 Agent 协作生成的深度分析报告，共 {reports.length} 份
          </Text>
        </div>
        {reports.length > 0 && (
          <Popconfirm
            title="确认清空所有报告？"
            description="此操作不可恢复"
            onConfirm={handleClearAll}
            okText="确认"
            cancelText="取消"
          >
            <Button size="small" danger icon={<DeleteOutlined />}>
              清空全部
            </Button>
          </Popconfirm>
        )}
      </div>

      {/* 空状态 */}
      {reports.length === 0 && (
        <Card
          bordered={false}
          style={{
            borderRadius: 12,
            boxShadow: '0 2px 8px rgba(0,0,0,0.04)',
            textAlign: 'center',
            padding: '60px 0',
          }}
        >
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description={
              <Space direction="vertical" size={8}>
                <Text type="secondary">暂无分析报告</Text>
                <Text type="secondary" style={{ fontSize: 13 }}>
                  请在「智能对话」页面发起深度分析，生成的报告将自动保存在这里
                </Text>
              </Space>
            }
          >
            <Button type="primary" onClick={() => navigate('/chat')}>
              去发起分析
            </Button>
          </Empty>
        </Card>
      )}

      {/* 报告列表 */}
      {reports.length > 0 && (
        <List
          dataSource={reports}
          renderItem={(report) => (
            <Card
              key={report.id}
              bordered={false}
              style={{
                borderRadius: 12,
                marginBottom: 12,
                boxShadow: '0 2px 8px rgba(0,0,0,0.04)',
                cursor: 'pointer',
                transition: 'all 0.2s',
              }}
              hoverable
              onClick={() => setSelectedReportId(report.id)}
              actions={[
                <Button
                  key="view"
                  type="link"
                  icon={<EyeOutlined />}
                  onClick={(e) => {
                    e.stopPropagation();
                    setSelectedReportId(report.id);
                  }}
                >
                  查看
                </Button>,
                <Popconfirm
                  key="delete"
                  title="确认删除此报告？"
                  onConfirm={(e) => {
                    e?.stopPropagation();
                    handleDeleteReport(report.id);
                  }}
                  onCancel={(e) => e?.stopPropagation()}
                  okText="确认"
                  cancelText="取消"
                >
                  <Button
                    type="link"
                    danger
                    icon={<DeleteOutlined />}
                    onClick={(e) => e.stopPropagation()}
                  >
                    删除
                  </Button>
                </Popconfirm>,
              ]}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div style={{ flex: 1 }}>
                  <Text strong style={{ fontSize: 15, color: '#1b4332' }}>
                    {report.title || '未命名分析'}
                  </Text>
                  <div style={{ marginTop: 8 }}>
                    <Text type="secondary" style={{ fontSize: 12 }}>
                      {new Date(report.createdAt).toLocaleString('zh-CN')}
                    </Text>
                    {report.sources.length > 0 && (
                      <Tag color="green" style={{ marginLeft: 12, fontSize: 11 }}>
                        {report.sources.length} 个来源
                      </Tag>
                    )}
                    {report.agentSteps.length > 0 && (
                      <Tag color="blue" style={{ marginLeft: 4, fontSize: 11 }}>
                        {report.agentSteps.filter(s => s.status === 'completed').length}/{report.agentSteps.length} Agent
                      </Tag>
                    )}
                  </div>
                  {/* 报告内容预览（取前 100 字符） */}
                  <Text
                    type="secondary"
                    style={{
                      fontSize: 13,
                      display: 'block',
                      marginTop: 8,
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                      whiteSpace: 'nowrap',
                      maxWidth: 600,
                    }}
                  >
                    {report.report.replace(/[#*`>\-\n]/g, ' ').trim().slice(0, 100)}...
                  </Text>
                </div>
              </div>
            </Card>
          )}
        />
      )}
    </div>
  );
}
