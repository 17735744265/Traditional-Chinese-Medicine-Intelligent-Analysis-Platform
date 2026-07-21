"""
中医药研究员Agent
=================
负责检索和整理中医药知识，包括：
- 中医典籍内容检索
- 方剂知识查询
- 药材信息检索
- 输出结构化的知识摘要
"""

# 导入日志记录器
import logging
# 导入类型提示
from typing import List, Dict, Optional, Any

# 导入LangChain消息类型
from langchain_core.messages import SystemMessage, HumanMessage
# 导入正则表达式和JSON
import re
import json

# 导入Agent基类
from agents.base_agent import BaseAgent

# 导入优化版Prompt模块（v2.0：模板化 + 变量注入 + 防注入）
from prompts.prompt_builder import PromptBuilder
from prompts.agent_prompts import RESEARCHER_PROMPT

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class TCMResearcherAgent(BaseAgent):
    """
    中医药研究员Agent
    ==================
    职责：
    1. 根据用户问题，使用RAG工具检索中医知识库
    2. 从检索结果中提取关键信息
    3. 输出结构化的知识摘要（包含来源标注）

    输入：用户的中医药问题
    输出：结构化的知识摘要 + 引用来源
    """

    def __init__(self, tools: Optional[List] = None):
        # 调用父类初始化
        super().__init__(
            name="中医研究员",  # Agent名称
            role="中医药知识检索与整理",  # 角色描述
            tools=tools,  # RAG检索工具
            temperature=0.2,  # 较低温度：需要准确的知识回答
        )

        # 存储最近一次检索的来源信息
        self.last_sources: List[Dict] = []

        # 记录初始化完成
        logger.info("📚 中医药研究员Agent初始化完成")

    def get_system_prompt(self, query: str = "") -> str:
        """
        使用PromptBuilder生成系统提示词（v2.0优化版）
        ================================================
        改进点：
        - 使用模板化渲染，支持变量注入（query、few_shot等）
        - 自动防注入清洗，转义用户输入中的特殊标记
        - 版本管理：RESEARCHER_PROMPT带版本号，便于追踪和回滚
        """
        builder = PromptBuilder(template=RESEARCHER_PROMPT)
        return builder.build(variables={"query": query})

    def run(self, query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        执行研究任务
        ===============
        流程：
        1. 构建消息（系统提示 + 用户问题）
        2. 调用LLM进行知识检索和整理
        3. 提取来源信息
        4. 返回结构化结果

        参数:
            query: 用户的中医药问题
            context: 上下文（如Supervisor传递的额外信息）

        返回:
            Dict: 包含摘要内容和来源信息的结果字典
        """
        # 记录任务开始
        logger.info(f"📚 研究员开始处理问题: {query[:50]}...")

        try:
            # 构建系统消息（使用PromptBuilder模板化渲染，注入query变量）
            system_msg = SystemMessage(content=self.get_system_prompt(query=query))

            # 构建用户消息
            # 如果有上下文信息，将其附加到用户问题中
            if context:
                # 将上下文信息加入用户消息
                user_content = f"## 问题\n{query}\n\n## 背景信息\n{context.get('background', '')}"
            else:
                # 无上下文，直接使用原始问题
                user_content = query

            user_msg = HumanMessage(content=user_content)

            # 构建消息列表
            messages = [system_msg, user_msg]

            # 调用LLM（使用工具以支持RAG检索）
            logger.info(f"研究员 call_llm 开始，tools数量={len(self.tools)}")
            response = self.call_llm(messages, use_tools=True)
            logger.info(f"研究员 call_llm 完成, tool_results长度={len(self._last_tool_results)}")
            for idx, tr in enumerate(self._last_tool_results):
                raw = tr.get("raw_output", "")
                logger.debug(f"tool_result[{idx}] tool_name={tr.get('tool_name','?')}, raw前200={raw[:200]}")

            # 提取响应内容
            content = response.content

            # 优先从工具原始输出中提取结构化来源信息
            sources = self._extract_sources_from_tools()
            logger.info(f"从工具提取到 {len(sources)} 条来源")
            # 如果工具来源为空，尝试从LLM输出中补充提取
            if not sources:
                sources = self._extract_sources(content)
            # 保存来源信息
            self.last_sources = sources

            # 构建返回结果
            result = {
                "agent": self.name,  # Agent名称
                "query": query,  # 原始问题
                "summary": content,  # 知识摘要
                "sources": sources,  # 引用来源列表
                "status": "completed",  # 执行状态
            }

            # 记录完成
            logger.info(
                f"✅ 研究员完成任务，提取到 {len(sources)} 条来源信息"
            )

            # 返回结果
            return result

        except Exception as e:
            # 执行失败
            logger.error(f"❌ 研究员执行失败: {e}")
            # 返回错误结果
            return {
                "agent": self.name,
                "query": query,
                "summary": f"检索失败: {str(e)}",
                "sources": [],
                "status": "error",
                "error": str(e),
            }

    def _extract_sources_from_tools(self) -> List[Dict]:
        """
        从工具原始输出中提取结构化来源信息
        ======================================
        从 _last_tool_results 的工具输出文本中提取JSON元数据块。
        工具输出末尾包含：
            ===SOURCE_METADATA_START===
            [{"id":1,"source":"xxx.txt","score":0.634,"snippet":"..."}]
            ===SOURCE_METADATA_END===

        输出格式与前端 SourceCitation 类型对齐：
        {id, title, source, snippet, confidence}

        返回:
            List[Dict]: 结构化来源列表
        """
        sources = []

        # 从 base_agent 收集的工具原始输出中提取
        tool_results = getattr(self, '_last_tool_results', [])
        logger.info(f"_extract_sources_from_tools 进入! tool_results长度={len(tool_results)}")
        logger.info(f"📚 工具原始结果数量: {len(tool_results)}")

        for tool_result in tool_results:
            raw_output = tool_result.get("raw_output", "")
            logger.info(f"📚 工具原始输出长度: {len(raw_output)} 字符")

            # 提取JSON元数据块（使用[\s\S]*?匹配包含换行符的JSON内容）
            metadata_match = re.search(
                r'===SOURCE_METADATA_START===\s*\n\s*([\s\S]*?)\s*\n\s*===SOURCE_METADATA_END===',
                raw_output,
            )

            if metadata_match:
                try:
                    metadata_items = json.loads(metadata_match.group(1))
                    logger.info(f" JSON元数据解析成功，共 {len(metadata_items)} 条")

                    for item in metadata_items:
                        source_file = item.get("source", "unknown")
                        doc_title = source_file.replace('.txt', '').replace('_', ' ')
                        snippet = re.sub(r'\s+', ' ', item.get("snippet", ""))[:200]
                        score = item.get("score", 0)

                        sources.append({
                            "id": str(item.get("id", len(sources) + 1)),
                            "title": doc_title,
                            "source": f"知识库 · {doc_title}",
                            "snippet": snippet,
                            "confidence": round(score, 2),
                        })
                except json.JSONDecodeError as e:
                    logger.warning(f"📚 JSON元数据解析失败: {e}")
            else:
                logger.warning("📚 未在工具输出中找到SOURCE_METADATA标记")

                # fallback: 正则解析文本格式
                pattern = r'【来源(\d+)】\(文件:\s*([^,]+),\s*相关度:\s*([\d.]+)'
                for match in re.finditer(pattern, raw_output):
                    idx, source_file, score = match.group(1), match.group(2).strip(), float(match.group(3))
                    doc_title = source_file.replace('.txt', '').replace('_', ' ')
                    sources.append({
                        "id": str(idx),
                        "title": doc_title,
                        "source": f"知识库 · {doc_title}",
                        "snippet": "",
                        "confidence": round(score, 2),
                    })

        logger.info(f" 最终提取到 {len(sources)} 条来源信息")
        return sources

    def _extract_sources(self, content: str) -> List[Dict]:
        """
        从LLM输出中提取来源信息（fallback方法）
        ==========================================
        当工具未返回 SOURCE_METADATA 时，从 LLM 输出的文本中
        智能解析来源标注。输出格式与前端 SourceCitation 类型对齐。

        参数:
            content: LLM输出的文本内容

        返回:
            List[Dict]: 格式为 {id, title, source, snippet, confidence}
        """
        sources = []

        # 模式1：匹配 "【来源N】(文件: xxx, 相关度: 0.xxx)" 格式
        pattern1 = re.compile(
            r'【来源(\d+)】\s*\(\s*文件:\s*([^,]+),\s*相关度:\s*([\d.]+)\s*\)',
        )
        for match in pattern1.finditer(content):
            idx, source_file, score = match.groups()
            doc_title = source_file.strip().replace('.txt', '').replace('_', ' ')
            sources.append({
                "id": str(idx),
                "title": doc_title,
                "source": f"知识库 · {doc_title}",
                "snippet": "",
                "confidence": round(float(score), 2),
            })

        # 模式2：匹配 "[文档N] 文件名" 或 "[N] 文件名" 格式
        pattern2 = re.compile(r'\[文档\s*(\d+)\]\s*(.+?)(?:[，,。\n]|$)')
        for match in pattern2.finditer(content):
            idx, doc_name = match.groups()
            doc_title = doc_name.strip().replace('.txt', '').replace('_', ' ')
            # 避免重复添加
            if not any(s["id"] == str(idx) for s in sources):
                sources.append({
                    "id": str(idx),
                    "title": doc_title,
                    "source": f"知识库 · {doc_title}",
                    "snippet": "",
                    "confidence": 0.0,
                })

        # 模式3：匹配 "[来源: xxx]" 或 "[来源：xxx]"
        pattern3 = re.compile(r'\[来源[：:]\s*(.+?)\]')
        for i, match in enumerate(pattern3.finditer(content), start=len(sources) + 1):
            doc_name = match.group(1).strip().replace('.txt', '').replace('_', ' ')
            sources.append({
                "id": str(i),
                "title": doc_name,
                "source": f"知识库 · {doc_name}",
                "snippet": "",
                "confidence": 0.0,
            })

        logger.info(f"📚 从LLM输出中提取到 {len(sources)} 条来源（fallback模式）")
        return sources
