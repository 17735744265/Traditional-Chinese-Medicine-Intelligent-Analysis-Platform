/**
 * 聊天输入框组件
 * 提供用户输入区域，支持多行输入、快捷提交和模式切换
 */
import { useState, useRef, useEffect } from 'react';
import { Input, Button, Radio, Tooltip, Space } from 'antd';
import {
  SendOutlined,
  BulbOutlined,
  ExperimentOutlined,
} from '@ant-design/icons';

const { TextArea } = Input;

/** 分析模式 */
export type AnalysisMode = 'quick' | 'deep';

interface ChatInputProps {
  onSend: (message: string, mode: AnalysisMode) => void;  // 发送回调
  disabled?: boolean;         // 是否禁用（分析中时禁用）
  placeholder?: string;       // 占位提示文字
}

/**
 * 聊天输入框组件
 * - 支持多行文本输入
 * - 快捷键 Enter 发送，Shift+Enter 换行
 * - 提供"快速问答"和"深度分析"两种模式切换
 */
export default function ChatInput({ onSend, disabled = false, placeholder }: ChatInputProps) {
  const [inputValue, setInputValue] = useState('');
  const [mode, setMode] = useState<AnalysisMode>('deep');
  const textAreaRef = useRef<HTMLTextAreaElement>(null);

  // 自动聚焦
  useEffect(() => {
    textAreaRef.current?.focus();
  }, []);

  /** 发送消息 */
  const handleSend = () => {
    const trimmed = inputValue.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed, mode);
    setInputValue('');
  };

  /** 键盘事件处理 */
  const handleKeyDown = (e: React.KeyboardEvent) => {
    // Enter 发送，Shift+Enter 换行
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const defaultPlaceholder = mode === 'deep'
    ? '输入中医药相关问题，将启动多 Agent 深度分析...'
    : '输入问题，快速获取答案...';

  return (
    <div
      style={{
        background: '#fff',
        borderTop: '1px solid #e8e4dc',
        padding: '16px 24px',
      }}
    >
      {/* 模式切换 */}
      <div style={{ marginBottom: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Radio.Group
          value={mode}
          onChange={(e) => setMode(e.target.value)}
          size="small"
          disabled={disabled}
        >
          <Tooltip title="基于知识库快速检索回答">
            <Radio.Button value="quick">
              <BulbOutlined /> 快速问答
            </Radio.Button>
          </Tooltip>
          <Tooltip title="启动多 Agent 协作进行深度分析">
            <Radio.Button value="deep">
              <ExperimentOutlined /> 深度分析
            </Radio.Button>
          </Tooltip>
        </Radio.Group>

        <Space size={4}>
          <span style={{ fontSize: 12, color: '#999' }}>
            Enter 发送 / Shift+Enter 换行
          </span>
        </Space>
      </div>

      {/* 输入框 + 发送按钮 */}
      <div style={{ display: 'flex', gap: 10, alignItems: 'flex-end' }}>
        <TextArea
          ref={textAreaRef as any}
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder || defaultPlaceholder}
          autoSize={{ minRows: 2, maxRows: 6 }}
          disabled={disabled}
          style={{
            borderRadius: 8,
            fontSize: 14,
            resize: 'none',
          }}
        />
        <Button
          type="primary"
          icon={<SendOutlined />}
          onClick={handleSend}
          disabled={!inputValue.trim() || disabled}
          loading={disabled}
          style={{
            height: 40,
            borderRadius: 8,
            minWidth: 80,
          }}
        >
          {disabled ? '分析中' : '发送'}
        </Button>
      </div>
    </div>
  );
}
