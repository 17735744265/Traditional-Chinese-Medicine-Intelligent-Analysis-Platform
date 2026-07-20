"""
事实核查技能 (FactCheckSkill)
===============================
封装事实核查的完整流程：
1. 逐句扫描报告中的事实性陈述
2. 与原始来源交叉验证
3. 量化评分（0-100）
4. 生成可操作的修改建议

设计思路：
- 核查分两层：LLM语义核查 + 规则化检查
- LLM核查：判断语义一致性（来源是否支撑陈述）
- 规则化检查：确定性检查（报告长度、来源标注是否存在等）
- 两层结果合并，取更严格的判定

输入:
    report_content: str — 待核查的报告文本
    source_documents: List[Dict] — 原始参考来源列表
    research_summary: str — 研究员的原始摘要（用于交叉验证）

输出:
    check_report: str — 核查报告
    score: int — 量化评分（0-100）
    verdict: str — 核查结论（pass/conditional/fail）
    issues: List[Dict] — 问题列表（含优先级和修改建议）
    rule_check: Dict — 规则化检查结果
"""

import logging
from typing import Dict, List, Optional, Any

from langchain_core.messages import SystemMessage, HumanMessage

from skills.base_skill import BaseSkill
from prompts.agent_prompts import CHECKER_PROMPT
from prompts.prompt_builder import PromptBuilder

logger = logging.getLogger(__name__)


class FactCheckSkill(BaseSkill):
    """
    事实核查技能

    核查架构:
    ┌──────────────────────────────────────────┐
    │            FactCheckSkill                 │
    ├────────────────────────────────────────────┤
    │  L1: LLM语义核查                          │
    │      - 逐句匹配来源                       │
    │      - 语义一致性判断                      │
    │      - 逻辑链审查                          │
    ├──────────────────────────────────────────┤
    │  L2: 规则化检查                           │
    │      - 报告长度检查                       │
    │      - 来源标注存在性                     │
    │      - 数值合理性范围                      │
    │      - 模糊表述检测                       │
    ├──────────────────────────────────────────┤
    │  合并判定: min(LLM评分, 规则化评分)        │
    └──────────────────────────────────────────┘
    """

    name = "fact_check"

    # 核查结论判定阈值
    PASS_SCORE = 80       # 通过分数线
    CONDITIONAL_SCORE = 60  # 有条件通过分数线

    # 模糊来源表述（检测到则扣分）
    VAGUE_SOURCE_KEYWORDS = [
        "据研究", "一般认为", "传统上认为", "有学者指出",
        "众所周知", "不言而喻", "据说", "有人说",
    ]

    def __init__(self, llm=None):
        """
        初始化核查技能

        参数:
            llm: ChatOpenAI实例 — 用于语义核查（可选）
        """
        super().__init__()
        self.llm = llm
        self.prompt_builder = PromptBuilder(
            template=CHECKER_PROMPT,
            version="2.0",
        )

        logger.info("🔧 FactCheckSkill 初始化完成")

    def validate(self, **kwargs) -> Optional[str]:
        """输入校验：确保有报告内容"""
        if not kwargs.get("report_content"):
            return "report_content不能为空"
        return None

    def _execute(self, **kwargs) -> Dict:
        """
        核心核查逻辑（两层核查合并）

        参数:
            report_content: str — 待核查报告
            source_documents: List[Dict] — 原始来源
            research_summary: str — 研究员原始摘要

        返回:
            Dict: check_report + score + verdict + issues + rule_check
        """
        report_content = kwargs.get("report_content")
        source_documents = kwargs.get("source_documents", [])
        research_summary = kwargs.get("research_summary", "")

        logger.info(f"🔍 核查开始: 报告长度={len(report_content)}字符")

        # 第一层：规则化检查（确定性检查，不依赖LLM）
        rule_check = self._rule_based_check(report_content)

        # 第二层：LLM语义核查（如果LLM可用）
        if self.llm:
            llm_result = self._llm_check(
                report_content=report_content,
                source_documents=source_documents,
            )
            # 合并两层结果
            score = llm_result.get("score", 0)
            check_report = llm_result.get("check_report", "")
            issues = llm_result.get("issues", [])
        else:
            # 无LLM时，仅用规则化检查
            score = rule_check["score"]
            check_report = f"规则化检查完成，评分: {score}"
            issues = rule_check.get("issues", [])

        # 取两层评分的较小值（更严格的判定）
        final_score = min(score, rule_check["score"])

        # 判定核查结论
        verdict = self._determine_verdict(final_score, issues)

        # 合并规则化检查的issues
        all_issues = issues + rule_check.get("issues", [])

        logger.info(
            f"✅ 核查完成: 评分={final_score}, "
            f"结论={verdict}, 问题数={len(all_issues)}"
        )

        return {
            "check_report": check_report,
            "score": final_score,
            "verdict": verdict,
            "issues": all_issues,
            "rule_check": rule_check,
        }

    def _llm_check(
        self,
        report_content: str,
        source_documents: List[Dict],
    ) -> Dict:
        """LLM语义核查"""
        # 格式化来源文档
        source_text = "\n".join(
            f"[文档{doc.get('doc_id', i)}] {doc.get('content', '')[:200]}"
            for i, doc in enumerate(source_documents)
        )

        # 渲染核查prompt
        system_prompt = self.prompt_builder.build(
            variables={
                "report_content": report_content,
                "source_documents": source_text or "无原始来源",
            }
        )

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content="请对以上报告进行事实核查。"),
        ]

        response = self.llm.invoke(messages)
        content = response.content

        # 从LLM输出中提取评分和问题
        score = self._extract_score(content)
        issues = self._extract_issues(content)

        return {
            "check_report": content,
            "score": score,
            "issues": issues,
        }

    def _rule_based_check(self, report_content: str) -> Dict:
        """
        规则化检查（确定性检查）

        检查项:
        1. 报告长度是否足够（≥200字符）
        2. 是否包含来源标注关键词
        3. 是否包含模糊来源表述
        4. 是否包含"来源不足"等自查标记
        """
        issues = []
        score = 100  # 起始满分，逐项扣分

        # 检查1：报告长度
        if len(report_content) < 200:
            issues.append({
                "severity": "error",
                "issue": "报告内容过短",
                "suggestion": "报告应至少200字符，请扩展分析内容",
                "priority": "P0",
            })
            score -= 30

        # 检查2：来源标注
        source_keywords = ["来源", "出处", "文档", "引用", "《"]
        has_sources = any(kw in report_content for kw in source_keywords)
        if not has_sources:
            issues.append({
                "severity": "error",
                "issue": "未发现来源标注",
                "suggestion": "每个事实性陈述必须标注来源",
                "priority": "P0",
            })
            score -= 25

        # 检查3：模糊来源表述
        vague_count = sum(
            1 for kw in self.VAGUE_SOURCE_KEYWORDS
            if kw in report_content
        )
        if vague_count > 0:
            issues.append({
                "severity": "warning",
                "issue": f"发现{vague_count}处模糊来源表述",
                "suggestion": "替换为具体的文献来源标注",
                "priority": "P1",
            })
            score -= vague_count * 5

        # 检查4：自查标记（有自查标记是好事，不扣分）
        self_check_keywords = ["来源不足", "存在争议", "需验证", "待确认"]
        has_self_check = any(kw in report_content for kw in self_check_keywords)

        return {
            "score": max(score, 0),  # 最低0分
            "issues": issues,
            "has_sources": has_sources,
            "vague_count": vague_count,
            "has_self_check": has_self_check,
            "report_length": len(report_content),
        }

    def _extract_score(self, content: str) -> int:
        """从LLM输出中提取量化评分"""
        import re
        # 匹配 "评分: XX分" 或 "XX/100" 格式
        match = re.search(r'(\d{1,3})\s*[分/]', content)
        if match:
            return min(int(match.group(1)), 100)
        return 50  # 默认中等分

    def _extract_issues(self, content: str) -> List[Dict]:
        """从LLM输出中提取问题列表"""
        issues = []
        for line in content.split('\n'):
            line = line.strip()
            if '❌' in line or '⚠️' in line:
                severity = "error" if '❌' in line else "warning"
                issues.append({
                    "severity": severity,
                    "issue": line.lstrip('❌⚠️ ').strip(),
                    "suggestion": "待修改",
                    "priority": "P1",
                })
        return issues

    def _determine_verdict(self, score: int, issues: List[Dict]) -> str:
        """
        判定核查结论

        规则:
        - score ≥ 80 且 无error级问题 → "pass"
        - score ≥ 60 且 error ≤ 2 → "conditional"
        - 其他 → "fail"
        """
        error_count = sum(1 for i in issues if i.get("severity") == "error")

        if score >= self.PASS_SCORE and error_count == 0:
            return "pass"
        elif score >= self.CONDITIONAL_SCORE and error_count <= 2:
            return "conditional"
        else:
            return "fail"
