"""
Supervisor调度器模块
====================
Multi-Agent协作的核心调度器，使用LangGraph StateGraph实现。

工作流：
1. 接收用户请求
2. 调度研究员Agent进行知识检索
3. 判断检索质量 → 不足则回退重试
4. 调度分析师Agent进行数据分析
5. 调度撰稿人Agent撰写报告
6. 调度核查员Agent进行事实核查
7. 核查不通过 → 回退到撰稿人修改
8. 返回最终结果

支持循环：
- 检索质量不佳 → 回退到搜索（最多2次）
- 核查不通过 → 回退到撰稿人修改（最多2次）
"""

# 导入日志记录器
import logging
# 导入时间模块
import time
# 导入类型提示
from typing import List, Dict, Optional, Any, TypedDict, Literal
# 导入枚举
from enum import Enum

# 导入LangGraph相关模块
from langgraph.graph import StateGraph, END
# 导入LangChain消息类型
from langchain_core.messages import HumanMessage, AIMessage

# 导入配置
from config.settings import settings
# 导入各个Agent
from agents.tcm_researcher import TCMResearcherAgent
from agents.data_analyst import DataAnalystAgent
from agents.report_writer import ReportWriterAgent
from agents.fact_checker import FactCheckerAgent
# 导入核心检索组件
from core.retriever import HybridRetriever
from core.reranker import BGEReranker
# 导入幻觉检测
from guardrails.hallucination_check import HallucinationChecker
# 导入记忆系统
from memory.short_term import ShortTermMemory

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)

# 前端 AgentStatus 合法值集合
_VALID_AGENT_STATUSES = {"pending", "running", "completed", "error"}


def _normalize_status(raw: str | None) -> str:
    """将后端状态值标准化为前端 AgentStatus 类型可接受的值"""
    if raw and raw in _VALID_AGENT_STATUSES:
        return raw
    if raw == "failed":
        return "error"
    return "pending"  # 未知或空值默认映射为 pending


# ===== 定义状态类型 =====
# AgentState定义了在工作流中传递的状态数据结构
# 每个节点可以读取和修改这个状态
class AgentState(TypedDict):
    """
    Multi-Agent工作流的状态定义
    =============================
    状态在Agent之间传递，每个Agent读取所需信息并写入自己的输出。

    字段说明：
    - query: 用户的原始问题
    - session_id: 会话ID，用于关联记忆
    - research_result: 研究员的输出
    - analysis_result: 分析师的输出
    - report_result: 撰稿人的输出
    - check_result: 核查员的输出
    - final_answer: 最终返回给用户的答案
    - current_step: 当前执行步骤
    - search_attempts: 搜索尝试次数（用于控制循环）
    - revision_attempts: 修改尝试次数（用于控制循环）
    - max_search_retries: 最大搜索重试次数
    - max_revision_retries: 最大修改重试次数
    - metadata: 额外元数据
    - start_time: 工作流开始时间
    """
    # 用户原始问题
    query: str
    # 会话ID
    session_id: str
    # 研究员的输出结果
    research_result: Optional[Dict[str, Any]]
    # 分析师的输出结果
    analysis_result: Optional[Dict[str, Any]]
    # 撰稿人的输出结果
    report_result: Optional[Dict[str, Any]]
    # 核查员的输出结果
    check_result: Optional[Dict[str, Any]]
    # 最终答案
    final_answer: Optional[str]
    # 当前步骤标识
    current_step: str
    # 搜索重试计数器
    search_attempts: int
    # 修改重试计数器
    revision_attempts: int
    # 最大搜索重试次数
    max_search_retries: int
    # 最大修改重试次数
    max_revision_retries: int
    # 元数据
    metadata: Dict[str, Any]
    # 开始时间戳
    start_time: float


class SupervisorAgent:
    """
    Supervisor调度器
    =================
    Multi-Agent协作的核心调度器，负责：
    1. 构建LangGraph工作流图
    2. 定义节点（各Agent的执行逻辑）
    3. 定义边（节点间的转移条件）
    4. 执行工作流并返回结果

    工作流图：
    ```
    START → researcher → evaluate_search → [需要重搜?] → analyst → writer → checker → [需要修改?] → END
                     ↑          |                                         |
                     └──────────┘ (回退搜索)                                └──→ writer (回退修改)
    ```
    """

    def __init__(self):
        # ===== 初始化核心组件 =====

        # 初始化向量库
        from core.vectorstore import VectorStore
        self.vector_store = VectorStore()

        # 初始化嵌入模型
        from core.embedding import BGEEmbedding
        self.embedder = BGEEmbedding()

        # 初始化混合检索器
        self.retriever = HybridRetriever(
            vector_store=self.vector_store,
            embedder=self.embedder,
        )

        # 初始化重排序器
        self.reranker = BGEReranker()

        # 初始化幻觉检测器
        self.hallucination_checker = HallucinationChecker()

        # 初始化短期记忆
        self.short_term_memory = ShortTermMemory()

        # ===== 初始化各Agent =====

        # 创建工具列表（供研究员和分析师使用）
        # 这些工具会被绑定到Agent的LLM上，支持Function Calling
        from tools.tcm_knowledge_tool import create_tcm_knowledge_tool
        from tools.herb_interaction_tool import create_herb_interaction_tool
        from tools.prescription_tool import create_prescription_tool
        from tools.calc_tool import create_calc_tool

        # 创建RAG知识检索工具
        self.knowledge_tool = create_tcm_knowledge_tool(
            retriever=self.retriever,
            reranker=self.reranker,
        )

        # 创建药材配伍工具
        self.herb_tool = create_herb_interaction_tool()

        # 创建方剂查询工具
        self.prescription_tool = create_prescription_tool()

        # 创建计算工具
        self.calc_tool = create_calc_tool()

        # 研究员Agent：配备知识检索工具
        self.researcher = TCMResearcherAgent(
            tools=[self.knowledge_tool, self.herb_tool, self.prescription_tool]
        )

        # 分析师Agent：配备分析和计算工具
        self.analyst = DataAnalystAgent(
            tools=[self.herb_tool, self.prescription_tool, self.calc_tool]
        )

        # 撰稿人Agent：不需要工具
        self.writer = ReportWriterAgent()

        # 核查员Agent：不需要工具
        self.checker = FactCheckerAgent()

        # ===== 构建工作流图 =====
        # 调用 _build_graph 方法构建LangGraph状态图
        self.graph = self._build_graph()

        # 记录Supervisor初始化完成
        logger.info("🎯 Supervisor调度器初始化完成，工作流图构建完毕")

    def _build_graph(self) -> StateGraph:
        """
        构建LangGraph工作流状态图
        =============================
        定义节点、边和条件路由，构建完整的Multi-Agent工作流。

        工作流节点：
        1. researcher_node: 研究员检索知识
        2. evaluate_search_node: 评估检索质量
        3. analyst_node: 分析师分析数据
        4. writer_node: 撰稿人撰写报告
        5. checker_node: 核查员核查事实

        条件边：
        1. evaluate_search → 检索质量好 → analyst
        2. evaluate_search → 检索质量差 且 重试次数未满 → researcher（回退搜索）
        3. evaluate_search → 检索质量差 且 重试次数已满 → analyst（继续执行）
        4. checker → 核查通过 → END
        5. checker → 核查不通过 且 重试次数未满 → writer（回退修改）
        6. checker → 核查不通过 且 重试次数已满 → END（接受当前结果）
        """

        # 创建状态图，指定状态类型为AgentState
        workflow = StateGraph(AgentState)

        # ===== 添加节点 =====
        # 每个节点是一个函数，接收当前状态，返回状态更新

        # 节点1：研究员检索知识
        workflow.add_node("researcher", self._researcher_node)

        # 节点2：评估检索质量
        workflow.add_node("evaluate_search", self._evaluate_search_node)

        # 节点3：分析师分析数据
        workflow.add_node("analyst", self._analyst_node)

        # 节点4：撰稿人撰写报告
        workflow.add_node("writer", self._writer_node)

        # 节点5：核查员核查事实
        workflow.add_node("checker", self._checker_node)

        # ===== 添加边 =====

        # 入口边：从START到researcher
        workflow.set_entry_point("researcher")

        # 研究员 → 检索评估（无条件边）
        workflow.add_edge("researcher", "evaluate_search")

        # 检索评估 → 条件路由
        # 根据检索质量决定下一步走向
        workflow.add_conditional_edges(
            "evaluate_search",
            self._route_after_search,  # 条件函数
            {
                "continue": "analyst",  # 检索质量好 → 继续到分析师
                "retry": "researcher",  # 检索质量差 → 回退到研究员重新搜索
                "force_continue": "analyst",  # 重试次数已满 → 强制继续
            }
        )

        # 分析师 → 撰稿人（无条件边）
        workflow.add_edge("analyst", "writer")

        # 撰稿人 → 核查员（无条件边）
        workflow.add_edge("writer", "checker")

        # 核查员 → 条件路由
        workflow.add_conditional_edges(
            "checker",
            self._route_after_check,  # 条件函数
            {
                "finish": END,  # 核查通过 → 结束
                "revise": "writer",  # 核查不通过 → 回退到撰稿人修改
                "force_finish": END,  # 修改次数已满 → 强制结束
            }
        )

        # 编译工作流图
        # compile()将状态图编译为可执行的Runnable
        compiled_graph = workflow.compile()

        # 记录编译成功
        logger.info("✅ 工作流图编译成功")

        # 返回编译后的图
        return compiled_graph

    def _researcher_node(self, state: AgentState) -> Dict:
        """
        研究员节点：执行知识检索
        ============================
        调用研究员Agent进行知识检索和整理。

        参数:
            state: 当前工作流状态

        返回:
            Dict: 状态更新（研究员的输出）
        """
        # 记录步骤开始
        logger.info("🔄 [工作流] 进入研究员节点")

        # 增加搜索尝试计数
        new_search_attempts = state.get("search_attempts", 0) + 1
        # 记录搜索尝试
        logger.info(f"🔢 搜索尝试次数: {new_search_attempts}")

        # 调用研究员Agent
        logger.info(f"[Supervisor] 调用研究员, query={state['query'][:50]}")
        research_result = self.researcher.run(
            query=state["query"],
            context={"background": state.get("metadata", {}).get("background", "")}
        )
        logger.info(f"[Supervisor] 研究员返回: keys={list(research_result.keys()) if research_result else 'None'}")
        logger.debug(f"[Supervisor] 研究员sources数量={len(research_result.get('sources', [])) if research_result else 0}")

        # 返回状态更新
        return {
            "research_result": research_result,  # 研究员输出
            "search_attempts": new_search_attempts,  # 更新搜索计数
            "current_step": "research_complete",  # 更新当前步骤
        }

    def _evaluate_search_node(self, state: AgentState) -> Dict:
        """
        检索评估节点：评估检索质量
        ===============================
        检查研究员的检索结果是否足够好。
        评估标准：
        1. 检索结果是否为空
        2. 来源数量是否充足
        3. 相似度分数是否达标

        参数:
            state: 当前工作流状态

        返回:
            Dict: 状态更新（评估结果）
        """
        # 记录步骤开始
        logger.info("🔄 [工作流] 进入检索评估节点")

        # 获取研究员的输出
        research_result = state.get("research_result", {})

        # 评估检索质量
        is_good = self._evaluate_search_quality(research_result)

        # 获取当前搜索尝试次数
        search_attempts = state.get("search_attempts", 0)
        # 获取最大重试次数
        max_retries = state.get("max_search_retries", 2)

        # 记录评估结果
        logger.info(
            f"📋 检索质量评估: {'好' if is_good else '差'}, "
            f"尝试次数={search_attempts}/{max_retries}"
        )

        # 返回状态更新
        return {
            "current_step": "search_evaluated",  # 更新步骤
            "metadata": {
                **state.get("metadata", {}),
                "search_quality_good": is_good,  # 记录评估结果
            }
        }

    def _route_after_search(self, state: AgentState) -> str:
        """
        搜索后的路由决策函数
        ========================
        根据检索质量和重试次数决定下一步。

        返回:
            str: 路由目标
            - "continue": 检索质量好，继续到分析师
            - "retry": 检索质量差且可重试，回退到研究员
            - "force_continue": 重试次数已满，强制继续
        """
        # 获取检索质量评估结果
        metadata = state.get("metadata", {})
        is_good = metadata.get("search_quality_good", False)

        # 获取重试信息
        search_attempts = state.get("search_attempts", 0)
        max_retries = state.get("max_search_retries", 2)

        # 路由决策
        if is_good:
            # 检索质量好，继续流程
            logger.info("➡️ 路由决策: 检索质量好 → 继续到分析师")
            return "continue"
        elif search_attempts < max_retries:
            # 检索质量差但可以重试
            logger.info(f"➡️ 路由决策: 检索质量差，重试 ({search_attempts}/{max_retries}) → 回退搜索")
            return "retry"
        else:
            # 重试次数已满，强制继续
            logger.info(f"➡️ 路由决策: 重试次数已满 → 强制继续")
            return "force_continue"

    def _analyst_node(self, state: AgentState) -> Dict:
        """
        分析师节点：执行数据分析
        ============================

        参数:
            state: 当前工作流状态

        返回:
            Dict: 状态更新（分析师的输出）
        """
        # 记录步骤开始
        logger.info("🔄 [工作流] 进入分析师节点")

        # 构建上下文，包含研究员的输出
        context = {
            "research_result": state.get("research_result", {}),
        }

        # 调用分析师Agent
        analysis_result = self.analyst.run(
            query=state["query"],
            context=context,
        )

        # 返回状态更新
        return {
            "analysis_result": analysis_result,
            "current_step": "analysis_complete",
        }

    def _writer_node(self, state: AgentState) -> Dict:
        """
        撰稿人节点：撰写分析报告
        ============================

        参数:
            state: 当前工作流状态

        返回:
            Dict: 状态更新（撰稿人的输出）
        """
        # 记录步骤开始
        logger.info("🔄 [工作流] 进入撰稿人节点")

        # 获取修改尝试次数
        revision_attempts = state.get("revision_attempts", 0)

        # 构建上下文，包含所有前序Agent的输出
        context = {
            "research_result": state.get("research_result", {}),
            "analysis_result": state.get("analysis_result", {}),
        }

        # 如果是修改模式，添加核查反馈
        if revision_attempts > 0 and state.get("check_result"):
            check = state["check_result"]
            context["revision_feedback"] = {
                "check_report": check.get("check_report", ""),
                "issues": check.get("rule_check", {}).get("errors", []),
                "warnings": check.get("rule_check", {}).get("warnings", []),
            }

        # 调用撰稿人Agent
        report_result = self.writer.run(
            query=state["query"],
            context=context,
        )

        # 递增修改计数（防止无限循环）
        revision_attempts += 1
        logger.info(f"🔄 修改计数: {revision_attempts}/{state.get('max_revision_retries', 2)}")

        # 返回状态更新
        return {
            "report_result": report_result,
            "revision_attempts": revision_attempts,
            "current_step": "writing_complete",
        }

    def _checker_node(self, state: AgentState) -> Dict:
        """
        核查员节点：事实核查
        ========================

        参数:
            state: 当前工作流状态

        返回:
            Dict: 状态更新（核查员的输出）
        """
        # 记录步骤开始
        logger.info("🔄 [工作流] 进入核查员节点")

        # 构建上下文
        context = {
            "report_result": state.get("report_result", {}),
            "research_result": state.get("research_result", {}),
            "analysis_result": state.get("analysis_result", {}),
        }

        # 调用核查员Agent
        check_result = self.checker.run(
            query=state["query"],
            context=context,
        )

        # 返回状态更新
        return {
            "check_result": check_result,
            "current_step": "checking_complete",
        }

    def _route_after_check(self, state: AgentState) -> str:
        """
        核查后的路由决策函数
        ========================
        根据核查结果决定是否通过。

        返回:
            str: 路由目标
            - "finish": 核查通过，结束
            - "revise": 核查不通过，回退修改
            - "force_finish": 修改次数已满，强制结束
        """
        # 获取核查结果
        check_result = state.get("check_result", {})
        passed = check_result.get("passed", False)

        # 获取修改次数
        revision_attempts = state.get("revision_attempts", 0)
        max_revisions = state.get("max_revision_retries", 2)

        # 路由决策
        if passed:
            # 核查通过
            logger.info("➡️ 路由决策: 核查通过 → 结束")
            return "finish"
        elif revision_attempts <= max_revisions:
            # 核查不通过但可以修改
            logger.info(f"➡️ 路由决策: 核查不通过，修改 ({revision_attempts}/{max_revisions}) → 回退撰稿人")
            # 增加修改计数
            return "revise"
        else:
            # 修改次数已满
            logger.info(f"➡️ 路由决策: 修改次数已满 → 强制结束")
            return "force_finish"

    def _evaluate_search_quality(self, research_result: Dict) -> bool:
        """
        评估检索质量
        ===============
        判断研究员的检索结果是否足够好。

        评估维度：
        1. 结果是否为空
        2. 来源数量是否充足（至少1条）
        3. 状态是否为completed

        参数:
            research_result: 研究员的输出结果

        返回:
            bool: 检索质量是否达标
        """
        # 检查研究员结果是否存在
        if not research_result:
            return False

        # 检查执行状态
        if research_result.get("status") != "completed":
            return False

        # 检查摘要是否为空
        summary = research_result.get("summary", "")
        if not summary or len(summary) < 20:
            return False

        # 检查是否包含"未找到"等标记
        negative_keywords = ["未找到", "没有相关", "无相关", "知识库中未"]
        has_negative = any(kw in summary for kw in negative_keywords)
        if has_negative:
            return False

        # 所有检查通过
        return True

    def analyze(self, query: str, session_id: str = "default") -> Dict[str, Any]:
        """
        执行完整的多Agent协作分析
        ==============================
        这是Supervisor的主要对外接口。

        参数:
            query: 用户的分析问题
            session_id: 会话ID

        返回:
            Dict: 完整的分析结果
        """
        # 记录分析开始
        logger.info(f"🎯 Supervisor 开始处理分析任务: {query[:50]}...")
        start_time = time.time()

        # 初始化工作流状态
        initial_state: AgentState = {
            "query": query,  # 用户问题
            "session_id": session_id,  # 会话ID
            "research_result": None,  # 研究员输出（初始为空）
            "analysis_result": None,  # 分析师输出
            "report_result": None,  # 撰稿人输出
            "check_result": None,  # 核查员输出
            "final_answer": None,  # 最终答案
            "current_step": "init",  # 当前步骤
            "search_attempts": 0,  # 搜索重试计数
            "revision_attempts": 0,  # 修改重试计数
            "max_search_retries": 2,  # 最大搜索重试次数
            "max_revision_retries": 2,  # 最大修改重试次数
            "metadata": {},  # 元数据
            "start_time": start_time,  # 开始时间
        }

        try:
            # 执行工作流图
            # invoke方法会按图的拓扑顺序执行所有节点
            final_state = self.graph.invoke(initial_state)

            # 计算总耗时
            total_time = time.time() - start_time

            # 从最终状态中提取结果
            report_result = final_state.get("report_result", {})
            check_result = final_state.get("check_result", {})
            research_result = final_state.get("research_result", {})

            # 构建最终返回结果
            result = {
                "query": query,  # 原始问题
                "report": report_result.get("report", "未生成报告"),  # 分析报告
                "agent_steps": [  # Agent执行步骤（key与前端agentConfig一致）
                    {
                        "agent": "researcher",
                        "agentName": "研究员",
                        "status": _normalize_status(research_result.get("status")),
                        "content": research_result.get("summary", "")[:200],
                    },
                    {
                        "agent": "analyst",
                        "agentName": "分析师",
                        "status": _normalize_status(
                            final_state.get("analysis_result", {}).get("status")
                        ),
                        "content": final_state.get("analysis_result", {}).get("summary", "")[:200],
                    },
                    {
                        "agent": "writer",
                        "agentName": "撰写员",
                        "status": _normalize_status(report_result.get("status")),
                        "content": report_result.get("report", "")[:200],
                    },
                    {
                        "agent": "reviewer",
                        "agentName": "核查员",
                        "status": _normalize_status(check_result.get("status")),
                        "content": "核查通过" if check_result.get("passed") else "核查完成",
                        "passed": check_result.get("passed", False),
                    },
                ],
                "sources": research_result.get("sources", []),  # 引用来源
                "metadata": {
                    "total_time": round(total_time, 2),  # 总耗时
                    "search_attempts": final_state.get("search_attempts", 0),  # 搜索尝试次数
                    "revision_attempts": final_state.get("revision_attempts", 0),  # 修改尝试次数
                    "final_step": final_state.get("current_step", "unknown"),  # 最终步骤
                },
                "status": "completed",  # 整体状态
            }

            # 保存到短期记忆
            self.short_term_memory.save_interaction(
                session_id=session_id,
                query=query,
                response=result["report"],
            )

            # 记录完成
            logger.info(
                f"✅ Supervisor 分析完成，耗时: {total_time:.2f}s"
            )

            return result

        except Exception as e:
            # 工作流执行失败
            total_time = time.time() - start_time
            logger.error(f"❌ Supervisor 执行失败: {e}, 耗时: {total_time:.2f}s")

            # 返回错误结果
            return {
                "query": query,
                "report": f"分析执行失败: {str(e)}",
                "agent_trace": [],
                "sources": [],
                "metadata": {"total_time": round(total_time, 2)},
                "status": "error",
                "error": str(e),
            }

    def query(self, question: str, session_id: str = "default") -> Dict[str, Any]:
        """
        简单查询模式（仅使用研究员Agent）
        =====================================
        对于简单问题，不需要完整的多Agent流程。

        参数:
            question: 用户问题
            session_id: 会话ID

        返回:
            Dict: 查询结果
        """
        # 记录查询开始
        logger.info(f"🎯 Supervisor 处理简单查询: {question[:50]}...")

        # 仅调用研究员Agent
        research_result = self.researcher.run(query=question)

        # 保存到短期记忆
        self.short_term_memory.save_interaction(
            session_id=session_id,
            query=question,
            response=research_result.get("summary", ""),
        )

        # 返回结果
        return {
            "answer": research_result.get("summary", ""),
            "sources": research_result.get("sources", []),
            "status": research_result.get("status", "completed"),
        }
