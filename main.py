"""
主入口模块
==========
FastAPI应用的启动入口，负责：
1. 创建FastAPI应用实例
2. 注册API路由
3. 配置跨域（CORS）
4. 启动时初始化数据
"""

# 导入日志记录器
import logging
import sys

# 强制 stderr 为 UTF-8，确保 emoji 日志在 Windows 终端正常显示
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# 导入时间模块
import time
# 导入上下文管理器（用于lifespan）
from contextlib import asynccontextmanager

# 导入FastAPI相关模块
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
# 导入loguru（统一日志拦截）
from loguru import logger as loguru_logger

# 导入配置
from config.settings import settings

# 导入API路由
from api.routes import router as api_router
from api.knowledge_routes import router as knowledge_router
from api.evaluate_routes import router as evaluate_router

# ===== 日志配置：loguru 接管所有日志，彩色实时输出 =====
# 移除 loguru 默认 handler，避免重复输出
loguru_logger.remove()

# 添加彩色终端输出（INFO 及以上）
loguru_logger.add(
    sys.stderr,
    format=(
        "<green>{time:HH:mm:ss}</green> | "
        "<level>{level:<7}</level> | "
        "<cyan>{name:<20}</cyan> | "
        "<level>{message}</level>"
    ),
    level="INFO",
    colorize=True,
    backtrace=False,
    diagnose=False,
)

# 同时写入日志文件（保留完整记录）
loguru_logger.add(
    "logs/app_{time:YYYY-MM-DD}.log",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level:<7} | {name:<20} | {message}",
    level="DEBUG",
    rotation="10 MB",
    retention="7 days",
    encoding="utf-8",
    backtrace=True,
    diagnose=True,
)

# 静音第三方库的噪声日志
for noisy_lib in ["httpx", "huggingface_hub", "sentence_transformers", "urllib3", "chromadb", "chromadb.telemetry"]:
    loguru_logger.disable(noisy_lib)
# 抑制 ChromaDB 的 "X changes detected" 轮询日志
logging.getLogger("chromadb").setLevel(logging.WARNING)
logging.getLogger("chromadb.telemetry").setLevel(logging.WARNING)

# 拦截标准 logging → loguru（统一格式、颜色、文件输出）
class _InterceptHandler(logging.Handler):
    def emit(self, record):
        try:
            level = loguru_logger.level(record.levelname).name
        except ValueError:
            level = record.levelno
        # 提取原始 logger 名称（截断超长名称）
        name = record.name
        if len(name) > 22:
            name = "..." + name[-19:]
        # 绑定 logger 名并输出，保留原始调用位置
        loguru_logger.bind(name=name).opt(
            depth=6, exception=record.exc_info
        ).log(level, record.getMessage())

logging.basicConfig(handlers=[_InterceptHandler()], level=logging.INFO, force=True)
logger = loguru_logger.bind(name="main")


# ===== 应用生命周期管理 =====

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan 上下文管理器
    ================================
    替代已废弃的 @app.on_event("startup"/"shutdown")，
    在应用启动时初始化数据和服务连接检查，关闭时执行清理。
    """
    # ===== 启动阶段 =====
    logger.info("=" * 60)
    logger.info("🚀 中医药知识智能分析平台启动中...")
    logger.info("=" * 60)

    # 验证配置
    settings.validate()
    settings.print_config()

    # ---- 检查 Redis 连接 ----
    try:
        import redis as redis_lib
        r = redis_lib.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            password=settings.REDIS_PASSWORD or None,
            decode_responses=True,
            socket_connect_timeout=3,
        )
        r.ping()
        logger.info(f"✅ Redis 连接成功: {settings.REDIS_HOST}:{settings.REDIS_PORT}")
    except Exception as e:
        logger.warning(f"⚠️ Redis 连接失败: {e}，缓存和短期记忆功能可能不可用")

    # ---- 检查 ChromaDB 数据目录 ----
    import os
    chroma_dir = settings.CHROMA_PERSIST_DIR
    if os.path.exists(chroma_dir):
        try:
            from core.vectorstore import VectorStore
            vs = VectorStore()
            count = vs.get_count()
            if count > 0:
                logger.info(f"✅ ChromaDB已有 {count} 条文档")
            else:
                logger.warning("⚠️ ChromaDB为空，请运行 python ingest.py 导入数据")
        except Exception as e:
            logger.warning(f"⚠️ ChromaDB检查失败: {e}")
    else:
        logger.warning("⚠️ ChromaDB数据目录不存在，请运行 python ingest.py 导入数据")

    logger.info(f"✅ 服务启动完成，监听: {settings.API_HOST}:{settings.API_PORT}")
    logger.info(f"📖 API文档: http://localhost:{settings.API_PORT}/docs")
    logger.info("=" * 60)

    yield

    # ===== 关闭阶段 =====
    logger.info("👋 中医药知识智能分析平台正在关闭...")
    # 关闭 Redis 连接
    try:
        import redis as redis_lib
        r = redis_lib.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            password=settings.REDIS_PASSWORD or None,
        )
        r.close()
        logger.info("✅ Redis 连接已关闭")
    except Exception:
        pass
    logger.info("✅ 服务已关闭")


# ===== 创建FastAPI应用实例 =====
app = FastAPI(
    # 应用标题
    title="中医药知识智能分析平台",
    # 应用描述
    description=(
        "基于Multi-Agent协作的中医药知识智能分析平台。\n\n"
        "提供单轮问答、多Agent协作分析、多轮对话三种API接口。\n\n"
        "技术栈：LangGraph + DeepSeek + BGE-m3 + ChromaDB + Redis"
    ),
    # API版本号
    version="1.0.0",
    # 生命周期管理（替代废弃的 on_event）
    lifespan=lifespan,
    # 文档路径配置
    docs_url="/docs",        # Swagger UI文档
    redoc_url="/redoc",      # ReDoc文档
    openapi_url="/openapi.json",  # OpenAPI JSON规范
)

# ===== 配置跨域中间件 =====
# 允许前端应用跨域访问API
app.add_middleware(
    CORSMiddleware,
    # 允许的源（生产环境应限制具体域名，开发环境为前端本地地址）
    allow_origins=settings.CORS_ORIGINS if hasattr(settings, "CORS_ORIGINS") else [
        "http://localhost:3000",
        "http://localhost:5173",
    ],
    # 允许的HTTP方法
    allow_methods=["*"],
    # 允许的请求头
    allow_headers=["*"],
    # 允许携带凭证（cookies等）
    allow_credentials=True,
)

# ===== 注册路由 =====
# 将API路由挂载到应用（统一 /api 前缀，与前端请求路径一致）
app.include_router(api_router, prefix="/api")
app.include_router(knowledge_router, prefix="/api")
app.include_router(evaluate_router, prefix="/api")


# ===== 根路由 =====

@app.get("/", tags=["系统"])
async def root():
    """
    根路由
    =======
    返回平台基本信息。
    """
    return {
        "name": "中医药知识智能分析平台",
        "version": "1.0.0",
        "description": "基于Multi-Agent协作的中医药知识智能分析平台",
        "docs": "/docs",
        "endpoints": {
            "health": "GET /health",
            "query": "POST /query",
            "analyze": "POST /analyze",
            "chat": "POST /chat",
        }
    }


# ===== 直接运行入口 =====
if __name__ == "__main__":
    # 导入uvicorn
    import uvicorn

    # 启动服务
    uvicorn.run(
        "main:app",         # 应用实例路径
        host=settings.API_HOST,   # 监听地址
        port=settings.API_PORT,   # 监听端口
        # 开发模式下启用热重载
        reload=True,
        # 日志级别
        log_level="info",
    )
