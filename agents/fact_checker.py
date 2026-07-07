"""
事实核查Agent
=============
对报告撰写Agent的输出进行事实核查，包括：
- 幻觉检测（识别LLM编造的信息）
- 数值交叉验证
- 来源可信度评估
"""

# 导入日志记录器
import logging
# 导入类型提示
from typing import List, Dict, Optional, Any
# 导入正则表达式
import re

# 导入LangChain消息类型
from langchain_core.messages import SystemMessage, HumanMessage

# 导入Agent基类
from agents.base_agent import BaseAgent

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class FactCheckerAgent(BaseAgent):
    """
    事实核查Agent
    ==============
    职责：
    1. 幻觉检测：识别报告中可能由LLM编造的信息
    2. 数值交叉验证：检查数值数据的一致性
    3. 来源可信度评估：评估每个来源的可靠性
    4. 输出核查报告，标注问题点

    输入：报告内容和原始检索来源
    输出：核查报告（包含通过/警告/错误标记）
    """

    def __init__(self, tools: Optional[List] = None):
        # 调用父类初始化
        super().__init__(
            name="事实核查员",  # Agent名称
            role="输出内容事实核查与幻觉检测",  # 角色描述
            tools=tools,  # 可选的验证工具
            temperature=0.1,  # 极低温度：核查需要高度确定性
        )

        # 记录初始化完成
        logger.info("🔍 事实核查员Agent初始化完成")

    def get_system_prompt(self) -> str:
        """
        定义核查员Agent的系统提示词
        """
        return """你是一位严谨的事实核查专家，专注于中医药领域的内容审核。

## 你的职责
1. **幻觉检测**：识别报告中可能由AI编造、无来源支撑的信息
2. **数值验证**：检查数值数据（用量、比例、日期等）的一致性
3. **来源评估**：评估引用来源的可靠性和相关性
4. **逻辑检查**：检查推理链条是否存在逻辑漏洞

## 核查标准
### 幻觉检测
- 如果某个陈述在所有来源中都找不到支撑，标记为"❌ 疑似幻觉"
- 如果某个陈述与来源内容矛盾，标记为"❌ 与来源矛盾"
- 如果某个陈述有来源支撑但来源不够权威，标记为"⚠️ 来源可信度低"

### 数值验证
- 检查同一数值在不同位置是否一致
- 检查数值是否在合理范围内（如药材用量）
- 检查百分比数据是否加总合理

### 来源评估
- 来源是否明确（不能是模糊的"据研究表明"）
- 来源是否与陈述直接相关
- 来源是否为中医药领域的权威文献

## 输出格式
```
### 核查总结
- 总体评级: [高/中/低] 可信度
- 发现问题数: X 个
- 核查通过率: XX%

### 详细核查结果
#### ✅ 已验证的信息
- [信息1] — 来源: [xxx] ✓
- [信息2] — 来源: [xxx] ✓

#### ⚠️ 需要注意的信息
- [信息] — 问题: [描述问题]

#### ❌ 疑似幻觉/错误
- [信息] — 问题: [描述问题]，建议: [修改建议]

### 修改建议
[具体的修改建议列表]
```"""

    def run(self, query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        执行事实核查
        ===============

        参数:
            query: 原始分析主题
            context: 包含报告内容和原始来源

        返回:
            Dict: 核查结果
        """
        # 记录核查开始
        logger.info(f"🔍 核查员开始核查: {query[:50]}...")

        try:
            # 构建系统消息
            system_msg = SystemMessage(content=self.get_system_prompt())

            # 构建用户消息
            user_parts = [f"## 核查目标\n{query}"]

            # 添加待核查的报告
            if context and context.get("report_result"):
                report = context["report_result"]
                user_parts.append(f"\n## 待核查的报告\n{report.get('report', '无报告内容')}")

            # 添加原始来源信息（用于交叉验证）
            if context and context.get("research_result"):
                sources = context["research_result"].get("sources", [])
                if sources:
                    source_text = "\n".join([s.get("raw_text", "") for s in sources])
                    user_parts.append(f"\n## 原始参考来源\n{source_text}")

            # 添加研究员的原始摘要（用于交叉验证）
            if context and context.get("research_result"):
                research = context["research_result"]
                user_parts.append(f"\n## 研究员原始摘要\n{research.get('summary', '无')}")

            user_content = "\n".join(user_parts)
            user_msg = HumanMessage(content=user_content)

            # 构建消息列表
            messages = [system_msg, user_msg]

            # 调用LLM
            response = self.call_llm(messages, use_tools=False)

            # 提取核查结果
            check_content = response.content

            # 执行额外的规则化检查
            rule_check = self._rule_based_check(context)

            # 构建返回结果
            result = {
                "agent": self.name,
                "query": query,
                "check_report": check_content,  # LLM核查报告
                "rule_check": rule_check,  # 规则化检查结果
                "passed": rule_check["passed"],  # 是否通过
                "status": "completed",
            }

            # 记录完成
            logger.info(
                f"✅ 核查完成，通过状态: {result['passed']}"
            )

            return result

        except Exception as e:
            # 执行失败
            logger.error(f"❌ 核查员执行失败: {e}")
            return {
                "agent": self.name,
                "query": query,
                "check_report": f"核查失败: {str(e)}",
                "passed": False,
                "status": "error",
                "error": str(e),
            }

    def _rule_based_check(self, context: Optional[Dict]) -> Dict[str, Any]:
        """
        基于规则的额外检查
        =====================
        不依赖LLM的确定性检查，包括：
        - 报告是否为空
        - 是否包含来源标注
        - 来源数量是否充足

        参数:
            context: 上下文信息

        返回:
            Dict: 规则检查结果
        """
        # 初始化检查结果
        check_result = {
            "passed": True,  # 默认通过
            "warnings": [],  # 警告列表
            "errors": [],  # 错误列表
        }

        # 检查报告是否存在
        if context and context.get("report_result"):
            report = context["report_result"].get("report", "")

            # 检查报告是否为空
            if not report or len(report) < 50:
                # 报告太短，可能是生成失败
                check_result["errors"].append("报告内容过短，可能生成不完整")
                check_result["passed"] = False

            # 检查是否包含来源标注（通过关键词匹配）
            has_sources = any(
                keyword in report
                for keyword in ["来源", "出处", "参考", "引用", "典籍", "《"]
            )
            if not has_sources:
                # 没有来源标注
                check_result["warnings"].append("报告中未发现来源标注")

            # 检查是否包含"来源不足"等标记
            has_insufficient = any(
                keyword in report
                for keyword in ["来源不足", "存在争议", "需进一步验证", "未找到"]
            )
            if has_insufficient:
                # 有信息不足标记，记录警告但不判定失败
                check_result["warnings"].append("报告中标注了部分信息来源不足")

        else:
            # 没有报告内容
            check_result["errors"].append("未找到报告内容")
            check_result["passed"] = False

        # 返回规则检查结果
        return check_result
