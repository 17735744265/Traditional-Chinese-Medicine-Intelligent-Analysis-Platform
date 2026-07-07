"""
报告撰写Agent
=============
负责汇总研究员和分析师的输出，生成完整的结构化分析报告。
强制要求标注所有信息的来源出处。
"""

# 导入日志记录器
import logging
# 导入类型提示
from typing import List, Dict, Optional, Any

# 导入LangChain消息类型
from langchain_core.messages import SystemMessage, HumanMessage

# 导入Agent基类
from agents.base_agent import BaseAgent

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class ReportWriterAgent(BaseAgent):
    """
    报告撰写Agent
    ==============
    职责：
    1. 汇总研究员的知识摘要和分析师的分析报告
    2. 生成完整的结构化分析报告
    3. 强制标注所有信息的来源出处
    4. 确保报告的完整性和可读性

    输入：研究员和分析师的输出
    输出：完整的分析报告
    """

    def __init__(self):
        # 调用父类初始化
        super().__init__(
            name="报告撰稿人",  # Agent名称
            role="中医药分析报告撰写",  # 角色描述
            tools=None,  # 撰稿人不需要工具
            temperature=0.4,  # 稍高温度：需要一定的文字组织能力
        )

        # 记录初始化完成
        logger.info("✍️ 报告撰稿人Agent初始化完成")

    def get_system_prompt(self) -> str:
        """
        定义撰稿人Agent的系统提示词
        """
        return """你是一位专业的中医药分析报告撰写专家。

## 你的职责
将研究员和分析师的输出整合为一篇完整、专业、有据可查的分析报告。

## 核心原则
1. **来源必标注**：报告中的每一个事实性陈述都必须标注出处来源
2. **忠实于原始数据**：不得添加研究员和分析师未提供的信息
3. **结构清晰**：使用标准的报告格式，层次分明
4. **专业准确**：中医药术语使用准确，概念解释清晰

## 报告结构要求
```
# [报告标题]

## 摘要
[200字以内的核心要点总结]

## 一、背景概述
[相关背景知识介绍]

## 二、详细分析
### 2.1 [分析维度1]
[详细分析内容]（来源：xxx）

### 2.2 [分析维度2]
[详细分析内容]（来源：xxx）

## 三、关键发现
[列出3-5个核心发现]

## 四、来源与参考
[完整的信息来源列表]

## 五、可信度评估
[对报告中各部分信息的可信度进行说明]
```

## 重要约束
- 如果某个部分缺乏足够的来源支撑，必须明确标注"[来源不足，仅供参考]"
- 对于有争议或不确定的信息，标注"[存在争议]"或"[需进一步验证]"
- 严禁编造来源或虚构引用"""

    def run(self, query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        撰写分析报告
        ================

        参数:
            query: 原始分析主题
            context: 包含研究员和分析师的输出

        返回:
            Dict: 完整报告
        """
        # 记录任务开始
        logger.info(f"✍️ 撰稿人开始撰写报告: {query[:50]}...")

        try:
            # 构建系统消息
            system_msg = SystemMessage(content=self.get_system_prompt())

            # 构建用户消息，整合所有前序Agent的输出
            user_parts = [f"## 分析主题\n{query}"]

            # 添加研究员的输出
            if context and context.get("research_result"):
                research = context["research_result"]
                user_parts.append(f"\n## 研究员的知识摘要\n{research.get('summary', '无输出')}")

            # 添加分析师的输出
            if context and context.get("analysis_result"):
                analysis = context["analysis_result"]
                user_parts.append(f"\n## 分析师的分析报告\n{analysis.get('analysis', '无输出')}")

            # 如果没有前序输出，提示撰稿人直接基于问题回答
            if len(user_parts) == 1:
                user_parts.append("\n## 注意\n研究员和分析师未提供输出，请基于自身知识回答，并标注'未检索到知识库来源'")

            user_content = "\n".join(user_parts)
            user_msg = HumanMessage(content=user_content)

            # 构建消息列表
            messages = [system_msg, user_msg]

            # 调用LLM（不使用工具）
            response = self.call_llm(messages, use_tools=False)

            # 提取报告内容
            report_content = response.content

            # 构建返回结果
            result = {
                "agent": self.name,
                "query": query,
                "report": report_content,  # 完整报告
                "status": "completed",
            }

            # 记录完成
            logger.info("✅ 撰稿人完成报告撰写")

            return result

        except Exception as e:
            # 执行失败
            logger.error(f"❌ 撰稿人执行失败: {e}")
            return {
                "agent": self.name,
                "query": query,
                "report": f"报告撰写失败: {str(e)}",
                "status": "error",
                "error": str(e),
            }
