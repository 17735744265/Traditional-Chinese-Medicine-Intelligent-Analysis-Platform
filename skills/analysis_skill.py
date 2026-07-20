"""
数据分析技能 (DataAnalysisSkill)
=================================
封装对中医药知识的结构化分析能力：
- 配伍关系分析（君臣佐使、七情合和、十八反十九畏）
- 方剂组成分析（药物频率、用量规律、适应症分布）
- 数据驱动的推理与关联发现

与Agent的关系：
- 旧版：分析师Agent的prompt+LLM调用混在一起
- 新版：Skill负责"分析框架+数据提取"，Agent负责"调用Skill+整合结果"
  这样换分析框架不需要改Agent代码

输入:
    knowledge_summary: str — 研究员提供的知识摘要
    analysis_type: str — 分析类型（compatibility/composition/statistics）
    domain: str — 分析领域

输出:
    analysis_report: str — 结构化分析报告
    key_findings: List[Dict] — 关键发现列表
    analysis_trace: List[Dict] — 分析溯源（结论→数据→推理）
"""

import logging
from typing import Dict, List, Optional, Any

from langchain_core.messages import SystemMessage, HumanMessage

from skills.base_skill import BaseSkill

logger = logging.getLogger(__name__)


class DataAnalysisSkill(BaseSkill):
    """
    数据分析技能

    与分析师Agent的区别：
    - Skill: 纯数据层面的分析（统计、匹配、规则推理）
    - Agent: Skill + LLM调用 + 结果整合

    分析类型:
    - compatibility: 配伍关系分析（药材间协同/拮抗）
    - composition: 方剂组成分析（君臣佐使结构）
    - statistics: 统计归纳（频率、用量范围）
    """

    name = "data_analysis"

    # 分析类型对应的分析框架
    # 每个框架定义了需要提取的维度和输出结构
    ANALYSIS_FRAMEWORKS = {
        "compatibility": {
            "dimensions": [
                "君臣佐使角色分配",
                "七情合和关系（相须/相使/相畏/相杀/相反）",
                "十八反十九畏检查",
                "用量比例合理性",
            ],
            "output_template": "配伍分析报告",
        },
        "composition": {
            "dimensions": [
                "方剂药物组成",
                "核心药物（出现频率>60%）",
                "辅助药物（出现频率30-60%）",
                "加减规律",
            ],
            "output_template": "方剂组成分析报告",
        },
        "statistics": {
            "dimensions": [
                "药物使用频率统计",
                "常用剂量范围",
                "适应症分布",
                "剂型分布",
            ],
            "output_template": "统计归纳报告",
        },
    }

    def __init__(self, llm=None):
        """
        初始化分析技能

        参数:
            llm: ChatOpenAI实例 — 用于需要LLM辅助的分析
        """
        super().__init__()
        self.llm = llm

        logger.info("🔧 DataAnalysisSkill 初始化完成")

    def validate(self, **kwargs) -> Optional[str]:
        """输入校验：确保有知识摘要和分析类型"""
        if not kwargs.get("knowledge_summary"):
            return "knowledge_summary不能为空"
        analysis_type = kwargs.get("analysis_type", "compatibility")
        if analysis_type not in self.ANALYSIS_FRAMEWORKS:
            return f"不支持的分析类型: {analysis_type}"
        return None

    def _execute(self, **kwargs) -> Dict:
        """
        核心分析逻辑

        参数:
            knowledge_summary: str — 研究员的知识摘要
            analysis_type: str — 分析类型（默认compatibility）
            domain: str — 分析领域

        返回:
            Dict: 分析结果，包含analysis_report和key_findings
        """
        knowledge_summary = kwargs.get("knowledge_summary")
        analysis_type = kwargs.get("analysis_type", "compatibility")
        domain = kwargs.get("domain", "中医药")

        logger.info(f"📊 分析开始: 类型={analysis_type}, 领域={domain}")

        # 获取对应分析框架
        framework = self.ANALYSIS_FRAMEWORKS[analysis_type]

        # 如果有LLM，使用LLM进行深度分析
        if self.llm:
            analysis_data = self._llm_analysis(
                knowledge_summary=knowledge_summary,
                framework=framework,
                analysis_type=analysis_type,
                domain=domain,
            )
        else:
            # 无LLM时，使用规则化分析
            analysis_data = self._rule_based_analysis(
                knowledge_summary=knowledge_summary,
                framework=framework,
            )

        logger.info(f"✅ 分析完成: 发现{len(analysis_data.get('key_findings', []))}个关键点")

        return analysis_data

    def _llm_analysis(
        self,
        knowledge_summary: str,
        framework: Dict,
        analysis_type: str,
        domain: str,
    ) -> Dict:
        """使用LLM进行深度分析"""
        # 构建分析提示词
        dimensions_str = "\n".join(
            f"  - {d}" for d in framework["dimensions"]
        )

        prompt = f"""你是一位中医药数据分析专家。请基于以下知识摘要，按指定维度进行分析。

## 分析类型
{analysis_type}

## 分析维度
{dimensions_str}

## 知识摘要
{knowledge_summary}

## 输出要求
请按以下格式输出：
1. 对每个维度给出分析结论
2. 每个结论标注数据依据（从知识摘要中引用）
3. 给出置信度评级（高/中/低）
4. 标注发现的矛盾或异常"""

        messages = [
            SystemMessage(content="你是中医药数据分析专家，擅长从结构化知识中发现规律。"),
            HumanMessage(content=prompt),
        ]

        response = self.llm.invoke(messages)
        content = response.content

        return {
            "analysis_report": content,
            "analysis_type": analysis_type,
            "key_findings": self._extract_findings(content),
            "analysis_trace": [],  # 溯源信息在LLM输出中
        }

    def _rule_based_analysis(
        self,
        knowledge_summary: str,
        framework: Dict,
    ) -> Dict:
        """基于规则的分析（无LLM时使用）"""
        findings = []
        for dimension in framework["dimensions"]:
            findings.append({
                "dimension": dimension,
                "status": "待LLM分析",
                "confidence": "N/A",
            })

        return {
            "analysis_report": f"规则化分析完成，共{len(findings)}个维度",
            "key_findings": findings,
            "analysis_trace": [],
        }

    def _extract_findings(self, content: str) -> List[Dict]:
        """从LLM输出中提取关键发现"""
        findings = []
        for line in content.split('\n'):
            line = line.strip()
            # 简单启发式：匹配以数字或"-"开头的行作为发现
            if line and (line[0].isdigit() or line.startswith('-')):
                findings.append({
                    "text": line.lstrip('-').lstrip('0123456789.').strip(),
                    "raw_line": line,
                })
        return findings
