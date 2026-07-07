"""
长期记忆模块
============
使用向量数据库存储对话摘要，实现跨会话的知识检索。

设计思路：
- 每次对话结束后，将对话摘要存入向量库
- 新对话开始时，检索相关历史摘要作为上下文
- 实现"记住用户之前问过什么"的能力
"""

# 导入日志记录器
import logging
# 导入时间模块
import time
# 导入类型提示
from typing import List, Dict, Optional, Any

# 导入配置
from config.settings import settings
# 导入向量库
from core.vectorstore import VectorStore
# 导入嵌入模型
from core.embedding import BGEEmbedding

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class LongTermMemory:
    """
    长期记忆管理类
    ================
    使用ChromaDB存储对话摘要，支持语义检索。

    功能：
    1. 保存对话摘要（自动向量化）
    2. 跨会话检索相关历史
    3. 支持按时间范围过滤
    """

    def __init__(
        self,
        # 向量库实例
        vector_store: Optional[VectorStore] = None,
        # 嵌入模型实例
        embedder: Optional[BGEEmbedding] = None,
        # 集合名称
        collection_name: Optional[str] = None,
    ):
        # 保存集合名称
        self.collection_name = collection_name or settings.LONG_TERM_COLLECTION

        # 初始化向量库（使用独立的集合，与知识库分开）
        self.vector_store = vector_store or VectorStore(
            collection_name=self.collection_name
        )

        # 初始化嵌入模型
        self.embedder = embedder or BGEEmbedding()

        # 记录初始化
        logger.info(f"🧠 长期记忆初始化完成，集合: {self.collection_name}")

    def save_summary(
        self,
        # 会话ID
        session_id: str,
        # 对话摘要文本
        summary: str,
        # 原始问题
        query: str,
        # 额外元数据
        metadata: Optional[Dict] = None,
    ) -> None:
        """
        保存对话摘要到长期记忆
        ==========================

        参数:
            session_id: 会话标识
            summary: 对话摘要
            query: 原始问题
            metadata: 额外信息
        """
        # 检查摘要是否为空
        if not summary or not summary.strip():
            logger.warning("⚠️ 摘要为空，跳过保存")
            return

        try:
            # 生成唯一ID：使用时间戳 + session_id
            memory_id = f"ltm_{session_id}_{int(time.time())}"

            # 构建元数据
            meta = {
                "session_id": session_id,  # 会话ID
                "query": query,  # 原始问题
                "timestamp": time.time(),  # 时间戳
                "type": "conversation_summary",  # 类型标识
            }

            # 合并额外元数据
            if metadata:
                meta.update(metadata)

            # 将摘要编码为向量
            embedding = self.embedder.embed(summary)

            # 存入向量库
            self.vector_store.add_documents(
                ids=[memory_id],
                documents=[summary],
                embeddings=[embedding],
                metadatas=[meta],
            )

            # 记录保存成功
            logger.info(f"💾 长期记忆保存成功: id={memory_id}, session={session_id}")

        except Exception as e:
            # 保存失败
            logger.error(f"❌ 长期记忆保存失败: {e}")

    def search_related(
        self,
        # 查询文本
        query: str,
        # 返回结果数
        top_k: int = 3,
    ) -> List[Dict]:
        """
        检索相关的历史对话摘要
        ============================

        参数:
            query: 查询文本
            top_k: 返回数量

        返回:
            List[Dict]: 相关的历史摘要列表
        """
        try:
            # 将查询编码为向量
            query_embedding = self.embedder.embed(query)

            # 在长期记忆向量库中检索
            results = self.vector_store.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
            )

            # 解析结果
            memories = []
            if results and results.get("ids") and results["ids"][0]:
                for i, doc_id in enumerate(results["ids"][0]):
                    # 获取文档文本
                    text = results["documents"][0][i] if results["documents"] else ""
                    # 获取距离
                    distance = results["distances"][0][i] if results["distances"] else 1.0
                    # 转换为相似度
                    similarity = 1.0 - distance
                    # 获取元数据
                    meta = results["metadatas"][0][i] if results["metadatas"] else {}

                    # 构建记忆记录
                    memories.append({
                        "id": doc_id,
                        "summary": text,
                        "similarity": similarity,
                        "session_id": meta.get("session_id", ""),
                        "query": meta.get("query", ""),
                        "timestamp": meta.get("timestamp", 0),
                    })

            # 记录检索结果
            logger.info(f"🔍 长期记忆检索: 查询='{query[:30]}...', 找到 {len(memories)} 条")

            return memories

        except Exception as e:
            # 检索失败
            logger.error(f"❌ 长期记忆检索失败: {e}")
            return []

    def get_context_for_llm(
        self,
        query: str,
        top_k: int = 3,
        # 最低相似度阈值
        min_similarity: float = 0.6,
    ) -> str:
        """
        获取适合传给LLM的长期记忆上下文
        ======================================

        参数:
            query: 当前查询
            top_k: 检索数量
            min_similarity: 最低相似度

        返回:
            str: 格式化的历史记忆文本
        """
        # 检索相关历史
        memories = self.search_related(query, top_k)

        # 过滤低相似度的结果
        relevant = [m for m in memories if m["similarity"] >= min_similarity]

        # 如果没有相关记忆
        if not relevant:
            return ""

        # 构建上下文文本
        context_parts = ["以下是之前对话中的相关信息："]
        for i, memory in enumerate(relevant, 1):
            # 格式化每条记忆
            context_parts.append(
                f"  {i}. 之前的问题: {memory['query']}\n"
                f"     回答摘要: {memory['summary']}"
            )

        return "\n".join(context_parts)

    def get_stats(self) -> Dict[str, Any]:
        """
        获取长期记忆统计信息
        """
        try:
            count = self.vector_store.get_count()
            return {
                "total_memories": count,
                "collection": self.collection_name,
            }
        except Exception as e:
            return {"total_memories": 0, "error": str(e)}
