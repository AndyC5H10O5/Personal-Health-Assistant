# post_manager_layer

本包负责：**在「问诊结构化提交」与「长期记忆落盘」之间做异步解耦**，并预留多下游扩展。主对话里的工具 `submit_consult_content` 只负责校验、写审计日志、`publish` 事件；记忆合并/压缩/写 `memory/personal_health.md` 在后台线程中执行。

---

## 和「消息队列」的关系

这里**没有**使用 RabbitMQ、Kafka 等外部消息中间件，实现的是进程内的：

- **事件总线（Event Bus）**：`publish` 时把同一个事件**扇出**给所有 `subscribe` 的处理器；
- **后台线程**：每个处理器在独立 `threading.Thread`（daemon）里运行，避免阻塞工具返回。

| 常见 MQ 概念 | 本包现状 |
|-------------|---------|
| 消息持久化在 Broker | 事件是内存中的 Python 对象；**审计**靠项目根目录 `logs/consult_content.jsonl`（非消费队列） |
| 多消费者抢一条消息 | 这里是**广播**：每个订阅者各收到一份相同事件 |
| 进程崩溃不丢消息 | 当前实现**不保证**未跑完的后台任务；可按 jsonl 自行做重放 |

若需跨进程或强持久化，可在此之上增加磁盘队列或外部 MQ，而不必改 `submit_consult_content` 的协议（仍以 `ConsultContentEvent` 为载荷）。

---

## 端到端时序（主对话 → 记忆文件 → 再注入）

下列流程与 [`agent_core/loop_core.py`](../agent_core/loop_core.py)、[`tools/submit_consult_content_tool.py`](../tools/submit_consult_content_tool.py) 一致。

```mermaid
sequenceDiagram
  participant User as User
  participant Loop as LoopCore
  participant MainAPI as MainChatAPI
  participant Tool as SubmitConsultTool
  participant DiskLog as LogsJsonl
  participant Bus as EventBus
  participant MemThread as MemoryConsumerThread
  participant MemAPI as MemoryChatAPI
  participant MdFile as personal_health_md

  User->>Loop: 输入消息
  Loop->>Loop: system 拼接 read_health_memory_block
  Loop->>MainAPI: chat completions plus tools
  MainAPI-->>Loop: tool_calls submit_consult_content
  Loop->>Tool: process_tool_call
  Tool->>DiskLog: append consult_content.jsonl
  Tool->>Bus: publish ConsultContentEvent
  Bus-->>MemThread: start thread with event
  Tool-->>Loop: 立即返回成功文案
  Loop->>MainAPI: 下一轮含 tool 结果
  Note over MemThread,MdFile: 与主对话并行
  MemThread->>MdFile: read personal_health.md
  MemThread->>MemAPI: merge 可选 compress
  MemAPI-->>MemThread: Markdown
  MemThread->>MdFile: write_health_memory
  User->>Loop: 后续轮次
  Loop->>Loop: system 已含更新后的记忆块
```

**文字版要点：**

1. `agent_loop` 启动时调用 `setup_post_manager_layer(project_root, config)`，创建总线并 `subscribe` 记忆消费者。
2. 每次请求前用 `read_health_memory_block(project_root)` 把 `memory/personal_health.md` 内容拼进 **system**（有内容时才追加标题与正文）。
3. 模型调用 `submit_consult_content` → 工具写 **jsonl** → `publish(event)` → 工具**立刻返回**。
4. 总线为每个订阅者起线程：记忆消费者读旧文件、调 **沉淀 API**（`ModelConfig` 的 `memory_*` 字段）、必要时压缩、再 `write_health_memory`。
5. 用户下一轮对话时，注入的 system 已反映新文件（同进程内无需重启）。

---

## 模块一览

| 文件 | 职责 |
|------|------|
| `bootstrap.py` | `setup_post_manager_layer`：初始化总线并注册默认消费者（当前为记忆沉淀） |
| `bus.py` | `EventBus`：`subscribe` / `publish`（扇出 + 每 handler 一线程）；`init_event_bus` / `get_event_bus` |
| `events.py` | `ConsultContentEvent`：结构化问诊快照（`symptom_course`、`turns`、`session_id` 等） |
| `memory_consumer.py` | 订阅后实际调用模型合并/压缩并写 `personal_health.md`；`_memory_write_lock` 防止并发写冲突 |
| `chat_client.py` | `post_chat_completion`：对 OpenAI 兼容 `chat/completions` 的 httpx 封装 |
| `io.py` | `read_health_memory` / `write_health_memory` / `read_health_memory_block`（**不**走主 Agent 的 `write_file` 工具） |
| `paths.py` | `memory/personal_health.md`、`logs/consult_content.jsonl`、`logs/memory_worker.log` 等路径 |
| `context.py` | `ContextVar`：工具执行时写入当前 `session_id`，供 jsonl 记录 |

对外常用入口见 [`__init__.py`](./__init__.py)。

---

## 扩展：增加第二个消费者

在已调用 `setup_post_manager_layer` 之后（保证 `get_event_bus()` 可用）：

```python
from post_manager_layer.bus import get_event_bus
from post_manager_layer.events import ConsultContentEvent

def my_handler(event: ConsultContentEvent) -> None:
    ...

get_event_bus().subscribe(my_handler)
```

同一事件会广播给**包括记忆消费者在内的**所有订阅者；各 handler 内请自行处理异常与耗时（当前 `bus` 仅 `traceback.print_exc()`，不重试）。

---

## 配置（与主 Agent 分离、默认相同）

记忆沉淀使用 `ModelConfig` 中的 `memory_model_id`、`memory_api_key`、`memory_base_url`（及派生的 `memory_chat_completions_url`）。未设置环境变量时与主对话的 `MODEL_ID`、`DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL` 一致；可通过 `MEMORY_MODEL_ID`、`MEMORY_API_KEY`、`MEMORY_DEEPSEEK_BASE_URL` 单独切换。长度阈值：`MEMORY_MAX_CHARS`、`MEMORY_MIN_CHARS`（见 [`config/api_key.py`](../config/api_key.py)）。

---

## 相关代码位置（包外）

- 启动与 system 注入：[`agent_core/loop_core.py`](../agent_core/loop_core.py)
- 工具定义与入队：[`tools/submit_consult_content_tool.py`](../tools/submit_consult_content_tool.py)
- 主 Agent 系统提示中对流程的约定：[`config/system_prompt.py`](../config/system_prompt.py)
