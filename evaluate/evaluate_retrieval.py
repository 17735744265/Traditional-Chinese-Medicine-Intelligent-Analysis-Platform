"""
检索评估模块
============
评估混合检索系统的性能。

评估指标：
- Recall@K: 前K个结果中包含多少相关文档
- Precision@K: 前K个结果中有多少是相关的
- MRR (Mean Reciprocal Rank): 第一个相关结果的排名倒数
"""

# 导入日志记录器
import logging
# 导入JSON模块
import json
# 导入时间模块
import time
# 导入类型提示
from typing import List, Dict, Optional

# 导入配置
from config.settings import settings

# 获取本模块的日志记录器
logger = logging.getLogger(__name__)


def load_test_set(test_set_path: Optional[str] = None) -> List[Dict]:
    """
    加载测试集
    ============

    参数:
        test_set_path: 测试集JSON文件路径

    返回:
        List[Dict]: 测试集数据
    """
    # 使用配置中的默认路径
    path = test_set_path or settings.TEST_SET_PATH

    try:
        # 读取JSON文件
        with open(path, 'r', encoding='utf-8') as f:
            test_data = json.load(f)

        # 记录加载成功
        logger.info(f"📊 测试集加载成功: {len(test_data)} 条测试用例")
        return test_data

    except FileNotFoundError:
        # 文件不存在
        logger.error(f"❌ 测试集文件不存在: {path}")
        return []
    except json.JSONDecodeError as e:
        # JSON解析失败
        logger.error(f"❌ 测试集JSON解析失败: {e}")
        return []


def evaluate_retrieval(
    test_set: List[Dict],
    # 评估的K值列表
    k_values: List[int] = None,
) -> Dict:
    """
    评估检索系统性能
    ===================

    参数:
        test_set: 测试集，每条包含query和relevant_docs
        k_values: 评估的K值列表

    返回:
        Dict: 评估报告
    """
    # 默认K值
    if k_values is None:
        k_values = [1, 3, 5, 10]

    # 初始化检索器
    from core.vectorstore import VectorStore
    from core.embedding import BGEEmbedding
    from core.retriever import HybridRetriever

    vector_store = VectorStore()
    embedder = BGEEmbedding()
    retriever = HybridRetriever(vector_store=vector_store, embedder=embedder)

    # 初始化评估指标累加器
    recall_at_k = {k: 0.0 for k in k_values}  # Recall@K累加
    precision_at_k = {k: 0.0 for k in k_values}  # Precision@K累加
    rr_sum = 0.0  # 倒数排名累加（用于计算MRR）

    # 测试用例计数
    total_queries = 0

    # 遍历测试集
    for i, test_case in enumerate(test_set):
        # 获取查询和相关文档
        query = test_case.get("query", "")
        relevant_ids = set(test_case.get("relevant_docs", []))

        # 跳过无效测试用例
        if not query or not relevant_ids:
            continue

        total_queries += 1

        try:
            # 执行检索（获取最大K值数量的结果）
            max_k = max(k_values)
            results = retriever.retrieve(query, top_k=max_k)

            # 提取检索到的文档标识
            retrieved_ids = set()
            for result in results:
                # 使用chunk_id或文本作为标识
                doc_id = result.get("metadata", {}).get("chunk_id", result.get("text", "")[:50])
                retrieved_ids.add(doc_id)

            # 计算各K值的指标
            for k in k_values:
                # 取前K个结果
                top_k_results = results[:k]
                top_k_ids = set()
                for r in top_k_results:
                    doc_id = r.get("metadata", {}).get("chunk_id", r.get("text", "")[:50])
                    top_k_ids.add(doc_id)

                # 计算Recall@K = |检索到的相关文档| / |所有相关文档|
                relevant_retrieved = len(top_k_ids & relevant_ids)
                recall_at_k[k] += relevant_retrieved / len(relevant_ids) if relevant_ids else 0

                # 计算Precision@K = |检索到的相关文档| / |检索到的文档总数|
                precision_at_k[k] += relevant_retrieved / k if k > 0 else 0

            # 计算MRR（第一个相关结果的排名倒数）
            for rank, result in enumerate(results, 1):
                doc_id = result.get("metadata", {}).get("chunk_id", result.get("text", "")[:50])
                if doc_id in relevant_ids:
                    # 找到第一个相关文档
                    rr_sum += 1.0 / rank
                    break

        except Exception as e:
            # 单个测试用例执行失败
            logger.error(f"❌ 测试用例 {i+1} 执行失败: {e}")
            continue

    # 计算平均指标
    report = {
        "total_queries": total_queries,
        "k_values": k_values,
    }

    # Recall@K
    for k in k_values:
        avg_recall = recall_at_k[k] / total_queries if total_queries > 0 else 0
        report[f"Recall@{k}"] = round(avg_recall, 4)

    # Precision@K
    for k in k_values:
        avg_precision = precision_at_k[k] / total_queries if total_queries > 0 else 0
        report[f"Precision@{k}"] = round(avg_precision, 4)

    # MRR
    report["MRR"] = round(rr_sum / total_queries, 4) if total_queries > 0 else 0

    # 记录评估结果
    logger.info(f"📊 检索评估完成: {total_queries} 条查询")
    for k in k_values:
        logger.info(f"   Recall@{k}: {report[f'Recall@{k}']:.4f}")
        logger.info(f"   Precision@{k}: {report[f'Precision@{k}']:.4f}")
    logger.info(f"   MRR: {report['MRR']:.4f}")

    return report


def generate_report(report: Dict) -> str:
    """
    生成可读的评估报告文本
    ==========================

    参数:
        report: 评估报告字典

    返回:
        str: 格式化的报告文本
    """
    lines = [
        "=" * 50,
        "📊 检索系统评估报告",
        "=" * 50,
        f"测试查询数: {report.get('total_queries', 0)}",
        f"评估K值: {report.get('k_values', [])}",
        "",
        "--- Recall@K ---",
    ]

    # 添加Recall@K
    for k in report.get("k_values", []):
        key = f"Recall@{k}"
        if key in report:
            lines.append(f"  Recall@{k}: {report[key]:.4f}")

    lines.append("")
    lines.append("--- Precision@K ---")

    # 添加Precision@K
    for k in report.get("k_values", []):
        key = f"Precision@{k}"
        if key in report:
            lines.append(f"  Precision@{k}: {report[key]:.4f}")

    # 添加MRR
    lines.append("")
    lines.append(f"MRR: {report.get('MRR', 0):.4f}")
    lines.append("=" * 50)

    return "\n".join(lines)


if __name__ == "__main__":
    # 直接运行时执行评估
    # 配置日志
    logging.basicConfig(level=logging.INFO)

    # 加载测试集
    test_set = load_test_set()

    if test_set:
        # 执行评估
        report = evaluate_retrieval(test_set)
        # 生成报告文本
        report_text = generate_report(report)
        # 打印报告
        print(report_text)
    else:
        print("⚠️ 测试集为空，无法执行评估")
