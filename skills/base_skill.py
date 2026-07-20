"""
Skill基类
==========
定义所有Skill的统一接口和执行协议。

核心概念：
- SkillResult: 统一的返回结构，包含成功/失败状态、数据、耗时、错误信息
- BaseSkill: 抽象基类，子类必须实现 _execute() 方法
- 生命周期: validate() → _execute() → format_output()

与Agent的关系：
- Agent 负责编排（决定调用哪些Skill、什么顺序）
- Skill 负责执行（具体怎么检索、怎么分析、怎么核查）
"""

import time
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class SkillResult:
    """
    Skill执行结果的统一结构

    字段说明:
    - success: 是否执行成功
    - data: 执行产出的数据（字典格式）
    - error: 失败时的错误信息
    - duration_ms: 执行耗时（毫秒）
    - metadata: 额外元数据（如token消耗、检索文档数等）

    为什么用dataclass:
    - 自动生成__init__和__repr__，代码更简洁
    - 类型安全，IDE可以自动补全
    - 比Dict更结构化，不容易拼错key
    """
    success: bool
    data: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    duration_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        """转换为字典，便于JSON序列化"""
        return {
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "duration_ms": round(self.duration_ms, 2),
            "metadata": self.metadata,
        }


class BaseSkill(ABC):
    """
    Skill抽象基类

    子类必须实现:
    - name: 技能名称（类属性）
    - _execute(): 核心执行逻辑

    子类可选覆盖:
    - validate(): 输入参数校验
    - format_output(): 输出格式化

    使用示例:
        class MySkill(BaseSkill):
            name = "my_skill"

            def _execute(self, **kwargs) -> Dict:
                # 具体执行逻辑
                return {"result": "..."}
    """

    # 子类必须定义的技能名称
    name: str = "base_skill"

    def __init__(self):
        """初始化Skill，记录执行统计"""
        self.total_executions = 0   # 总执行次数
        self.total_successes = 0    # 成功次数
        self.total_failures = 0     # 失败次数
        self.total_duration_ms = 0  # 累计耗时

    def execute(self, **kwargs) -> SkillResult:
        """
        执行Skill的入口方法（模板方法模式）

        执行流程:
        1. validate() — 校验输入参数
        2. _execute() — 核心执行逻辑（子类实现）
        3. 记录耗时和统计信息
        4. 返回统一的 SkillResult

        参数:
            **kwargs: 技能所需的输入参数，不同Skill所需参数不同

        返回:
            SkillResult: 统一的执行结果
        """
        start_time = time.time()
        logger.info(f"🔧 Skill [{self.name}] 开始执行")

        try:
            # 第一步：输入校验
            validation_error = self.validate(**kwargs)
            if validation_error:
                raise ValueError(f"输入校验失败: {validation_error}")

            # 第二步：执行核心逻辑
            data = self._execute(**kwargs)

            # 第三步：记录成功
            duration_ms = (time.time() - start_time) * 1000
            self.total_executions += 1
            self.total_successes += 1
            self.total_duration_ms += duration_ms

            logger.info(
                f"✅ Skill [{self.name}] 执行成功, "
                f"耗时: {duration_ms:.1f}ms"
            )

            return SkillResult(
                success=True,
                data=data,
                duration_ms=duration_ms,
            )

        except Exception as e:
            # 记录失败
            duration_ms = (time.time() - start_time) * 1000
            self.total_executions += 1
            self.total_failures += 1
            self.total_duration_ms += duration_ms

            logger.error(
                f"❌ Skill [{self.name}] 执行失败: {e}, "
                f"耗时: {duration_ms:.1f}ms"
            )

            return SkillResult(
                success=False,
                error=str(e),
                duration_ms=duration_ms,
            )

    def validate(self, **kwargs) -> Optional[str]:
        """
        输入参数校验（可选覆盖）

        返回:
            None: 校验通过
            str: 校验失败的原因

        默认实现: 不做任何校验，直接返回None
        """
        return None

    def get_stats(self) -> Dict:
        """获取Skill执行统计"""
        avg_ms = (
            self.total_duration_ms / self.total_executions
            if self.total_executions > 0
            else 0
        )
        return {
            "skill_name": self.name,
            "total_executions": self.total_executions,
            "successes": self.total_successes,
            "failures": self.total_failures,
            "success_rate": (
                f"{self.total_successes / self.total_executions * 100:.1f}%"
                if self.total_executions > 0
                else "N/A"
            ),
            "avg_duration_ms": round(avg_ms, 2),
        }

    @abstractmethod
    def _execute(self, **kwargs) -> Dict:
        """
        核心执行逻辑（子类必须实现）

        返回:
            Dict: 执行结果数据
        """
        pass
