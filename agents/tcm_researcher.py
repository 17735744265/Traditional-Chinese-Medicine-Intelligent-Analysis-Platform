"""
中医药研究员Agent
=================
负责检索和整理中医药知识，包括：
- 中医典籍内容检索
- 方剂知识查询
- 药材信息检索
- 输出结构化的知识摘要
"""

# 导入日志记录器
import logging
# 导入类型提示
from typing import List, Dict, Optional, Any

# 导入LangChain消息类型
from langchain_core.messages import SystemMessage, HumanMessage

# 导入Agent基类
from agents.base_agent import BaseAgent

# 导入优化版Prompt模块（v2.0：模板化 + 变量注入 + 防注入）
from prompts.prompt_builder import PromptBuilder
from prompts.agent_prompts import RESEARCHER_PROMPT

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class TCMResearcherAgent(BaseAgent):
    """
    中医药研究员Agent
    ==================
    职责：
    1. 根据用户问题，使用RAG工具检索中医知识库
    2. 从检索结果中提取关键信息
    3. 输出结构化的知识摘要（包含来源标注）

    输入：用户的中医药相关问题
    输出：结构化的知识摘要 + 引用来源
    """

    def __init__(self, tools: Optional[List] = None):
        # 调用父类初始化
        super().__init__(
            name="中医研究员",  # Agent名称
            role="中医药知识检索与整理",  # 角色描述
            tools=tools,  # RAG检索工具
            temperature=0.2,  # 较低温度：需要准确的知识回答
        )

        # 存储最近一次检索的来源信息
        self.last_sources: List[Dict] = []

        # 记录初始化完成
        logger.info("📚 中医药研究员Agent初始化完成")

    def get_system_prompt(self, query: str = "") -> str:
        """
        使用PromptBuilder生成系统提示词（v2.0优化版）
        ================================================
        改进点：
        - 使用模板化渲染，支持变量注入（query、few_shot等）
        - 自动防注入清洗，转义用户输入中的特殊标记
        - 版本管理：RESEARCHER_PROMPT带版本号，便于追踪和回滚
        """
        builder = PromptBuilder(template=RESEARCHER_PROMPT)
        return builder.build(variables={"query": query})

    def run(self, query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        执行研究任务
        ===============
        流程：
        1. 构建消息（系统提示 + 用户问题）
        2. 调用LLM进行知识检索和整理
        3. 提取来源信息
        4. 返回结构化结果

        参数:
            query: 用户的中医药问题
            context: 上下文（如Supervisor传递的额外信息）

        返回:
            Dict: 包含摘要内容和来源信息的结果字典
        """
        # 记录任务开始
        logger.info(f"📚 研究员开始处理问题: {query[:50]}...")

        try:
            # 构建系统消息（使用PromptBuilder模板化渲染，注入query变量）
            system_msg = SystemMessage(content=self.get_system_prompt(query=query))

            # 构建用户消息
            # 如果有上下文信息，将其附加到用户问题中
            if context:
                # 将上下文信息加入用户消息
                user_content = f"## 问题\n{query}\n\n## 背景信息\n{context.get('background', '')}"
            else:
                # 无上下文，直接使用原始问题
                user_content = query

            user_msg = HumanMessage(content=user_content)

            # 构建消息列表
            messages = [system_msg, user_msg]

            # 调用LLM（使用工具以支持RAG检索）
            response = self.call_llm(messages, use_tools=True)

            # 提取响应内容
            content = response.content

            # 尝试解析来源信息
            sources = self._extract_sources(content)
            # 保存来源信息
            self.last_sources = sources

            # 构建返回结果
            result = {
                "agent": self.name,  # Agent名称
                "query": query,  # 原始问题
                "summary": content,  # 知识摘要
                "sources": sources,  # 引用来源列表
                "status": "completed",  # 执行状态
            }

            # 记录完成
            logger.info(
                f"✅ 研究员完成任务，提取到 {len(sources)} 条来源信息"
            )

            # 返回结果
            return result

        except Exception as e:
            # 执行失败
            logger.error(f"❌ 研究员执行失败: {e}")
            # 返回错误结果
            return {
                "agent": self.name,
                "query": query,
                "summary": f"检索失败: {str(e)}",
                "sources": [],
                "status": "error",
                "error": str(e),
            }

    def _extract_sources(self, content: str) -> List[Dict]:
        """
        从LLM输出中提取来源信息
        ============================
        解析LLM输出中的来源标注，提取结构化的来源列表。

        参数:
            content: LLM输出的文本内容

        返回:
            List[Dict]: 来源信息列表
        """
        # 初始化来源列表
        sources = []

        # 按行解析，寻找来源标注
        # 常见格式："来源：xxx" 或 "（出处：xxx）" 或 "[文档名]"
        lines = content.split('\n')
        for line in lines:
            # 检查是否包含来源关键词
            if '来源' in line or '出处' in line or '引用' in line:
                # 提取来源信息
                source_text = line.strip()
                # 添加到来源列表
                sources.append({
                    "raw_text": source_text,  # 原始文本
                    "type": "inline_citation",  # 来源类型
                })

        # 如果没有从文本中提取到来源，返回空列表
        return sources
