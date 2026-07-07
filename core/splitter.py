"""
文档切分模块
============
实现中医文档的语义切分与父块回溯（Child-Parent Chunk）策略。

设计思路：
- 先按较大粒度（父块）切分，保留上下文完整性
- 再将父块细分为更小的子块，提高检索精度
- 检索时先匹配子块，再回溯到父块获取完整上下文
- 特别处理中文文本的分段、标点等特殊逻辑
"""

# 导入日志记录器
import logging
# 导入正则表达式模块，用于中文文本处理
import re
# 导入数据类装饰器，用于定义数据结构
from dataclasses import dataclass, field
# 导入列表类型提示
from typing import List, Optional, Tuple

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


@dataclass
class Chunk:
    """
    文档块数据类
    ============
    表示一个切分后的文本块，包含内容和元数据。

    属性:
        text: 文本块的正文内容
        chunk_id: 块的唯一标识符
        parent_id: 父块ID（用于Child-Parent回溯）
        source_file: 来源文件名
        chunk_type: 块类型，'parent' 或 'child'
        metadata: 额外元数据字典
    """
    # 文本块的正文内容
    text: str
    # 块的唯一标识符，格式如 "filename_parent_0"
    chunk_id: str
    # 父块ID，子块通过此字段关联到父块；父块自身的parent_id为None
    parent_id: Optional[str] = None
    # 来源文件名，用于追踪内容出处
    source_file: str = ""
    # 块类型标识：'parent'表示父块，'child'表示子块
    chunk_type: str = "parent"
    # 额外的元数据信息，如段落号、标题等
    metadata: dict = field(default_factory=dict)


class TCMDocumentSplitter:
    """
    中医药文档切分器
    ================
    针对中医文献的特点设计，支持：
    1. 基于语义的段落切分（非简单按字符数切分）
    2. 父块-子块层级切分（Child-Parent策略）
    3. 中医特有的章节结构识别

    中医文献特点：
    - 常有"方剂组成→功效→主治→用法"等固定结构
    - 章节之间用"一、二、三"或"第一节"等标记
    - 方剂名、药材名需要保持完整，不能被切断
    """

    def __init__(
        self,
        # 父块的最大字符数，默认1500字符，保证一个完整的知识段落
        parent_chunk_size: int = 1500,
        # 子块的最大字符数，默认500字符，提高检索精度
        child_chunk_size: int = 500,
        # 相邻块之间的重叠字符数，避免关键信息在边界处被截断
        overlap: int = 100,
    ):
        # 保存父块大小配置
        self.parent_chunk_size = parent_chunk_size
        # 保存子块大小配置
        self.child_chunk_size = child_chunk_size
        # 保存重叠大小配置
        self.overlap = overlap

        # 定义中医文献的章节分隔正则模式
        # 匹配如"第一章"、"第一节"、"一、"、"1."等常见中文章节标记
        self.section_patterns = [
            # 匹配 "第X章"、"第X节" 格式
            r'第[一二三四五六七八九十百]+[章节篇]',
            # 匹配 "一、"、"二、" 等中文数字编号
            r'[一二三四五六七八九十]+、',
            # 匹配 "1."、"2.1" 等阿拉伯数字编号
            r'\d+[\.\、]\s*',
            # 匹配 "【功效】"、"【主治】" 等方括号标记
            r'【[^】]+】',
        ]

        # 将所有模式合并为一个正则表达式（用 | 表示"或"关系）
        self.combined_pattern = '|'.join(
            f'({p})' for p in self.section_patterns
        )

        # 记录初始化完成
        logger.info(
            f"📄 TCMDocumentSplitter 初始化完成: "
            f"父块={parent_chunk_size}, 子块={child_chunk_size}, 重叠={overlap}"
        )

    def split_document(
        self,
        text: str,
        source_file: str = "unknown"
    ) -> List[Chunk]:
        """
        将完整文档切分为父块和子块的层级结构
        ============================================

        流程：
        1. 先按语义边界切分为父块（较大粒度）
        2. 再将每个父块细分为子块（较小粒度）
        3. 子块通过 parent_id 关联到父块

        参数:
            text: 待切分的完整文档文本
            source_file: 来源文件名，用于标注出处

        返回:
            List[Chunk]: 包含父块和子块的列表
        """
        # 检查输入文本是否为空
        if not text or not text.strip():
            # 空文档直接返回空列表
            logger.warning(f"⚠️ 文档 {source_file} 为空，跳过切分")
            return []

        # ===== 第一步：按语义边界切分为父块 =====
        # 调用 _split_by_semantic 方法，获取父块列表
        parent_texts = self._split_by_semantic(text)
        # 记录切分出的父块数量
        logger.info(f"📝 文档 {source_file} 切分出 {len(parent_texts)} 个父块")

        # 存储所有块（父块+子块）的列表
        all_chunks: List[Chunk] = []
        # 父块计数器，用于生成唯一ID
        parent_idx = 0

        # ===== 第二步：遍历每个父块，生成父块Chunk和子块Chunk =====
        for parent_text in parent_texts:
            # 生成父块的唯一ID，格式如 "source_parent_0"
            parent_id = f"{source_file}_parent_{parent_idx}"

            # 创建父块 Chunk 对象
            parent_chunk = Chunk(
                text=parent_text.strip(),  # 去除首尾空白
                chunk_id=parent_id,  # 父块ID
                parent_id=None,  # 父块自身没有parent
                source_file=source_file,  # 来源文件
                chunk_type="parent",  # 标记为父块类型
            )
            # 将父块加入结果列表
            all_chunks.append(parent_chunk)

            # ===== 第三步：将父块细分为子块 =====
            child_texts = self._split_into_children(parent_text)
            # 遍历子块
            for child_idx, child_text in enumerate(child_texts):
                # 生成子块的唯一ID
                child_id = f"{source_file}_parent_{parent_idx}_child_{child_idx}"
                # 创建子块 Chunk 对象
                child_chunk = Chunk(
                    text=child_text.strip(),  # 去除首尾空白
                    chunk_id=child_id,  # 子块ID
                    parent_id=parent_id,  # 关联到父块ID（用于回溯）
                    source_file=source_file,  # 来源文件
                    chunk_type="child",  # 标记为子块类型
                )
                # 将子块加入结果列表
                all_chunks.append(child_chunk)

            # 父块计数器递增
            parent_idx += 1

        # 记录总块数（父块+子块）
        logger.info(f"📊 文档 {source_file} 共生成 {len(all_chunks)} 个块（含子块）")
        # 返回所有块
        return all_chunks

    def _split_by_semantic(self, text: str) -> List[str]:
        """
        按语义边界切分文本为多个父块
        ==================================
        优先在章节标题、段落边界处切分，保持语义完整性。
        如果单个段落超过父块大小限制，则进行二次切分。

        参数:
            text: 待切分的文本

        返回:
            List[str]: 切分后的文本块列表
        """
        # 首先按段落分割文本（中文以换行符分隔段落）
        # 使用正则匹配一个或多个连续的换行符作为段落分隔符
        paragraphs = re.split(r'\n\s*\n', text)
        # 去除空段落
        paragraphs = [p.strip() for p in paragraphs if p.strip()]

        # 存储最终父块的列表
        parents: List[str] = []
        # 当前正在累积的父块文本
        current_parent = ""

        # 遍历每个段落
        for para in paragraphs:
            # 检查当前段落是否为章节标题（通过正则匹配）
            is_section_header = bool(re.match(self.combined_pattern, para))

            # 判断加入当前段落后是否会超过父块大小限制
            if is_section_header and current_parent:
                # 遇到新章节标题，且当前父块已有内容
                # → 先将之前的内容保存为一个父块
                parents.append(current_parent)
                # 重置当前父块
                current_parent = para
            elif len(current_parent) + len(para) > self.parent_chunk_size and current_parent:
                # 超过父块大小限制，且当前父块已有内容
                # → 保存当前父块，开始新父块
                parents.append(current_parent)
                # 如果单个段落本身就超过限制，需要进行二次切分
                if len(para) > self.parent_chunk_size:
                    # 对超长段落进行按句子切分
                    sub_parts = self._split_long_paragraph(para)
                    # 将切分结果直接加入父块列表
                    parents.extend(sub_parts)
                    # 重置当前父块为空
                    current_parent = ""
                else:
                    # 正常段落作为新父块的开头
                    current_parent = para
            else:
                # 未超过限制，将段落追加到当前父块
                if current_parent:
                    # 如果当前父块已有内容，添加换行符分隔
                    current_parent += "\n\n" + para
                else:
                    # 当前父块为空，直接赋值
                    current_parent = para

        # 处理最后一个未保存的父块
        if current_parent:
            parents.append(current_parent)

        # 返回所有父块
        return parents

    def _split_long_paragraph(self, text: str) -> List[str]:
        """
        对超长段落进行二次切分
        =============================
        优先在句子边界处切分，保持句子完整性。
        中文句子以句号、问号、感叹号、分号结尾。

        参数:
            text: 超长段落文本

        返回:
            List[str]: 切分后的文本片段列表
        """
        # 使用正则按中文句子边界切分
        # (?<=[。？！；]) 是正向后顾断言，保留标点符号在前一句末尾
        sentences = re.split(r'(?<=[。？！；\n])', text)
        # 去除空句子
        sentences = [s for s in sentences if s.strip()]

        # 存储切分结果
        parts: List[str] = []
        # 当前正在累积的文本片段
        current_part = ""

        # 遍历每个句子
        for sent in sentences:
            # 判断加入当前句子后是否会超过限制
            if len(current_part) + len(sent) > self.parent_chunk_size and current_part:
                # 超过限制，保存当前片段
                parts.append(current_part)
                # 开始新片段
                current_part = sent
            else:
                # 未超过限制，追加句子
                current_part += sent

        # 处理最后一个未保存的片段
        if current_part:
            parts.append(current_part)

        # 返回切分结果
        return parts

    def _split_into_children(self, parent_text: str) -> List[str]:
        """
        将一个父块细分为多个子块
        =============================
        使用滑动窗口方式切分，窗口大小=child_chunk_size，步长=child_chunk_size-overlap。
        尽量在句子边界处切分，避免切断句子。

        参数:
            parent_text: 父块文本

        返回:
            List[str]: 子块文本列表
        """
        # 如果父块文本小于子块大小，无需切分，直接返回
        if len(parent_text) <= self.child_chunk_size:
            return [parent_text]

        # 存储子块列表
        children: List[str] = []
        # 滑动窗口的起始位置
        start = 0

        # 滑动窗口遍历
        while start < len(parent_text):
            # 计算窗口结束位置
            end = start + self.child_chunk_size

            # 如果未到文本末尾，尝试在句子边界处切分
            if end < len(parent_text):
                # 在窗口末尾附近寻找句子结束标点
                # 从end位置往前搜索最多50个字符，寻找句子边界
                boundary = self._find_sentence_boundary(
                    parent_text, start, end
                )
                # 如果找到了句子边界，使用边界位置替代end
                if boundary > start:
                    end = boundary

            # 提取当前窗口的文本作为子块
            child = parent_text[start:end].strip()
            # 如果子块非空，加入结果列表
            if child:
                children.append(child)

            # 滑动窗口前进：步长 = 子块大小 - 重叠大小
            # 这样相邻子块之间会有 overlap 个字符的重叠
            start = end - self.overlap

            # 安全检查：如果步长为0或负数，强制前进
            # 避免死循环
            if start <= (end - self.child_chunk_size + self.overlap):
                start = end

        # 返回所有子块
        return children

    def _find_sentence_boundary(
        self,
        text: str,
        start: int,
        end: int
    ) -> int:
        """
        在指定范围内寻找句子边界位置
        ==================================
        从end位置向前搜索，找到最近的中文句子结束标点。
        这样可以在自然断句处切分，而非硬切。

        参数:
            text: 完整文本
            start: 搜索起始位置
            end: 搜索结束位置（从该位置向前搜索）

        返回:
            int: 找到的句子边界位置，未找到则返回start（表示不切分）
        """
        # 定义中文句子结束标点
        sentence_endings = '。？！；\n'
        # 搜索范围：从end向前最多50个字符
        search_start = max(start, end - 50)

        # 从end位置向前搜索，寻找最近的句子结束标点
        for i in range(end, search_start, -1):
            # 检查当前字符是否为句子结束标点
            if i < len(text) and text[i] in sentence_endings:
                # 找到句子边界，返回该位置+1（包含标点）
                return i + 1

        # 未找到合适的句子边界，返回原始start
        return start
