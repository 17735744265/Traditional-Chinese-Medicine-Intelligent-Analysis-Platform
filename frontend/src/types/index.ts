/**
 * 全局类型定义
 * 定义所有 TypeScript 接口和类型，确保前后端数据交互的类型安全
 */

// ==================== 消息与对话相关类型 ====================

/** 消息发送者角色 */
export type MessageRole = 'user' | 'assistant' | 'agent';

/** Agent 类型枚举 */
export type AgentType = 'researcher' | 'analyst' | 'writer' | 'reviewer';

/** Agent 执行状态 */
export type AgentStatus = 'pending' | 'running' | 'completed' | 'error';

/** 来源引用 */
export interface SourceCitation {
  id: string;          // 引用编号
  title: string;       // 文献/来源标题
  url?: string;        // 原文链接
  source: string;      // 来源名称
  snippet?: string;    // 摘要片段
  confidence?: number; // 置信度 0-1
}

/** Agent 执行步骤 */
export interface AgentStep {
  agent: AgentType;
  agentName: string;      // Agent 显示名称
  status: AgentStatus;
  content: string;        // 该 Agent 的输出内容
  startTime?: string;     // 开始时间
  endTime?: string;       // 结束时间
  duration?: number;      // 耗时(毫秒)
}

/** 对话消息 */
export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  timestamp: string;
  sources?: SourceCitation[];    // 来源引用
  agentSteps?: AgentStep[];      // Agent 执行步骤
  isStreaming?: boolean;         // 是否正在流式输出
}

/** 对话会话 */
export interface ChatSession {
  id: string;
  title: string;
  messages: ChatMessage[];
  createdAt: string;
  updatedAt: string;
}

// ==================== API 请求/响应类型 ====================

/** 单轮问答请求 */
export interface QueryRequest {
  question: string;
}

/** 单轮问答响应 */
export interface QueryResponse {
  answer: string;
  sources: SourceCitation[];
}

/** 多 Agent 分析请求 */
export interface AnalyzeRequest {
  question: string;
}

/** 多 Agent 分析响应 */
export interface AnalyzeResponse {
  report: string;              // Markdown 格式报告
  agent_steps: AgentStep[];    // 各 Agent 执行步骤
  sources: SourceCitation[];   // 来源引用
}

/** 多轮对话请求 */
export interface ChatRequest {
  session_id: string;
  message: string;
}

/** 多轮对话响应 */
export interface ChatResponse {
  reply: string;
  sources: SourceCitation[];
  session_id: string;
}

// ==================== 知识库相关类型 ====================

/** 知识库文档 */
export interface KnowledgeDoc {
  id: string;
  filename: string;        // 文件名
  fileType: string;        // 文件类型 (pdf/txt)
  fileSize: number;        // 文件大小(bytes)
  chunkCount: number;      // 分块数量
  status: 'processing' | 'ready' | 'error';
  uploadedAt: string;      // 上传时间
  errorMessage?: string;
}

/** 检索测试结果 */
export interface SearchResult {
  content: string;
  score: number;           // 相关性得分
  source: string;          // 来源文档
  metadata?: Record<string, any>;
}

// ==================== 评估相关类型 ====================

/** 检索评估指标 */
export interface RetrievalMetrics {
  recall: number;          // 召回率
  precision: number;       // 精确率
  f1Score: number;         // F1 分数
  mrr: number;             // 平均倒数排名
  topKAccuracy: number[];  // Top-K 准确率
}

/** Agent 评估指标 */
export interface AgentMetrics {
  taskCompletionRate: number;   // 任务完成率
  hallucinationRate: number;    // 幻觉率
  avgResponseTime: number;      // 平均响应时间(秒)
  accuracyScore: number;        // 准确度评分
  userSatisfaction: number;     // 用户满意度
}

/** 综合评估数据 */
export interface EvaluationData {
  retrieval: RetrievalMetrics;
  agent: AgentMetrics;
  lastUpdated: string;
}

// ==================== 系统状态类型 ====================

/** 健康检查结果 */
export interface HealthStatus {
  status: 'healthy' | 'degraded' | 'unhealthy';
  api: boolean;
  knowledgeBase: boolean;
  agents: boolean;
  timestamp: string;
}

// ==================== 报告持久化类型 ====================

/** 保存的分析报告（存储在 localStorage） */
export interface SavedReport {
  id: string;
  title: string;              // 分析主题（用户的问题）
  report: string;             // Markdown 格式报告内容
  sources: SourceCitation[];  // 来源引用
  agentSteps: AgentStep[];    // Agent 执行步骤
  createdAt: string;          // 创建时间
}
