"""
指标计算工具
============
提供简单的统计计算功能，供数据分析师Agent使用。
"""

# 导入日志记录器
import logging
# 导入数学模块
import math
# 导入统计模块
from statistics import mean, median, stdev

# 导入LangChain Tool
from langchain_core.tools import Tool

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


def create_calc_tool() -> Tool:
    """
    创建指标计算工具
    ===================

    返回:
        Tool: LangChain工具实例
    """

    def calculate(expression: str) -> str:
        """
        计算数学表达式或统计指标
        ============================

        支持的计算：
        1. 基本数学运算（加减乘除、幂运算）
        2. 统计计算（平均值、中位数、标准差）
        3. 百分比计算

        参数:
            expression: 数学表达式或统计命令

        返回:
            str: 计算结果
        """
        # 记录计算请求
        logger.info(f"🔧 [工具] 计算请求: {expression}")

        try:
            # 解析表达式
            expr = expression.strip().lower()

            # 处理统计类命令
            if expr.startswith("平均") or expr.startswith("mean"):
                # 提取数字列表
                numbers = _extract_numbers(expr)
                if numbers:
                    result = mean(numbers)
                    return f"平均值 = {result:.4f}\n数据: {numbers}"
                return "无法解析数字列表"

            elif expr.startswith("中位") or expr.startswith("median"):
                numbers = _extract_numbers(expr)
                if numbers:
                    result = median(numbers)
                    return f"中位数 = {result:.4f}\n数据: {numbers}"
                return "无法解析数字列表"

            elif expr.startswith("标准差") or expr.startswith("stdev"):
                numbers = _extract_numbers(expr)
                if len(numbers) >= 2:
                    result = stdev(numbers)
                    return f"标准差 = {result:.4f}\n数据: {numbers}"
                return "标准差至少需要2个数据点"

            elif expr.startswith("百分比") or expr.startswith("percent"):
                # 百分比计算：百分比 X Y = X/Y * 100
                numbers = _extract_numbers(expr)
                if len(numbers) >= 2 and numbers[1] != 0:
                    result = (numbers[0] / numbers[1]) * 100
                    return f"百分比 = {result:.2f}%"
                return "百分比计算需要2个数字（分子和分母）"

            else:
                # 基本数学运算
                # 安全地计算数学表达式
                # 只允许数字和基本运算符
                allowed_chars = set("0123456789+-*/.() %,")
                safe_expr = expr.replace("^", "**")  # 将^转为幂运算符
                if all(c in allowed_chars for c in safe_expr):
                    result = eval(safe_expr)  # 注意：已在安全范围内
                    return f"计算结果: {result}"
                else:
                    return "不支持的表达式格式"

        except Exception as e:
            # 计算失败
            logger.error(f"❌ [工具] 计算失败: {e}")
            return f"计算失败: {str(e)}"

    # 创建并返回Tool
    return Tool(
        name="calculate",
        description=(
            "进行数学和统计计算。支持基本运算（如 1+2*3）、"
            "统计计算（如 平均值 1,2,3,4,5）和百分比计算。"
        ),
        func=calculate,
    )


def _extract_numbers(text: str):
    """
    从文本中提取数字列表
    ========================

    参数:
        text: 包含数字的文本

    返回:
        list: 提取出的浮点数列表
    """
    # 导入正则表达式
    import re

    # 使用正则匹配所有数字（整数或浮点数）
    numbers = re.findall(r'-?\d+\.?\d*', text)
    # 转换为浮点数
    return [float(n) for n in numbers]
