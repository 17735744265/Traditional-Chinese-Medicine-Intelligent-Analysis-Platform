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

    def get_system_prompt(self) -> str:
        """
        定义分析师Agent的系统提示词
        """
        return """你是一位专业的中医药数据分析师，擅长从中医药知识中提取和分析数据。

## 你的职责
1. 分析药材配伍关系（君臣佐使、七情合和、十八反、十九畏等）
2. 分析方剂的组成结构、配伍原理和用量比例
3. 整理和统计临床数据
4. 发现数据中的规律和关联

## 分析方法
1. **配伍分析**：识别方剂中各药材的角色（君、臣、佐、使）
2. **关系分析**：分析药材之间的协同/拮抗关系
3. **统计归纳**：对药材频率、用量范围等进行统计
4. **比较分析**：对比不同方剂/疗法的异同

## 输出要求
1. **数据驱动**：结论必须基于检索到的数据，标注数据来源
2. **结构清晰**：使用表格、列表等形式呈现分析结果
3. **逻辑严谨**：分析过程要有清晰的推理链条
4. **实用导向**：分析结论要有实际应用价值

## 输出格式
```
### 分析概述
[简要描述分析目标和方法]

### 详细分析
#### 1. [分析维度1]
[分析内容和数据]

#### 2. [分析维度2]
[分析内容和数据]

### 关键发现
- 发现1
- 发现2

### 数据来源
1. [来源信息]
```"""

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
            # 构建系统消息
            system_msg = SystemMessage(content=self.get_system_prompt())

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
