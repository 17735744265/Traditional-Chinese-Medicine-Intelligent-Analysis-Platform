"""
数据分析师Agent
===============
负责分析中医药数据，包括：
- 药材配伍关系分析
- 方剂组成分析
- 临床数据整理
- 数据统计与可视化建议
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
from prompts.agent_prompts import ANALYST_PROMPT

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class DataAnalystAgent(BaseAgent):
    """
    数据分析师Agent
    ================
    职责：
    1. 分析药材之间的配伍关系（君臣佐使、十八反、十九畏等）
    2. 分析方剂的组成结构和配伍原理
    3. 整理临床数据和统计信息
    4. 提供数据驱动的分析结论

    输入：研究员的知识摘要 + 分析任务
    输出：结构化的分析报告
    """

    def __init__(self, tools: Optional[List] = None):
        # 调用父类初始化
        super().__init__(
            name="数据分析师",  # Agent名称
            role="中医药数据分析与统计",  # 角色描述
            tools=tools,  # 计算工具和查询工具
            temperature=0.3,  # 适度温度：平衡创造性和准确性
        )

        # 记录初始化完成
        logger.info("📊 数据分析师Agent初始化完成")

    def get_system_prompt(self, query: str = "") -> str:
        """
        使用PromptBuilder生成系统提示词（v2.0优化版）
        """
        builder = PromptBuilder(template=ANALYST_PROMPT)
        return builder.build(variables={"query": query})

    def run(self, query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        执行数据分析任务
        ===================

        参数:
            query: 分析任务描述
            context: 上下文信息，通常包含研究员的输出

        返回:
            Dict: 分析结果
        """
        # 记录任务开始
        logger.info(f"📊 分析师开始处理: {query[:50]}...")

        try:
            # 构建系统消息（使用PromptBuilder模板化渲染，注入query变量）
            system_msg = SystemMessage(content=self.get_system_prompt(query=query))

            # 构建用户消息，整合研究员的输出
            user_content = f"## 分析任务\n{query}"

            # 如果上下文中有研究员的输出，加入作为分析基础
            if context and context.get("research_result"):
                research_output = context["research_result"]
                user_content += f"\n\n## 研究员提供的知识摘要\n{research_output.get('summary', '无')}"
                # 添加来源信息
                if research_output.get("sources"):
                    user_content += "\n\n## 参考来源\n"
                    for src in research_output["sources"]:
                        user_content += f"- {src.get('raw_text', '')}\n"

            user_msg = HumanMessage(content=user_content)

            # 构建消息列表
            messages = [system_msg, user_msg]

            # 调用LLM
            response = self.call_llm(messages, use_tools=True)

            # 提取分析内容
            content = response.content

            # 构建返回结果
            result = {
                "agent": self.name,
                "query": query,
                "analysis": content,  # 分析报告内容
                "status": "completed",
            }

            # 记录完成
            logger.info("✅ 分析师完成任务")

            return result

        except Exception as e:
            # 执行失败
            logger.error(f"❌ 分析师执行失败: {e}")
            return {
                "agent": self.name,
                "query": query,
                "analysis": f"分析失败: {str(e)}",
                "status": "error",
                "error": str(e),
            }
