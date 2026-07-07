"""
重排序模块
==========
使用BGE-Reranker对初步检索结果进行二次精排。

设计思路：
- 初步检索（混合检索）返回较多候选文档（top_k=20）
- 重排序器对每个候选文档与查询的相关性进行精确打分
- 选出最终最相关的top_n个文档
- 这样既保证了召回率（初步检索多），又保证了精确度（重排序精选）
"""

# 导入日志记录器
import logging
# 导入类型提示
from typing import List, Dict, Optional, Any

# 导入配置
from config.settings import settings

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class BGEReranker:
    """
    BGE-Reranker 重排序器
    ======================
    使用交叉编码器（Cross-Encoder）对 (query, document) 对进行精确的相关性评分。

    与Bi-Encoder（如BGE-m3）的区别：
    - Bi-Encoder: query和doc分别编码，然后计算相似度（快但精度稍低）
    - Cross-Encoder: query和doc一起编码，直接输出相关性分数（慢但精度高）

    使用方式：
        reranker = BGEReranker()
        results = reranker.rerank("当归功效", candidate_docs, top_n=5)
    """

    def __init__(
        self,
        # 重排序模型名称
        model_name: Optional[str] = None,
        # 最终保留的文档数
        top_n: Optional[int] = None,
    ):
        # 保存模型名称
        self.model_name = model_name or settings.RERANKER_MODEL_NAME
        # 保存top_n配置
        self.top_n = top_n or settings.RERANK_TOP_N

        # 模型实例（延迟加载）
        self._model = None

        # 记录初始化信息
        logger.info(
            f"🔃 BGEReranker 初始化: 模型={self.model_name}, top_n={self.top_n}"
        )

    def _load_model(self):
        """
        延迟加载重排序模型
        =====================
        使用 FlagEmbedding 库加载 BGE-Reranker 模型。
        """
        # 检查模型是否已加载
        if self._model is not None:
            return

        # 记录加载开始
        logger.info(f"⏳ 正在加载重排序模型: {self.model_name} ...")

        try:
            # 导入FlagEmbedding库
            from FlagEmbedding import FlagReranker

            # 加载重排序模型
            # use_fp16=True: 使用半精度浮点，加速推理并减少内存占用
            self._model = FlagReranker(
                self.model_name,
                use_fp16=True
            )

            # 记录加载成功
            logger.info(f"✅ 重排序模型加载成功: {self.model_name}")

        except ImportError:
            # FlagEmbedding未安装
            logger.error("❌ FlagEmbedding 未安装，请执行: pip install FlagEmbedding")
            raise
        except Exception as e:
            # 其他异常
            logger.error(f"❌ 重排序模型加载失败: {e}")
            raise

    def rerank(
        self,
        # 查询文本
        query: str,
        # 候选文档列表
        documents: List[Dict[str, Any]],
        # 最终保留数量
        top_n: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        对候选文档进行重排序
        ========================

        流程：
        1. 构建 (query, document) 对
        2. 使用Cross-Encoder计算每对的相关性分数
        3. 按分数降序排序
        4. 返回top_n个最相关的文档

        参数:
            query: 查询文本
            documents: 候选文档列表（每个元素包含text字段）
            top_n: 返回数量

        返回:
            List[Dict]: 重排序后的文档列表，每个元素新增rerank_score字段
        """
        # 使用传入的top_n或默认配置
        n = top_n or self.top_n

        # 检查候选文档是否为空
        if not documents:
            logger.warning("⚠️ 候选文档为空，跳过重排序")
            return []

        # 如果候选文档数量少于top_n，直接返回所有文档
        if len(documents) <= n:
            logger.info(f"📎 候选文档数({len(documents)}) <= top_n({n})，无需重排序")
            return documents

        try:
            # 确保模型已加载
            self._load_model()

            # 构建 (query, document_text) 对列表
            # Cross-Encoder需要同时输入query和document
            pairs = []
            for doc in documents:
                # 获取文档文本
                text = doc.get("text", "")
                # 构建配对
                pairs.append([query, text])

            # 使用重排序模型计算每对的相关性分数
            # compute_score返回每个pair的相关性分数
            scores = self._model.compute_score(pairs)

            # 如果返回的是单个值（只有一对），转为列表
            if isinstance(scores, (int, float)):
                scores = [scores]

            # 将重排序分数添加到每个文档中
            for i, doc in enumerate(documents):
                # 保存重排序分数
                doc["rerank_score"] = float(scores[i])

            # 按重排序分数降序排序
            sorted_docs = sorted(
                documents,
                key=lambda d: d.get("rerank_score", 0),
                reverse=True  # 降序：分数高的排前面
            )

            # 记录重排序结果
            logger.info(
                f"🔃 重排序完成: {len(documents)} 个候选 → "
                f"保留 top {n}, 最高分={sorted_docs[0].get('rerank_score', 0):.4f}"
            )

            # 返回前top_n个文档
            return sorted_docs[:n]

        except Exception as e:
            # 重排序失败时，退化为按原始分数排序
            logger.error(f"❌ 重排序失败: {e}，退化为原始排序")
            # 按原始score降序排序作为降级方案
            sorted_docs = sorted(
                documents,
                key=lambda d: d.get("score", 0),
                reverse=True
            )
            # 返回前top_n个
            return sorted_docs[:n]

    def rerank_with_threshold(
        self,
        query: str,
        documents: List[Dict[str, Any]],
        # 重排序分数阈值
        score_threshold: float = 0.5,
        top_n: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        带阈值过滤的重排序
        ========================
        在重排序的基础上，额外过滤掉分数低于阈值的文档。

        参数:
            query: 查询文本
            documents: 候选文档列表
            score_threshold: 重排序分数阈值
            top_n: 返回数量

        返回:
            List[Dict]: 过滤后的文档列表
        """
        # 先执行重排序
        reranked = self.rerank(query, documents, top_n)

        # 过滤低于阈值的结果
        filtered = [
            doc for doc in reranked
            if doc.get("rerank_score", 0) >= score_threshold
        ]

        # 记录过滤结果
        logger.info(
            f"🔍 重排序阈值过滤: {len(reranked)} → {len(filtered)} "
            f"(阈值={score_threshold})"
        )

        # 返回过滤后的结果
        return filtered
