/**
 * 来源引用组件
 * 显示来源引用信息，支持点击跳转到原文
 */
import { Typography, Tag, Tooltip } from 'antd';
import { LinkOutlined, BookOutlined } from '@ant-design/icons';
import type { SourceCitation as SourceCitationType } from '../types';

const { Text } = Typography;

interface SourceCitationProps {
  source: SourceCitationType;  // 来源引用数据
  showDetail?: boolean;        // 是否显示详细信息（摘要等）
}

/**
 * 来源引用组件
 * - 显示引用编号、标题、来源
 * - 可点击跳转到原文
 * - 可选显示摘要和置信度
 */
export default function SourceCitation({ source, showDetail = false }: SourceCitationProps) {
  /** 处理点击跳转 */
  const handleClick = () => {
    if (source.url) {
      window.open(source.url, '_blank', 'noopener,noreferrer');
    }
  };

  return (
    <div
      onClick={handleClick}
      style={{
        display: 'flex',
        alignItems: showDetail ? 'flex-start' : 'center',
        gap: 8,
        padding: showDetail ? '10px 14px' : '4px 10px',
        background: source.url ? 'linear-gradient(135deg, #f0ede6, #f8f5ef)' : '#f0ede6',
        border: '1px solid #d4a96a30',
        borderRadius: showDetail ? 8 : 14,
        cursor: source.url ? 'pointer' : 'default',
        transition: 'all 0.2s',
      }}
      onMouseEnter={(e) => {
        if (source.url) {
          (e.currentTarget as HTMLDivElement).style.background = '#d4a96a';
          (e.currentTarget as HTMLDivElement).style.color = '#fff';
          (e.currentTarget as HTMLDivElement).style.transform = 'translateY(-1px)';
        }
      }}
      onMouseLeave={(e) => {
        (e.currentTarget as HTMLDivElement).style.background = 'linear-gradient(135deg, #f0ede6, #f8f5ef)';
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
        {source.id}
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
          {source.title}
        </Text>
        <Text
          type="secondary"
          style={{ fontSize: 11 }}
        >
          {source.source}
          {source.confidence !== undefined && (
            <span style={{ marginLeft: 8 }}>
              置信度: {(source.confidence * 100).toFixed(0)}%
            </span>
          )}
        </Text>

        {/* 详细模式：显示摘要 */}
        {showDetail && source.snippet && (
          <Text
            type="secondary"
            style={{
              fontSize: 12,
              display: 'block',
              marginTop: 4,
              lineHeight: 1.5,
            }}
          >
            {source.snippet}
          </Text>
        )}
      </div>

      {/* 外链图标 */}
      {source.url && (
        <Tooltip title="点击跳转原文">
          <LinkOutlined style={{ color: '#b08d57', fontSize: 14, flexShrink: 0 }} />
        </Tooltip>
      )}
    </div>
  );
}
