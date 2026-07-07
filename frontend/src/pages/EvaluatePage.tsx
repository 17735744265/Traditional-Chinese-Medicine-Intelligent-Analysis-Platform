/**
 * 评估数据页
 * 展示系统评估指标，包含：
 * - 检索评估指标（recall、precision、F1 等）
 * - Agent 评估指标（任务完成率、幻觉率等）
 * - 可视化图表展示
 */
import { useState, useEffect } from 'react';
import { Typography, Card, Spin, Empty, Space, Tag, Row, Col, Descriptions, message } from 'antd';
import {
  BarChartOutlined,
  ReloadOutlined,
  CheckCircleOutlined,
  WarningOutlined,
  ClockCircleOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons';
import MetricsChart from '../components/MetricsChart';
import { getMetrics } from '../api/evaluate';
import { formatPercent, formatDateTime } from '../utils/format';
import type { EvaluationData } from '../types';

const { Title, Text } = Typography;

/**
 * 评估数据页面
 * - 展示检索和 Agent 的评估指标
 * - 使用图表进行可视化展示
 */
export default function EvaluatePage() {
  // 评估数据
  const [data, setData] = useState<EvaluationData | null>(null);
  // 加载状态
  const [loading, setLoading] = useState(true);

  /** 加载评估数据 */
  const loadData = async () => {
    setLoading(true);
    try {
      const result = await getMetrics();
      setData(result);
    } catch (error) {
      message.error('加载评估数据失败，请检查后端服务是否启动');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  // 加载状态
  if (loading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '60vh' }}>
        <Spin size="large" />
      </div>
    );
  }

  // 无数据
  if (!data) {
    return (
      <div style={{ maxWidth: 800, margin: '0 auto' }}>
        <Title level={4} style={{ color: '#1b4332' }}>
          <BarChartOutlined /> 评估数据
        </Title>
        <Card bordered={false} style={{ borderRadius: 12, textAlign: 'center', padding: '60px 0' }}>
          <Empty description="暂无评估数据，请先完成评估流程" />
        </Card>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: 1000, margin: '0 auto' }}>
      {/* 页面标题 */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <div>
          <Title level={4} style={{ color: '#1b4332', margin: 0 }}>
            <BarChartOutlined /> 评估数据
          </Title>
          <Text type="secondary" style={{ fontSize: 13 }}>
            系统检索与 Agent 性能的综合评估指标
            {data.lastUpdated && (
              <span style={{ marginLeft: 12 }}>
                <ClockCircleOutlined /> 更新于 {formatDateTime(data.lastUpdated)}
              </span>
            )}
          </Text>
        </div>
        <Space>
          <Tag
            color={
              data.agent.taskCompletionRate >= 0.8 ? 'green'
              : data.agent.taskCompletionRate >= 0.6 ? 'orange'
              : 'red'
            }
          >
            {data.agent.taskCompletionRate >= 0.8 ? '🟢 表现良好'
              : data.agent.taskCompletionRate >= 0.6 ? '🟡 有待提升'
              : '🔴 需要优化'}
          </Tag>
        </Space>
      </div>

      {/* 可视化图表 */}
      <MetricsChart data={data} />

      {/* 详细数据表格 */}
      <Row gutter={[16, 16]} style={{ marginTop: 24 }}>
        {/* 检索评估详情 */}
        <Col xs={24} lg={12}>
          <Card
            title="📋 检索指标详情"
            bordered={false}
            size="small"
            style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}
          >
            <Descriptions column={1} size="small">
              <Descriptions.Item label="召回率 (Recall)">
                <Space>
                  <Text strong style={{ color: '#2d6a4f' }}>
                    {formatPercent(data.retrieval.recall)}
                  </Text>
                  <Tag color="green">越高越好</Tag>
                </Space>
              </Descriptions.Item>
              <Descriptions.Item label="精确率 (Precision)">
                <Space>
                  <Text strong style={{ color: '#2d6a4f' }}>
                    {formatPercent(data.retrieval.precision)}
                  </Text>
                  <Tag color="green">越高越好</Tag>
                </Space>
              </Descriptions.Item>
              <Descriptions.Item label="F1 分数">
                <Text strong style={{ color: '#b08d57' }}>
                  {formatPercent(data.retrieval.f1Score)}
                </Text>
              </Descriptions.Item>
              <Descriptions.Item label="平均倒数排名 (MRR)">
                <Text strong style={{ color: '#b08d57' }}>
                  {formatPercent(data.retrieval.mrr)}
                </Text>
              </Descriptions.Item>
              <Descriptions.Item label="Top-K 准确率">
                <Space wrap>
                  {data.retrieval.topKAccuracy.map((acc, i) => (
                    <Tag key={i} color="#2d6a4f">
                      Top-{i + 1}: {formatPercent(acc)}
                    </Tag>
                  ))}
                </Space>
              </Descriptions.Item>
            </Descriptions>
          </Card>
        </Col>

        {/* Agent 评估详情 */}
        <Col xs={24} lg={12}>
          <Card
            title="🤖 Agent 指标详情"
            bordered={false}
            size="small"
            style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}
          >
            <Descriptions column={1} size="small">
              <Descriptions.Item label="任务完成率">
                <Space>
                  <Text strong style={{ color: '#2d6a4f' }}>
                    {formatPercent(data.agent.taskCompletionRate)}
                  </Text>
                  <CheckCircleOutlined style={{ color: '#52b788' }} />
                </Space>
              </Descriptions.Item>
              <Descriptions.Item label="幻觉率">
                <Space>
                  <Text
                    strong
                    style={{ color: data.agent.hallucinationRate > 0.1 ? '#ff4d4f' : '#52b788' }}
                  >
                    {formatPercent(data.agent.hallucinationRate)}
                  </Text>
                  <WarningOutlined style={{ color: data.agent.hallucinationRate > 0.1 ? '#ff4d4f' : '#52b788' }} />
                  <Tag color={data.agent.hallucinationRate > 0.1 ? 'red' : 'green'}>
                    {data.agent.hallucinationRate > 0.1 ? '偏高' : '正常'}
                  </Tag>
                </Space>
              </Descriptions.Item>
              <Descriptions.Item label="平均响应时间">
                <Text strong style={{ color: '#b08d57' }}>
                  {data.agent.avgResponseTime.toFixed(1)} 秒
                </Text>
              </Descriptions.Item>
              <Descriptions.Item label="准确度评分">
                <Text strong style={{ color: '#2d6a4f' }}>
                  {formatPercent(data.agent.accuracyScore)}
                </Text>
              </Descriptions.Item>
              <Descriptions.Item label="用户满意度">
                <Text strong style={{ color: '#2d6a4f' }}>
                  {formatPercent(data.agent.userSatisfaction)}
                </Text>
              </Descriptions.Item>
            </Descriptions>
          </Card>
        </Col>
      </Row>
    </div>
  );
}
