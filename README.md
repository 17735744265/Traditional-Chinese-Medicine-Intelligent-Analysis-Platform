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

### 环境要求

- **Python** 3.10+
- **Node.js** 18+ (前端)
- **DeepSeek API Key** ([获取地址](https://platform.deepseek.com))

### 方式一：一键启动（推荐）

```bash
cd tcm-analysis-platform

# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置 .env（填入 DEEPSEEK_API_KEY）
cp .env.example .env

# 3. 导入数据 + 检查环境
python start.py ingest

# 4. 分别在两个终端启动：
# 终端1：后端
python start.py backend
# 终端2：前端
cd frontend && npx vite --host 0.0.0.0 --port 3000

# 然后访问 http://localhost:3000/chat
```

### 方式二：手动启动

```bash
# 1. 安装依赖
pip install -r requirements.txt
cd frontend && npm install && cd ..

# 2. 配置环境变量
cp .env.example .env  # 编辑填入 DEEPSEEK_API_KEY

# 3. 导入数据
python ingest.py

# 4. 启动后端 (http://localhost:8000)
python main.py

# 5. 启动前端 (http://localhost:3000)
cd frontend && npx vite --host 0.0.0.0 --port 3000
```

### 方式三：Docker 部署

```bash
docker-compose up -d
```

### 📺 实时日志监控

```bash
python logs.py            # 实时跟踪（Ctrl+C 退出）
python logs.py -n 30      # 显示最近 30 行
python logs.py -a         # 显示今日全部日志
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
├── frontend/                  # 前端 (React + TypeScript)
│   ├── src/
│   │   ├── pages/ChatPage.tsx # 对话主页面
│   │   ├── components/        # UI 组件
│   │   └── api/               # API 调用
│   └── vite.config.ts
├── evaluate/                  # 评估模块
│   ├── evaluate_retrieval.py  # 检索评估
│   └── evaluate_agent.py      # Agent评估
├── start.py                   # 一键启动脚本
├── logs.py                    # 实时日志查看
└── data/                      # 数据目录
    ├── test_set.json          # 测试集（20条问答对）
    └── sample_docs/           # 示例文档
        ├── 针灸基础理论.txt
        ├── 针灸学基础知识.txt
        ├── 黄芪药理作用.txt
        ├── 六味地黄丸.txt
        └── ...
```

## 📡 API 接口

服务启动后访问 http://localhost:8000/docs 查看 Swagger 文档。

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/health` | GET | 健康检查 |
| `/api/chat` | POST | 多轮对话（带知识库检索） |
| `/api/analyze` | POST | 多Agent深度分析（研究员→分析师→撰写员→核查员） |
| `/api/analyze/stream` | GET | SSE 流式分析（实时进度） |
| `/api/query` | POST | 单轮问答 |
| `/api/chat/history` | GET | 对话历史 |

**请求示例：**

```bash
# 快速问答（带知识库检索）
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "什么是针灸", "session_id": "test"}'

# 深度多Agent分析
curl -X POST http://localhost:8000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"question": "分析黄芪的药理作用", "session_id": "test"}'
```

### 响应字段

**ChatResponse：**
```json
{
  "reply": "针灸是中医的重要组成部分...",
  "sources": [
    {"id": "1", "title": "针灸基础理论", "source": "知识库 · 针灸基础理论",
     "snippet": "针灸包括针法和灸法...", "confidence": 0.85}
  ],
  "status": "completed"
}
```

**AnalyzeResponse：**
```json
{
  "report": "# 黄芪药理作用分析报告\n\n## 摘要...",
  "agent_steps": [
    {"agent": "researcher", "agentName": "研究员", "status": "completed", "content": "..."},
    {"agent": "analyst", "agentName": "分析师", "status": "completed", "content": "..."},
    {"agent": "writer", "agentName": "撰写员", "status": "completed", "content": "..."},
    {"agent": "reviewer", "agentName": "核查员", "status": "completed", "content": "核查通过"}
  ],
  "sources": [...],
  "metadata": {"total_time": 22.5, "search_attempts": 1},
  "status": "completed"
}
```

## 📊 评估指标

- **检索评估**：Recall@K, Precision@K, MRR
- **Agent评估**：任务完成率, 幻觉率, 来源标注率

## 📄 许可证

MIT License
