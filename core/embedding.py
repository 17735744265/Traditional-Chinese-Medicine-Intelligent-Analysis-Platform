"""
嵌入模型模块
============
封装BGE-m3嵌入模型的加载和调用逻辑。

BGE-m3特点：
- 支持中英文及多种语言
- 输出1024维向量
- 支持Dense（稠密）、Sparse（稀疏）、ColBERT三种表示
- 本模块主要使用Dense表示进行向量检索
"""

# 导入日志记录器
import logging
# 导入列表和可选类型提示
from typing import List, Optional, Union
# 导入numpy用于向量运算
import numpy as np

# 导入配置
from config.settings import settings

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class BGEEmbedding:
    """
    BGE-m3 嵌入模型封装类
    =====================
    负责加载BGE-m3模型并将文本转换为向量表示。
    支持单条和批量处理，自动进行L2归一化。

    使用方式:
        embedder = BGEEmbedding()
        vector = embedder.embed("当归的功效")
        vectors = embedder.embed_batch(["当归", "黄芪", "人参"])
    """

    def __init__(
        self,
        # 模型名称，从配置读取，默认为 BAAI/bge-m3
        model_name: Optional[str] = None,
        # 是否使用GPU加速，默认False（CPU模式）
        use_gpu: bool = False,
    ):
        # 保存模型名称，优先使用传入参数，否则从配置读取
        self.model_name = model_name or settings.EMBEDDING_MODEL_NAME
        # 保存GPU使用配置
        self.use_gpu = use_gpu
        # 嵌入向量维度，BGE-m3固定为1024维
        self.dimension = settings.EMBEDDING_DIMENSION

        # 模型实例，延迟加载（首次使用时才加载，节省启动时间）
        self._model = None

        # 记录初始化信息
        logger.info(
            f"🔢 BGEEmbedding 初始化: 模型={self.model_name}, "
            f"维度={self.dimension}, GPU={self.use_gpu}"
        )

    def _load_model(self):
        """
        延迟加载嵌入模型
        ===================
        使用 SentenceTransformer 加载 BGE-m3 模型。
        延迟加载的好处：
        1. 应用启动更快（不需要等模型下载/加载）
        2. 只在首次需要嵌入时才占用内存
        3. 某些场景（如纯API服务）可能不需要嵌入功能
        """
        # 检查模型是否已加载，避免重复加载
        if self._model is not None:
            return

        # 记录模型加载开始
        logger.info(f"⏳ 正在加载嵌入模型: {self.model_name} ...")

        try:
            # 尝试导入 SentenceTransformer
            # 如果未安装 sentence-transformers 包，会抛出 ImportError
            from sentence_transformers import SentenceTransformer

            # 加载模型
            # trust_remote_code=True: 允许加载自定义模型代码（某些BGE模型需要）
            self._model = SentenceTransformer(
                self.model_name,
                trust_remote_code=True
            )

            # 记录模型加载成功
            logger.info(f"✅ 嵌入模型加载成功: {self.model_name}")

        except ImportError:
            # 如果 sentence-transformers 未安装，记录错误
            logger.error("❌ sentence-transformers 未安装，请执行: pip install sentence-transformers")
            # 抛出异常，阻止后续操作
            raise
        except Exception as e:
            # 其他异常（如模型下载失败、模型文件损坏等）
            logger.error(f"❌ 嵌入模型加载失败: {e}")
            # 重新抛出异常
            raise

    def embed(self, text: str) -> List[float]:
        """
        将单条文本转换为嵌入向量
        =============================

        参数:
            text: 待嵌入的文本字符串

        返回:
            List[float]: 1024维浮点数向量
        """
        # 调用批量嵌入方法，传入单元素列表
        # 返回结果取第一个元素
        result = self.embed_batch([text])
        # 返回单条向量
        return result[0]

    def embed_batch(
        self,
        texts: List[str],
        # 批处理大小，默认32，可根据内存大小调整
        batch_size: int = 32,
    ) -> List[List[float]]:
        """
        批量将文本转换为嵌入向量
        =============================

        处理流程：
        1. 确保模型已加载
        2. 对文本进行批量编码
        3. L2归一化向量（使余弦相似度等价于内积）
        4. 转换为列表格式返回

        参数:
            texts: 文本列表
            batch_size: 批处理大小

        返回:
            List[List[float]]: 向量列表，每个向量1024维
        """
        # 确保模型已加载（首次调用时自动加载）
        self._load_model()

        # 过滤空文本，避免模型处理空字符串报错
        # 同时记录空文本的位置，以便恢复原始顺序
        valid_texts = []  # 有效文本列表
        valid_indices = []  # 有效文本在原始列表中的索引
        for i, text in enumerate(texts):
            if text and text.strip():
                # 非空文本加入有效列表
                valid_texts.append(text.strip())
                # 记录原始索引
                valid_indices.append(i)
            else:
                # 空文本记录警告
                logger.warning(f"⚠️ 第 {i} 条文本为空，跳过嵌入")

        # 如果没有有效文本，返回全零向量列表
        if not valid_texts:
            logger.warning("⚠️ 所有文本均为空，返回零向量")
            # 返回与输入等长的零向量列表
            return [[0.0] * self.dimension for _ in texts]

        try:
            # 使用模型进行批量编码
            # encode参数说明：
            # - batch_size: 批处理大小，控制内存使用
            # - show_progress_bar: 是否显示进度条（大批量时建议开启）
            # - normalize_embeddings: 是否L2归一化（BGE-m3推荐开启）
            embeddings = self._model.encode(
                valid_texts,
                batch_size=batch_size,
                show_progress_bar=len(valid_texts) > 100,  # 超过100条才显示进度条
                normalize_embeddings=True,  # L2归一化，使cosine similarity = dot product
            )

            # 将numpy数组转换为Python列表
            # 注意：需要先恢复原始顺序（因为过滤了空文本）
            result = [None] * len(texts)  # 预分配结果列表
            for idx, embedding in zip(valid_indices, embeddings):
                # 将每个嵌入向量转为list格式，并放到正确位置
                result[idx] = embedding.tolist()

            # 处理原始列表中的空文本位置，填充零向量
            for i in range(len(texts)):
                if result[i] is None:
                    # 空文本位置填充零向量
                    result[i] = [0.0] * self.dimension

            # 返回结果
            return result

        except Exception as e:
            # 嵌入过程出错时记录错误
            logger.error(f"❌ 批量嵌入失败: {e}")
            # 抛出异常
            raise

    def get_dimension(self) -> int:
        """
        获取嵌入向量的维度
        =====================

        返回:
            int: 向量维度（BGE-m3为1024）
        """
        # 返回配置的维度值
        return self.dimension
