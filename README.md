# 基于Multi-Agent协作的中医药知识智能分析平台

## 📖 项目简介

本项目是一个基于多智能体（Multi-Agent）协作架构的中医药知识智能分析平台。通过 LangGraph 编排多个专业 Agent（研究员、分析师、撰稿人、核查员），结合 RAG（检索增强生成）技术，实现对中医典籍、方剂、药材等知识的智能检索与分析。

### 核心特性

- **Multi-Agent协作**：四个专业Agent各司其职，Supervisor统一调度
- **混合检索**：BM25稀疏检索 + BGE-m3稠密检索 + BGE-Reranker重排序
- **多层记忆**：Redis短期记忆 + ChromaDB长期记忆 + LLM摘要压缩
- **安全防护**：幻觉检测、来源追踪、相似度阈值兜底
- **完整API**：FastAPI提供单轮问答、多Agent分析、多轮对话三种接口
- **一键部署**：Docker Compose编排，开箱即用

## 🏗️ 架构图

```
用户请求
   │
   ▼
┌─────────────────────────────────────────────┐
│              FastAPI 路由层                   │
│   POST /query | POST /analyze | POST /chat  │
└──────────────────────┬──────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────┐
│           Supervisor 调度器                   │
│          (LangGraph StateGraph)              │
├─────────────────────────────────────────────┤
│                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  │
│  │ 研究员   │→ │ 分析师   │→ │ 撰稿人   │  │
│  │ Agent    │  │ Agent    │  │ Agent    │  │
│  └──────────┘  └──────────┘  └──────────┘  │
│       ↑                           │         │
│       │         ┌──────────┐      │         │
│       └─────────│ 核查员   │←─────┘         │
│                 │ Agent    │                │
│                 └──────────┘                │
└──────────────────────┬──────────────────────┘
                       │
          ┌────────────┼────────────┐
          ▼            ▼            ▼
   ┌────────────┐ ┌─────────┐ ┌──────────┐
   │ 混合检索   │ │ 记忆系统│ │ 安全护栏 │
   │ BM25+Dense │ │短期+长期│ │幻觉+来源 │
   │ +Reranker  │ │+摘要压缩│ │检测+追踪 │
   └────────────┘ └─────────┘ └──────────┘
          │            │            │
          ▼            ▼            ▼
   ┌────────────┐ ┌─────────┐ ┌──────────┐
   │ ChromaDB   │ │  Redis  │ │ DeepSeek │
   │ 向量数据库 │ │ 缓存    │ │   LLM    │
   └────────────┘ └─────────┘ └──────────┘
```

## 🛠️ 技术栈

| 组件 | 技术选型 | 说明 |
|------|---------|------|
| Agent框架 | LangGraph + LangChain | 多Agent编排与工具调用 |
| 大语言模型 | DeepSeek API (deepseek-chat) | OpenAI兼容接口 |
| 嵌入模型 | BGE-m3 | 本地运行，支持中英文 |
| 向量数据库 | ChromaDB | 本地持久化模式 |
| 短期记忆 | Redis | 会话上下文缓存，可降级为内存 |
| 重排序 | BGE-Reranker | 二次精排提升检索质量 |
| API服务 | FastAPI | 高性能异步API |
| 部署 | Docker + Docker Compose | 一键编排部署 |

## 🚀 快速启动

### 方式一：本地运行

```bash
# 1. 克隆项目
cd tcm-analysis-platform

# 2. 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置环境变量
cp .env.example .env
# 编辑 .env 文件，填入 DEEPSEEK_API_KEY

# 5. 导入示例数据
python ingest.py

# 6. 启动服务
python main.py
# 服务启动在 http://localhost:8000
```

### 方式二：Docker部署

```bash
# 确保 .env 文件已配置
docker-compose up -d
# 服务启动在 http://localhost:8000
```

## 📂 目录结构

```
tcm-analysis-platform/
├── README.md                  # 项目说明文档
├── requirements.txt           # Python依赖
├── .env.example               # 环境变量模板
├── docker-compose.yml         # Docker编排文件
├── Dockerfile                 # Docker镜像构建
├── main.py                    # 主入口
├── ingest.py                  # 数据导入脚本
├── config/
│   └── settings.py            # 全局配置
├── core/                      # 核心模块
│   ├── splitter.py            # 文档切分（语义+父块回溯）
│   ├── embedding.py           # BGE-m3嵌入模块
│   ├── retriever.py           # 混合检索（BM25+Dense+融合）
│   ├── reranker.py            # BGE-Reranker重排序
│   └── vectorstore.py         # ChromaDB向量库管理
├── agents/                    # 智能体模块
│   ├── base_agent.py          # Agent基类
│   ├── tcm_researcher.py      # 中医药研究员Agent
│   ├── data_analyst.py        # 数据分析师Agent
│   ├── report_writer.py       # 报告撰写Agent
│   ├── fact_checker.py        # 事实核查Agent
│   └── supervisor.py          # Supervisor调度器
├── memory/                    # 记忆系统
│   ├── short_term.py          # 短期记忆（Redis/内存）
│   ├── long_term.py           # 长期记忆（向量库）
│   └── summarizer.py          # 摘要压缩
├── guardrails/                # 安全护栏
│   ├── hallucination_check.py # 幻觉检测
│   └── source_tracker.py      # 来源追踪
├── tools/                     # 工具集
│   ├── tcm_knowledge_tool.py  # 中医知识查询工具
│   ├── herb_interaction_tool.py # 药材配伍查询
│   ├── prescription_tool.py   # 方剂查询
│   └── calc_tool.py           # 指标计算
├── api/                       # API层
│   ├── routes.py              # FastAPI路由
│   └── schemas.py             # 请求响应模型
├── evaluate/                  # 评估模块
│   ├── evaluate_retrieval.py  # 检索评估
│   └── evaluate_agent.py      # Agent评估
└── data/                      # 数据目录
    ├── test_set.json          # 测试集（20条问答对）
    └── sample_docs/           # 示例文档
        ├── 中药基础知识.txt
        ├── 经典方剂介绍.txt
        └── 中医诊断方法.txt
```

## 📡 API接口文档

### 1. 健康检查

```
GET /health
响应: {"status": "healthy", "version": "1.0.0"}
```

### 2. 单轮问答

```
POST /query
请求体: {"question": "当归的功效是什么？", "session_id": "test-001"}
响应: {"answer": "...", "sources": [...]}
```

### 3. 多Agent协作分析

```
POST /analyze
请求体: {"topic": "分析四物汤的配伍原理", "session_id": "test-001"}
响应: {"report": "...", "agent_trace": [...], "sources": [...]}
```

### 4. 多轮对话

```
POST /chat
请求体: {"message": "帮我分析这个方子", "session_id": "test-001", "history": [...]}
响应: {"reply": "...", "sources": [...]}
```

## 📊 评估指标

- **检索评估**：Recall@K, Precision@K, MRR
- **Agent评估**：任务完成率, 幻觉率, 来源标注率

## 📄 许可证

MIT License
