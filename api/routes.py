"""
FastAPI路由模块
===============
定义API的路由端点，包括：
- POST /query - 单轮问答
- POST /analyze - 多Agent协作分析
- POST /chat - 多轮对话（带记忆）
- GET /health - 健康检查
"""

# 导入日志记录器
import logging
# 导入时间模块
import time
# 导入异步和JSON
import asyncio
import json
# 导入类型提示
from typing import Dict, Any, AsyncGenerator

# 导入FastAPI相关模块
from fastapi import APIRouter, HTTPException, Query
# 导入响应模型
from fastapi.responses import JSONResponse, StreamingResponse

# 导入请求响应模型
from api.schemas import (
    QueryRequest, QueryResponse,
    AnalyzeRequest, AnalyzeResponse,
    ChatRequest, ChatResponse,
    HealthResponse,
)

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)

# 创建API路由实例
# prefix和tags用于API文档分组
router = APIRouter()

# Supervisor调度器实例（延迟初始化）
_supervisor = None


def get_supervisor():
    """
    获取Supervisor调度器实例（单例模式）
    =======================================
    首次调用时才初始化，避免应用启动时阻塞。
    """
    global _supervisor
    if _supervisor is None:
        # 导入Supervisor类
        from agents.supervisor import SupervisorAgent
        # 创建实例
        _supervisor = SupervisorAgent()
        logger.info("✅ Supervisor调度器初始化完成")
    return _supervisor


# ===== 路由定义 =====

@router.get("/health", response_model=HealthResponse, tags=["系统"])
async def health_check():
    """
    健康检查接口
    ==============
    用于监控和负载均衡器检测服务是否正常运行。

    返回:
        HealthResponse: 服务状态信息
    """
    # 记录健康检查请求
    logger.info("🏥 健康检查请求")

    # 检查Supervisor是否可用
    try:
        supervisor = get_supervisor()
        supervisor_available = True
    except Exception as e:
        # Supervisor初始化失败
        supervisor_available = False
        logger.error(f"❌ Supervisor不可用: {e}")

    # 返回健康状态
    return HealthResponse(
        status="healthy" if supervisor_available else "degraded",
        version="1.0.0",
        details={
            "supervisor_ready": supervisor_available,
            "timestamp": time.time(),
        }
    )


@router.post("/query", response_model=QueryResponse, tags=["问答"])
async def single_query(request: QueryRequest):
    """
    单轮问答接口
    ==============
    简单的单轮问答，使用研究员Agent直接回答。
    适合快速查询中医药知识。

    参数:
        request: 问答请求

    返回:
        QueryResponse: 问答响应
    """
    # 记录请求
    logger.info(f"📩 单轮问答请求: {request.question[:50]}...")

    try:
        # 获取Supervisor
        supervisor = get_supervisor()

        # 调用Supervisor的简单查询方法
        result = supervisor.query(
            question=request.question,
            session_id=request.session_id,
        )

        # 构建响应
        return QueryResponse(
            answer=result.get("answer", ""),
            sources=result.get("sources", []),
            status=result.get("status", "completed"),
        )

    except Exception as e:
        # 处理异常
        logger.error(f"❌ 单轮问答失败: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"问答处理失败: {str(e)}"
        )


@router.post("/analyze", response_model=AnalyzeResponse, tags=["分析"])
async def multi_agent_analyze(request: AnalyzeRequest):
    """
    多Agent协作分析接口
    =====================
    触发完整的多Agent工作流：
    研究员 → 分析师 → 撰稿人 → 核查员

    参数:
        request: 分析请求

    返回:
        AnalyzeResponse: 分析报告
    """
    # 记录请求
    logger.info(f"📩 多Agent分析请求: {request.question[:50]}...")
    # 记录开始时间
    start_time = time.time()

    try:
        # 获取Supervisor
        supervisor = get_supervisor()

        # 调用Supervisor的完整分析方法
        result = supervisor.analyze(
            query=request.question,
            session_id=request.session_id,
        )

        # 构建响应
        return AnalyzeResponse(
            query=result.get("query", ""),
            report=result.get("report", ""),
            agent_steps=result.get("agent_steps", []),
            sources=result.get("sources", []),
            metadata=result.get("metadata", {}),
            status=result.get("status", "completed"),
        )

    except Exception as e:
        # 处理异常
        elapsed = time.time() - start_time
        logger.error(f"❌ 多Agent分析失败: {e}, 耗时: {elapsed:.2f}s")
        raise HTTPException(
            status_code=500,
            detail=f"分析处理失败: {str(e)}"
        )


@router.get("/analyze/stream", tags=["分析"])
async def analyze_stream_sse(
    question: str = Query(..., description="分析主题或问题"),
    session_id: str = Query(default="default", description="会话标识符"),
):
    """
    SSE 流式多 Agent 分析接口
    ============================
    使用 Server-Sent Events 实时推送每个 Agent 的执行状态。
    前端通过 EventSource 接收事件，实时更新进度条。

    事件类型：
    - agent_step: Agent 状态变更（开始/完成/出错）
    - content: 最终报告内容片段
    - complete: 分析完成，发送完整结果
    """
    logger.info(f"📡 SSE流式分析请求: {question[:50]}...")

    async def event_generator() -> AsyncGenerator[str, None]:
        """生成 SSE 事件流"""
        try:
            supervisor = get_supervisor()

            # ===== 通过 LangGraph StateGraph 流式执行 =====
            # 构建初始状态（与 supervisor.analyze() 一致）
            initial_state = {
                "query": question,
                "session_id": session_id,
                "research_result": None,
                "analysis_result": None,
                "report_result": None,
                "check_result": None,
                "final_answer": None,
                "current_step": "init",
                "search_attempts": 0,
                "revision_attempts": 0,
                "max_search_retries": 2,
                "max_revision_retries": 2,
                "metadata": {},
                "start_time": time.time(),
            }

            # Agent 节点到前端标识的映射（与前端 agentConfig 保持一致）
            node_to_agent = {
                "researcher": ("researcher", "研究员"),
                "analyst": ("analyst", "分析师"),
                "writer": ("writer", "撰写员"),
                "checker": ("reviewer", "核查员"),
            }

            # 跟踪各节点执行结果
            completed_results = {}

            # 发送第一个 Agent 开始事件
            yield _sse_event("agent_step", {
                "type": "agent_step",
                "agent": "researcher",
                "status": "running",
                "content": "",
            })

            # 使用 LangGraph graph.stream() 流式获取每个节点的执行结果
            # run_in_executor 将同步的 graph.stream 放到线程池执行，避免阻塞事件循环
            loop = asyncio.get_event_loop()
            graph_stream = await loop.run_in_executor(
                None,
                lambda: list(supervisor.graph.stream(initial_state))
            )

            for node_name, node_output in graph_stream:
                if node_name in node_to_agent:
                    agent_id, agent_name = node_to_agent[node_name]
                    completed_results[node_name] = node_output

                    # 根据节点类型提取展示内容
                    content = ""
                    if node_name == "researcher":
                        content = node_output.get("research_result", {}).get("summary", "知识检索完成")[:200]
                    elif node_name == "analyst":
                        content = node_output.get("analysis_result", {}).get("summary", "数据分析完成")[:200]
                    elif node_name == "writer":
                        content = node_output.get("report_result", {}).get("report", "")[:200]
                    elif node_name == "checker":
                        passed = node_output.get("check_result", {}).get("passed", False)
                        content = "核查通过" if passed else "核查完成（有修改建议）"

                    # 发送当前节点完成事件
                    yield _sse_event("agent_step", {
                        "type": "agent_step",
                        "agent": agent_id,
                        "status": "completed",
                        "content": content,
                    })

            # ===== 发送最终完成事件 =====
            report_text = completed_results.get("writer", {}).get("report_result", {}).get("report", "")
            research_result = completed_results.get("researcher", {}).get("research_result", {})

            final_agent_steps = []
            for node_name, (agent_id, agent_name) in node_to_agent.items():
                node_out = completed_results.get(node_name, {})
                if node_name == "researcher":
                    step_content = node_out.get("research_result", {}).get("summary", "")[:200]
                elif node_name == "analyst":
                    step_content = node_out.get("analysis_result", {}).get("summary", "")[:200]
                elif node_name == "writer":
                    step_content = node_out.get("report_result", {}).get("report", "")[:200]
                elif node_name == "checker":
                    passed = node_out.get("check_result", {}).get("passed", False)
                    step_content = "核查通过" if passed else "核查完成"
                else:
                    step_content = ""

                final_agent_steps.append({
                    "agent": agent_id,
                    "agentName": agent_name,
                    "status": "completed" if node_name in completed_results else "pending",
                    "content": step_content,
                })

            yield _sse_event("complete", {
                "type": "complete",
                "report": report_text,
                "sources": research_result.get("sources", []) if research_result else [],
                "agent_steps": final_agent_steps,
            })

        except Exception as e:
            logger.error(f"❌ SSE流式分析失败: {e}")
            yield _sse_event("error", {
                "type": "error",
                "content": f"分析执行失败: {str(e)}",
            })

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _sse_event(event_type: str, data: dict) -> str:
    """格式化一条 SSE 事件"""
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _run_agent_async(agent, query: str, context: dict = None) -> dict:
    """
    在线程池中运行同步 Agent，避免阻塞事件循环。
    每个 Agent 执行完后 yield 控制权，让 SSE 事件及时推送给前端。
    """
    loop = asyncio.get_event_loop()
    if context:
        result = await loop.run_in_executor(
            None, lambda: agent.run(query=query, context=context)
        )
    else:
        result = await loop.run_in_executor(
            None, lambda: agent.run(query=query)
        )
    # 让出控制权，确保前面的 SSE 事件已发送
    await asyncio.sleep(0.1)
    return result


@router.post("/chat", response_model=ChatResponse, tags=["对话"])
async def multi_turn_chat(request: ChatRequest):
    """
    多轮对话接口
    ==============
    支持上下文记忆的多轮对话。
    自动从短期记忆中获取历史上下文。

    参数:
        request: 对话请求

    返回:
        ChatResponse: 对话响应
    """
    # 记录请求
    logger.info(f"📩 多轮对话请求: {request.message[:50]}...")

    try:
        # 获取Supervisor
        supervisor = get_supervisor()

        # 如果提供了历史消息，保存到短期记忆
        if request.history:
            from memory.short_term import ShortTermMemory
            stm = ShortTermMemory()
            for msg in request.history:
                if msg.role == "user":
                    # 保存用户消息到记忆
                    stm.save_interaction(
                        session_id=request.session_id,
                        query=msg.content,
                        response="",  # 响应稍后更新
                    )

        # 获取短期记忆中的上下文
        from memory.short_term import ShortTermMemory
        stm = ShortTermMemory()
        context = stm.get_context_for_llm(request.session_id)

        # 构建完整的查询（包含上下文）
        if context:
            full_query = f"[历史上下文]\n{context}\n\n[当前问题]\n{request.message}"
        else:
            full_query = request.message

        # 调用Supervisor进行查询
        result = supervisor.query(
            question=full_query,
            session_id=request.session_id,
        )

        # 构建响应
        return ChatResponse(
            reply=result.get("answer", ""),
            sources=result.get("sources", []),
            status=result.get("status", "completed"),
        )

    except Exception as e:
        # 处理异常
        logger.error(f"❌ 多轮对话失败: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"对话处理失败: {str(e)}"
        )

@router.get("/chat/history", tags=["对话"])
async def get_chat_history(
    session_id: str = Query(default="default", description="会话标识符"),
    limit: int = Query(default=50, description="返回消息数量上限"),
):
    """
    获取对话历史
    ==============
    返回指定会话的历史对话记录。

    参数:
        session_id: 会话标识符
        limit: 返回消息数量上限

    返回:
        对话历史列表
    """
    logger.info(f"📜 请求对话历史: session={session_id}, limit={limit}")

    try:
        from memory.short_term import ShortTermMemory
        stm = ShortTermMemory()

        history = stm.get_history(session_id, last_n=limit)

        # 格式化为前端需要的消息格式
        messages = []
        for record in history:
            # 添加用户消息
            if record.get("query"):
                messages.append({
                    "id": str(record.get("timestamp", "")),
                    "role": "user",
                    "content": record["query"],
                    "timestamp": record.get("timestamp", ""),
                })
            # 添加助手回复
            if record.get("response"):
                messages.append({
                    "id": str(record.get("timestamp", "")) + "_reply",
                    "role": "assistant",
                    "content": record["response"],
                    "timestamp": record.get("timestamp", ""),
                    "sources": record.get("sources", []),
                })

        return {"messages": messages, "session_id": session_id}

    except Exception as e:
        logger.error(f"❌ 获取对话历史失败: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"获取对话历史失败: {str(e)}"
        )
