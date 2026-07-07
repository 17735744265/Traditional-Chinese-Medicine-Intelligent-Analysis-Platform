/**
 * Markdown 处理工具
 * 提供 Markdown 文本的清洗、提取、转换等功能
 */

/**
 * 清洗 Markdown 文本
 * 移除多余的空白行、标准化格式
 */
export const cleanMarkdown = (text: string): string => {
  return text
    // 移除连续多个空行，保留最多两个
    .replace(/\n{3,}/g, '\n\n')
    // 移除行尾空白
    .replace(/[ \t]+$/gm, '')
    .trim();
};

/**
 * 从 Markdown 中提取所有标题
 * 用于生成报告目录
 */
export const extractHeadings = (
  markdown: string
): Array<{ level: number; text: string; id: string }> => {
  const headingRegex = /^(#{1,6})\s+(.+)$/gm;
  const headings: Array<{ level: number; text: string; id: string }> = [];
  let match;

  while ((match = headingRegex.exec(markdown)) !== null) {
    const level = match[1].length;
    const text = match[2].trim();
    // 生成锚点 ID
    const id = text
      .toLowerCase()
      .replace(/[^\w\u4e00-\u9fff]+/g, '-')
      .replace(/^-+|-+$/g, '');
    headings.push({ level, text, id });
  }

  return headings;
};

/**
 * 从 Markdown 中提取所有链接
 * 用于提取来源引用链接
 */
export const extractLinks = (
  markdown: string
): Array<{ text: string; url: string }> => {
  const linkRegex = /\[([^\]]+)\]\(([^)]+)\)/g;
  const links: Array<{ text: string; url: string }> = [];
  let match;

  while ((match = linkRegex.exec(markdown)) !== null) {
    links.push({ text: match[1], url: match[2] });
  }

  return links;
};

/**
 * 将 Markdown 中的引用标记转换为可点击的引用
 * 例如将 [1] 转换为带有来源信息的引用标记
 */
export const processCitations = (
  markdown: string,
  sources: Array<{ id: string; title: string }>
): string => {
  let processed = markdown;
  sources.forEach((source) => {
    const regex = new RegExp(`\\[${source.id}\\]`, 'g');
    processed = processed.replace(
      regex,
      `<span class="source-citation" data-source="${source.id}" title="${source.title}">[${source.id}] ${source.title}</span>`
    );
  });
  return processed;
};

/**
 * 估算 Markdown 文本的阅读时间
 * 按中文 300 字/分钟估算
 */
export const estimateReadingTime = (markdown: string): string => {
  // 移除 Markdown 标记，只计算文字
  const textOnly = markdown
    .replace(/[#*_`~\[\]()>|-]/g, '')
    .replace(/\n/g, '');
  const charCount = textOnly.replace(/\s/g, '').length;
  const minutes = Math.ceil(charCount / 300);

  if (minutes < 1) return '不到 1 分钟';
  return `约 ${minutes} 分钟`;
};
