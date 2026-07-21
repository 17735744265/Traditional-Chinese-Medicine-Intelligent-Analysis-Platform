"""
Agent基类模块
=============
定义所有Agent的通用基类，提供统一的：
- 工具注册接口
- Prompt模板管理
- LLM调用封装
- 日志记录
"""

# 导入日志记录器
import logging
# 导入时间模块，用于记录执行时间
import time
# 导入类型提示
from typing import List, Dict, Optional, Any, Callable
# 导入基类
from abc import ABC, abstractmethod

# 导入LangChain的ChatOpenAI，用于调用DeepSeek API
from langchain_openai import ChatOpenAI
# 导入LangChain的工具和消息类型
from langchain_core.tools import Tool
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage

# 导入配置
from config.settings import settings

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """
    Agent基类（抽象类）
    ====================
    所有具体Agent的父类，提供通用的Agent能力。

    子类需要实现：
    - get_system_prompt(): 返回该Agent的系统提示词
    - run(): Agent的主要执行逻辑

    基类提供：
    - LLM实例管理
    - 工具注册与管理
    - 统一的日志记录
    - token消耗统计
    """

    def __init__(
        self,
        # Agent名称，用于日志和追踪
        name: str,
        # Agent的角色描述
        role: str,
        # 额外注册的工具列表
        tools: Optional[List[Tool]] = None,
        # LLM温度参数（0-1，越低越确定）
        temperature: float = 0.3,
    ):
        # 保存Agent名称
        self.name = name
        # 保存角色描述
        self.role = role
        # 保存工具列表（如果未提供则初始化为空列表）
        self.tools: List[Tool] = tools or []
        # 保存温度参数
        self.temperature = temperature

        # LLM实例（延迟初始化）
        self._llm = None
        # 绑定工具后的LLM实例
        self._llm_with_tools = None

        # 统计信息
        # 总token消耗
        self.total_tokens = 0
        # 总调用次数
        self.total_calls = 0
        # 最近一次工具执行结果（用于来源追踪）
        self._last_tool_results: List[Dict] = []

        # 记录Agent初始化
        logger.info(f"🤖 Agent [{self.name}] 初始化完成，角色: {self.role}")

    def _get_llm(self) -> ChatOpenAI:
        """
        获取或创建LLM实例
        =====================
        使用Lazy初始化模式，首次调用时才创建LLM实例。
        配置为使用DeepSeek API（通过OpenAI兼容接口）。
        """
        # 检查LLM是否已初始化
        if self._llm is None:
            # 检查API Key是否已配置
            if not settings.DEEPSEEK_API_KEY:
                # API Key未配置，抛出错误
                raise ValueError(
                    "DEEPSEEK_API_KEY 未配置！请在 .env 文件中设置 DeepSeek API Key"
                )

            # 创建ChatOpenAI实例，配置为DeepSeek API
            self._llm = ChatOpenAI(
                # DeepSeek API Key
                api_key=settings.DEEPSEEK_API_KEY,
                # DeepSeek API基础URL
                base_url=settings.DEEPSEEK_BASE_URL,
                # 使用的模型名称
                model_name=settings.DEEPSEEK_MODEL_NAME,
                # 温度参数：控制输出的随机性
                temperature=self.temperature,
                # 请求超时时间（秒）
                request_timeout=60,
                # 最大重试次数
                max_retries=3,
            )

            # 如果有工具注册，则绑定工具到LLM
            if self.tools:
                # 使用bind_tools将工具绑定到LLM
                # 这样LLM在响应时可以调用这些工具（Function Calling）
                self._llm_with_tools = self._llm.bind_tools(self.tools)
                # 记录绑定的工具数量
                logger.info(f"🔧 Agent [{self.name}] 绑定了 {len(self.tools)} 个工具")
            else:
                # 没有工具时，直接使用普通LLM
                self._llm_with_tools = self._llm

            # 记录LLM初始化成功
            logger.info(
                f"🧠 Agent [{self.name}] LLM初始化成功: "
                f"模型={settings.DEEPSEEK_MODEL_NAME}, 温度={self.temperature}"
            )

        # 返回LLM实例
        return self._llm

    def call_llm(
        self,
        # 消息列表（包含system/user/assistant消息）
        messages: List,
        # 是否使用工具
        use_tools: bool = True,
    ) -> AIMessage:
        """
        统一的LLM调用接口
        =====================
        封装LLM调用逻辑，自动记录日志和统计token消耗。

        参数:
            messages: LangChain消息列表
            use_tools: 是否允许使用工具

        返回:
            AIMessage: LLM的响应消息
        """
        # 获取LLM实例
        llm = self._get_llm()

        # 选择是否使用带工具的LLM
        target_llm = self._llm_with_tools if use_tools else llm

        # 记录调用开始
        logger.info(f"📤 Agent [{self.name}] 调用LLM，消息数: {len(messages)}")
        # 记录开始时间
        start_time = time.time()

        try:
            # 调用LLM
            response = target_llm.invoke(messages)
            # 增加调用计数
            self.total_calls += 1

            # ===== Function Calling 工具执行循环 =====
            # 当LLM返回tool_calls时，需要：
            # 1. 执行工具函数
            # 2. 将工具结果作为ToolMessage返回给LLM
            # 3. LLM根据工具结果生成最终回答
            # 循环直到LLM不再调用工具（返回最终文本回复）
            max_tool_rounds = 5  # 最多5轮工具调用，防止死循环
            tool_round = 0
            # 收集所有工具执行的原始结果（用于来源追踪）
            self._last_tool_results = []

            while hasattr(response, 'tool_calls') and response.tool_calls and tool_round < max_tool_rounds:
                tool_round += 1
                logger.info(f"🔧 Agent [{self.name}] 第{tool_round}轮工具调用，共{len(response.tool_calls)}个tool_calls")

                # 将AI的tool_call消息加入对话历史
                messages.append(response)

                # 逐个执行工具调用
                for tool_call in response.tool_calls:
                    tool_name = tool_call["name"]
                    tool_args = tool_call["args"]
                    tool_id = tool_call["id"]

                    logger.info(f"🔧 执行工具: {tool_name}({tool_args})")

                    # 查找并执行工具
                    tool_result = self._execute_tool(tool_name, tool_args)

                    # 保存工具原始结果（用于来源追踪）
                    self._last_tool_results.append({
                        "tool_name": tool_name,
                        "tool_args": tool_args,
                        "raw_output": tool_result,
                    })

                    # 将工具结果作为ToolMessage加入消息列表
                    messages.append(ToolMessage(
                        content=tool_result,
                        tool_call_id=tool_id,
                    ))

                # 将带有工具结果的完整消息重新发送给LLM
                response = target_llm.invoke(messages)

            # 计算耗时
            elapsed = time.time() - start_time

            # 尝试获取token使用信息
            if hasattr(response, 'response_metadata'):
                # 从响应元数据中提取token使用量
                usage = response.response_metadata.get("token_usage", {})
                tokens = usage.get("total_tokens", 0)
                self.total_tokens += tokens
            else:
                tokens = 0

            # 记录调用结果
            logger.info(
                f"📥 Agent [{self.name}] LLM响应完成: "
                f"耗时={elapsed:.2f}s, tokens={tokens}, 工具轮次={tool_round}"
            )

            # 返回响应
            return response

        except Exception as e:
            # LLM调用失败
            elapsed = time.time() - start_time
            logger.error(
                f"❌ Agent [{self.name}] LLM调用失败: {e}, 耗时={elapsed:.2f}s"
            )
            # 抛出异常，由上层处理
            raise

    def _execute_tool(self, tool_name: str, tool_args: dict) -> str:
        """
        根据工具名称查找并执行工具
        ================================
        在已注册的工具列表中查找匹配的工具，传入参数并执行。

        参数:
            tool_name: 工具名称
            tool_args: 工具参数字典

        返回:
            str: 工具执行结果文本
        """
        for tool in self.tools:
            if tool.name == tool_name:
                try:
                    # LangChain Tool 的 invoke 方法接收参数字典
                    result = tool.invoke(tool_args)
                    return str(result)
                except Exception as e:
                    logger.error(f"❌ 工具 [{tool_name}] 执行失败: {e}")
                    return f"工具执行失败: {str(e)}"

        # 未找到匹配工具
        logger.warning(f"⚠️ 未找到工具: {tool_name}")
        return f"未找到工具: {tool_name}"

    def register_tool(self, tool: Tool) -> None:
        """
        注册新工具到Agent
        =====================

        参数:
            tool: LangChain Tool实例
        """
        # 将工具添加到工具列表
        self.tools.append(tool)
        # 重置LLM实例（需要重新绑定工具）
        self._llm = None
        self._llm_with_tools = None
        # 记录工具注册
        logger.info(f"🔧 Agent [{self.name}] 注册新工具: {tool.name}")

    def get_system_prompt(self, query: str = "") -> str:
        """
        获取Agent的系统提示词
        =========================
        子类必须实现此方法，定义自己的系统提示词。
        v2.0：支持可选的query参数，用于PromptBuilder模板变量注入。

        参数:
            query: 用户问题（可选），用于注入到Prompt模板中

        返回:
            str: 系统提示词文本
        """
        # 抽象方法，子类必须实现
        raise NotImplementedError("子类必须实现 get_system_prompt 方法")

    @abstractmethod
    def run(self, query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Agent的主要执行方法
        =====================
        子类必须实现此方法，定义Agent的具体行为。

        参数:
            query: 输入查询/任务
            context: 上下文信息（如其他Agent的输出）

        返回:
            Dict: 执行结果字典
        """
        # 抽象方法，子类必须实现
        pass

    def get_stats(self) -> Dict[str, Any]:
        """
        获取Agent的统计信息
        =======================

        返回:
            Dict: 包含调用次数、token消耗等统计信息
        """
        # 返回统计数据
        return {
            "agent_name": self.name,  # Agent名称
            "role": self.role,  # 角色描述
            "total_calls": self.total_calls,  # 总调用次数
            "total_tokens": self.total_tokens,  # 总token消耗
            "tools_count": len(self.tools),  # 工具数量
        }

    def __repr__(self) -> str:
        """
        Agent的字符串表示
        =====================
        用于日志和调试输出。
        """
        return f"<Agent: {self.name} ({self.role})>"
