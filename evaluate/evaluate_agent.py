"""
Agent评估模块
=============
评估Multi-Agent系统的工作质量。

评估指标：
- 任务完成率: 成功完成分析任务的比例
- 幻觉率: 输出中包含编造信息的比例
- 来源标注率: 输出中正确标注来源的比例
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
    """
    path = test_set_path or settings.TEST_SET_PATH
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"❌ 加载测试集失败: {e}")
        return []


def evaluate_agent_performance(
    test_set: List[Dict],
    # 评估的最大查询数（避免长时间运行）
    max_queries: int = 10,
) -> Dict:
    """
    评估Agent系统性能
    =====================

    参数:
        test_set: 测试集
        max_queries: 最大评估查询数

    返回:
        Dict: 评估报告
    """
    # 初始化Supervisor
    from agents.supervisor import SupervisorAgent
    supervisor = SupervisorAgent()

    # 初始化评估指标
    total_queries = 0  # 总查询数
    completed_queries = 0  # 成功完成的查询数
    hallucination_count = 0  # 检测到幻觉的次数
    has_sources_count = 0  # 有来源标注的次数
    total_time = 0.0  # 总耗时

    # 详细结果列表
    detailed_results = []

    # 遍历测试集（限制数量）
    for i, test_case in enumerate(test_set[:max_queries]):
        query = test_case.get("query", "")
        expected_answer = test_case.get("answer", "")

        if not query:
            continue

        total_queries += 1
        logger.info(f"📊 评估 [{i+1}/{min(len(test_set), max_queries)}]: {query[:30]}...")

        try:
            # 执行分析
            start_time = time.time()
            result = supervisor.query(question=query)
            elapsed = time.time() - start_time
            total_time += elapsed

            # 检查是否成功完成
            status = result.get("status", "unknown")
            if status == "completed":
                completed_queries += 1

            # 检查来源标注
            sources = result.get("sources", [])
            if sources and len(sources) > 0:
                has_sources_count += 1

            # 简单的幻觉检测：检查回答是否为空或过短
            answer = result.get("answer", "")
            if not answer or len(answer) < 10:
                hallucination_count += 1

            # 记录详细结果
            detailed_results.append({
                "query": query,
                "status": status,
                "has_sources": len(sources) > 0,
                "answer_length": len(answer),
                "time": round(elapsed, 2),
            })

        except Exception as e:
            # 单个查询失败
            logger.error(f"❌ 评估查询 {i+1} 失败: {e}")
            detailed_results.append({
                "query": query,
                "status": "error",
                "error": str(e),
            })

    # 计算评估指标
    report = {
        "total_queries": total_queries,
        "completed_queries": completed_queries,
        "completion_rate": round(completed_queries / total_queries, 4) if total_queries > 0 else 0,
        "hallucination_count": hallucination_count,
        "hallucination_rate": round(hallucination_count / total_queries, 4) if total_queries > 0 else 0,
        "has_sources_count": has_sources_count,
        "source_annotation_rate": round(has_sources_count / total_queries, 4) if total_queries > 0 else 0,
        "avg_time": round(total_time / total_queries, 2) if total_queries > 0 else 0,
        "detailed_results": detailed_results,
    }

    # 记录评估结果
    logger.info(f"📊 Agent评估完成: {total_queries} 条查询")
    logger.info(f"   任务完成率: {report['completion_rate']:.2%}")
    logger.info(f"   幻觉率: {report['hallucination_rate']:.2%}")
    logger.info(f"   来源标注率: {report['source_annotation_rate']:.2%}")
    logger.info(f"   平均耗时: {report['avg_time']:.2f}s")

    return report


if __name__ == "__main__":
    # 直接运行时执行评估
    logging.basicConfig(level=logging.INFO)

    # 加载测试集
    test_set = load_test_set()

    if test_set:
        # 执行评估
        report = evaluate_agent_performance(test_set, max_queries=5)
        # 打印报告
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("⚠️ 测试集为空，无法执行评估")
