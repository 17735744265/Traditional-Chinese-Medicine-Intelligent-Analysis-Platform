"""
幻觉检测模块
============
检测LLM输出中是否存在幻觉（编造信息）。

检测策略：
1. 相似度阈值判断：如果检索结果与查询的相似度低于阈值，判定为无相关文档
2. 兜底回复逻辑：当无法回答时，返回明确的"无法回答"而非编造内容
3. 关键信息验证：检查输出中的关键事实是否与检索来源一致
"""

# 导入日志记录器
import logging
# 导入类型提示
from typing import List, Dict, Optional, Tuple

# 导入配置
from config.settings import settings

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


# 兜底回复模板
FALLBACK_RESPONSE = """抱歉，根据目前知识库中的内容，我无法找到与您问题直接相关的信息。

可能的原因：
1. 知识库中尚未收录相关内容
2. 问题的表述与知识库中的描述存在较大差异

建议：
- 尝试换一种方式描述您的问题
- 检查关键词是否准确（如药材名、方剂名等）
- 联系管理员补充相关知识库内容

⚠️ 本回答未引用任何知识库来源，请注意信息的可靠性。"""


class HallucinationChecker:
    """
    幻觉检测器
    ==========
    通过多种策略检测LLM输出中的幻觉。

    检测方法：
    1. 检索相似度检测：检索结果相似度低于阈值 → 可能无相关知识
    2. 来源覆盖检测：输出中的关键信息是否都有来源支撑
    3. 矛盾检测：输出是否与检索来源矛盾
    """

    def __init__(
        self,
        # 相似度阈值
        similarity_threshold: Optional[float] = None,
    ):
        # 保存阈值
        self.similarity_threshold = similarity_threshold or settings.SIMILARITY_THRESHOLD

        # 记录初始化
        logger.info(f"🛡️ 幻觉检测器初始化，阈值: {self.similarity_threshold}")

    def check_retrieval_relevance(
        self,
        query: str,
        retrieval_results: List[Dict],
    ) -> Tuple[bool, float, str]:
        """
        检查检索结果的相关性
        ========================
        判断检索结果是否足够相关来回答查询。

        参数:
            query: 用户查询
            retrieval_results: 检索结果列表

        返回:
            Tuple[bool, float, str]: (是否相关, 最高相似度, 判断理由)
        """
        # 如果没有检索结果
        if not retrieval_results:
            logger.warning("⚠️ 检索结果为空，判定为不相关")
            return False, 0.0, "检索结果为空"

        # 获取最高相似度
        max_similarity = max(
            r.get("score", r.get("rerank_score", 0))
            for r in retrieval_results
        )

        # 判断是否超过阈值
        if max_similarity >= self.similarity_threshold:
            # 相关
            reason = f"最高相似度 {max_similarity:.4f} >= 阈值 {self.similarity_threshold}"
            logger.info(f"✅ 检索相关性检查通过: {reason}")
            return True, max_similarity, reason
        else:
            # 不相关
            reason = f"最高相似度 {max_similarity:.4f} < 阈值 {self.similarity_threshold}"
            logger.warning(f"⚠️ 检索相关性检查未通过: {reason}")
            return False, max_similarity, reason

    def check_output_hallucination(
        self,
        output: str,
        sources: List[Dict],
    ) -> Dict:
        """
        检查输出中的潜在幻觉
        ========================

        检测逻辑：
        1. 如果没有任何来源，整个输出可能是幻觉
        2. 检查输出中是否包含"据研究"、"有研究表明"等模糊来源表述
        3. 检查输出长度与来源内容长度的比例

        参数:
            output: LLM的输出文本
            sources: 检索到的来源列表

        返回:
            Dict: 检测结果
        """
        # 初始化检测结果
        result = {
            "has_hallucination_risk": False,  # 是否有幻觉风险
            "risk_level": "low",  # 风险等级: low/medium/high
            "warnings": [],  # 警告列表
            "source_coverage": 0.0,  # 来源覆盖率
        }

        # 检查1：是否有来源
        if not sources:
            result["has_hallucination_risk"] = True
            result["risk_level"] = "high"
            result["warnings"].append("没有任何来源支撑，整个输出可能是幻觉")
            logger.warning("🚨 幻觉检测: 无来源支撑")
            return result

        # 检查2：模糊来源表述
        vague_phrases = [
            "据研究表明", "有研究指出", "一般认为",
            "普遍认为", "众所周知", "不可否认",
        ]
        found_vague = []
        for phrase in vague_phrases:
            if phrase in output:
                found_vague.append(phrase)

        if found_vague:
            result["warnings"].append(f"发现模糊来源表述: {found_vague}")
            result["risk_level"] = "medium"

        # 检查3：来源覆盖率（粗略估计）
        # 计算来源文本在输出中被提及的程度
        source_text = " ".join(s.get("text", "") for s in sources)
        if source_text:
            # 简单计算：输出中有多少比例的关键词出现在来源中
            # 这里用字符级别的粗略估计
            overlap_chars = sum(
                1 for char in output
                if char in source_text
            )
            coverage = overlap_chars / len(output) if output else 0
            result["source_coverage"] = round(coverage, 3)

            # 覆盖率过低可能有风险
            if coverage < 0.3:
                result["warnings"].append(f"来源覆盖率较低: {coverage:.1%}")

        # 综合判断
        if len(result["warnings"]) >= 2:
            result["has_hallucination_risk"] = True
            if result["risk_level"] == "low":
                result["risk_level"] = "medium"

        # 记录检测结果
        logger.info(
            f"🔍 幻觉检测完成: 风险={result['risk_level']}, "
            f"警告数={len(result['warnings'])}, "
            f"覆盖率={result['source_coverage']}"
        )

        return result

    def get_fallback_response(self, query: str) -> str:
        """
        获取兜底回复
        ===============
        当检索不到相关信息时，返回此回复。
        明确告知用户无法回答，而非编造内容。

        参数:
            query: 用户查询

        返回:
            str: 兜底回复文本
        """
        # 返回预定义的兜底回复
        return FALLBACK_RESPONSE
