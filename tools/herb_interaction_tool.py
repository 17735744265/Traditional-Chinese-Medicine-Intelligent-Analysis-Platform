"""
药材配伍查询工具
================
查询药材之间的配伍关系，包括十八反、十九畏等传统配伍禁忌。
"""

# 导入日志记录器
import logging
# 导入类型提示
from typing import Dict, List

# 导入LangChain Tool
from langchain_core.tools import Tool

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


# ===== 十八反数据 =====
# 中医传统配伍禁忌，记载于《本草纲目》等典籍
EIGHTEEN_INCOMPATIBILITIES = {
    # 甘草反甘遂、大戟、海藻、芫花
    "甘草": ["甘遂", "大戟", "海藻", "芫花"],
    # 乌头反贝母、瓜蒌、半夏、白蔹、白及
    "乌头": ["贝母", "瓜蒌", "半夏", "白蔹", "白及"],
    "川乌": ["贝母", "瓜蒌", "半夏", "白蔹", "白及"],
    "草乌": ["贝母", "瓜蒌", "半夏", "白蔹", "白及"],
    "附子": ["贝母", "瓜蒌", "半夏", "白蔹", "白及"],
    # 藜芦反人参、沙参、丹参、玄参、细辛、芍药
    "藜芦": ["人参", "沙参", "丹参", "玄参", "细辛", "芍药", "赤芍", "白芍"],
}

# ===== 十九畏数据 =====
# 十九畏是指某些药物合用会产生副作用或降低疗效
NINETEEN_FEARS = {
    # 硫黄畏朴硝
    "硫黄": ["朴硝"],
    # 水银畏砒霜
    "水银": ["砒霜"],
    # 狼毒畏密陀僧
    "狼毒": ["密陀僧"],
    # 巴豆畏牵牛
    "巴豆": ["牵牛子", "牵牛"],
    # 丁香畏郁金
    "丁香": ["郁金"],
    # 牙硝畏三棱
    "牙硝": ["三棱"],
    # 川乌草乌畏犀角
    "犀角": ["川乌", "草乌", "乌头"],
    # 人参畏五灵脂
    "人参": ["五灵脂"],
    # 官桂畏石脂
    "官桂": ["赤石脂", "石脂"],
    "肉桂": ["赤石脂", "石脂"],
}


def create_herb_interaction_tool() -> Tool:
    """
    创建药材配伍查询工具
    ========================

    返回:
        Tool: LangChain工具实例
    """

    def query_herb_interaction(herb_names: str) -> str:
        """
        查询药材配伍关系
        ===================

        参数:
            herb_names: 药材名称，多个用逗号分隔

        返回:
            str: 配伍关系查询结果
        """
        # 记录查询请求
        logger.info(f"🔧 [工具] 药材配伍查询: {herb_names}")

        # 解析输入的药材名称
        herbs = [h.strip() for h in herb_names.replace("，", ",").split(",") if h.strip()]

        if not herbs:
            return "请提供至少一个药材名称。"

        # 存储查询结果
        results = []

        # 检查十八反
        for herb in herbs:
            if herb in EIGHTEEN_INCOMPATIBILITIES:
                incompatible = EIGHTEEN_INCOMPATIBILITIES[herb]
                results.append(
                    f"【十八反】{herb} 反: {', '.join(incompatible)}\n"
                    f"  说明: {herb}与{', '.join(incompatible)}不宜同用，合用可能产生毒副作用。"
                )

        # 检查十九畏
        for herb in herbs:
            if herb in NINETEEN_FEARS:
                feared = NINETEEN_FEARS[herb]
                results.append(
                    f"【十九畏】{herb} 畏: {', '.join(feared)}\n"
                    f"  说明: {herb}与{', '.join(feared)}合用可能降低疗效或产生不良反应。"
                )

        # 检查输入药材之间是否有配伍禁忌
        if len(herbs) >= 2:
            for i, herb1 in enumerate(herbs):
                for herb2 in herbs[i + 1:]:
                    # 检查herb1是否反herb2
                    if herb1 in EIGHTEEN_INCOMPATIBILITIES and herb2 in EIGHTEEN_INCOMPATIBILITIES[herb1]:
                        results.append(
                            f"⚠️ 【配伍禁忌】{herb1} 与 {herb2} 存在十八反禁忌！"
                        )
                    # 检查herb1是否畏herb2
                    if herb1 in NINETEEN_FEARS and herb2 in NINETEEN_FEARS[herb1]:
                        results.append(
                            f"⚠️ 【配伍禁忌】{herb1} 与 {herb2} 存在十九畏禁忌！"
                        )

        # 如果没有找到配伍信息
        if not results:
            results.append(f"未找到 {', '.join(herbs)} 的配伍禁忌信息，建议在专业医师指导下使用。")

        # 合并结果
        result_text = "\n\n".join(results)
        # 记录结果
        logger.info(f"🔧 [工具] 配伍查询返回 {len(results)} 条信息")
        return result_text

    # 创建并返回Tool
    return Tool(
        name="query_herb_interaction",
        description=(
            "查询中药材之间的配伍关系，包括十八反、十九畏等配伍禁忌。"
            "输入一个或多个药材名称（逗号分隔），返回配伍禁忌信息。"
            "用于分析方剂的配伍安全性。"
        ),
        func=query_herb_interaction,
    )
