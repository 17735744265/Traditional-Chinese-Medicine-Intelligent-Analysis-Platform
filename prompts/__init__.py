"""
Prompt模板管理模块
==================
统一管理所有Agent的系统提示词，支持：
- 变量注入（动态填充上下文、历史、约束等）
- Few-shot示例（提升输出格式一致性）
- 思维链引导（CoT，提升推理准确性）
- 防注入保护（避免用户输入覆盖系统指令）
"""

from prompts.prompt_builder import PromptBuilder
from prompts.agent_prompts import (
    RESEARCHER_PROMPT,
    ANALYST_PROMPT,
    WRITER_PROMPT,
    CHECKER_PROMPT,
)

__all__ = [
    "PromptBuilder",
    "RESEARCHER_PROMPT",
    "ANALYST_PROMPT",
    "WRITER_PROMPT",
    "CHECKER_PROMPT",
]
