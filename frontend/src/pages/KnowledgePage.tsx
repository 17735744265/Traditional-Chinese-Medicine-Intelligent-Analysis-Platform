/**
 * 知识库管理页
 * 功能：
 * - 上传中医药文档（PDF/TXT）
 * - 查看已导入的文档列表
 * - 简单的检索测试
 */
import { useState, useEffect } from 'react';
import {
  Typography,
  Card,
  Table,
  Button,
  Input,
  Tag,
  Space,
  Row,
  Col,
  Empty,
  Spin,
  Popconfirm,
  message,
  Divider,
  List,
} from 'antd';
import {
  DatabaseOutlined,
  UploadOutlined,
  SearchOutlined,
  DeleteOutlined,
  ReloadOutlined,
  FileTextOutlined,
  CheckCircleOutlined,
  SyncOutlined,
  ExclamationCircleOutlined,
} from '@ant-design/icons';
import FileUpload from '../components/FileUpload';
import { getDocumentList, deleteDocument, uploadDocument, testSearch } from '../api/knowledge';
import { formatFileSize, formatDateTime } from '../utils/format';
import type { KnowledgeDoc, SearchResult } from '../types';

const { Title, Text, Paragraph } = Typography;
const { Search } = Input;

/** 文档状态对应的标签 */
const statusConfig: Record<string, { color: string; icon: React.ReactNode; text: string }> = {
  ready: { color: 'green', icon: <CheckCircleOutlined />, text: '就绪' },
  processing: { color: 'blue', icon: <SyncOutlined spin />, text: '处理中' },
  error: { color: 'red', icon: <ExclamationCircleOutlined />, text: '异常' },
};

/**
 * 知识库管理页面
 */
export default function KnowledgePage() {
  // 文档列表
  const [documents, setDocuments] = useState<KnowledgeDoc[]>([]);
  // 加载状态
  const [loading, setLoading] = useState(false);
  // 搜索测试相关状态
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [searching, setSearching] = useState(false);

  /** 加载文档列表 */
  const loadDocuments = async () => {
    setLoading(true);
    try {
      const data = await getDocumentList();
      setDocuments(data);
    } catch (error) {
      message.error('加载文档列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDocuments();
  }, []);

  /** 处理文档上传 */
  const handleUpload = async (file: File, onProgress?: (percent: number) => void) => {
    return uploadDocument(file, onProgress);
  };

  /** 上传成功后刷新列表 */
  const handleUploadSuccess = () => {
    loadDocuments();
  };

  /** 删除文档 */
  const handleDelete = async (docId: string) => {
    try {
      await deleteDocument(docId);
      message.success('文档已删除');
      loadDocuments();
    } catch (error) {
      message.error('删除失败');
    }
  };

  /** 执行检索测试 */
  const handleSearch = async (value: string) => {
    if (!value.trim()) return;
    setSearching(true);
    try {
      const data = await testSearch(value);
      setSearchResults(data.results);
    } catch (error) {
      message.error('检索测试失败');
    } finally {
      setSearching(false);
    }
  };

  // 文档列表表格列配置
  const columns = [
    {
      title: '文件名',
      dataIndex: 'filename',
      key: 'filename',
      render: (text: string) => (
        <Space>
          <FileTextOutlined style={{ color: '#2d6a4f' }} />
          <Text strong>{text}</Text>
        </Space>
      ),
    },
    {
      title: '类型',
      dataIndex: 'fileType',
      key: 'fileType',
      width: 80,
      render: (type: string) => (
        <Tag color={type === 'pdf' ? 'red' : 'blue'} style={{ textTransform: 'uppercase' }}>
          {type}
        </Tag>
      ),
    },
    {
      title: '大小',
      dataIndex: 'fileSize',
      key: 'fileSize',
      width: 100,
      render: (size: number) => formatFileSize(size),
    },
    {
      title: '分块数',
      dataIndex: 'chunkCount',
      key: 'chunkCount',
      width: 80,
      render: (count: number) => <Tag>{count} 块</Tag>,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (status: string) => {
        const config = statusConfig[status] || statusConfig.error;
        return (
          <Tag icon={config.icon} color={config.color}>
            {config.text}
          </Tag>
        );
      },
    },
    {
      title: '上传时间',
      dataIndex: 'uploadedAt',
      key: 'uploadedAt',
      width: 160,
      render: (time: string) => formatDateTime(time),
    },
    {
      title: '操作',
      key: 'action',
      width: 80,
      render: (_: any, record: KnowledgeDoc) => (
        <Popconfirm
          title="确认删除此文档？"
          onConfirm={() => handleDelete(record.id)}
          okText="确认"
          cancelText="取消"
        >
          <Button type="link" danger icon={<DeleteOutlined />} size="small">
            删除
          </Button>
        </Popconfirm>
      ),
    },
  ];

  return (
    <div style={{ maxWidth: 1000, margin: '0 auto' }}>
      {/* 页面标题 */}
      <div style={{ marginBottom: 24 }}>
        <Title level={4} style={{ color: '#1b4332', margin: 0 }}>
          <DatabaseOutlined /> 知识库管理
        </Title>
        <Text type="secondary" style={{ fontSize: 13 }}>
          管理中医药知识库文档，支持上传、查看和检索测试
        </Text>
      </div>

      <Row gutter={[20, 20]}>
        {/* 左侧：上传区域 + 文档列表 */}
        <Col xs={24} lg={16}>
          {/* 文件上传区域 */}
          <Card
            title={
              <Space>
                <UploadOutlined style={{ color: '#2d6a4f' }} />
                <span>上传文档</span>
              </Space>
            }
            bordered={false}
            style={{ borderRadius: 12, marginBottom: 20, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}
          >
            <FileUpload onUpload={handleUpload} onSuccess={handleUploadSuccess} />
          </Card>

          {/* 文档列表 */}
          <Card
            title={
              <Space>
                <FileTextOutlined style={{ color: '#2d6a4f' }} />
                <span>已导入文档</span>
                <Tag>{documents.length}</Tag>
              </Space>
            }
            bordered={false}
            style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}
            extra={
              <Button icon={<ReloadOutlined />} onClick={loadDocuments} size="small">
                刷新
              </Button>
            }
          >
            <Table
              columns={columns}
              dataSource={documents}
              rowKey="id"
              loading={loading}
              size="small"
              pagination={{ pageSize: 10, showSizeChanger: false }}
              locale={{ emptyText: <Empty description="暂无文档，请先上传" /> }}
            />
          </Card>
        </Col>

        {/* 右侧：检索测试 */}
        <Col xs={24} lg={8}>
          <Card
            title={
              <Space>
                <SearchOutlined style={{ color: '#b08d57' }} />
                <span>检索测试</span>
              </Space>
            }
            bordered={false}
            style={{
              borderRadius: 12,
              boxShadow: '0 2px 8px rgba(0,0,0,0.04)',
              position: 'sticky',
              top: 24,
            }}
          >
            <Search
              placeholder="输入查询内容进行检索测试"
              enterButton="检索"
              loading={searching}
              onSearch={handleSearch}
              style={{ marginBottom: 16 }}
            />

            {/* 检索结果 */}
            {searchResults.length > 0 ? (
              <List
                size="small"
                dataSource={searchResults}
                renderItem={(item, index) => (
                  <List.Item
                    style={{
                      display: 'block',
                      padding: '10px 0',
                      borderBottom: '1px solid #f0ede6',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                      <Tag color="#2d6a4f" style={{ marginRight: 0 }}>#{index + 1}</Tag>
                      <Tag style={{ marginRight: 0 }}>
                        相关度: {(item.score * 100).toFixed(1)}%
                      </Tag>
                    </div>
                    <Paragraph
                      ellipsis={{ rows: 3, expandable: true }}
                      style={{ fontSize: 13, margin: '6px 0 4px', color: '#2c3e2d' }}
                    >
                      {item.content}
                    </Paragraph>
                    <Text type="secondary" style={{ fontSize: 11 }}>
                      📄 {item.source}
                    </Text>
                  </List.Item>
                )}
              />
            ) : searching ? (
              <div style={{ textAlign: 'center', padding: 24 }}>
                <Spin />
                <div style={{ marginTop: 8 }}>
                  <Text type="secondary">检索中...</Text>
                </div>
              </div>
            ) : (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description="输入关键词测试检索效果"
              />
            )}
          </Card>
        </Col>
      </Row>
    </div>
  );
}
