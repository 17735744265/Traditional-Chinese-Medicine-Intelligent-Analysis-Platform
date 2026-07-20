"""
报告生成技能 (ReportGenerationSkill)
======================================
封装报告撰写的完整流程：
1. 接收研究员知识摘要 + 分析师分析报告
2. 按标准报告模板整合
3. 自动添加来源标注和可信度分级
4. 支持修改模式（接收核查反馈后定向修改）

设计思路：
- 旧版: 撰稿人Agent直接在run()里拼接prompt调用LLM
- 新版: 报告生成逻辑拆到Skill中，Agent只负责调用和整合
  好处：换报告模板/加新章节不需要改Agent代码

输入:
    topic: str — 分析主题
    research_summary: str — 研究员的知识摘要
    analysis_report: str — 分析师的分析报告
    revision_feedback: Optional[str] — 核查反馈（修改模式时传入）

输出:
    report: str — 完整报告文本
    section_sources: Dict — 各章节来源映射（用于溯源）
    confidence_map: Dict — 各章节可信度评级
"""

import logging
from typing import Dict, Optional, Any

from langchain_core.messages import SystemMessage, HumanMessage

from skills.base_skill import BaseSkill
from prompts.agent_prompts import WRITER_PROMPT
from prompts.prompt_builder import PromptBuilder

logger = logging.getLogger(__name__)


class ReportGenerationSkill(BaseSkill):
    """
    报告生成技能

    报告生成流程:
    1. 构建prompt（使用PromptBuilder渲染模板）
    2. 拼接前序Agent的输出作为输入
    3. 调用LLM生成报告
    4. 解析报告结构（提取各章节来源和可信度）

    两种模式:
    - 首次撰写: 不传revision_feedback
    - 修改模式: 传入revision_feedback，LLM会针对性修改
    """

    name = "report_generation"

    def __init__(self, llm):
        """
        初始化报告生成技能

        参数:
            llm: ChatOpenAI实例 — 用于生成报告
        """
        super().__init__()
        self.llm = llm
        # 使用PromptBuilder渲染报告模板（v2.0版本）
        self.prompt_builder = PromptBuilder(
            template=WRITER_PROMPT,
            version="2.0",
        )

        logger.info("🔧 ReportGenerationSkill 初始化完成")

    def validate(self, **kwargs) -> Optional[str]:
        """
        输入校验

        检查:
        - topic不能为空
        - 至少要有research_summary或analysis_report之一
        """
        if not kwargs.get("topic"):
            return "topic不能为空"
        if not kwargs.get("research_summary") and not kwargs.get("analysis_report"):
            return "research_summary和analysis_report至少需要一个"
        return None

    def _execute(self, **kwargs) -> Dict:
        """
        核心报告生成逻辑

        参数:
            topic: str — 分析主题
            research_summary: str — 研究员知识摘要
            analysis_report: str — 分析师分析报告
            revision_feedback: Optional[str] — 核查反馈（修改模式）

        返回:
            Dict: report(报告文本) + section_sources + confidence_map
        """
        topic = kwargs.get("topic")
        research_summary = kwargs.get("research_summary", "无")
        analysis_report = kwargs.get("analysis_report", "无")
        revision_feedback = kwargs.get("revision_feedback", "")

        logger.info(f"✍️ 报告生成开始: topic='{topic[:30]}...'")

        # 第一步：用PromptBuilder渲染最终prompt
        # 将模板中的 {domain}、{revision_feedback}、{topic} 替换为实际值
        system_prompt = self.prompt_builder.build(
            variables={
                "domain": topic,
                "revision_feedback": (
                    f"## 核查反馈（必须逐条回应）\n{revision_feedback}"
                    if revision_feedback
                    else "无（首次撰写）"
                ),
                "topic": topic,
            }
        )

        # 第二步：构建用户消息（拼接前序输出）
        user_content = self._build_user_message(
            topic=topic,
            research_summary=research_summary,
            analysis_report=analysis_report,
        )

        # 第三步：调用LLM生成报告
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_content),
        ]

        response = self.llm.invoke(messages)
        report_content = response.content

        # 第四步：解析报告结构（提取来源和可信度信息）
        section_info = self._parse_report_structure(report_content)

        logger.info(
            f"✅ 报告生成完成: "
            f"{len(report_content)}字符, "
            f"{len(section_info.get('sections', []))}个章节"
        )

        return {
            "report": report_content,
            "section_sources": section_info.get("sources", {}),
            "confidence_map": section_info.get("confidence", {}),
            "char_count": len(report_content),
        }

    def _build_user_message(
        self,
        topic: str,
        research_summary: str,
        analysis_report: str,
    ) -> str:
        """
        构建用户消息（拼接前序Agent输出）

        为什么要单独抽出来：
        - 便于单元测试（可以mock这个方法）
        - 便于修改拼接逻辑（不影响主流程）
        """
        parts = [f"## 分析主题\n{topic}"]

        # 拼接研究员输出
        if research_summary and research_summary != "无":
            parts.append(f"\n## 研究员知识摘要\n{research_summary}")

        # 拼接分析师输出
        if analysis_report and analysis_report != "无":
            parts.append(f"\n## 分析师分析报告\n{analysis_report}")

        # 如果两者都没有，提示LLM标注来源不足
        if len(parts) == 1:
            parts.append(
                "\n## 注意\n"
                "研究员和分析师未提供输出，请标注'未检索到知识库来源'"
            )

        return "\n".join(parts)

    def _parse_report_structure(self, report: str) -> Dict:
        """
        解析报告结构（启发式解析）

        提取:
        - 各章节标题
        - 各章节的来源标注
        - 各章节的可信度标记（🟢/🟡/🔴）

        返回:
            Dict: {"sections": [...], "sources": {...}, "confidence": {...}}
        """
        sections = []
        sources = {}
        confidence = {}

        current_section = "摘要"
        for line in report.split('\n'):
            line = line.strip()

            # 检测章节标题（## 开头）
            if line.startswith('## '):
                current_section = line[3:].strip()
                sections.append(current_section)

            # 检测来源标注
            if '来源' in line or '文档' in line:
                sources[current_section] = line

            # 检测可信度标记
            for emoji, level in [('🟢', '高'), ('🟡', '中'), ('🔴', '低')]:
                if emoji in line:
                    confidence[current_section] = level
                    break

        return {
            "sections": sections,
            "sources": sources,
            "confidence": confidence,
        }
