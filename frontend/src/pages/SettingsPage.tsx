/**
 * 系统设置页
 * 展示系统连接状态和配置信息
 * 包含：API 连接状态、知识库状态、Agent 状态
 */
import { useState, useEffect } from 'react';
import {
  Typography,
  Card,
  Row,
  Col,
  Tag,
  Space,
  Descriptions,
  Button,
  Spin,
  Alert,
  Divider,
} from 'antd';
import {
  SettingOutlined,
  ApiOutlined,
  DatabaseOutlined,
  RobotOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  ReloadOutlined,
  CloudServerOutlined,
} from '@ant-design/icons';
import { checkHealth } from '../api/chat';
import type { HealthStatus } from '../types';
import { formatDateTime } from '../utils/format';

const { Title, Text, Paragraph } = Typography;

/**
 * 系统设置页面
 * - 展示 API 连接状态
 * - 展示各组件运行状态
 * - 提供系统信息概览
 */
export default function SettingsPage() {
  // 健康状态
  const [health, setHealth] = useState<HealthStatus | null>(null);
  // 检查中状态
  const [checking, setChecking] = useState(false);

  /** 检查系统状态 */
  const handleCheckHealth = async () => {
    setChecking(true);
    try {
      const status = await checkHealth();
      setHealth(status);
    } catch (error) {
      setHealth({
        status: 'unhealthy',
        api: false,
        knowledgeBase: false,
        agents: false,
        timestamp: new Date().toISOString(),
      });
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    handleCheckHealth();
  }, []);

  /** 状态指示器 */
  const StatusIndicator = ({ ok, label }: { ok: boolean; label: string }) => (
    <Space>
      {ok ? (
        <CheckCircleOutlined style={{ color: '#52b788', fontSize: 16 }} />
      ) : (
        <CloseCircleOutlined style={{ color: '#ff4d4f', fontSize: 16 }} />
      )}
      <Text>{label}</Text>
      <Tag color={ok ? 'green' : 'red'} style={{ marginLeft: 8 }}>
        {ok ? '正常' : '异常'}
      </Tag>
    </Space>
  );

  return (
    <div style={{ maxWidth: 800, margin: '0 auto' }}>
      {/* 页面标题 */}
      <div style={{ marginBottom: 24 }}>
        <Title level={4} style={{ color: '#1b4332', margin: 0 }}>
          <SettingOutlined /> 系统设置
        </Title>
        <Text type="secondary" style={{ fontSize: 13 }}>
          查看系统运行状态和配置信息
        </Text>
      </div>

      {/* 连接状态概览 */}
      <Card
        title={
          <Space>
            <CloudServerOutlined style={{ color: '#2d6a4f' }} />
            <span>系统连接状态</span>
          </Space>
        }
        bordered={false}
        style={{ borderRadius: 12, marginBottom: 20, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}
        extra={
          <Button
            icon={<ReloadOutlined spin={checking} />}
            onClick={handleCheckHealth}
            loading={checking}
            size="small"
          >
            刷新状态
          </Button>
        }
      >
        {checking ? (
          <div style={{ textAlign: 'center', padding: 24 }}>
            <Spin />
            <div style={{ marginTop: 8 }}>
              <Text type="secondary">正在检查系统状态...</Text>
            </div>
          </div>
        ) : health ? (
          <Space direction="vertical" size={16} style={{ width: '100%' }}>
            {/* 整体状态 */}
            <Alert
              type={
                health.status === 'healthy' ? 'success'
                : health.status === 'degraded' ? 'warning'
                : 'error'
              }
              message={
                health.status === 'healthy' ? '✅ 系统运行正常'
                : health.status === 'degraded' ? '⚠️ 部分服务异常'
                : '❌ 系统不可用'
              }
              description={
                health.timestamp
                  ? `最后检查时间: ${formatDateTime(health.timestamp)}`
                  : undefined
              }
              showIcon
              style={{ borderRadius: 8 }}
            />

            {/* 各组件状态 */}
            <Row gutter={[16, 16]}>
              <Col xs={24} sm={8}>
                <Card
                  size="small"
                  style={{
                    borderRadius: 8,
                    border: `1px solid ${health.api ? '#52b788' : '#ff4d4f'}`,
                    textAlign: 'center',
                  }}
                >
                  <ApiOutlined style={{ fontSize: 24, color: health.api ? '#52b788' : '#ff4d4f', marginBottom: 8 }} />
                  <div>
                    <StatusIndicator ok={health.api} label="API 服务" />
                  </div>
                </Card>
              </Col>
              <Col xs={24} sm={8}>
                <Card
                  size="small"
                  style={{
                    borderRadius: 8,
                    border: `1px solid ${health.knowledgeBase ? '#52b788' : '#ff4d4f'}`,
                    textAlign: 'center',
                  }}
                >
                  <DatabaseOutlined style={{ fontSize: 24, color: health.knowledgeBase ? '#52b788' : '#ff4d4f', marginBottom: 8 }} />
                  <div>
                    <StatusIndicator ok={health.knowledgeBase} label="知识库" />
                  </div>
                </Card>
              </Col>
              <Col xs={24} sm={8}>
                <Card
                  size="small"
                  style={{
                    borderRadius: 8,
                    border: `1px solid ${health.agents ? '#52b788' : '#ff4d4f'}`,
                    textAlign: 'center',
                  }}
                >
                  <RobotOutlined style={{ fontSize: 24, color: health.agents ? '#52b788' : '#ff4d4f', marginBottom: 8 }} />
                  <div>
                    <StatusIndicator ok={health.agents} label="Agent 系统" />
                  </div>
                </Card>
              </Col>
            </Row>
          </Space>
        ) : (
          <Alert type="error" message="无法连接到后端服务" description="请检查后端服务是否启动" showIcon />
        )}
      </Card>

      {/* 系统信息 */}
      <Card
        title={
          <Space>
            <SettingOutlined style={{ color: '#b08d57' }} />
            <span>系统信息</span>
          </Space>
        }
        bordered={false}
        style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}
      >
        <Descriptions column={1} size="small" bordered>
          <Descriptions.Item label="系统名称">中医药知识智能分析平台</Descriptions.Item>
          <Descriptions.Item label="前端版本">1.0.0</Descriptions.Item>
          <Descriptions.Item label="技术栈">
            <Space wrap>
              <Tag color="blue">React 18</Tag>
              <Tag color="blue">TypeScript</Tag>
              <Tag color="purple">Ant Design 5</Tag>
              <Tag color="cyan">Vite</Tag>
            </Space>
          </Descriptions.Item>
          <Descriptions.Item label="后端 API">
            <Text code>http://localhost:8000/api</Text>
          </Descriptions.Item>
          <Descriptions.Item label="Agent 架构">
            <Space wrap>
              <Tag color="#2d6a4f">研究员</Tag>
              <Tag color="#b08d57">分析师</Tag>
              <Tag color="#52b788">撰写员</Tag>
              <Tag color="#d4a96a">核查员</Tag>
            </Space>
          </Descriptions.Item>
          <Descriptions.Item label="知识库">
            向量数据库（支持 PDF/TXT 文档导入）
          </Descriptions.Item>
          <Descriptions.Item label="API 文档">
            <Text code>POST /api/query</Text>
            <br />
            <Text code>POST /api/analyze</Text>
            <br />
            <Text code>POST /api/chat</Text>
          </Descriptions.Item>
        </Descriptions>
      </Card>
    </div>
  );
}
