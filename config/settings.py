"""
全局配置模块
============
从 .env 文件加载所有环境变量，提供统一的配置访问接口。
所有敏感信息（API Key等）通过环境变量注入，不硬编码在代码中。
"""

# 导入操作系统路径工具
import os
# 导入dotenv库，用于从.env文件加载环境变量
from dotenv import load_dotenv
# 导入日志库
import logging

# 加载项目根目录下的 .env 文件
# override=False 表示不覆盖已存在的环境变量（系统变量优先）
load_dotenv(override=False)

# 配置日志记录器
# 设置日志级别为INFO，格式包含时间、级别、文件名和消息
logging.basicConfig(
    level=logging.INFO,  # 日志级别：DEBUG/INFO/WARNING/ERROR/CRITICAL
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",  # 日志格式
    datefmt="%Y-%m-%d %H:%M:%S"  # 时间格式
)
# 获取本模块的日志记录器实例
logger = logging.getLogger(__name__)

# 配置loguru日志拦截器：标准logging模块的输出自动转发到loguru统一处理
# 这样即使其他模块仍使用 logging.getLogger()，日志也能被loguru统一格式化和管理
try:
    from loguru import logger as loguru_logger
    loguru_logger.add(
        logging.StreamHandler(),
        format="{time:YYYY-MM-DD HH:mm:ss} | {level:<8} | {name} | {message}",
        level="INFO",
        filter="",
    )
except ImportError:
    pass  # loguru 未安装时静默降级，使用标准 logging


class Settings:
    """
    全局配置类
    ==========
    集中管理所有配置项，支持从环境变量读取，并提供默认值。
    使用类属性方式访问，无需实例化。
    """

    # ===== DeepSeek API 配置 =====
    # 从环境变量读取DeepSeek API密钥，如果未设置则默认为空字符串
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
    # DeepSeek API的基础URL，使用OpenAI兼容接口
    DEEPSEEK_BASE_URL: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    # DeepSeek模型名称，deepseek-chat 是通用的对话模型
    DEEPSEEK_MODEL_NAME: str = os.getenv("DEEPSEEK_MODEL_NAME", "deepseek-chat")

    # ===== Redis 配置 =====
    # Redis服务主机地址，Docker环境中使用服务名"redis"
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    # Redis服务端口，默认6379
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    # Redis数据库编号（0-15），默认使用0号库
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    # Redis密码，默认为空（无密码认证）
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", "")

    # ===== ChromaDB 配置 =====
    # ChromaDB本地持久化存储目录路径
    CHROMA_PERSIST_DIR: str = os.getenv("CHROMA_PERSIST_DIR", "./chroma_data")
    # ChromaDB中知识库集合的名称
    CHROMA_COLLECTION_NAME: str = os.getenv("CHROMA_COLLECTION_NAME", "tcm_knowledge")

    # ===== 嵌入模型配置 =====
    # BGE-m3模型的HuggingFace模型ID或本地路径
    EMBEDDING_MODEL_NAME: str = os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-m3")
    # 嵌入向量的维度，BGE-m3固定输出1024维向量
    EMBEDDING_DIMENSION: int = int(os.getenv("EMBEDDING_DIMENSION", "1024"))

    # ===== 重排序模型配置 =====
    # BGE-Reranker模型的名称
    RERANKER_MODEL_NAME: str = os.getenv("RERANKER_MODEL_NAME", "BAAI/bge-reranker-v2-m3")

    # ===== 检索参数 =====
    # 余弦相似度阈值，低于此值认为检索结果不相关
    SIMILARITY_THRESHOLD: float = float(os.getenv("SIMILARITY_THRESHOLD", "0.75"))
    # 初始检索返回的文档数量（重排序前的候选集大小）
    TOP_K: int = int(os.getenv("TOP_K", "20"))
    # 重排序后最终保留的文档数量
    RERANK_TOP_N: int = int(os.getenv("RERANK_TOP_N", "5"))

    # ===== 记忆系统配置 =====
    # 短期记忆过期时间（秒），默认24小时 = 86400秒
    SHORT_TERM_TTL: int = int(os.getenv("SHORT_TERM_TTL", "86400"))
    # 每隔N轮对话触发一次摘要压缩
    SUMMARY_INTERVAL: int = int(os.getenv("SUMMARY_INTERVAL", "5"))
    # 长期记忆向量库集合名称
    LONG_TERM_COLLECTION: str = os.getenv("LONG_TERM_COLLECTION", "long_term_memory")

    # ===== API服务配置 =====
    # FastAPI服务监听的端口
    API_PORT: int = int(os.getenv("API_PORT", "8000"))
    # FastAPI服务监听的Host地址
    API_HOST: str = os.getenv("API_HOST", "0.0.0.0")

    # ===== 数据目录 =====
    # 示例文档目录路径
    SAMPLE_DOCS_DIR: str = os.getenv("SAMPLE_DOCS_DIR", "./data/sample_docs")
    # 测试集JSON文件路径
    TEST_SET_PATH: str = os.getenv("TEST_SET_PATH", "./data/test_set.json")

    @classmethod
    def validate(cls) -> bool:
        """
        验证关键配置项是否已正确设置
        =========================================
        检查必须存在的配置（如API Key），缺失时记录警告并返回False。
        这样应用可以在启动时就知道哪些功能不可用。

        返回:
            bool: 配置是否完整有效
        """
        # 标记配置是否有效
        is_valid = True

        # 检查DeepSeek API Key是否已设置
        if not cls.DEEPSEEK_API_KEY or cls.DEEPSEEK_API_KEY == "sk-your-deepseek-api-key-here":
            # 如果API Key为空或仍为占位符，记录警告
            logger.warning("⚠️ DEEPSEEK_API_KEY 未配置或为默认值，LLM功能将不可用")
            # 将有效标记设为False
            is_valid = False

        # 检查嵌入模型名称是否设置
        if not cls.EMBEDDING_MODEL_NAME:
            # 嵌入模型未配置，记录警告
            logger.warning("⚠️ EMBEDDING_MODEL_NAME 未配置，嵌入功能将不可用")
            # 将有效标记设为False
            is_valid = False

        # 如果配置验证通过，记录成功信息
        if is_valid:
            logger.info("✅ 配置验证通过，所有关键配置项已就绪")

        # 返回验证结果
        return is_valid

    @classmethod
    def get_redis_url(cls) -> str:
        """
        构建Redis连接URL
        =========================================
        格式：redis://[:password@]host:port/db

        返回:
            str: Redis连接URL字符串
        """
        # 如果设置了密码，则包含密码在URL中
        if cls.REDIS_PASSWORD:
            # 带密码的Redis URL格式
            return f"redis://:{cls.REDIS_PASSWORD}@{cls.REDIS_HOST}:{cls.REDIS_PORT}/{cls.REDIS_DB}"
        else:
            # 无密码的Redis URL格式
            return f"redis://{cls.REDIS_HOST}:{cls.REDIS_PORT}/{cls.REDIS_DB}"

    @classmethod
    def print_config(cls) -> None:
        """
        打印当前配置信息（隐藏敏感信息）
        =========================================
        用于调试和启动时确认配置，API Key仅显示前6位。
        """
        # 隐藏API Key，只显示前6个字符
        masked_key = cls.DEEPSEEK_API_KEY[:6] + "***" if len(cls.DEEPSEEK_API_KEY) > 6 else "***"
        # 打印配置摘要
        logger.info(f"📋 当前配置摘要:")
        logger.info(f"   DeepSeek API Key: {masked_key}")
        logger.info(f"   DeepSeek 模型: {cls.DEEPSEEK_MODEL_NAME}")
        logger.info(f"   嵌入模型: {cls.EMBEDDING_MODEL_NAME}")
        logger.info(f"   重排序模型: {cls.RERANKER_MODEL_NAME}")
        logger.info(f"   ChromaDB路径: {cls.CHROMA_PERSIST_DIR}")
        logger.info(f"   Redis: {cls.REDIS_HOST}:{cls.REDIS_PORT}")
        logger.info(f"   相似度阈值: {cls.SIMILARITY_THRESHOLD}")
        logger.info(f"   检索Top-K: {cls.TOP_K}, 重排序Top-N: {cls.RERANK_TOP_N}")


# 模块级别的配置实例（单例模式的简化版）
# 其他模块直接 from config.settings import settings 即可使用
settings = Settings()
