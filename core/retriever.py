"""
混合检索模块
============
实现BM25稀疏检索 + Dense稠密检索的融合检索策略。

设计思路：
1. Dense检索（ChromaDB）：语义相似度高，但可能忽略关键词精确匹配
2. BM25稀疏检索：关键词精确匹配好，但不理解语义
3. 融合两者优势，取长补短
4. 相似度阈值过滤：cosine < 0.75 判定无相关文档，返回兜底回复
"""

# 导入日志记录器
import logging
# 导入类型提示
from typing import List, Dict, Optional, Tuple, Any
# 导入numpy用于向量运算
import numpy as np

# 导入配置
from config.settings import settings
# 导入向量库
from core.vectorstore import VectorStore
# 导入嵌入模型
from core.embedding import BGEEmbedding

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class HybridRetriever:
    """
    混合检索器
    ==========
    融合BM25稀疏检索和Dense稠密检索的结果，
    使用加权融合策略（Reciprocal Rank Fusion）合并排序。

    工作流程：
    1. 分别执行BM25和Dense检索
    2. 使用RRF算法融合两路结果
    3. 应用相似度阈值过滤
    4. 返回最终结果
    """

    def __init__(
        self,
        # 向量库实例
        vector_store: Optional[VectorStore] = None,
        # 嵌入模型实例
        embedder: Optional[BGEEmbedding] = None,
        # Dense检索权重（0-1之间，BM25权重=1-Dense权重）
        dense_weight: float = 0.6,
        # 相似度阈值
        similarity_threshold: Optional[float] = None,
    ):
        # 保存向量库实例，如果未提供则创建新实例
        self.vector_store = vector_store or VectorStore()
        # 保存嵌入模型实例，如果未提供则创建新实例
        self.embedder = embedder or BGEEmbedding()
        # 保存Dense检索权重
        self.dense_weight = dense_weight
        # BM25权重 = 1 - Dense权重
        self.bm25_weight = 1.0 - dense_weight
        # 相似度阈值，低于此值判定无相关文档
        self.similarity_threshold = similarity_threshold or settings.SIMILARITY_THRESHOLD
        # 检索返回数量
        self.top_k = settings.TOP_K

        # BM25索引实例（延迟构建）
        self._bm25_index = None
        # BM25语料库（存储所有文档文本）
        self._corpus: List[str] = []
        # 语料库对应的元数据
        self._corpus_metadata: List[Dict] = []

        # 记录初始化信息
        logger.info(
            f"🔀 HybridRetriever 初始化: "
            f"Dense权重={self.dense_weight}, BM25权重={self.bm25_weight}, "
            f"阈值={self.similarity_threshold}"
        )

    def _build_bm25_index(self):
        """
        构建BM25索引
        ===============
        从向量库中加载所有文档，使用jieba分词后构建BM25索引。
        BM25需要全量语料才能工作，因此在首次检索时构建。
        """
        # 检查BM25索引是否已构建
        if self._bm25_index is not None:
            return

        # 检查向量库是否为空
        if self.vector_store.get_count() == 0:
            logger.warning("⚠️ 向量库为空，无法构建BM25索引")
            return

        try:
            # 导入BM25库
            from rank_bm25 import BM25Okapi
            # 导入中文分词库
            import jieba

            # 从向量库获取所有文档
            # 使用get方法获取全部数据
            collection = self.vector_store._collection
            # 获取所有文档数据和元数据
            all_data = collection.get(include=["documents", "metadatas"])

            # 存储语料库文本
            self._corpus = all_data["documents"] or []
            # 存储元数据
            self._corpus_metadata = all_data["metadatas"] or [{}] * len(self._corpus)

            # 对中文文本进行分词
            # jieba分词后以空格连接，BM25需要分词后的token列表
            tokenized_corpus = []
            for doc in self._corpus:
                # 使用jieba精确模式分词
                tokens = list(jieba.cut(doc, cut_all=False))
                # 将分词结果加入语料
                tokenized_corpus.append(tokens)

            # 构建BM25索引
            # BM25Okapi是BM25的改进版本，效果优于标准BM25
            self._bm25_index = BM25Okapi(tokenized_corpus)

            # 记录构建成功
            logger.info(f"✅ BM25索引构建完成，语料量: {len(self._corpus)}")

        except ImportError as e:
            # 依赖库未安装
            logger.error(f"❌ BM25索引构建失败，缺少依赖: {e}")
            raise
        except Exception as e:
            # 其他异常
            logger.error(f"❌ BM25索引构建失败: {e}")
            raise

    def retrieve(
        self,
        # 查询文本
        query: str,
        # 返回结果数量
        top_k: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        执行混合检索
        ===============
        融合BM25和Dense两路检索结果，返回排序后的文档列表。

        参数:
            query: 查询文本
            top_k: 返回结果数量

        返回:
            List[Dict]: 检索结果列表，每个元素包含：
                - text: 文档文本
                - score: 融合分数
                - metadata: 文档元数据
                - source: 来源文件
        """
        # 使用配置的top_k或传入的top_k
        k = top_k or self.top_k

        # 检查查询文本是否为空
        if not query or not query.strip():
            logger.warning("⚠️ 查询文本为空")
            return []

        # ===== 第一步：执行Dense检索 =====
        dense_results = self._dense_retrieve(query, n_results=k * 2)
        # 记录Dense检索结果数
        logger.info(f"[Dense] 检索返回 {len(dense_results)} 条结果")

        # ===== 第二步：执行BM25检索 =====
        bm25_results = self._bm25_retrieve(query, top_n=k * 2)
        # 记录BM25检索结果数
        logger.info(f"[BM25] 检索返回 {len(bm25_results)} 条结果")

        # ===== 第三步：融合两路结果 =====
        # 使用Reciprocal Rank Fusion (RRF) 算法融合
        fused_results = self._reciprocal_rank_fusion(
            dense_results, bm25_results
        )

        # ===== 第四步：相似度阈值过滤 =====
        # 过滤掉相似度低于阈值的结果
        filtered_results = self._filter_by_threshold(fused_results)

        # 记录最终结果数
        logger.info(
            f"📊 融合后 {len(fused_results)} 条，"
            f"阈值过滤后 {len(filtered_results)} 条"
        )

        # 取top_k条结果返回
        return filtered_results[:k]

    def _dense_retrieve(
        self,
        query: str,
        n_results: int = 20,
    ) -> List[Dict[str, Any]]:
        """
        执行Dense（稠密向量）检索
        ==============================
        使用BGE-m3将查询文本编码为向量，然后在ChromaDB中检索最相似的文档。

        参数:
            query: 查询文本
            n_results: 返回结果数

        返回:
            List[Dict]: 检索结果列表
        """
        try:
            # 将查询文本编码为向量
            query_embedding = self.embedder.embed(query)

            # 在向量库中检索
            results = self.vector_store.query(
                query_embeddings=[query_embedding],
                n_results=n_results,
            )

            # 解析检索结果
            dense_results = []
            # 检查结果是否为空
            if results and results.get("ids") and results["ids"][0]:
                # 遍历每条结果
                for i, doc_id in enumerate(results["ids"][0]):
                    # 获取文档文本
                    text = results["documents"][0][i] if results["documents"] else ""
                    # 获取距离（ChromaDB使用余弦距离 = 1 - cosine_similarity）
                    distance = results["distances"][0][i] if results["distances"] else 1.0
                    # 转换为余弦相似度
                    similarity = 1.0 - distance
                    # 获取元数据
                    metadata = results["metadatas"][0][i] if results["metadatas"] else {}

                    # 构建结果字典
                    dense_results.append({
                        "id": doc_id,  # 文档ID
                        "text": text,  # 文档文本
                        "score": similarity,  # 余弦相似度分数
                        "metadata": metadata,  # 元数据
                        "source": metadata.get("source_file", "unknown"),  # 来源文件
                    })

            # 返回Dense检索结果
            return dense_results

        except Exception as e:
            # Dense检索失败，记录错误但不中断（BM25仍可工作）
            logger.error(f"❌ Dense检索失败: {e}")
            return []

    def _bm25_retrieve(
        self,
        query: str,
        top_n: int = 20,
    ) -> List[Dict[str, Any]]:
        """
        执行BM25稀疏检索
        ====================
        使用BM25算法进行关键词精确匹配检索。

        参数:
            query: 查询文本
            top_n: 返回结果数

        返回:
            List[Dict]: 检索结果列表
        """
        try:
            # 确保BM25索引已构建
            self._build_bm25_index()

            # 检查BM25索引是否存在
            if self._bm25_index is None:
                logger.warning("⚠️ BM25索引未构建，跳过BM25检索")
                return []

            # 导入jieba分词
            import jieba

            # 对查询文本进行分词
            query_tokens = list(jieba.cut(query, cut_all=False))

            # 执行BM25检索，获取所有文档的BM25分数
            scores = self._bm25_index.get_scores(query_tokens)

            # 获取分数最高的top_n个文档的索引
            top_indices = np.argsort(scores)[::-1][:top_n]

            # 构建BM25检索结果
            bm25_results = []
            for idx in top_indices:
                # 获取该文档的BM25分数
                score = scores[idx]
                # 分数为0的跳过（无匹配）
                if score <= 0:
                    continue

                # 构建结果字典
                bm25_results.append({
                    "id": f"bm25_{idx}",  # BM25结果使用特殊ID
                    "text": self._corpus[idx],  # 文档文本
                    "score": float(score),  # BM25分数
                    "metadata": self._corpus_metadata[idx] if idx < len(self._corpus_metadata) else {},
                    "source": (self._corpus_metadata[idx].get("source_file", "unknown")
                               if idx < len(self._corpus_metadata) else "unknown"),
                })

            # 返回BM25结果
            return bm25_results

        except Exception as e:
            # BM25检索失败，不影响Dense检索
            logger.error(f"❌ BM25检索失败: {e}")
            return []

    def _reciprocal_rank_fusion(
        self,
        dense_results: List[Dict],
        bm25_results: List[Dict],
        # RRF常数k，用于平滑排名差异
        rrf_k: int = 60,
    ) -> List[Dict[str, Any]]:
        """
        使用RRF算法融合两路检索结果
        ======================================
        Reciprocal Rank Fusion公式：
        RRF_score(d) = Σ 1 / (k + rank_i(d))

        其中rank_i(d)是文档d在第i路检索中的排名。
        k是平滑常数，防止高排名文档的分数过高。

        参数:
            dense_results: Dense检索结果
            bm25_results: BM25检索结果
            rrf_k: RRF常数

        返回:
            List[Dict]: 融合后的排序结果
        """
        # 存储每个文档的RRF分数，key为文档文本（用于去重）
        rrf_scores: Dict[str, float] = {}
        # 存储文档文本到文档信息的映射
        doc_map: Dict[str, Dict] = {}

        # ===== 处理Dense检索结果 =====
        for rank, result in enumerate(dense_results):
            # 获取文档文本作为去重key
            text = result["text"]
            # RRF分数 = 权重 / (k + 排名)
            # 排名从0开始，所以+1使排名从1开始
            rrf_score = self.dense_weight / (rrf_k + rank + 1)

            if text in rrf_scores:
                # 如果文档已在Dense和BM25中都出现，累加分数
                rrf_scores[text] += rrf_score
            else:
                # 新文档，初始化分数
                rrf_scores[text] = rrf_score
                # 保存文档信息，保留原始dense分数用于阈值过滤
                doc_copy = result.copy()
                doc_copy["dense_score"] = result["score"]  # 余弦相似度
                doc_map[text] = doc_copy

        # ===== 处理BM25检索结果 =====
        for rank, result in enumerate(bm25_results):
            text = result["text"]
            # BM25的RRF分数
            rrf_score = self.bm25_weight / (rrf_k + rank + 1)

            if text in rrf_scores:
                # 两路都命中，累加分数（说明该文档在语义和关键词上都匹配）
                rrf_scores[text] += rrf_score
            else:
                # 仅BM25命中，无dense分数
                rrf_scores[text] = rrf_score
                doc_copy = result.copy()
                doc_copy["dense_score"] = 0.0  # BM25-only，无余弦相似度
                doc_map[text] = doc_copy

        # ===== 按RRF分数降序排序 =====
        sorted_texts = sorted(
            rrf_scores.keys(),
            key=lambda t: rrf_scores[t],
            reverse=True  # 降序排列
        )

        # 构建融合后的结果列表
        fused_results = []
        for text in sorted_texts:
            # 获取文档信息
            doc = doc_map[text].copy()
            # 更新分数为RRF分数
            doc["score"] = rrf_scores[text]
            # 加入结果列表
            fused_results.append(doc)

        # 返回融合结果
        return fused_results

    def _filter_by_threshold(
        self,
        results: List[Dict],
    ) -> List[Dict]:
        """
        根据相似度阈值过滤结果
        =============================
        如果最高相似度低于阈值，判定无相关文档。
        此时返回空列表，由上层触发兜底回复。

        参数:
            results: 待过滤的结果列表

        返回:
            List[Dict]: 过滤后的结果列表
        """
        # 如果结果为空，直接返回
        if not results:
            return []

        # 使用原始余弦相似度(dense_score)做阈值过滤
        # RRF分数是排名分数(通常<1)，不适合与cosine阈值比较
        max_score = max(r.get("dense_score", 0) for r in results)

        # 检查最高分是否低于阈值
        if max_score < self.similarity_threshold:
            # 无相关文档，记录警告
            logger.warning(
                f"⚠️ 最高相似度 {max_score:.4f} < 阈值 {self.similarity_threshold}，"
                f"判定无相关文档"
            )
            # 返回空列表
            return []

        # 按原始余弦相似度过滤低于阈值的结果
        filtered = [
            r for r in results
            if r.get("dense_score", 0) >= self.similarity_threshold
        ]

        # 返回过滤后的结果
        return filtered

    def check_relevance(self, query: str) -> Tuple[bool, float]:
        """
        检查查询是否与知识库相关
        =============================
        快速判断查询是否有相关文档，用于决定是否触发兜底回复。

        参数:
            query: 查询文本

        返回:
            Tuple[bool, float]: (是否相关, 最高相似度)
        """
        # 执行Dense检索（仅获取top1）
        results = self._dense_retrieve(query, n_results=1)

        # 如果没有结果，判定不相关
        if not results:
            return False, 0.0

        # 获取最高相似度
        max_similarity = results[0].get("score", 0.0)

        # 判断是否超过阈值
        is_relevant = max_similarity >= self.similarity_threshold

        # 返回判断结果
        return is_relevant, max_similarity
