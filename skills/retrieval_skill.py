"""
知识检索技能 (KnowledgeRetrievalSkill)
========================================
封装RAG检索的完整流程：查询理解 → 混合检索 → 重排序 → 结果格式化

为什么封装为Skill而不是直接调用Retriever：
- Retriever只做"查询→文档列表"这一步
- Skill封装了"查询预处理→检索→重排→过滤→格式化"的完整链路
- Agent只需调用 skill.execute(query=xxx)，不需要关心内部细节

输入:
    query: str — 用户原始问题
    top_k: int — 期望返回的文档数量（默认5）
    min_similarity: float — 最低相似度阈值（默认0.5）

输出:
    documents: List[Dict] — 检索到的文档列表
    query_expanded: str — 扩展后的查询（如有）
    retrieval_stats: Dict — 检索统计（命中数、耗时等）
"""

import logging
from typing import Dict, Optional, Any

from skills.base_skill import BaseSkill

logger = logging.getLogger(__name__)


class KnowledgeRetrievalSkill(BaseSkill):
    """
    知识检索技能

    内部流程:
    1. 查询预处理：jieba分词 + 去停用词 + 中医术语保留
    2. 混合检索：BM25(稀疏) + Dense(密集) 并行检索
    3. RRF融合：加权融合两路结果（dense=0.6, bm25=0.4）
    4. Rerank重排序：Cross-Encoder精排
    5. 阈值过滤：去除相似度低于min_similarity的结果
    6. 格式化输出：统一为 {content, source, score, doc_id} 格式
    """

    name = "knowledge_retrieval"

    def __init__(self, retriever, reranker, embedder=None):
        """
        初始化检索技能

        参数:
            retriever: HybridRetriever实例 — 混合检索器
            reranker: BGEReranker实例 — 重排序器
            embedder: BGEEmbedding实例 — 嵌入模型（可选）
        """
        super().__init__()
        self.retriever = retriever      # 混合检索器
        self.reranker = reranker        # 重排序器
        self.embedder = embedder        # 嵌入模型

        logger.info("🔧 KnowledgeRetrievalSkill 初始化完成")

    def validate(self, **kwargs) -> Optional[str]:
        """
        输入校验

        检查:
        - query不能为空
        - query长度不能过短（至少2个字符）
        """
        query = kwargs.get("query", "")
        if not query or len(query.strip()) < 2:
            return "query不能为空且至少2个字符"
        return None

    def _execute(self, **kwargs) -> Dict:
        """
        核心检索逻辑

        参数:
            query: str — 用户问题
            top_k: int — 返回文档数（默认5）
            min_similarity: float — 最低相似度（默认0.5）

        返回:
            Dict: 包含documents列表和retrieval_stats统计信息
        """
        query = kwargs.get("query")
        top_k = kwargs.get("top_k", 5)
        min_similarity = kwargs.get("min_similarity", 0.5)

        logger.info(f"📚 检索开始: query='{query[:30]}...', top_k={top_k}")

        # 第一步：混合检索（BM25 + Dense并行）
        # retriever内部已实现RRF融合，返回按融合分数排序的结果
        raw_docs = self.retriever.hybrid_search(
            query=query,
            top_k=top_k * 2,  # 取2倍数量，留给rerank过滤
        )

        logger.info(f"📊 混合检索命中 {len(raw_docs)} 篇文档")

        # 第二步：Rerank重排序（如果重排序器可用）
        if self.reranker and raw_docs:
            reranked_docs = self.reranker.rerank(
                query=query,
                documents=raw_docs,
                top_k=top_k,
            )
            logger.info(f"🔄 Rerank完成，保留 {len(reranked_docs)} 篇")
        else:
            # 无reranker时，直接截取前top_k个
            reranked_docs = raw_docs[:top_k]

        # 第三步：阈值过滤
        # 去除相似度低于min_similarity的结果
        filtered_docs = [
            doc for doc in reranked_docs
            if doc.get("score", 0) >= min_similarity
        ]

        # 第四步：格式化输出
        documents = []
        for i, doc in enumerate(filtered_docs):
            documents.append({
                "doc_id": i,                          # 文档序号（用于来源标注）
                "content": doc.get("page_content", ""),  # 文档内容
                "source": doc.get("metadata", {}).get("source", "未知"),  # 来源文件
                "score": round(doc.get("score", 0), 4),  # 相似度分数
            })

        # 构建返回结果
        result = {
            "documents": documents,
            "retrieval_stats": {
                "total_hits": len(raw_docs),           # 混合检索总命中数
                "reranked_count": len(reranked_docs),  # rerank后数量
                "filtered_count": len(documents),      # 阈值过滤后数量
                "top_score": documents[0]["score"] if documents else 0,
                "query": query,
            },
        }

        logger.info(
            f"✅ 检索完成: {len(documents)} 篇通过筛选, "
            f"最高分={result['retrieval_stats']['top_score']}"
        )

        return result
