# 修改日志 (Changelog)

> 中医药知识智能分析平台 — 问题修复与优化全记录  
> 基准提交: `285c742` → 最新提交: `391c2a0`

---

## 目录

1. [SSE 流式传输修复](#1-sse-流式传输修复)
2. [类型安全修复](#2-类型安全修复)
3. [来源引用功能修复](#3-来源引用功能修复)
4. [GBK 编码崩溃修复](#4-gbk-编码崩溃修复)
5. [日志系统优化](#5-日志系统优化)
6. [前端超时与错误处理修复](#6-前端超时与错误处理修复)
7. [健康检查接口修复](#7-健康检查接口修复)
8. [项目工具新增](#8-项目工具新增)
9. [依赖补全](#9-依赖补全)
10. [测试数据](#10-测试数据)
11. [文件变更清单](#11-文件变更清单)

---

## 1. SSE 流式传输修复

### 问题

`/api/analyze/stream` 端点使用 `list()` 强制求值 `graph.stream()`，导致所有 Agent 节点完成后才一次性推送事件。前端进度条无意义，SSE 完全失去实时性。

另外 `graph.stream()` 返回 `{node_name: state}` 字典格式，但代码按元组 `(node_name, node_output)` 解包，导致运行时报错崩溃。

### 修复

**文件：`api/routes.py`**

```python
# 旧代码（两个BUG）
graph_stream = await loop.run_in_executor(
    None,
    lambda: list(supervisor.graph.stream(initial_state))  # BUG1: list() 强制求值
)
for node_name, node_output in graph_stream:  # BUG2: 字典当元组解包
    ...

# 新代码：asyncio.Queue + 线程实现真正流式
event_loop = asyncio.get_event_loop()
result_queue: asyncio.Queue = asyncio.Queue()

def run_graph_thread():
    for chunk in supervisor.graph.stream(initial_state):
        for node_name, node_output in chunk.items():  # 正确：字典解包
            event_loop.call_soon_threadsafe(
                result_queue.put_nowait, (node_name, node_output)
            )
    event_loop.call_soon_threadsafe(result_queue.put_nowait, None)

executor = ThreadPoolExecutor(max_workers=1)
loop.run_in_executor(executor, run_graph_thread)

while True:
    item = await result_queue.get()
    if item is None:
        break
    node_name, node_output = item
    # 实时 yield SSE 事件...
```

### 效果

```
修复前: [34s] 所有事件一次性到达（无进度反馈）
修复后:
  [ 2s] researcher   -> running
  [10s] researcher   -> completed
  [10s] analyst      -> running
  [13s] analyst      -> completed
  [13s] writer       -> running
  ...
  [22s] COMPLETE
```

### 附加优化

- 新增 `_extract_stream_content()` 和 `_build_final_agent_steps()` 辅助函数
- 发送每个 Agent 的 `running` 事件（之前只有 researcher 有 running）
- 使用 `seen_nodes` 追踪已完成的节点，避免重复发送 running 事件

---

## 2. 类型安全修复

### 2.1 `agent_steps` 状态值非法

**问题：** 后端返回 `status: "unknown"`，但前端 `AgentStatus` 类型只接受 `'pending' | 'running' | 'completed' | 'error'`。组件 `statusConfig[step.status]` 查找返回 `undefined`，渲染崩溃。

**文件：`agents/supervisor.py`**

```python
# 新增状态标准化函数
_VALID_AGENT_STATUSES = {"pending", "running", "completed", "error"}

def _normalize_status(raw: str | None) -> str:
    if raw and raw in _VALID_AGENT_STATUSES:
        return raw
    if raw == "failed":
        return "error"
    return "pending"  # 未知值默认映射为 pending

# 所有 agent_steps 构建处使用
"status": _normalize_status(research_result.get("status")),  # 旧: "unknown"
```

### 2.2 `AgentTrace` Schema 缺少字段

**问题：** Pydantic `AgentTrace` 模型只有 `agent`, `status`, `passed` 三个字段。后端返回的 `agentName`, `content` 被 Pydantic 自动剥离，前端收到空对象导致 `KeyError`。

**文件：`api/schemas.py`**

```python
# 修复后
class AgentTrace(BaseModel):
    agent: str = Field(description="Agent标识")
    agentName: str = Field(default="", description="Agent显示名称")   # 新增
    status: str = Field(description="执行状态")
    content: str = Field(default="", description="输出内容摘要")       # 新增
    passed: Optional[bool] = Field(default=None, description="是否通过核查")
```

---

## 3. 来源引用功能修复

### 问题

前端点击"参考来源"标签无反应。根因有三层：

1. **后端崩溃** — `print(emoji)` 在 Windows GBK 下触发 `UnicodeEncodeError`，研究员崩溃，来源数据全空
2. **Fallback 格式错误** — `_extract_sources()` 返回 `{raw_text, type}` 格式，前端期望 `{id, title, source, snippet, confidence}`
3. **前端限制** — `SourceCitation` 组件仅当 `url` 或 `snippet` 非空时才可点击

### 修复

**文件：`agents/tcm_researcher.py`**

```python
# 新增方法：从工具 SOURCE_METADATA 块提取结构化来源
def _extract_sources_from_tools(self) -> List[Dict]:
    """解析 ===SOURCE_METADATA_START=== ... ===SOURCE_METADATA_END==="""
    # 正则提取 JSON 元数据 → {id, title, source, snippet, confidence}

# 重写 fallback 方法：3 种正则匹配 LLM 输出文本
def _extract_sources(self, content: str) -> List[Dict]:
    pattern1 = r'【来源(\d+)】\s*\(\s*文件:\s*([^,]+),\s*相关度:\s*([\d.]+)\s*\)'
    pattern2 = r'\[文档\s*(\d+)\]\s*(.+?)(?:[，,。\n]|$)'
    pattern3 = r'\[来源[：:]\s*(.+?)\]'
```

**文件：`frontend/src/components/SourceCitation.tsx`** — 全面重写

```tsx
// 旧代码：仅 url 或 snippet 非空时 isClickable = true
const isClickable = hasUrl || hasSnippet;

// 新代码：所有来源均可点击
const handleClick = () => {
    if (hasUrl) window.open(source.url, '_blank');
    else setDetailVisible(true);  // 弹出 Modal 显示所有信息
};

// Modal 内容：Descriptions 组件展示所有字段
<Modal>
  <Descriptions>
    <Item label="编号">{sourceId}</Item>
    <Item label="标题">{sourceTitle}</Item>
    <Item label="来源">{sourceDesc}</Item>
    <Item label="置信度"><Tag color={...}>85%</Tag></Item>
  </Descriptions>
  <div>相关内容：{snippet || <Empty description="暂无详细摘要" />}</div>
</Modal>
```

---

## 4. GBK 编码崩溃修复

### 问题

Windows 控制台默认 GBK 编码无法处理 emoji 字符（🔴🟢🟡🔵...），所有包含 emoji 的 `print()` 语句在运行时触发 `UnicodeEncodeError`。

### 修复

**全局搜索清除 `print(emoji)`，替换为 `logger`。**

| 文件 | 修改 |
|------|------|
| `agents/tcm_researcher.py` | `print("🔴 DEBUG...")` → `logger.info("研究员...")` |
| `agents/supervisor.py` | `print("🟡 [Supervisor]...")` → `logger.info("[Supervisor]...")` |
| `tools/tcm_knowledge_tool.py` | `print("🟢 [工具]...")` → `logger.info("[工具]...")` |
| `api/routes.py` | `print("🔵 SSE DEBUG...")` → 删除（改用 logger） |
| `core/retriever.py` | `logger.info("🔵 Dense...")` → `logger.info("[Dense]...")` |

### 预防措施

**文件：`main.py`**

```python
# 强制 stderr 为 UTF-8，确保 emoji 日志在 Windows 终端正常显示
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
```

**文件：`logs.py`**

```python
# 强制 stdout 为 UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
```

---

## 5. 日志系统优化

### 问题

- `main.py` 和 `config/settings.py` 各有一套 loguru 配置，冲突导致重复输出
- 标准 `logging` 模块的日志无法被 loguru 统一管理
- 第三方库（chromadb, httpx, huggingface_hub）的 DEBUG 日志过于嘈杂
- 无日志文件持久化

### 修复

**文件：`main.py`** — 集中化日志配置

```python
# 移除 loguru 默认 handler
loguru_logger.remove()

# 彩色终端输出
loguru_logger.add(
    sys.stderr,
    format="<green>{time:HH:mm:ss}</green> | <level>{level:<7}</level> | "
           "<cyan>{name:<20}</cyan> | <level>{message}</level>",
    level="INFO", colorize=True, backtrace=False, diagnose=False,
)

# 文件日志（10MB 轮转，保留 7 天）
loguru_logger.add(
    "logs/app_{time:YYYY-MM-DD}.log",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level:<7} | {name:<20} | {message}",
    level="DEBUG", rotation="10 MB", retention="7 days", encoding="utf-8",
)

# 静音第三方库
for noisy in ["httpx", "huggingface_hub", "sentence_transformers", "urllib3",
               "chromadb", "chromadb.telemetry"]:
    loguru_logger.disable(noisy)
logging.getLogger("chromadb").setLevel(logging.WARNING)

# 标准 logging → loguru 桥接
class _InterceptHandler(logging.Handler):
    def emit(self, record):
        loguru_logger.bind(name=record.name[:22]).opt(
            depth=6, exception=record.exc_info
        ).log(record.levelname, record.getMessage())

logging.basicConfig(handlers=[_InterceptHandler()], level=logging.INFO, force=True)
```

**文件：`config/settings.py`** — 移除重复的 loguru 配置块

---

## 6. 前端超时与错误处理修复

### 6.1 120s 超时 race condition

**问题：** `ChatPage.tsx` 中 `setTimeout` 无条件在 120s 后 `reject()`，即使分析仍在正常进行。没有 `clearTimeout` 清理机制。

**文件：`frontend/src/pages/ChatPage.tsx`**

```typescript
// 旧代码
setTimeout(() => { eventSource.close(); reject(new Error('分析超时')); }, 120000);

// 新代码：safeResolve/safeReject 模式 + 正确清理
let settled = false;
let timeoutId: ReturnType<typeof setTimeout> | null = null;

const safeResolve = () => {
    if (!settled) { settled = true; clearTimeout(timeoutId); resolve(); }
};
const safeReject = (err) => {
    if (!settled) { settled = true; clearTimeout(timeoutId); reject(err); }
};

// 延迟提升到 5 分钟，正常完成/降级会自动清除
timeoutId = setTimeout(() => { eventSource.close(); safeReject(...); }, 300000);
```

### 6.2 SSE 双重 fallback

**问题：** 后端发送 SSE `error` 事件 → `eventSource.close()` → 触发 `onerror` → 再次调用降级 API。

**文件：`frontend/src/api/chat.ts`**

```typescript
let alreadyFailed = false;

// 自定义 error 事件
eventSource.addEventListener('error', (event) => {
    alreadyFailed = true;  // 标记为已知错误
    // ... 处理业务错误
    eventSource.close();
});

// 原生 onerror：仅在非业务错误时触发 fallback
eventSource.onerror = (event) => {
    if (!alreadyFailed) {  // 防止二次触发
        onError?.(event);
    }
    eventSource.close();
};
```

### 6.3 错误消息不显示

**问题：** `ChatPage` 的 `onMessage` 回调只处理 `agent_step`、`content`、`complete`，不处理 `error` 类型。

```typescript
// 新增
if (data.type === 'error') {
    return { ...msg, content: data.content || '分析失败，请重试', isStreaming: false };
}
```

---

## 7. 健康检查接口修复

### 问题

前端 `SettingsPage` 显示"系统运行正常"但 **API 服务、知识库、Agent 系统**三个组件全部显示"异常"。

**根因：** 前后端字段名完全不匹配。

| 前端期望 (`HealthStatus`) | 后端实际返回 (`HealthResponse`) |
|---|---|
| `api: boolean` | ❌ 不存在，`undefined` |
| `knowledgeBase: boolean` | ❌ 不存在，`undefined` |
| `agents: boolean` | ❌ 不存在，`undefined` |
| `timestamp: string` | ❌ 在 `details` 内，`undefined` |
| `status: string` | ✅ `"healthy"` |

### 修复

**文件：`api/routes.py`**

```python
@router.get("/health", tags=["系统"])  # 移除 response_model=HealthResponse
async def health_check():
    # 逐组件检测
    api_ok = True
    agents_ok = True
    try: get_supervisor()
    except: agents_ok = False

    kb_ok = True
    try:
        vs = VectorStore()
        kb_ok = vs.get_count() > 0  # 知识库为空时降级
    except: kb_ok = False

    return JSONResponse(content={
        "status": "healthy" if (api_ok and kb_ok and agents_ok) else "degraded",
        "api": api_ok,
        "knowledgeBase": kb_ok,
        "agents": agents_ok,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "version": "1.0.0",
    })
```

**文件：`api/schemas.py`** — 同步更新 `HealthResponse` 模型字段

---

## 8. 项目工具新增

### 8.1 `start.py` — 一键启动脚本

```bash
python start.py              # 交互式启动
python start.py backend      # 后端：依赖检查 → 数据检查 → 启动
python start.py frontend     # 前端：Vite dev server
python start.py ingest       # 仅导入数据
```

### 8.2 `logs.py` — 实时日志查看

```bash
python logs.py               # 实时跟踪（Ctrl+C 退出）
python logs.py -n 30         # 显示最近 30 行
python logs.py -a            # 显示今日全部
```

---

## 9. 依赖补全

**文件：`requirements.txt`**

```
# 新增依赖
loguru>=0.7.0                       # 增强日志库（彩色终端 + 文件轮转）
FlagEmbedding>=1.2.0                # BGE 系列模型工具包
rank-bm25>=0.2.2                    # BM25 稀疏检索
redis>=5.0.0                        # Redis 客户端
python-multipart>=0.0.6             # FastAPI 文件上传支持
```

---

## 10. 测试数据

**新增文件：`data/sample_docs/`**

| 文档 | 内容 |
|------|------|
| `针灸基础理论.txt` | 针灸定义、经络学说、腧穴、针刺手法、灸法分类 |
| `针灸学基础知识.txt` | 经络系统详解、常用穴位 |
| `黄芪药理作用.txt` | 黄芪化学成分、免疫/心血管/抗肿瘤药理作用 |
| `六味地黄丸.txt` | 组方原理（三补三泻）、临床应用、现代药理研究 |

---

## 11. 文件变更清单

```
34 files changed, 3493 insertions(+), 619 deletions(-)

后端核心:
  api/routes.py          +350/-??  SSE流式、健康检查、辅助函数
  api/schemas.py         +30 /-??  AgentTrace、HealthResponse 字段补全
  agents/supervisor.py   +35 /-??  _normalize_status、emoji → logger
  agents/tcm_researcher.py +208/-?  _extract_sources_from_tools、3种fallback正则
  agents/base_agent.py   +88 /-??  工具调用日志增强
  config/settings.py     -14       移除重复loguru配置
  core/retriever.py      +25 /-??  emoji → text 日志
  tools/tcm_knowledge_tool.py +27/-?  emoji print → logger
  main.py                +223/-??  集中化日志系统、UTF-8 stderr

前端:
  frontend/src/components/SourceCitation.tsx +275/-??  全面重写
  frontend/src/pages/ChatPage.tsx             +37 /-??  超时race condition
  frontend/src/api/chat.ts                    +11 /-??  SSE双重fallback

新增工具文件:
  start.py                                    一键启动脚本
  logs.py                                     实时日志查看
  CHANGELOG.md                                本文档

新增数据:
  data/sample_docs/针灸基础理论.txt
  data/sample_docs/针灸学基础知识.txt
  data/sample_docs/黄芪药理作用.txt
  data/sample_docs/六味地黄丸.txt

新增模块:
  prompts/                                    提示词管理（agent_prompts, prompt_builder）
  skills/                                     技能模块（analysis, check, report, retrieval）
```
