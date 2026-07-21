"""
API请求响应模型
===============
使用Pydantic定义API的请求和响应数据结构。
确保输入数据的验证和输出数据的格式化。
"""

# 导入Pydantic基类和字段
from pydantic import BaseModel, Field
# 导入类型提示
from typing import List, Optional, Dict, Any


# ===== 单轮问答模型 =====

class QueryRequest(BaseModel):
    """
    单轮问答请求模型
    ==================
    用于POST /query接口
    """
    # 用户问题（必填）
    question: str = Field(
        ...,  # ... 表示必填
        description="用户的问题",
        min_length=1,  # 最小长度1个字符
        max_length=2000,  # 最大长度2000字符
        examples=["当归的功效是什么？"]  # 示例值
    )
    # 会话ID（可选，默认为"default"）
    session_id: str = Field(
        default="default",
        description="会话标识符，用于关联上下文"
    )


class QueryResponse(BaseModel):
    """
    单轮问答响应模型
    ==================
    """
    # 回答内容
    answer: str = Field(description="系统回答")
    # 引用来源列表
    sources: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="引用来源列表"
    )
    # 执行状态
    status: str = Field(description="执行状态: completed/error")


# ===== 多Agent协作分析模型 =====

class AnalyzeRequest(BaseModel):
    """
    多Agent协作分析请求模型
    =========================
    用于POST /analyze接口
    """
    # 分析主题（必填，前端发送 question 字段）
    question: str = Field(
        ...,
        description="分析主题或问题",
        min_length=1,
        max_length=5000,
        examples=["分析四物汤的配伍原理和临床应用"]
    )
    # 会话ID
    session_id: str = Field(
        default="default",
        description="会话标识符"
    )


class AgentTrace(BaseModel):
    """
    Agent执行轨迹
    ===============
    记录每个Agent的执行状态
    """
    # Agent标识（与前端agentConfig key对应，如 researcher/analyst/writer/reviewer）
    agent: str = Field(description="Agent标识")
    # Agent显示名称（如 研究员/分析师/撰写员/核查员）
    agentName: str = Field(default="", description="Agent显示名称")
    # 执行状态: pending/running/completed/error
    status: str = Field(description="执行状态")
    # 该Agent的输出内容摘要
    content: str = Field(default="", description="输出内容摘要")
    # 是否通过（核查员专用）
    passed: Optional[bool] = Field(default=None, description="是否通过核查")


class AnalyzeResponse(BaseModel):
    """
    多Agent协作分析响应模型
    =========================
    """
    # 原始问题
    query: str = Field(description="原始分析主题")
    # 分析报告
    report: str = Field(description="完整分析报告")
    # Agent执行步骤（前端使用 agent_steps）
    agent_steps: List[AgentTrace] = Field(
        default_factory=list,
        description="各Agent的执行记录"
    )
    # 引用来源
    sources: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="引用来源列表"
    )
    # 元数据（耗时、重试次数等）
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="执行元数据"
    )
    # 执行状态
    status: str = Field(description="执行状态")


# ===== 多轮对话模型 =====

class ChatMessage(BaseModel):
    """
    单条对话消息
    =============
    """
    # 角色: user/assistant
    role: str = Field(description="消息角色: user或assistant")
    # 消息内容
    content: str = Field(description="消息内容")


class ChatRequest(BaseModel):
    """
    多轮对话请求模型
    ==================
    用于POST /chat接口
    """
    # 当前消息
    message: str = Field(
        ...,
        description="用户当前消息",
        min_length=1,
        max_length=2000
    )
    # 会话ID
    session_id: str = Field(
        default="default",
        description="会话标识符"
    )
    # 历史消息列表（可选，如果提供了短期记忆则不需要）
    history: Optional[List[ChatMessage]] = Field(
        default=None,
        description="历史对话消息列表"
    )


class ChatResponse(BaseModel):
    """
    多轮对话响应模型
    ==================
    """
    # 系统回复
    reply: str = Field(description="系统回复内容")
    # 引用来源
    sources: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="引用来源列表"
    )
    # 执行状态
    status: str = Field(description="执行状态")


# ===== 健康检查模型 =====

class HealthResponse(BaseModel):
    """
    健康检查响应模型
    ==================
    字段与前端 HealthStatus 类型对齐。
    """
    # 整体状态
    status: str = Field(description="整体服务状态: healthy/degraded/unhealthy")
    # API 服务是否正常
    api: bool = Field(description="API 服务状态")
    # 知识库是否可用
    knowledgeBase: bool = Field(description="知识库（ChromaDB）状态")
    # Agent 系统是否可用
    agents: bool = Field(description="Agent 系统状态")
    # 检查时间戳
    timestamp: str = Field(description="检查时间")
    # 版本号
    version: str = Field(default="1.0.0", description="版本号")
