/**
 * 知识库相关 API
 * 处理文档上传、文档列表查询、检索测试等接口
 */
import apiClient from './index';
import type { KnowledgeDoc, SearchResult } from '../types';

/**
 * 上传文档到知识库
 * 支持 PDF 和 TXT 格式的中医药文档
 * @param file - 要上传的文件
 * @param onProgress - 上传进度回调
 */
export const uploadDocument = (
  file: File,
  onProgress?: (percent: number) => void
): Promise<{ id: string; filename: string; status: string }> => {
  const formData = new FormData();
  formData.append('file', file);

  return apiClient.post('/knowledge/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (progressEvent) => {
      if (progressEvent.total) {
        const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
        onProgress?.(percent);
      }
    },
  });
};

/**
 * 获取已上传的文档列表
 * 返回所有已导入的知识库文档及其状态
 */
export const getDocumentList = (): Promise<KnowledgeDoc[]> => {
  return apiClient.get('/knowledge/list');
};

/**
 * 删除文档
 * @param docId - 要删除的文档 ID
 */
export const deleteDocument = (docId: string): Promise<{ success: boolean }> => {
  return apiClient.delete(`/knowledge/document/${docId}`);
};

/**
 * 检索测试
 * 输入 query 进行检索测试，返回匹配的文档片段
 * @param queryStr - 搜索查询
 * @param topK - 返回结果数量
 */
export const testSearch = (
  queryStr: string,
  topK: number = 5
): Promise<{ results: SearchResult[] }> => {
  return apiClient.get('/knowledge/search', {
    params: { query: queryStr, top_k: topK },
  });
};
