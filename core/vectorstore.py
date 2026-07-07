"""
向量数据库管理模块
==================
封装ChromaDB向量数据库的初始化、文档添加、查询和集合管理。

ChromaDB使用模式：
- 本地持久化模式（PersistentClient），数据存储在本地磁盘
- 不需要单独启动ChromaDB服务
- 自动管理向量索引
"""

# 导入日志记录器
import logging
# 导入类型提示
from typing import List, Dict, Optional, Any
# 导入操作系统模块
import os

# 导入配置
from config.settings import settings

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


class VectorStore:
    """
    ChromaDB向量数据库管理类
    =========================
    负责向量数据库的完整生命周期管理：
    1. 初始化/连接ChromaDB
    2. 创建/获取集合
    3. 添加文档（自动向量化）
    4. 查询文档
    5. 集合管理（删除、统计等）
    """

    def __init__(
        self,
        # 集合名称，从配置读取默认值
        collection_name: Optional[str] = None,
        # 持久化目录，从配置读取默认值
        persist_directory: Optional[str] = None,
    ):
        # 保存集合名称
        self.collection_name = collection_name or settings.CHROMA_COLLECTION_NAME
        # 保存持久化目录
        self.persist_directory = persist_directory or settings.CHROMA_PERSIST_DIR

        # ChromaDB客户端实例
        self._client = None
        # ChromaDB集合实例
        self._collection = None

        # 记录初始化信息
        logger.info(
            f"🗄️ VectorStore 初始化: 集合={self.collection_name}, "
            f"路径={self.persist_directory}"
        )

    def _init_client(self):
        """
        初始化ChromaDB客户端
        =========================
        使用PersistentClient模式，数据持久化到本地磁盘。
        好处：无需额外启动ChromaDB服务，适合单机部署。
        """
        # 检查客户端是否已初始化，避免重复创建
        if self._client is not None:
            return

        try:
            # 导入ChromaDB库
            import chromadb

            # 确保持久化目录存在
            # exist_ok=True 表示目录已存在时不报错
            os.makedirs(self.persist_directory, exist_ok=True)

            # 创建持久化客户端
            # persist_directory: 数据持久化目录
            self._client = chromadb.PersistentClient(
                path=self.persist_directory
            )

            # 记录客户端创建成功
            logger.info(f"✅ ChromaDB客户端初始化成功，数据目录: {self.persist_directory}")

        except ImportError:
            # chromadb未安装时的错误处理
            logger.error("❌ chromadb 未安装，请执行: pip install chromadb")
            raise
        except Exception as e:
            # 其他异常
            logger.error(f"❌ ChromaDB客户端初始化失败: {e}")
            raise

    def _get_or_create_collection(self):
        """
        获取或创建ChromaDB集合
        =============================
        如果集合已存在则直接获取，否则创建新集合。
        集合类似于关系数据库中的表，用于组织同类型的向量数据。
        """
        # 确保客户端已初始化
        self._init_client()

        # 如果集合已获取，直接返回
        if self._collection is not None:
            return

        try:
            # 获取或创建集合
            # get_or_create_collection: 如果存在则获取，不存在则创建
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                # 使用余弦相似度作为距离度量
                # cosine: 余弦距离 = 1 - cosine_similarity
                metadata={"hnsw:space": "cosine"}
            )

            # 记录集合信息
            logger.info(
                f"✅ 集合 '{self.collection_name}' 就绪，"
                f"当前包含 {self._collection.count()} 条文档"
            )

        except Exception as e:
            # 集合创建失败
            logger.error(f"❌ 集合 '{self.collection_name}' 创建失败: {e}")
            raise

    def add_documents(
        self,
        # 文档ID列表
        ids: List[str],
        # 文档内容列表
        documents: List[str],
        # 文档向量列表（可选，如果不提供则由ChromaDB自动嵌入）
        embeddings: Optional[List[List[float]]] = None,
        # 文档元数据列表
        metadatas: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """
        向集合中添加文档
        ====================
        支持批量添加，需要提供文档ID、内容和可选的向量/元数据。

        参数:
            ids: 文档唯一标识符列表
            documents: 文档文本内容列表
            embeddings: 文档向量列表（可选）
            metadatas: 文档元数据列表（可选）
        """
        # 确保集合已就绪
        self._get_or_create_collection()

        # 检查输入数据是否为空
        if not ids or not documents:
            logger.warning("⚠️ 添加文档时ids或documents为空，跳过")
            return

        # 检查ids和documents长度是否一致
        if len(ids) != len(documents):
            logger.error(f"❌ ids长度({len(ids)})与documents长度({len(documents)})不一致")
            return

        try:
            # 构建添加参数
            add_params = {
                "ids": ids,           # 文档ID列表
                "documents": documents,  # 文档内容列表
            }

            # 如果提供了预计算的向量，则加入参数
            if embeddings is not None:
                add_params["embeddings"] = embeddings

            # 如果提供了元数据，则加入参数
            if metadatas is not None:
                add_params["metadatas"] = metadatas

            # 执行添加操作
            self._collection.add(**add_params)

            # 记录添加成功
            logger.info(f"✅ 成功添加 {len(ids)} 条文档到集合 '{self.collection_name}'")

        except Exception as e:
            # 添加失败时的错误处理
            logger.error(f"❌ 添加文档失败: {e}")
            raise

    def query(
        self,
        # 查询向量
        query_embeddings: List[List[float]],
        # 返回结果数量
        n_results: int = 5,
        # 元数据过滤条件（可选）
        where: Optional[Dict] = None,
    ) -> Dict:
        """
        根据查询向量检索文档
        ========================

        参数:
            query_embeddings: 查询向量列表（支持批量查询）
            n_results: 返回的最相似文档数量
            where: 元数据过滤条件（如 {"source_file": "xxx"}）

        返回:
            Dict: 包含 ids, documents, distances, metadatas 的结果字典
        """
        # 确保集合已就绪
        self._get_or_create_collection()

        # 检查集合是否为空
        if self._collection.count() == 0:
            logger.warning("⚠️ 集合为空，无法查询")
            # 返回空结果
            return {"ids": [], "documents": [], "distances": [], "metadatas": []}

        try:
            # 构建查询参数
            query_params = {
                "query_embeddings": query_embeddings,  # 查询向量
                "n_results": n_results,  # 返回结果数
                # 包含文档内容和元数据
                "include": ["documents", "metadatas", "distances"],
            }

            # 如果有过滤条件，加入参数
            if where is not None:
                query_params["where"] = where

            # 执行查询
            results = self._collection.query(**query_params)

            # 记录查询结果
            logger.info(
                f"🔍 查询返回 {len(results['ids'][0])} 条结果"
            )

            # 返回结果
            return results

        except Exception as e:
            # 查询失败
            logger.error(f"❌ 向量查询失败: {e}")
            raise

    def query_with_texts(
        self,
        # 查询文本（由ChromaDB自动嵌入）
        query_texts: List[str],
        # 返回结果数量
        n_results: int = 5,
        # 元数据过滤条件
        where: Optional[Dict] = None,
    ) -> Dict:
        """
        根据查询文本检索文档（自动嵌入）
        =======================================
        与 query 方法的区别：直接传入文本，由ChromaDB内部的嵌入模型处理。
        注意：ChromaDB内置嵌入模型可能与我们的BGE-m3不同，
        建议优先使用 query 方法传入预计算的向量。

        参数:
            query_texts: 查询文本列表
            n_results: 返回结果数
            where: 过滤条件

        返回:
            Dict: 查询结果
        """
        # 确保集合已就绪
        self._get_or_create_collection()

        try:
            # 构建查询参数
            query_params = {
                "query_texts": query_texts,
                "n_results": n_results,
                "include": ["documents", "metadatas", "distances"],
            }

            # 如果有过滤条件
            if where is not None:
                query_params["where"] = where

            # 执行查询
            results = self._collection.query(**query_params)
            return results

        except Exception as e:
            logger.error(f"❌ 文本查询失败: {e}")
            raise

    def get_count(self) -> int:
        """
        获取集合中的文档总数
        ========================

        返回:
            int: 文档总数
        """
        # 确保集合已就绪
        self._get_or_create_collection()
        # 返回集合中的文档数量
        return self._collection.count()

    def delete_collection(self) -> None:
        """
        删除当前集合
        ===============
        危险操作！会删除集合中的所有数据。
        """
        # 确保客户端已初始化
        self._init_client()

        try:
            # 删除集合
            self._client.delete_collection(name=self.collection_name)
            # 清空本地集合引用
            self._collection = None
            # 记录删除成功
            logger.info(f"🗑️ 集合 '{self.collection_name}' 已删除")
        except Exception as e:
            logger.error(f"❌ 删除集合失败: {e}")
            raise

    def list_collections(self) -> List[str]:
        """
        列出所有集合名称
        ===================

        返回:
            List[str]: 集合名称列表
        """
        # 确保客户端已初始化
        self._init_client()

        try:
            # 获取所有集合
            collections = self._client.list_collections()
            # 提取集合名称
            names = [c.name for c in collections]
            # 记录并返回
            logger.info(f"📋 当前共有 {len(names)} 个集合: {names}")
            return names
        except Exception as e:
            logger.error(f"❌ 列出集合失败: {e}")
            return []
