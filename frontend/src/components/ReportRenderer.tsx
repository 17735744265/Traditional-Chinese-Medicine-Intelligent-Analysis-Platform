/**
 * 报告 Markdown 渲染组件
 * 负责渲染分析报告，包含目录、来源引用高亮、导出功能
 */
import { useState } from 'react';
import { Button, Typography, Space, Divider, Tooltip, message } from 'antd';
import {
  ExportOutlined,
  FileTextOutlined,
  ClockCircleOutlined,
  CopyOutlined,
} from '@ant-design/icons';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { SourceCitation as SourceCitationType } from '../types';
import { extractHeadings, estimateReadingTime } from '../utils/markdown';
import SourceCitation from './SourceCitation';

const { Title, Text } = Typography;

interface ReportRendererProps {
  report: string;                     // Markdown 格式的报告内容
  sources?: SourceCitationType[];     // 来源引用列表
  title?: string;                     // 报告标题
  generatedAt?: string;               // 生成时间
}

/**
 * 报告渲染组件
 * - 渲染 Markdown 报告
 * - 自动生成目录
 * - 来源引用高亮可点击
 * - 支持导出/复制
 */
export default function ReportRenderer({
  report,
  sources = [],
  title = '分析报告',
  generatedAt,
}: ReportRendererProps) {
  const [showToc, setShowToc] = useState(true);

  // 提取标题生成目录
  const headings = extractHeadings(report);
  const readingTime = estimateReadingTime(report);

  /** 复制报告内容 */
  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(report);
      message.success('报告已复制到剪贴板');
    } catch {
      message.error('复制失败，请手动选择复制');
    }
  };

  /** 导出为 HTML（可通过浏览器打印为 PDF） */
  const handleExportHTML = () => {
    const htmlContent = `
      <!DOCTYPE html>
      <html><head><meta charset="utf-8"><title>${title}</title>
      <style>body{font-family:sans-serif;max-width:800px;margin:40px auto;padding:20px;line-height:1.8;color:#2c3e2d;}
      h1{color:#1b4332;border-bottom:2px solid #b08d57;padding-bottom:8px;}
      h2,h3{color:#1b4332;}blockquote{border-left:4px solid #b08d57;background:#f8f5ef;padding:8px 16px;margin:16px 0;}
      table{border-collapse:collapse;width:100%;}th,td{border:1px solid #e8e4dc;padding:8px;}th{background:#1b4332;color:#fff;}
      code{background:#f0ede6;padding:2px 6px;border-radius:4px;}</style>
      </head><body>${document.querySelector('.report-content')?.innerHTML || ''}</body></html>`;
    const blob = new Blob([htmlContent], { type: 'text/html' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${title}.html`;
    a.click();
    URL.revokeObjectURL(url);
    message.info('已导出 HTML，可通过浏览器打印为 PDF');
  };

  return (
    <div style={{ maxWidth: 900, margin: '0 auto' }}>
      {/* 报告头部 */}
      <div
        style={{
          background: 'linear-gradient(135deg, #1b4332, #2d6a4f)',
          borderRadius: 12,
          padding: '24px 32px',
          color: '#fff',
          marginBottom: 24,
        }}
      >
        <Space direction="vertical" size={8} style={{ width: '100%' }}>
          <Title level={3} style={{ color: '#d4a96a', margin: 0 }}>
            <FileTextOutlined /> {title}
          </Title>
          {generatedAt && (
            <Text style={{ color: 'rgba(255,255,255,0.7)', fontSize: 13 }}>
              <ClockCircleOutlined /> 生成于 {generatedAt}
            </Text>
          )}
          <Text style={{ color: 'rgba(255,255,255,0.7)', fontSize: 13 }}>
            预计阅读时间：{readingTime}
          </Text>
          <Divider style={{ borderColor: 'rgba(255,255,255,0.2)', margin: '8px 0' }} />
          <Space>
            <Button
              size="small"
              icon={<CopyOutlined />}
              onClick={handleCopy}
              style={{ background: 'rgba(255,255,255,0.15)', color: '#fff', border: 'none' }}
            >
              复制
            </Button>
            <Button
              size="small"
              icon={<ExportOutlined />}
              onClick={handleExportHTML}
              style={{ background: 'rgba(255,255,255,0.15)', color: '#fff', border: 'none' }}
            >
              导出
            </Button>
            <Button
              size="small"
              onClick={() => setShowToc(!showToc)}
              style={{ background: 'rgba(255,255,255,0.15)', color: '#fff', border: 'none' }}
            >
              {showToc ? '隐藏目录' : '显示目录'}
            </Button>
          </Space>
        </Space>
      </div>

      {/* 目录区域 */}
      {showToc && headings.length > 0 && (
        <div
          style={{
            background: '#f8f5ef',
            border: '1px solid #e8e4dc',
            borderRadius: 8,
            padding: 16,
            marginBottom: 20,
          }}
        >
          <Text strong style={{ color: '#1b4332', display: 'block', marginBottom: 8 }}>
            📑 目录
          </Text>
          {headings.map((h, i) => (
            <div
              key={i}
              style={{
                paddingLeft: (h.level - 1) * 16,
                padding: '3px 0',
                fontSize: 13,
                cursor: 'pointer',
                color: '#2d6a4f',
              }}
              onClick={() => {
                const el = document.getElementById(h.id);
                el?.scrollIntoView({ behavior: 'smooth' });
              }}
            >
              {h.text}
            </div>
          ))}
        </div>
      )}

      {/* 报告正文 */}
      <div
        className="report-content markdown-body"
        style={{
          background: '#fff',
          borderRadius: 12,
          padding: '24px 32px',
          boxShadow: '0 2px 8px rgba(0,0,0,0.04)',
          border: '1px solid #e8e4dc',
        }}
      >
        <ReactMarkdown remarkPlugins={[remarkGfm]}>
          {report}
        </ReactMarkdown>
      </div>

      {/* 来源引用区域 */}
      {sources.length > 0 && (
        <div
          style={{
            marginTop: 24,
            background: '#f8f5ef',
            borderRadius: 12,
            padding: '16px 24px',
            border: '1px solid #e8e4dc',
          }}
        >
          <Title level={5} style={{ color: '#1b4332', marginBottom: 12 }}>
            📚 参考来源
          </Title>
          <Space direction="vertical" size={8} style={{ width: '100%' }}>
            {sources.map((source) => (
              <SourceCitation key={source.id} source={source} showDetail />
            ))}
          </Space>
        </div>
      )}
    </div>
  );
}
