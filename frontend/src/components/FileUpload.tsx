/**
 * 文件上传组件
 * 支持上传 PDF/TXT 格式的中医药文档到知识库
 * 带进度条和文件类型校验
 */
import { useState } from 'react';
import { Upload, Button, Typography, Progress, message, Alert } from 'antd';
import {
  InboxOutlined,
  FilePdfOutlined,
  FileTextOutlined,
  UploadOutlined,
  CheckCircleOutlined,
} from '@ant-design/icons';
import type { UploadFile, RcFile } from 'antd/es/upload';
import { formatFileSize } from '../utils/format';

const { Dragger } = Upload;
const { Text } = Typography;

/** 支持的文件类型 */
const ACCEPTED_TYPES = ['.pdf', '.txt'];
const MAX_SIZE = 50 * 1024 * 1024; // 50MB

interface FileUploadProps {
  onUpload: (file: File, onProgress?: (percent: number) => void) => Promise<any>;  // 上传回调
  onSuccess?: () => void;   // 上传成功回调（用于刷新列表）
}

/**
 * 文件上传组件
 * - 支持拖拽上传和点击上传
 * - 校验文件类型和大小
 * - 展示上传进度
 */
export default function FileUpload({ onUpload, onSuccess }: FileUploadProps) {
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [uploadedFile, setUploadedFile] = useState<string | null>(null);

  /** 上传前校验 */
  const beforeUpload = (file: RcFile): boolean => {
    // 检查文件类型
    const ext = '.' + file.name.split('.').pop()?.toLowerCase();
    if (!ACCEPTED_TYPES.includes(ext)) {
      message.error(`不支持的文件格式，仅支持 ${ACCEPTED_TYPES.join('、')}`);
      return false;
    }
    // 检查文件大小
    if (file.size > MAX_SIZE) {
      message.error('文件大小不能超过 50MB');
      return false;
    }
    return true;
  };

  /** 自定义上传逻辑 */
  const customRequest = async (options: any) => {
    const { file } = options;
    setUploading(true);
    setProgress(0);

    try {
      await onUpload(file, (percent: number) => {
        setProgress(percent);
      });
      setProgress(100);
      setUploadedFile(file.name);
      message.success(`${file.name} 上传成功`);
      onSuccess?.();
    } catch (error: any) {
      message.error(error?.message || '上传失败，请重试');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div>
      {/* 拖拽上传区域 */}
      <Dragger
        accept={ACCEPTED_TYPES.join(',')}
        beforeUpload={beforeUpload}
        customRequest={customRequest}
        showUploadList={false}
        disabled={uploading}
        style={{
          padding: '24px',
          borderRadius: 12,
          border: '2px dashed #d4a96a',
          background: '#fafaf7',
        }}
      >
        <p style={{ marginBottom: 8 }}>
          <InboxOutlined style={{ fontSize: 40, color: '#b08d57' }} />
        </p>
        <Text strong style={{ fontSize: 15, color: '#1b4332' }}>
          点击或拖拽文件到此区域上传
        </Text>
        <br />
        <Text type="secondary" style={{ fontSize: 13 }}>
          支持 PDF、TXT 格式，单文件最大 50MB
        </Text>
      </Dragger>

      {/* 上传进度 */}
      {uploading && (
        <div style={{ marginTop: 16 }}>
          <Text style={{ fontSize: 13, color: '#2d6a4f' }}>
            <UploadOutlined /> 正在上传并解析文档...
          </Text>
          <Progress
            percent={progress}
            strokeColor={{ from: '#2d6a4f', to: '#52b788' }}
            style={{ marginTop: 8 }}
          />
        </div>
      )}

      {/* 上传成功提示 */}
      {uploadedFile && !uploading && (
        <Alert
          type="success"
          showIcon
          icon={<CheckCircleOutlined />}
          message={
            <span>
              <FileTextOutlined /> <strong>{uploadedFile}</strong> 已成功导入知识库
            </span>
          }
          style={{ marginTop: 16, borderRadius: 8 }}
        />
      )}
    </div>
  );
}
