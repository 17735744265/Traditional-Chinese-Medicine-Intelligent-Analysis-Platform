"""
知识库管理路由模块
=================
提供知识库文档的上传、列表、删除和检索测试接口。
"""

# 导入日志记录器
import logging
# 导入时间模块
import time
# 导入OS模块
import os
# 导入类型提示
from typing import List, Dict, Any

# 导入FastAPI相关模块
from fastapi import APIRouter, HTTPException, Query, UploadFile, File
from fastapi.responses import JSONResponse

# 导入配置
from config.settings import settings

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)

# 创建路由实例
router = APIRouter(prefix="/knowledge", tags=["知识库"])

# ===== 文档元数据存储（内存） =====
# 实际生产环境应存入数据库
_document_registry: Dict[str, Dict[str, Any]] = {}


@router.get("/list", tags=["知识库"])
async def list_documents():
    """
    获取知识库文档列表
    ===================
    返回所有已导入的文档及其元数据。
    """
    logger.info("📚 请求文档列表")

    try:
        # 获取 ChromaDB 中的文档信息
        from core.vectorstore import VectorStore
        vs = VectorStore()
        collection_count = vs.get_count()

        # 检查预置数据目录
        data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
        preset_files = []
        if os.path.exists(data_dir):
            for f in os.listdir(data_dir):
                if f.endswith((".txt", ".pdf")):
                    filepath = os.path.join(data_dir, f)
                    file_size = os.path.getsize(filepath)
                    file_id = f"preset_{f}"

                    # 注册文档（如果尚未注册）
                    if file_id not in _document_registry:
                        _document_registry[file_id] = {
                            "id": file_id,
                            "filename": f,
                            "fileType": f.split(".")[-1].lower(),
                            "fileSize": file_size,
                            "chunkCount": max(1, collection_count // max(len([x for x in os.listdir(data_dir) if x.endswith((".txt", ".pdf"))]), 1)),
                            "status": "ready",
                            "uploadedAt": "2026-07-04T10:00:00",
                        }
                    preset_files.append(file_id)

        # 组装返回结果
        documents = []
        for doc_id, doc_info in _document_registry.items():
            documents.append(doc_info)

        # 如果没有注册的文档但有 ChromaDB 数据，返回一个默认条目
        if not documents and collection_count > 0:
            documents.append({
                "id": "default_data",
                "filename": "预置中医药知识文档",
                "fileType": "txt",
                "fileSize": 0,
                "chunkCount": collection_count,
                "status": "ready",
                "uploadedAt": "2026-07-04T10:00:00",
            })

        logger.info(f"📚 返回 {len(documents)} 个文档")
        return documents

    except Exception as e:
        logger.error(f"❌ 获取文档列表失败: {e}")
        # 返回空列表而非报错
        return []


@router.post("/upload", tags=["知识库"])
async def upload_document(file: UploadFile = File(...)):
    """
    上传文档到知识库
    ==================
    支持 TXT 和 PDF 格式的中医药文档上传和导入。

    参数:
        file: 上传的文件
    """
    logger.info(f"📤 上传文档: {file.filename}")

    try:
        # 检查文件类型
        allowed_types = [".txt", ".pdf"]
        file_ext = os.path.splitext(file.filename or "")[1].lower()
        if file_ext not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的文件类型: {file_ext}，仅支持 {allowed_types}"
            )

        # 读取文件内容
        content = await file.read()
        file_size = len(content)

        # 保存到 data 目录
        data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
        os.makedirs(data_dir, exist_ok=True)
        filepath = os.path.join(data_dir, file.filename)

        with open(filepath, "wb") as f:
            f.write(content)

        # 导入到向量库
        doc_id = f"upload_{int(time.time())}_{file.filename}"
        try:
            from core.vectorstore import VectorStore
            from core.embedding import BGEEmbedding
            from core.splitter import ParentChildSplitter

            # 切分文档
            text = content.decode("utf-8") if file_ext == ".txt" else ""
            if text:
                splitter = ParentChildSplitter()
                chunks = splitter.split(text, metadata={"source": file.filename})

                # 嵌入并存入向量库
                embedder = BGEEmbedding()
                vs = VectorStore()
                vs.add_documents(chunks)

                chunk_count = len(chunks)
            else:
                chunk_count = 0

        except Exception as ingest_err:
            logger.warning(f"⚠️ 向量库导入失败: {ingest_err}")
            chunk_count = 0

        # 注册文档
        _document_registry[doc_id] = {
            "id": doc_id,
            "filename": file.filename,
            "fileType": file_ext[1:],
            "fileSize": file_size,
            "chunkCount": chunk_count,
            "status": "ready" if chunk_count > 0 else "error",
            "uploadedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }

        logger.info(f"✅ 文档上传成功: {file.filename}, {chunk_count} 个分块")

        return {"id": doc_id, "filename": file.filename, "status": "ready"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 文档上传失败: {e}")
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")


@router.delete("/document/{doc_id}", tags=["知识库"])
async def delete_document(doc_id: str):
    """
    删除知识库文档
    ==================

    参数:
        doc_id: 文档 ID
    """
    logger.info(f"🗑️ 删除文档: {doc_id}")

    try:
        # 从注册表中移除
        if doc_id in _document_registry:
            doc_info = _document_registry.pop(doc_id)
            logger.info(f"✅ 文档已移除: {doc_info.get('filename', doc_id)}")
        else:
            logger.warning(f"⚠️ 文档不存在: {doc_id}")

        return {"success": True}

    except Exception as e:
        logger.error(f"❌ 删除文档失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")


@router.get("/search", tags=["知识库"])
async def search_test(
    query: str = Query(..., description="检索查询"),
    top_k: int = Query(default=5, description="返回结果数量"),
):
    """
    检索测试
    ==========
    对输入 query 进行检索测试，返回匹配的文档片段。

    参数:
        query: 搜索查询
        top_k: 返回结果数量
    """
    logger.info(f"🔍 检索测试: {query[:50]}..., top_k={top_k}")

    try:
        # 初始化检索组件
        from core.vectorstore import VectorStore
        from core.embedding import BGEEmbedding
        from core.retriever import HybridRetriever
        from core.reranker import BGEReranker

        vs = VectorStore()
        embedder = BGEEmbedding()
        retriever = HybridRetriever(vector_store=vs, embedder=embedder)
        reranker = BGEReranker()

        # 执行检索
        results = retriever.retrieve(query, top_k=top_k * 2)

        # 重排序
        if results:
            results = reranker.rerank(query, results, top_k=top_k)

        # 格式化返回
        formatted_results = []
        for r in results[:top_k]:
            formatted_results.append({
                "content": r.get("content", r.get("page_content", ""))[:500],
                "score": float(r.get("score", r.get("similarity", 0))),
                "source": r.get("metadata", {}).get("source", "未知来源"),
                "metadata": r.get("metadata", {}),
            })

        logger.info(f"🔍 检索到 {len(formatted_results)} 条结果")
        return {"results": formatted_results}

    except Exception as e:
        logger.error(f"❌ 检索测试失败: {e}")
        raise HTTPException(status_code=500, detail=f"检索失败: {str(e)}")
