/**
 * 对话主页面 - 应用核心页面
 * 类似 ChatGPT 的对话界面，支持：
 * - 单轮快速问答
 * - 多轮上下文对话
 * - 多 Agent 深度分析模式
 * - 流式输出展示
 * - Agent 执行过程可视化
 * - 对话历史持久化（localStorage）
 * - 分析报告自动保存到报告页
 */
import { useState, useRef, useEffect, useCallback } from 'react';
import { Typography, Empty, Spin, message, FloatButton } from 'antd';
import {
  BulbOutlined,
  ClearOutlined,
} from '@ant-design/icons';
import ChatInput, { AnalysisMode } from '../components/ChatInput';
import MessageBubble from '../components/MessageBubble';
import { analyze, chat, analyzeStream, getChatHistory } from '../api/chat';
import { generateId } from '../utils/format';
import type { ChatMessage, AgentStep, SavedReport } from '../types';

const { Title, Text } = Typography;

/** 预置的快捷问题示例 */
const EXAMPLE_QUESTIONS = [
  '分析黄芪的药理作用与临床应用',
  '比较经方与时方在治疗感冒方面的异同',
  '探讨针灸治疗失眠的循证依据',
  '分析六味地黄丸的组方原理和现代研究进展',
];

// ===== localStorage Key 常量 =====
const STORAGE_KEY_MESSAGES = 'tcm_chat_messages';
const STORAGE_KEY_SESSION_ID = 'tcm_session_id';
const STORAGE_KEY_REPORTS = 'tcm_reports';

/**
 * 从 localStorage 加载对话历史
 */
function loadMessages(): ChatMessage[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY_MESSAGES);
    if (raw) {
      const parsed = JSON.parse(raw) as ChatMessage[];
      // 过滤掉仍在流式输出的消息（上次中断的残留）
      return parsed.filter(m => !m.isStreaming);
    }
  } catch (e) {
    console.warn('加载对话历史失败:', e);
  }
  return [];
}

/**
 * 保存对话历史到 localStorage
 * 只保存已完成的（非流式）消息
 */
function saveMessages(messages: ChatMessage[]) {
  try {
    // 过滤掉流式中的消息，只保存完成的消息
    const completed = messages.filter(m => !m.isStreaming);
    localStorage.setItem(STORAGE_KEY_MESSAGES, JSON.stringify(completed));
  } catch (e) {
    console.warn('保存对话历史失败:', e);
  }
}

/**
 * 保存分析报告到 localStorage
 */
function saveReportToStorage(report: SavedReport) {
  try {
    const raw = localStorage.getItem(STORAGE_KEY_REPORTS);
    const reports: SavedReport[] = raw ? JSON.parse(raw) : [];
    // 添加到列表头部（最新的在前）
    reports.unshift(report);
    // 最多保留 50 份报告
    if (reports.length > 50) reports.length = 50;
    localStorage.setItem(STORAGE_KEY_REPORTS, JSON.stringify(reports));
  } catch (e) {
    console.warn('保存报告失败:', e);
  }
}

/**
 * 对话页面组件
 * 管理对话消息列表，处理用户输入和 API 调用
 */
export default function ChatPage() {
  // 对话消息列表 —— 从 localStorage 恢复
  const [messages, setMessages] = useState<ChatMessage[]>(() => loadMessages());
  // 当前会话 ID —— 从 localStorage 恢复
  const [sessionId, setSessionId] = useState<string>(
    () => localStorage.getItem(STORAGE_KEY_SESSION_ID) || generateId()
  );
  // 是否正在分析中
  const [loading, setLoading] = useState(false);
  // 消息列表滚动容器引用
  const messagesEndRef = useRef<HTMLDivElement>(null);

  /** 自动滚动到底部 */
  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  /**
   * 每次 messages 变化时自动保存到 localStorage
   * 使用 setTimeout 防抖，避免流式更新时频繁写入
   */
  useEffect(() => {
    const timer = setTimeout(() => {
      saveMessages(messages);
    }, 500);
    return () => clearTimeout(timer);
  }, [messages]);

  /**
   * sessionId 变化时同步到 localStorage
   */
  useEffect(() => {
    localStorage.setItem(STORAGE_KEY_SESSION_ID, sessionId);
  }, [sessionId]);

  /**
   * 处理用户发送消息
   * 根据模式选择快速问答或深度分析
   */
  const handleSend = async (text: string, mode: AnalysisMode) => {
    // 添加用户消息
    const userMessage: ChatMessage = {
      id: generateId(),
      role: 'user',
      content: text,
      timestamp: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMessage]);
    setLoading(true);

    try {
      if (mode === 'quick') {
        // ========== 快速问答模式 ==========
        await handleQuickQuery(text);
      } else {
        // ========== 深度分析模式 ==========
        await handleDeepAnalysis(text);
      }
    } catch (error: any) {
      message.error(error?.message || '分析失败，请重试');
      // 添加错误消息
      const errorMessage: ChatMessage = {
        id: generateId(),
        role: 'assistant',
        content: '抱歉，分析过程中遇到了问题。请检查网络连接或稍后重试。',
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setLoading(false);
    }
  };

  /**
   * 快速问答模式
   * 调用 /api/chat 接口进行多轮对话
   */
  const handleQuickQuery = async (text: string) => {
    const response = await chat({
      session_id: sessionId,
      message: text,
    });

    const assistantMessage: ChatMessage = {
      id: generateId(),
      role: 'assistant',
      content: response.reply,
      timestamp: new Date().toISOString(),
      sources: response.sources,
    };
    setMessages((prev) => [...prev, assistantMessage]);
    // 更新 session ID
    if (response.session_id) {
      setSessionId(response.session_id);
    }
  };

  /**
   * 深度分析模式
   * 启动多 Agent 协作流程，先尝试 SSE 流式，降级为普通请求
   * 分析完成后自动保存报告到 localStorage
   */
  const handleDeepAnalysis = async (text: string) => {
    // 先添加一个 agent 消息占位
    const agentMessageId = generateId();
    const agentMessage: ChatMessage = {
      id: agentMessageId,
      role: 'agent',
      content: '',
      timestamp: new Date().toISOString(),
      agentSteps: [
        { agent: 'researcher', agentName: '研究员', status: 'running', content: '' },
        { agent: 'analyst', agentName: '分析师', status: 'pending', content: '' },
        { agent: 'writer', agentName: '撰写员', status: 'pending', content: '' },
        { agent: 'reviewer', agentName: '核查员', status: 'pending', content: '' },
      ],
      isStreaming: true,
    };
    setMessages((prev) => [...prev, agentMessage]);

    // 保存报告的辅助函数（避免重复代码）
    const persistReport = (reportText: string, reportSources: any[], reportSteps: AgentStep[]) => {
      if (reportText) {
        const savedReport: SavedReport = {
          id: generateId(),
          title: text, // 用户的问题作为报告标题
          report: reportText,
          sources: reportSources || [],
          agentSteps: reportSteps || [],
          createdAt: new Date().toISOString(),
        };
        saveReportToStorage(savedReport);
        message.success('分析报告已保存到「分析报告」页面');
      }
    };

    try {
      // 尝试 SSE 流式输出
      let settled = false; // 防止超时与回调互相冲突
      let timeoutId: ReturnType<typeof setTimeout> | null = null;

      const cleanup = () => {
        if (timeoutId !== null) {
          clearTimeout(timeoutId);
          timeoutId = null;
        }
      };

      await new Promise<void>((resolve, reject) => {
        const safeResolve = () => { if (!settled) { settled = true; cleanup(); resolve(); } };
        const safeReject = (err: any) => { if (!settled) { settled = true; cleanup(); reject(err); } };

        const eventSource = analyzeStream(
          text,
          // onMessage: 处理每条 SSE 消息
          (data) => {
            setMessages((prev) =>
              prev.map((msg) => {
                if (msg.id !== agentMessageId) return msg;
                // 更新 Agent 步骤状态
                if (data.type === 'agent_step') {
                  const steps = [...(msg.agentSteps || [])];
                  const stepIndex = steps.findIndex((s) => s.agent === data.agent);
                  if (stepIndex >= 0) {
                    steps[stepIndex] = {
                      ...steps[stepIndex],
                      status: data.status,
                      content: data.content || steps[stepIndex].content,
                    };
                  }
                  return { ...msg, agentSteps: steps };
                }
                // 更新最终报告内容
                if (data.type === 'content') {
                  return { ...msg, content: msg.content + data.content };
                }
                // 完成信号 —— 同时保存报告
                if (data.type === 'complete') {
                  const finalReport = data.report || msg.content;
                  const finalSources = data.sources || msg.sources || [];
                  const finalSteps = data.agent_steps || msg.agentSteps || [];
                  // 自动保存报告到 localStorage
                  persistReport(finalReport, finalSources, finalSteps);
                  return {
                    ...msg,
                    content: finalReport,
                    sources: finalSources,
                    agentSteps: finalSteps,
                    isStreaming: false,
                  };
                }
                // 后端业务错误 —— 停止流式并显示错误
                if (data.type === 'error') {
                  return {
                    ...msg,
                    content: data.content || '分析失败，请重试',
                    isStreaming: false,
                  };
                }
                return msg;
              })
            );
          },
          // onError: SSE 失败时降级为普通请求
          async () => {
            try {
              const response = await analyze({ question: text });
              setMessages((prev) =>
                prev.map((msg) => {
                  if (msg.id !== agentMessageId) return msg;
                  return {
                    ...msg,
                    content: response.report,
                    sources: response.sources,
                    agentSteps: response.agent_steps,
                    isStreaming: false,
                  };
                })
              );
              // 降级方案也保存报告
              persistReport(response.report, response.sources, response.agent_steps);
              safeResolve();
            } catch (err) {
              safeReject(err);
            }
          },
          // onComplete: SSE 正常完成
          () => safeResolve()
        );

        // 超时保护（仅用于防止无限等待，正常完成/降级会自动清除）
        timeoutId = setTimeout(() => {
          eventSource.close();
          safeReject(new Error('分析超时，请重试'));
        }, 300000); // 5 分钟超时
      });
    } catch (error) {
      throw error;
    }
  };

  /** 清空对话 */
  const handleClear = () => {
    setMessages([]);
    const newSessionId = generateId();
    setSessionId(newSessionId);
    // 同步清空 localStorage
    localStorage.removeItem(STORAGE_KEY_MESSAGES);
    localStorage.setItem(STORAGE_KEY_SESSION_ID, newSessionId);
  };

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: 'calc(100vh - 48px)',
        maxWidth: 960,
        margin: '0 auto',
      }}
    >
      {/* 页面标题 */}
      <div style={{ padding: '16px 0', flexShrink: 0 }}>
        <Title level={4} style={{ color: '#1b4332', margin: 0 }}>
          🏥 中医药知识智能分析
        </Title>
        <Text type="secondary" style={{ fontSize: 13 }}>
          基于知识库的多 Agent 协作分析系统
        </Text>
      </div>

      {/* 消息列表区域 */}
      <div
        style={{
          flex: 1,
          overflow: 'auto',
          padding: '8px 0',
        }}
      >
        {messages.length === 0 ? (
          // 空状态：显示欢迎信息和建议问题
          <div
            style={{
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              height: '100%',
              gap: 24,
            }}
          >
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: 48, marginBottom: 16 }}>🌿</div>
              <Title level={4} style={{ color: '#1b4332' }}>
                欢迎使用中医药知识智能分析平台
              </Title>
              <Text type="secondary" style={{ fontSize: 14, display: 'block', maxWidth: 400 }}>
                输入您的问题，系统将调用多 Agent 协作进行深度分析。
                支持方剂分析、药理研究、经典解读等多个方向。
              </Text>
            </div>

            {/* 快捷问题按钮 */}
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center', maxWidth: 600 }}>
              {EXAMPLE_QUESTIONS.map((q, i) => (
                <div
                  key={i}
                  onClick={() => !loading && handleSend(q, 'deep')}
                  style={{
                    padding: '10px 16px',
                    background: '#f8f5ef',
                    border: '1px solid #e8e4dc',
                    borderRadius: 20,
                    cursor: loading ? 'not-allowed' : 'pointer',
                    fontSize: 13,
                    color: '#2d6a4f',
                    transition: 'all 0.2s',
                  }}
                  onMouseEnter={(e) => {
                    if (!loading) {
                      (e.currentTarget as HTMLDivElement).style.background = '#2d6a4f';
                      (e.currentTarget as HTMLDivElement).style.color = '#fff';
                    }
                  }}
                  onMouseLeave={(e) => {
                    (e.currentTarget as HTMLDivElement).style.background = '#f8f5ef';
                    (e.currentTarget as HTMLDivElement).style.color = '#2d6a4f';
                  }}
                >
                  <BulbOutlined style={{ marginRight: 4 }} />
                  {q}
                </div>
              ))}
            </div>
          </div>
        ) : (
          // 消息列表
          <div style={{ padding: '0 8px' }}>
            {messages.map((msg) => (
              <MessageBubble key={msg.id} message={msg} />
            ))}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* 输入框区域 */}
      <ChatInput onSend={handleSend} disabled={loading} />

      {/* 浮动按钮：清空对话 */}
      {messages.length > 0 && (
        <FloatButton
          icon={<ClearOutlined />}
          tooltip="清空对话"
          onClick={handleClear}
          style={{ right: 24, bottom: 100 }}
        />
      )}
    </div>
  );
}
