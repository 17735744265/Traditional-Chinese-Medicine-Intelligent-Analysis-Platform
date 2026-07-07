"""
数据导入脚本
============
将data/sample_docs/目录下的文本文件导入到ChromaDB向量数据库中。

导入流程：
1. 读取文本文件
2. 使用TCMDocumentSplitter切分文档（父块+子块）
3. 使用BGE-m3将文本转换为嵌入向量
4. 将文档和向量存入ChromaDB

使用方法：
    python ingest.py
"""

# 导入日志记录器
import logging
# 导入操作系统模块
import os
# 导入时间模块
import time
# 导入glob模块用于文件匹配
import glob

# 导入配置
from config.settings import settings
# 导入文档切分器
from core.splitter import TCMDocumentSplitter
# 导入嵌入模型
from core.embedding import BGEEmbedding
# 导入向量库
from core.vectorstore import VectorStore

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


def discover_documents(docs_dir: str) -> list:
    """
    发现并列出文档目录下的所有文本文件
    =======================================

    支持的文件格式：.txt, .md, .text

    参数:
        docs_dir: 文档目录路径

    返回:
        list: 文件路径列表
    """
    # 支持的文件扩展名
    extensions = ["*.txt", "*.md", "*.text"]
    # 存储找到的文件
    files = []

    # 遍历每种扩展名
    for ext in extensions:
        # 使用glob匹配文件
        pattern = os.path.join(docs_dir, ext)
        matched = glob.glob(pattern)
        # 将匹配到的文件加入列表
        files.extend(matched)

    # 按文件名排序
    files.sort()

    # 记录发现的文件
    logger.info(f"📂 在 {docs_dir} 中发现 {len(files)} 个文档文件:")
    for f in files:
        logger.info(f"   - {os.path.basename(f)}")

    # 返回文件列表
    return files


def ingest_documents(
    docs_dir: str = None,
    # 是否清空已有数据
    clear_existing: bool = False,
):
    """
    执行文档导入
    ==============
    完整的导入流程：读取 → 切分 → 嵌入 → 存储

    参数:
        docs_dir: 文档目录路径
        clear_existing: 是否清空已有数据
    """
    # 使用配置中的默认目录
    docs_dir = docs_dir or settings.SAMPLE_DOCS_DIR

    # 记录导入开始
    logger.info("=" * 60)
    logger.info("📥 开始数据导入")
    logger.info("=" * 60)

    # 记录开始时间
    start_time = time.time()

    # ===== 第一步：发现文档 =====
    files = discover_documents(docs_dir)
    if not files:
        logger.warning("⚠️ 未找到任何文档文件，导入终止")
        return

    # ===== 第二步：初始化组件 =====
    logger.info("⏳ 初始化处理组件...")

    # 创建文档切分器
    splitter = TCMDocumentSplitter(
        parent_chunk_size=1500,  # 父块大小
        child_chunk_size=500,    # 子块大小
        overlap=100,             # 重叠大小
    )

    # 创建嵌入模型
    embedder = BGEEmbedding()

    # 创建向量库
    vector_store = VectorStore()

    # 如果需要清空已有数据
    if clear_existing:
        logger.warning("🗑️ 清空已有向量数据...")
        try:
            vector_store.delete_collection()
            logger.info("✅ 已有数据已清空")
        except Exception as e:
            logger.warning(f"⚠️ 清空数据失败（可能集合不存在）: {e}")

    # ===== 第三步：处理每个文档 =====
    total_chunks = 0  # 总块数计数
    total_parents = 0  # 总父块数计数

    for file_path in files:
        # 获取文件名（不含扩展名）
        file_name = os.path.splitext(os.path.basename(file_path))[0]
        # 记录处理进度
        logger.info(f"\n{'='*40}")
        logger.info(f"📄 处理文档: {file_name}")

        try:
            # 读取文件内容
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()

            # 检查文件内容是否为空
            if not text.strip():
                logger.warning(f"⚠️ 文件 {file_name} 为空，跳过")
                continue

            # 记录文件字符数
            logger.info(f"   字符数: {len(text)}")

            # ===== 切分文档 =====
            chunks = splitter.split_document(text, source_file=file_name)

            # 统计父块和子块数量
            parent_chunks = [c for c in chunks if c.chunk_type == "parent"]
            child_chunks = [c for c in chunks if c.chunk_type == "child"]
            logger.info(f"   父块: {len(parent_chunks)}, 子块: {len(child_chunks)}")

            total_parents += len(parent_chunks)
            total_chunks += len(chunks)

            # ===== 提取文本和元数据 =====
            # 只存储子块用于检索（子块更精细，检索精度更高）
            # 但保留父块信息用于回溯
            docs_to_store = []
            for chunk in chunks:
                docs_to_store.append({
                    "id": chunk.chunk_id,
                    "text": chunk.text,
                    "metadata": {
                        "source_file": chunk.source_file,
                        "chunk_type": chunk.chunk_type,
                        "parent_id": chunk.parent_id or "",
                        "chunk_id": chunk.chunk_id,
                    }
                })

            # ===== 批量嵌入 =====
            logger.info(f"   正在生成嵌入向量...")
            texts = [d["text"] for d in docs_to_store]
            # 使用BGE-m3生成嵌入向量
            embeddings = embedder.embed_batch(texts, batch_size=32)
            logger.info(f"   嵌入完成，向量维度: {len(embeddings[0]) if embeddings else 0}")

            # ===== 存入向量库 =====
            logger.info(f"   正在写入ChromaDB...")
            vector_store.add_documents(
                ids=[d["id"] for d in docs_to_store],
                documents=[d["text"] for d in docs_to_store],
                embeddings=embeddings,
                metadatas=[d["metadata"] for d in docs_to_store],
            )
            logger.info(f"   ✅ 文档 {file_name} 导入成功")

        except FileNotFoundError:
            # 文件不存在
            logger.error(f"❌ 文件不存在: {file_path}")
        except Exception as e:
            # 其他异常
            logger.error(f"❌ 处理文件 {file_name} 失败: {e}")

    # ===== 第四步：导入完成汇总 =====
    elapsed = time.time() - start_time
    logger.info(f"\n{'='*60}")
    logger.info("📊 数据导入完成汇总:")
    logger.info(f"   处理文件数: {len(files)}")
    logger.info(f"   总块数: {total_chunks} (父块: {total_parents})")
    logger.info(f"   总耗时: {elapsed:.2f}秒")

    # 检查向量库中的总文档数
    try:
        total_in_db = vector_store.get_count()
        logger.info(f"   向量库总文档数: {total_in_db}")
    except Exception:
        pass

    logger.info("=" * 60)


if __name__ == "__main__":
    # 直接运行时执行导入
    # 验证配置
    settings.validate()

    # 执行导入（不清空已有数据）
    ingest_documents(clear_existing=False)
