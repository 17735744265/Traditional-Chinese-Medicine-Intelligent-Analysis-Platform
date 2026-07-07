"""
来源追踪模块
============
追踪和管理LLM输出中的信息来源。

功能：
1. 要求Agent标注引用出处
2. 评估来源的可信度
3. 格式化和验证来源信息
"""

# 导入日志记录器
import logging
# 导入类型提示
from typing import List, Dict, Optional, Any
# 导入正则表达式
import re

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


# 来源可信度等级定义
CREDIBILITY_LEVELS = {
    "high": "高可信度 - 来自权威中医典籍或官方指南",
    "medium": "中可信度 - 来自教材或一般文献",
    "low": "低可信度 - 来源不明或非权威渠道",
}


class SourceTracker:
    """
    来源追踪器
    ==========
    管理LLM输出中的来源信息，评估可信度。

    可信度评估标准：
    - 高可信度：引用了具体典籍名称（如《本草纲目》）
    - 中可信度：有来源标注但不够具体
    - 低可信度：无来源标注或使用模糊表述
    """

    def __init__(self):
        # 定义权威中医典籍关键词列表
        # 包含这些关键词的来源被视为高可信度
        self.authoritative_sources = [
            "本草纲目", "伤寒论", "金匮要略", "黄帝内经",
            "神农本草经", "难经", "千金方", "备急千金要方",
            "太平惠民和剂局方", "温病条辨", "医宗金鉴",
            "中医大辞典", "中华本草", "中药大辞典",
            "药典", "中国药典", "国家药品标准",
            "中医内科学", "中医外科学", "方剂学",
            "中药学", "针灸学",
        ]

        # 记录初始化
        logger.info("📋 来源追踪器初始化完成")

    def evaluate_source_credibility(
        self,
        source_text: str,
    ) -> Dict[str, Any]:
        """
        评估单个来源的可信度
        ========================

        参数:
            source_text: 来源描述文本

        返回:
            Dict: 可信度评估结果
        """
        # 初始化评估结果
        result = {
            "source_text": source_text,  # 原始来源文本
            "credibility": "low",  # 可信度等级
            "matched_authority": [],  # 匹配到的权威来源
            "score": 0.0,  # 可信度分数（0-1）
        }

        # 检查是否包含权威来源关键词
        matched = []
        for auth_source in self.authoritative_sources:
            if auth_source in source_text:
                matched.append(auth_source)

        result["matched_authority"] = matched

        # 根据匹配结果评估可信度
        if len(matched) >= 2:
            # 匹配到2个以上权威来源，高可信度
            result["credibility"] = "high"
            result["score"] = 0.9
        elif len(matched) == 1:
            # 匹配到1个权威来源，中高可信度
            result["credibility"] = "high" if "药典" in matched or "标准" in matched else "medium"
            result["score"] = 0.7
        elif any(kw in source_text for kw in ["来源", "出处", "《"]):
            # 有来源标注但无法匹配权威来源，中可信度
            result["credibility"] = "medium"
            result["score"] = 0.5
        else:
            # 无来源标注，低可信度
            result["credibility"] = "low"
            result["score"] = 0.2

        # 记录评估结果
        logger.debug(
            f"📋 来源可信度评估: '{source_text[:30]}...' → "
            f"{result['credibility']}({result['score']})"
        )

        return result

    def check_source_coverage(
        self,
        output_text: str,
    ) -> Dict[str, Any]:
        """
        检查输出文本的来源覆盖情况
        ================================
        检查输出中的事实性陈述是否都标注了来源。

        参数:
            output_text: LLM的输出文本

        返回:
            Dict: 覆盖检查结果
        """
        # 初始化结果
        result = {
            "total_claims": 0,  # 事实性陈述总数
            "cited_claims": 0,  # 有来源标注的陈述数
            "uncited_claims": 0,  # 无来源标注的陈述数
            "coverage_rate": 0.0,  # 覆盖率
            "warnings": [],  # 警告列表
        }

        # 按段落分析
        paragraphs = output_text.split('\n')

        for para in paragraphs:
            # 跳过空段落和标题行
            if not para.strip() or para.strip().startswith('#'):
                continue

            # 检查段落是否包含事实性陈述的标志
            # 如：数字、专业术语、具体描述等
            has_factual_content = bool(
                re.search(r'\d', para) or  # 包含数字
                re.search(r'[《【]', para) or  # 包含书名号或方括号
                any(term in para for term in ["功效", "主治", "用法", "组成", "性味"])
            )

            if has_factual_content:
                result["total_claims"] += 1

                # 检查是否有来源标注
                has_citation = any(
                    kw in para for kw in
                    ["来源", "出处", "引自", "参考", "《", "（出处"]
                )

                if has_citation:
                    result["cited_claims"] += 1
                else:
                    result["uncited_claims"] += 1

        # 计算覆盖率
        if result["total_claims"] > 0:
            result["coverage_rate"] = round(
                result["cited_claims"] / result["total_claims"], 2
            )

        # 生成警告
        if result["uncited_claims"] > 0:
            result["warnings"].append(
                f"发现 {result['uncited_claims']} 条事实性陈述缺少来源标注"
            )

        if result["coverage_rate"] < 0.5 and result["total_claims"] > 0:
            result["warnings"].append(
                f"来源覆盖率仅 {result['coverage_rate']:.0%}，建议补充来源标注"
            )

        # 记录结果
        logger.info(
            f"📋 来源覆盖检查: "
            f"事实陈述={result['total_claims']}, "
            f"已标注={result['cited_claims']}, "
            f"覆盖率={result['coverage_rate']:.0%}"
        )

        return result

    def format_sources(
        self,
        sources: List[Dict],
    ) -> str:
        """
        格式化来源列表为可读文本
        ============================

        参数:
            sources: 来源信息列表

        返回:
            str: 格式化后的来源文本
        """
        if not sources:
            return "无来源信息"

        # 构建格式化文本
        parts = ["## 引用来源\n"]
        for i, source in enumerate(sources, 1):
            # 获取来源描述
            raw_text = source.get("raw_text", "")
            source_file = source.get("source_file", "")
            # 评估可信度
            credibility = self.evaluate_source_credibility(raw_text)

            # 格式化输出
            parts.append(
                f"{i}. [{credibility['credibility'].upper()}] "
                f"{raw_text}"
            )
            if source_file:
                parts[-1] += f" (文件: {source_file})"

        return "\n".join(parts)
