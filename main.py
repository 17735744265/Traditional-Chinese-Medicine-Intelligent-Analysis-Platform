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
# 导入时间模块
import time

# 导入FastAPI相关模块
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# 导入配置
from config.settings import settings

# 导入API路由
from api.routes import router as api_router
from api.knowledge_routes import router as knowledge_router
from api.evaluate_routes import router as evaluate_router

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
# 获取本模块的日志记录器
logger = logging.getLogger(__name__)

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
    # 文档路径配置
    docs_url="/docs",  # Swagger UI文档
    redoc_url="/redoc",  # ReDoc文档
    openapi_url="/openapi.json",  # OpenAPI JSON规范
)

# ===== 配置跨域中间件 =====
# 允许前端应用跨域访问API
app.add_middleware(
    CORSMiddleware,
    # 允许的源（生产环境应限制具体域名）
    allow_origins=["*"],
    # 允许的HTTP方法
    allow_credentials=True,
    # 允许的请求头
    allow_methods=["*"],
    # 允许的请求头
    allow_headers=["*"],
)

# ===== 注册路由 =====
# 将API路由挂载到应用（统一 /api 前缀，与前端请求路径一致）
app.include_router(api_router, prefix="/api")
app.include_router(knowledge_router, prefix="/api")
app.include_router(evaluate_router, prefix="/api")


# ===== 应用生命周期事件 =====

@app.on_event("startup")
async def startup_event():
    """
    应用启动事件
    ==============
    在应用启动时执行初始化操作。
    """
    # 记录启动开始
    logger.info("=" * 60)
    logger.info("🚀 中医药知识智能分析平台启动中...")
    logger.info("=" * 60)

    # 验证配置
    settings.validate()
    # 打印配置摘要
    settings.print_config()

    # 检查ChromaDB数据目录
    import os
    chroma_dir = settings.CHROMA_PERSIST_DIR
    if os.path.exists(chroma_dir):
        # 如果数据目录存在，检查是否有数据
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

    # 记录启动完成
    logger.info(f"✅ 服务启动完成，监听: {settings.API_HOST}:{settings.API_PORT}")
    logger.info(f"📖 API文档: http://localhost:{settings.API_PORT}/docs")
    logger.info("=" * 60)


@app.on_event("shutdown")
async def shutdown_event():
    """
    应用关闭事件
    ==============
    在应用关闭时执行清理操作。
    """
    logger.info("👋 中医药知识智能分析平台正在关闭...")
    # 这里可以添加清理逻辑，如关闭数据库连接等
    logger.info("✅ 服务已关闭")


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
            "health": "GET /api/health",
            "query": "POST /api/query",
            "analyze": "POST /api/analyze",
            "chat": "POST /api/chat",
        }
    }


# ===== 直接运行入口 =====
if __name__ == "__main__":
    # 导入uvicorn
    import uvicorn

    # 启动服务
    uvicorn.run(
        "main:app",  # 应用实例路径
        host=settings.API_HOST,  # 监听地址
        port=settings.API_PORT,  # 监听端口
        # 开发模式下启用热重载
        reload=True,
        # 日志级别
        log_level="info",
    )
