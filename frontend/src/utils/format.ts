/**
 * 格式化工具
 * 提供文件大小、时间、数字等格式化功能
 */
import dayjs from 'dayjs';
import relativeTime from 'dayjs/plugin/relativeTime';
import 'dayjs/locale/zh-cn';

// 配置 dayjs 中文支持
dayjs.extend(relativeTime);
dayjs.locale('zh-cn');

/**
 * 格式化文件大小
 * 自动转换为合适的单位 (B/KB/MB/GB)
 */
export const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  const k = 1024;
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  const size = (bytes / Math.pow(k, i)).toFixed(i === 0 ? 0 : 1);
  return `${size} ${units[i]}`;
};

/**
 * 格式化时间为相对时间
 * 如 "3分钟前"、"2小时前"
 */
export const formatRelativeTime = (dateStr: string): string => {
  return dayjs(dateStr).fromNow();
};

/**
 * 格式化时间为标准格式
 * 如 "2024-01-15 14:30"
 */
export const formatDateTime = (dateStr: string): string => {
  return dayjs(dateStr).format('YYYY-MM-DD HH:mm');
};

/**
 * 格式化耗时
 * 将毫秒数转换为可读的时间格式
 */
export const formatDuration = (ms: number): string => {
  if (ms < 1000) return `${ms}ms`;
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`;
  const minutes = Math.floor(ms / 60000);
  const seconds = Math.round((ms % 60000) / 1000);
  return `${minutes}m ${seconds}s`;
};

/**
 * 格式化百分比
 */
export const formatPercent = (value: number, decimals: number = 1): string => {
  return `${(value * 100).toFixed(decimals)}%`;
};

/**
 * 格式化数字，添加千位分隔符
 */
export const formatNumber = (num: number): string => {
  return num.toLocaleString('zh-CN');
};

/**
 * 截断文本
 * 超过指定长度时截断并添加省略号
 */
export const truncateText = (text: string, maxLength: number): string => {
  if (text.length <= maxLength) return text;
  return text.slice(0, maxLength) + '...';
};

/**
 * 生成唯一 ID
 */
export const generateId = (): string => {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
};
