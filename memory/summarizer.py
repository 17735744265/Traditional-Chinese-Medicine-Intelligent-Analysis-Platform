"""
摘要压缩模块
============
定期将多轮对话压缩为摘要，减少上下文长度。

设计思路：
- 每N轮对话触发一次摘要压缩
- 使用LLM将历史对话压缩为简短摘要
- 保留关键信息（主题、结论、重要决策）
- 压缩后的摘要替代原始对话记录
"""

# 导入日志记录器
import logging
# 导入类型提示
from typing import List, Dict, Optional

# 导入LangChain的ChatOpenAI
from langchain_openai import ChatOpenAI
# 导入LangChain消息类型
from langchain_core.messages import SystemMessage, HumanMessage

# 导入配置
from config.settings import settings

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class ConversationSummarizer:
    """
    对话摘要压缩器
    ================
    使用LLM将多轮对话压缩为简短摘要。

    触发条件：每SUMMARY_INTERVAL轮对话触发一次
    """

    def __init__(
        self,
        # 摘要触发间隔（对话轮数）
        summary_interval: Optional[int] = None,
    ):
        # 保存摘要间隔
        self.summary_interval = summary_interval or settings.SUMMARY_INTERVAL

        # LLM实例（延迟初始化）
        self._llm = None

        # 计数器：当前会话的对话轮数
        self._turn_counter = 0

        # 记录初始化
        logger.info(f"📝 摘要压缩器初始化，间隔: {self.summary_interval} 轮")

    def _get_llm(self) -> ChatOpenAI:
        """
        获取LLM实例
        """
        if self._llm is None:
            # 创建LLM实例
            self._llm = ChatOpenAI(
                api_key=settings.DEEPSEEK_API_KEY,
                base_url=settings.DEEPSEEK_BASE_URL,
                model_name=settings.DEEPSEEK_MODEL_NAME,
                temperature=0.3,  # 摘要需要较稳定的输出
                request_timeout=30,
            )
        return self._llm

    def should_summarize(self) -> bool:
        """
        判断是否需要触发摘要压缩
        ============================

        返回:
            bool: 是否应该压缩
        """
        # 当对话轮数达到间隔时触发
        should = self._turn_counter >= self.summary_interval
        if should:
            logger.info(f"📝 对话轮数({self._turn_counter})达到阈值，触发摘要压缩")
        return should

    def add_turn(self) -> None:
        """
        增加对话轮数计数
        """
        self._turn_counter += 1

    def reset_counter(self) -> None:
        """
        重置对话轮数计数器（摘要完成后调用）
        """
        self._turn_counter = 0

    def summarize(self, conversation: List[Dict]) -> str:
        """
        将对话历史压缩为摘要
        ========================

        参数:
            conversation: 对话历史列表，每条包含query和response

        返回:
            str: 压缩后的摘要文本
        """
        # 检查对话是否为空
        if not conversation:
            return ""

        # 如果对话轮数很少，无需压缩
        if len(conversation) <= 2:
            # 直接拼接返回
            parts = []
            for turn in conversation:
                parts.append(f"用户: {turn.get('query', '')}")
                parts.append(f"助手: {turn.get('response', '')}")
            return "\n".join(parts)

        try:
            # 获取LLM
            llm = self._get_llm()

            # 构建待压缩的对话文本
            dialogue_text = self._format_conversation(conversation)

            # 构建摘要提示词
            system_prompt = """你是一个对话摘要专家。请将以下多轮对话压缩为简洁的摘要。

要求：
1. 保留关键信息：讨论的主题、得出的结论、重要的知识点
2. 去除冗余：重复的内容、寒暄、无关紧要的细节
3. 保留中医专业术语和数据
4. 摘要长度控制在原文的30%以内
5. 使用第三人称描述

输出格式：
- 主题：[讨论的核心主题]
- 关键内容：[要点1]、[要点2]、[要点3]
- 结论：[如有明确结论则记录]"""

            user_prompt = f"请压缩以下对话：\n\n{dialogue_text}"

            # 调用LLM生成摘要
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
            response = llm.invoke(messages)

            # 提取摘要内容
            summary = response.content

            # 重置计数器
            self.reset_counter()

            # 记录摘要结果
            original_len = len(dialogue_text)
            summary_len = len(summary)
            compression_ratio = summary_len / original_len if original_len > 0 else 0
            logger.info(
                f"📝 摘要压缩完成: {original_len}字 → {summary_len}字 "
                f"(压缩率: {compression_ratio:.1%})"
            )

            return summary

        except Exception as e:
            # 摘要失败
            logger.error(f"❌ 摘要压缩失败: {e}")
            # 返回原始对话的简化版
            return self._simple_compress(conversation)

    def _format_conversation(self, conversation: List[Dict]) -> str:
        """
        格式化对话历史为文本
        """
        parts = []
        for i, turn in enumerate(conversation, 1):
            # 格式化每一轮对话
            parts.append(f"第{i}轮:")
            parts.append(f"  用户: {turn.get('query', '')}")
            # 截断过长的响应
            response = turn.get('response', '')
            if len(response) > 500:
                response = response[:500] + "..."
            parts.append(f"  助手: {response}")
            parts.append("")

        return "\n".join(parts)

    def _simple_compress(self, conversation: List[Dict]) -> str:
        """
        简单的非LLM压缩（LLM调用失败时的降级方案）
        """
        # 提取每轮的核心信息
        parts = []
        for turn in conversation:
            query = turn.get("query", "")
            response = turn.get("response", "")

            # 取问题的前100字和回答的前200字
            short_query = query[:100] + "..." if len(query) > 100 else query
            short_response = response[:200] + "..." if len(response) > 200 else response

            parts.append(f"Q: {short_query}\nA: {short_response}")

        return "\n---\n".join(parts)
