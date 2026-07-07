/**
 * 评估相关 API
 * 获取检索评估指标和 Agent 评估指标
 */
import apiClient from './index';
import type { EvaluationData } from '../types';

/**
 * 获取评估指标数据
 * 包含检索指标（recall、precision、F1等）和 Agent 指标（任务完成率、幻觉率等）
 */
export const getMetrics = (): Promise<EvaluationData> => {
  return apiClient.get('/evaluate/metrics');
};

/**
 * 获取检索评估详情
 * 返回详细的检索测试结果数据
 */
export const getRetrievalDetails = (): Promise<{
  testCases: Array<{
    query: string;
    expected: string[];
    retrieved: string[];
    scores: Record<string, number>;
  }>;
}> => {
  return apiClient.get('/evaluate/retrieval-details');
};

/**
 * 获取 Agent 评估详情
 * 返回各 Agent 的详细评估数据
 */
export const getAgentDetails = (): Promise<{
  agents: Array<{
    name: string;
    type: string;
    metrics: Record<string, number>;
    recentTasks: Array<{
      task: string;
      completedAt: string;
      success: boolean;
    }>;
  }>;
}> => {
  return apiClient.get('/evaluate/agent-details');
};
