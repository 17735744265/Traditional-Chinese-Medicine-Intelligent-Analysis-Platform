"""
Agent如何使用优化后的Prompt + Skills
======================================

本文件演示优化后的Agent如何调用新的Prompt模板和Skill模块。
对比旧版（Agent直接拼prompt+直接调工具），新版的核心变化：

旧版流程:
    Agent.__init__() → 硬编码prompt → 直接调LLM → 解析输出
    问题：prompt改了要改Agent代码，换检索策略要改Agent代码

新版流程:
    Agent.__init__() → 加载Skill → 调用Skill.execute() → 使用SkillResult
    好处：
    - Prompt模板化：改prompt不需要改Agent代码
    - Skill可替换：换检索策略只需传不同的Skill实例
    - 统一错误处理：SkillResult包含成功/失败状态
    - 可测试：每个Skill可以单独单元测试

架构对比:
    旧: Agent = prompt硬编码 + LLM调用 + 工具调用 + 输出解析（全混在一起）
    新: Agent = Skill编排 + LLM调用（Skill负责具体能力，Agent负责编排）
"""

import logging
from typing import Dict, Any, Optional, List

from langchain_core.messages import SystemMessage, HumanMessage

from agents.base_agent import BaseAgent
from prompts.prompt_builder import PromptBuilder
from prompts.agent_prompts import RESEARCHER_PROMPT, ANALYST_PROMPT
from skills.retrieval_skill import KnowledgeRetrievalSkill
from skills.analysis_skill import DataAnalysisSkill

logger = logging.getLogger(__name__)


# ============================================================
# 示例1：优化后的研究员Agent
# 对比旧版 tcm_researcher.py 的改进：
# 1. Prompt从硬编码改为PromptBuilder模板渲染
# 2. 检索逻辑从直接调工具改为调用KnowledgeRetrievalSkill
# 3. 来源提取从正则匹配改为Skill返回的结构化数据
# ============================================================
class OptimizedResearcherAgent(BaseAgent):
    """
    优化版研究员Agent

    改进点（vs旧版）:
    - prompt使用PromptBuilder渲染，支持变量注入和版本管理
    - 检索能力封装为KnowledgeRetrievalSkill，可独立测试和替换
    - 来源信息从Skill返回的结构化数据中获取，不再用正则提取
    - 防注入保护：用户输入经过sanitize处理
    """

    def __init__(self, retrieval_skill: KnowledgeRetrievalSkill, llm=None):
        super().__init__(
            name="中医研究员",
            role="中医药知识检索与整理",
            temperature=0.2,
        )
        # 注入检索技能（依赖注入，便于测试时mock）
        self.retrieval_skill = retrieval_skill
        # Prompt构建器（v2.0版本）
        self.prompt_builder = PromptBuilder(
            template=RESEARCHER_PROMPT,
            version="2.0",
        )

    def get_system_prompt(self) -> str:
        """使用PromptBuilder渲染prompt（替代旧版硬编码）"""
        return self.prompt_builder.build(
            variables={
                "domain": "中医药知识检索",
                "background": "",
            }
        )

    def run(self, query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        优化后的执行流程:
        1. 清洗用户输入（防注入）
        2. 调用检索Skill获取文档
        3. 将检索结果注入prompt上下文
        4. 调用LLM生成结构化摘要
        5. 从Skill返回的结构化数据中提取来源
        """
        logger.info(f"📚 优化版研究员处理: {query[:50]}...")

        # 第一步：防注入清洗
        safe_query = PromptBuilder.sanitize_user_input(query)

        # 第二步：调用检索Skill
        retrieval_result = self.retrieval_skill.execute(
            query=safe_query,
            top_k=5,
            min_similarity=0.5,
        )

        # 检查检索是否成功
        if not retrieval_result.success:
            return {
                "agent": self.name,
                "query": query,
                "summary": f"检索失败: {retrieval_result.error}",
                "sources": [],
                "status": "error",
            }

        # 第三步：从SkillResult中提取检索文档
        documents = retrieval_result.data.get("documents", [])

        # 第四步：将检索结果构建为LLM输入
        doc_context = "\n\n".join(
            f"[文档{doc['doc_id']}] (来源:{doc['source']}, 相似度:{doc['score']})\n"
            f"{doc['content']}"
            for doc in documents
        )

        # 第五步：渲染prompt并调用LLM
        system_prompt = self.prompt_builder.build(
            variables={
                "domain": "中医药知识检索",
                "background": context.get("background", "") if context else "",
            }
        )

        user_content = f"## 用户问题\n{safe_query}\n\n## 检索结果\n{doc_context}"
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_content),
        ]

        response = self.call_llm(messages, use_tools=False)

        # 第六步：从Skill的结构化数据中直接获取来源（不再用正则提取）
        sources = [
            {"doc_id": doc["doc_id"], "source": doc["source"], "score": doc["score"]}
            for doc in documents
        ]

        return {
            "agent": self.name,
            "query": query,
            "summary": response.content,
            "sources": sources,
            "retrieval_stats": retrieval_result.data.get("retrieval_stats", {}),
            "status": "completed",
        }


# ============================================================
# 示例2：优化后的分析师Agent
# 对比旧版 data_analyst.py 的改进：
# 1. 分析能力封装为DataAnalysisSkill
# 2. 支持多种分析类型（compatibility/composition/statistics）
# 3. 分析框架可配置（换框架不改Agent代码）
# ============================================================
class OptimizedAnalystAgent(BaseAgent):
    """
    优化版分析师Agent

    改进点（vs旧版）:
    - 分析能力封装为DataAnalysisSkill，可独立测试
    - 支持分析类型选择（配伍/组成/统计）
    - 分析框架可配置（ANALYSIS_FRAMEWORKS字典）
    - 输出包含分析溯源（结论→数据→推理的映射）
    """

    def __init__(self, analysis_skill: DataAnalysisSkill, llm=None):
        super().__init__(
            name="数据分析师",
            role="中医药数据分析与统计",
            temperature=0.3,
        )
        self.analysis_skill = analysis_skill
        self.prompt_builder = PromptBuilder(
            template=ANALYST_PROMPT,
            version="2.0",
        )

    def get_system_prompt(self) -> str:
        return self.prompt_builder.build(
            variables={"domain": "中医药数据分析"}
        )

    def run(self, query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        优化后的执行流程:
        1. 从上下文中提取研究员的知识摘要
        2. 调用分析Skill进行结构化分析
        3. 如果需要深度分析，调用LLM补充推理
        4. 返回包含溯源信息的分析结果
        """
        logger.info(f"📊 优化版分析师处理: {query[:50]}...")

        # 提取研究员输出
        research_result = (context or {}).get("research_result", {})
        knowledge_summary = research_result.get("summary", "")

        # 调用分析Skill
        analysis_result = self.analysis_skill.execute(
            knowledge_summary=knowledge_summary,
            analysis_type="compatibility",  # 默认配伍分析
            domain="中医药",
        )

        if not analysis_result.success:
            return {
                "agent": self.name,
                "query": query,
                "analysis": f"分析失败: {analysis_result.error}",
                "status": "error",
            }

        return {
            "agent": self.name,
            "query": query,
            "analysis": analysis_result.data.get("analysis_report", ""),
            "key_findings": analysis_result.data.get("key_findings", []),
            "analysis_trace": analysis_result.data.get("analysis_trace", []),
            "duration_ms": analysis_result.duration_ms,
            "status": "completed",
        }


# ============================================================
# 使用示例（伪代码，展示如何组装）
# ============================================================
"""
# 初始化组件
retriever = HybridRetriever(vector_store, embedder)
reranker = BGEReranker()
llm = ChatOpenAI(model="deepseek-chat", temperature=0.2)

# 初始化Skills
retrieval_skill = KnowledgeRetrievalSkill(retriever, reranker)
analysis_skill = DataAnalysisSkill(llm)

# 初始化优化后的Agent（依赖注入）
researcher = OptimizedResearcherAgent(retrieval_skill, llm)
analyst = OptimizedAnalystAgent(analysis_skill, llm)

# 执行流程
result = researcher.run(query="六味地黄丸的配伍分析")
analysis = analyst.run(query="六味地黄丸的配伍分析", context={"research_result": result})
"""
