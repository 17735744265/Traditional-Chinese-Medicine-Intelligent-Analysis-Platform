/**
 * 对话相关 API
 * 处理单轮问答、多 Agent 分析、多轮对话等接口
 */
import apiClient from './index';
import type {
  QueryRequest,
  QueryResponse,
  AnalyzeRequest,
  AnalyzeResponse,
  ChatRequest,
  ChatResponse,
  HealthStatus,
} from '../types';

/**
 * 单轮问答
 * 直接提问，获取答案和来源引用
 */
export const query = (data: QueryRequest): Promise<QueryResponse> => {
  return apiClient.post('/query', data);
};

/**
 * 多 Agent 分析
 * 启动多 Agent 协作流程（研究员→分析师→撰写员→核查员）
 * 返回完整分析报告、Agent 执行步骤和来源
 */
export const analyze = (data: AnalyzeRequest): Promise<AnalyzeResponse> => {
  return apiClient.post('/analyze', data);
};

/**
 * 多轮对话
 * 维持上下文的对话接口，支持 session 管理
 */
export const chat = (data: ChatRequest): Promise<ChatResponse> => {
  return apiClient.post('/chat', data);
};

/**
 * 健康检查
 * 检查后端服务、知识库、Agent 的运行状态
 */
export const checkHealth = (): Promise<HealthStatus> => {
  return apiClient.get('/health');
};

/**
 * 流式分析（SSE）
 * 使用 Server-Sent Events 实现流式输出
 * 返回 EventSource 对象，由调用方管理生命周期
 */
export const analyzeStream = (
  question: string,
  onMessage: (data: any) => void,
  onError?: (error: Event) => void,
  onComplete?: () => void
): EventSource => {
  const encodedQuestion = encodeURIComponent(question);
  const eventSource = new EventSource(`/api/analyze/stream?question=${encodedQuestion}`);

  let alreadyFailed = false; // 防止业务错误事件触发二次 onerror → 重复 fallback

  // 监听 agent_step 事件（每个 Agent 状态变更）
  eventSource.addEventListener('agent_step', (event: MessageEvent) => {
    try {
      const data = JSON.parse(event.data);
      onMessage(data);
    } catch (e) {
      console.error('解析 agent_step 消息失败:', e);
    }
  });

  // 监听 content 事件（报告内容流式输出）
  eventSource.addEventListener('content', (event: MessageEvent) => {
    try {
      const data = JSON.parse(event.data);
      onMessage(data);
    } catch (e) {
      console.error('解析 content 消息失败:', e);
    }
  });

  // 监听 complete 事件（分析完成）
  eventSource.addEventListener('complete', (event: MessageEvent) => {
    try {
      const data = JSON.parse(event.data);
      onMessage(data);
    } catch (e) {
      console.error('解析 complete 消息失败:', e);
    }
    onComplete?.();
    eventSource.close();
  });

  // 监听 error 事件（后端业务错误）
  eventSource.addEventListener('error', (event: MessageEvent) => {
    alreadyFailed = true; // 标记为已知错误，阻止 onerror 二次触发 fallback
    if (event.data) {
      try {
        const data = JSON.parse(event.data);
        onMessage({ type: 'error', content: data.content || '分析失败' });
      } catch (e) {
        // 忽略
      }
    }
    eventSource.close();
  });

  // 连接级别的网络错误（SSE 意外断开），仅在非业务错误时触发 fallback
  eventSource.onerror = (event) => {
    if (!alreadyFailed) {
      console.error('SSE 连接错误:', event);
      onError?.(event);
    }
    eventSource.close();
  };

  return eventSource;
};

/**
 * 获取对话历史
 * 从后端获取指定会话的历史对话记录
 */
export const getChatHistory = (sessionId: string, limit: number = 50): Promise<{ messages: any[]; session_id: string }> => {
  return apiClient.get(`/chat/history?session_id=${sessionId}&limit=${limit}`);
};
