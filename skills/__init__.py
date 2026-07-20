"""
Skills技能封装模块
==================
将 Agent 的核心能力拆解为独立的 Skill 单元，每个 Skill 封装：
- 输入输出规范（InputSchema / OutputSchema）
- 执行逻辑（execute方法）
- 错误处理与重试
- 性能日志

设计原则：
1. 单一职责：每个Skill只做一件事
2. 可组合：Skill之间可以串联，前一个的输出作为后一个的输入
3. 可测试：每个Skill可以独立单元测试
4. 可替换：同一接口不同实现（如换检索策略不需要改Agent代码）

Skill vs Tool 的区别：
- Tool: 轻量级函数，输入文本→输出文本，由LLM决定何时调用
- Skill: 重量级流程，包含多步推理、错误处理、日志记录，由Agent编排调用
"""

from skills.base_skill import BaseSkill, SkillResult
from skills.retrieval_skill import KnowledgeRetrievalSkill
from skills.analysis_skill import DataAnalysisSkill
from skills.report_skill import ReportGenerationSkill
from skills.check_skill import FactCheckSkill

__all__ = [
    "BaseSkill",
    "SkillResult",
    "KnowledgeRetrievalSkill",
    "DataAnalysisSkill",
    "ReportGenerationSkill",
    "FactCheckSkill",
]
