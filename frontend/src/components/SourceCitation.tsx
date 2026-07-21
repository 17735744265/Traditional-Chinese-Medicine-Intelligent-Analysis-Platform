/**
 * 来源引用组件
 * 显示来源引用标签，点击弹出详情 Modal。
 * 所有来源均可点击查看，不依赖 URL 或 snippet 是否存在。
 */
import { useState } from 'react';
import { Typography, Tag, Tooltip, Modal, Descriptions, Empty } from 'antd';
import {
  LinkOutlined,
  BookOutlined,
  FileTextOutlined,
  InfoCircleOutlined,
} from '@ant-design/icons';
import type { SourceCitation as SourceCitationType } from '../types';

const { Text, Paragraph } = Typography;

interface SourceCitationProps {
  source: SourceCitationType;
  showDetail?: boolean;
}

/**
 * 来源引用组件
 * - 所有来源都可以点击（不再要求 url 或 snippet 非空）
 * - 有 URL 时：点击直接跳转原文（新标签页）
 * - 无 URL 时：点击弹出 Modal 显示来源的所有信息
 * - 显示引用编号、标题、来源、摘要和置信度
 */
export default function SourceCitation({ source, showDetail = false }: SourceCitationProps) {
  const [detailVisible, setDetailVisible] = useState(false);

  // 安全获取字段值
  const sourceId = source.id || '?';
  const sourceTitle = source.title || source.source || '未知来源';
  // 清理来源描述：去掉 "知识库 · " 前缀（如果有的话保留原始值）
  const sourceDesc = source.source || '';
  const hasUrl = !!source.url;
  const snippet = source.snippet || '';
  const confidence = source.confidence;

  /** 处理点击：有 URL 跳转，无 URL 弹窗 */
  const handleClick = () => {
    if (hasUrl) {
      window.open(source.url, '_blank', 'noopener,noreferrer');
    } else {
      setDetailVisible(true);
    }
  };

  return (
    <>
      <div
        onClick={handleClick}
        style={{
          display: 'flex',
          alignItems: showDetail ? 'flex-start' : 'center',
          gap: 8,
          padding: showDetail ? '10px 14px' : '4px 10px',
          background: 'linear-gradient(135deg, #f0ede6, #f8f5ef)',
          border: '1px solid #d4a96a30',
          borderRadius: showDetail ? 8 : 14,
          cursor: 'pointer',
          transition: 'all 0.2s',
        }}
        onMouseEnter={(e) => {
          (e.currentTarget as HTMLDivElement).style.background = '#d4a96a';
          (e.currentTarget as HTMLDivElement).style.color = '#fff';
          (e.currentTarget as HTMLDivElement).style.transform = 'translateY(-1px)';
        }}
        onMouseLeave={(e) => {
          (e.currentTarget as HTMLDivElement).style.background =
            'linear-gradient(135deg, #f0ede6, #f8f5ef)';
          (e.currentTarget as HTMLDivElement).style.color = 'inherit';
          (e.currentTarget as HTMLDivElement).style.transform = 'none';
        }}
      >
        {/* 引用编号 */}
        <Tag
          color="#b08d57"
          style={{
            margin: 0,
            borderRadius: '50%',
            width: 22,
            height: 22,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: 11,
            fontWeight: 600,
            flexShrink: 0,
          }}
        >
          {sourceId}
        </Tag>

        {/* 标题和来源 */}
        <div style={{ flex: 1, minWidth: 0 }}>
          <Text
            ellipsis
            style={{
              fontSize: showDetail ? 14 : 12,
              fontWeight: 500,
              color: showDetail ? '#1b4332' : '#b08d57',
              display: 'block',
            }}
          >
            <BookOutlined style={{ marginRight: 4 }} />
            {sourceTitle}
          </Text>
          {sourceDesc && (
            <Text type="secondary" style={{ fontSize: 11 }}>
              {sourceDesc}
              {confidence !== undefined && confidence !== null && (
                <span style={{ marginLeft: 8 }}>
                  置信度: {(confidence * 100).toFixed(0)}%
                </span>
              )}
            </Text>
          )}

          {/* 详细模式：直接显示摘要 */}
          {showDetail && snippet && (
            <Text
              type="secondary"
              style={{
                fontSize: 12,
                display: 'block',
                marginTop: 4,
                lineHeight: 1.5,
              }}
            >
              {snippet}
            </Text>
          )}
        </div>

        {/* 右侧图标 */}
        {hasUrl ? (
          <Tooltip title="点击跳转原文">
            <LinkOutlined style={{ color: '#b08d57', fontSize: 14, flexShrink: 0 }} />
          </Tooltip>
        ) : (
          <Tooltip title="点击查看来源详情">
            <InfoCircleOutlined style={{ color: '#b08d57', fontSize: 14, flexShrink: 0 }} />
          </Tooltip>
        )}
      </div>

      {/* 来源详情弹窗 */}
      <Modal
        title={
          <span>
            <BookOutlined style={{ marginRight: 8, color: '#b08d57' }} />
            来源详情
          </span>
        }
        open={detailVisible}
        onCancel={() => setDetailVisible(false)}
        footer={null}
        width={560}
      >
        <Descriptions column={1} size="small" style={{ marginBottom: 16 }}>
          <Descriptions.Item label="编号">{sourceId}</Descriptions.Item>
          <Descriptions.Item label="标题">{sourceTitle}</Descriptions.Item>
          {sourceDesc && (
            <Descriptions.Item label="来源">{sourceDesc}</Descriptions.Item>
          )}
          {confidence !== undefined && confidence !== null && (
            <Descriptions.Item label="置信度">
              <Tag
                color={
                  confidence >= 0.6 ? 'green' : confidence >= 0.4 ? 'orange' : 'red'
                }
              >
                {(confidence * 100).toFixed(0)}%
              </Tag>
            </Descriptions.Item>
          )}
        </Descriptions>

        {/* 摘要 / 相关内容 */}
        <div
          style={{
            background: '#f9f7f2',
            border: '1px solid #d4a96a30',
            borderRadius: 8,
            padding: '12px 16px',
          }}
        >
          <Text strong style={{ display: 'block', marginBottom: 8, color: '#1b4332' }}>
            <FileTextOutlined style={{ marginRight: 4 }} />
            相关内容：
          </Text>
          {snippet ? (
            <Paragraph
              style={{
                margin: 0,
                fontSize: 14,
                lineHeight: 1.8,
                color: '#333',
                whiteSpace: 'pre-wrap',
              }}
            >
              {snippet}
            </Paragraph>
          ) : (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description="暂无详细摘要"
              style={{ margin: '8px 0' }}
            />
          )}
        </div>

        {/* 外部链接按钮 */}
        {hasUrl && (
          <div style={{ marginTop: 16, textAlign: 'right' }}>
            <a href={source.url} target="_blank" rel="noopener noreferrer">
              在原文中查看 <LinkOutlined />
            </a>
          </div>
        )}
      </Modal>
    </>
  );
}
