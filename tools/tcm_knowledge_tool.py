"""
中医知识查询工具
================
将RAG检索封装为LangChain Tool，供Agent通过Function Calling调用。

Agent可以在推理过程中主动调用此工具来检索中医药知识。
"""

# 导入日志记录器
import logging
# 导入JSON模块（用于在输出末尾附加结构化元数据）
import json
# 导入类型提示
from typing import Optional

# 导入LangChain Tool
from langchain_core.tools import Tool

# 导入检索器和重排序器
from core.retriever import HybridRetriever
from core.reranker import BGEReranker

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


def create_tcm_knowledge_tool(
    retriever: HybridRetriever,
    reranker: Optional[BGEReranker] = None,
) -> Tool:
    """
    创建中医知识查询工具
    ========================
    将RAG检索流程封装为LangChain Tool。

    参数:
        retriever: 混合检索器实例
        reranker: 重排序器实例（可选）

    返回:
        Tool: LangChain工具实例
    """

    def search_tcm_knowledge(query: str) -> str:
        """
        中医知识检索函数
        ===================
        根据查询检索中医药知识库。

        参数:
            query: 检索查询文本

        返回:
            str: 检索到的知识文本（末尾附带结构化JSON元数据）
        """
        # 记录检索请求
        logger.info(f"[工具] 中医知识检索: {query[:50]}...")

        try:
            # 执行混合检索
            results = retriever.retrieve(query)
            logger.info(f"[工具] 检索结果: results数量={len(results) if results else 0}")

            # 如果没有检索结果
            if not results:
                logger.info(" [工具] 未检索到相关知识")
                return "未在知识库中找到相关信息。"

            # 如果有重排序器，进行重排序
            if reranker is not None:
                results = reranker.rerank(query, results)

            # 将检索结果格式化为文本
            formatted_parts = []
            metadata_items = []
            for i, result in enumerate(results, 1):
                text = result.get("text", "")
                source = result.get("source", "unknown")
                score = result.get("score", 0)
                rerank_score = result.get("rerank_score", None)

                # 构建格式化的结果文本（供LLM阅读理解）
                part = f"【来源{i}】(文件: {source}, 相关度: {score:.3f}"
                if rerank_score is not None:
                    part += f", 重排分: {rerank_score:.3f}"
                part += f")\n{text}\n"

                formatted_parts.append(part)

                # 构建结构化元数据（供来源追踪提取）
                metadata_items.append({
                    "id": i,
                    "source": source,
                    "score": round(score, 3),
                    "snippet": text[:300],
                })

            # 合并所有结果
            formatted_text = "\n---\n".join(formatted_parts)

            # 在末尾附加JSON元数据块（用特殊标记包裹，便于正则提取）
            metadata_json = json.dumps(metadata_items, ensure_ascii=False)
            formatted_text += f"\n\n===SOURCE_METADATA_START===\n{metadata_json}\n===SOURCE_METADATA_END===\n"

            logger.info(f"[工具] 输出完毕: metadata_items={len(metadata_items)}条, 总长度={len(formatted_text)}字符")
            logger.debug(f"[工具] JSON块预览: {metadata_json[:200]}")

            # 记录检索结果
            logger.info(f"🔧 [工具] 检索到 {len(results)} 条相关知识")

            return formatted_text

        except Exception as e:
            # 检索失败
            logger.error(f"❌ [工具] 中医知识检索失败: {e}")
            return f"知识检索失败: {str(e)}"

    # 创建并返回LangChain Tool
    return Tool(
        name="search_tcm_knowledge",  # 工具名称（Agent通过此名称调用）
        description=(  # 工具描述（告诉Agent何时使用此工具）
            "搜索中医药知识库，获取中医典籍、方剂、药材等相关知识。"
            "输入查询关键词或问题，返回相关知识片段及其来源。"
            "当需要查找中医药专业知识时使用此工具。"
        ),
        func=search_tcm_knowledge,  # 工具函数
    )
