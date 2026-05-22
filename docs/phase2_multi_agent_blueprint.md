# NexaSight Phase 2：企业级 Multi-Agent 多模态平台升级蓝图

> 文档版本：v0.1-baseline | 创建时间：2026-04-23 | 状态：基线确认中

---

## 1. 现状盘点

### 1.1 Co-Sight 当前核心模块清单

| 模块路径 | 功能描述 | 现状评价 |
|---|---|---|
| `CoSight.py` | 主入口，负责 LLM 初始化、Plan/Act 线程调度 | 单 Agent、强耦合 LLM 实例 |
| `app/core/engine/workflow.py` | 自制状态机：Planner→Router→Executor 线性循环 | 无图编排、无持久化 checkpoint |
| `app/core/engine/planner.py` | 基于 LLM 的计划生成 + refine_plan | 无结构化输出 repair |
| `app/core/engine/router.py` | 启发式路由（正则嗅探模态类型） | 无 ReAct 推理循环 |
| `app/core/engine/executor.py` | 按路由类型调用 Provider 方法 | 无 function calling schema |
| `app/core/engine/persistence.py` | JSON 文件 Checkpoint | 只有单机文件快照，无分布式 |
| `app/core/models/dashscope_provider.py` | DashScope text/image/audio/video | qwen-vl-max，无流式输出 |
| `app/core/tools/tool_manager.py` | 静态白名单 + 注册表 | 无 MCP、无动态发现 |
| `app/core/memory/local_memory.py` | 本地滑动窗口记忆 | 无 RAG、无向量检索 |
| `app/core/security/guardrails.py` | Prompt 注入检测 + 文件路径沙箱 | 无 RBAC、无 cost 限流 |
| `app/core/observability/logger.py` | 结构化 JSON 日志 + trace_id | 无 replay、无 eval/回归 |
| `app/cosight/` | 原始 TaskPlanner + TaskActor 双 Agent 框架 | 未接入 V2 Engine |
| `app/eval/` | golden_set + chaos_tester + boundary_tester | 无多 agent 评测场景 |
| `cli.py` | 统一命令行入口 | 可用 |
| `web_ui.py` | Gradio 简单前端 | 可用但无会话持久化 |

### 1.2 Qwen-Agent 参考项目关键能力（只读）

| Qwen-Agent 模块 | 提供的能力 | 对 Co-Sight 的参考价值 |
|---|---|---|
| `agents/assistant.py` | 通用 FunctionCalling Agent 基类 | ReAct + FunctionCalling 范式参考 |
| `agents/group_chat.py` | 多 Agent 群聊协作 + 仲裁路由 | Multi-Agent Handoff 协议参考 |
| `agents/react_chat.py` | ReAct 思考-行动循环 | ReAct policy 实现参考 |
| `agents/fncall_agent.py` | 结构化 function calling | Executor FunctionCall schema 参考 |
| `tools/mcp_manager.py` | MCP Client + Tool Gateway | MCP 适配层参考 |
| `tools/retrieval.py` | RAG 检索工具 | 知识层接入参考 |
| `tools/doc_parser.py` | 多模态文档解析 | 多模态 RAG 输入参考 |
| `agents/router.py` | LLM 驱动的 Agent 路由器 | 动态 Router 参考 |
| `memory/` | 多轮记忆管理 | 知识层记忆接入参考 |

---

## 2. 差距矩阵

| 能力维度 | 当前状态 | Phase 2 目标 | 缺口等级 | 计划 Step |
|---|---|---|---|---|
| **Multi-Agent Runtime** | 无 Role/Team/Handoff | Team+Role+Task+Handoff+Arbitration | 🔴 全缺 | Step 2 |
| **图编排（LangGraph）** | 自制简单 while 状态机 | LangGraph StateGraph + checkpoint | 🔴 全缺 | Step 3 |
| **组合链（LCEL）** | 无 | LangChain LCEL 可组合链 | 🔴 全缺 | Step 3 |
| **ReAct 推理策略** | 无结构化 ReAct | ReAct loop + structured output | 🔴 全缺 | Step 4 |
| **FunctionCalling** | 无 schema 约束 | JSON Schema + repair 兜底 | 🔴 全缺 | Step 4 |
| **RAG 知识层** | 无 | 向量检索 + 多模态 RAG + citation | 🔴 全缺 | Step 5 |
| **MCP 工具联邦** | 静态白名单 ToolManager | MCP Client + Gateway adapter | 🔴 全缺 | Step 5 |
| **Qwen-Agent 适配** | 无 | Facade adapter 集成 | 🔴 全缺 | Step 6 |
| **DevLLMOps** | trace_id + JSON log | +replay/eval/regression/cost metrics | 🟡 部分 | Step 7 |
| **持久化/Resume** | 单机 JSON checkpoint | LangGraph durable + resume | 🟡 部分 | Step 3 |
| **可观测性** | 基础 trace_id | + agent_id/tool_call_id/step_id/cost | 🟡 部分 | Step 7 |
| **Prompt 版本管理** | 无 | 配置隔离 + prompt versioning | 🔴 全缺 | Step 7 |

---

## 3. 目标系统分层架构

```text
┌──────────────────────────────────────────────────────────────────┐
│                     入口层 (Entry Points)                        │
│  CLI (cli.py) │ Web UI (Gradio) │ REST API (FastAPI) │ SDK      │
└─────────────────────────────┬────────────────────────────────────┘
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│              Agent Runtime Layer (Multi-Agent)                   │
│  NexaCrew (Team 协调器)                                          │
│  ├── Role (角色定义：Planner/Researcher/Executor/Critic)        │
│  ├── Task (任务描述 + 依赖图 + 指派规则)                         │
│  ├── Handoff (移交协议：条件触发 + 上下文传递)                  │
│  └── Arbitration (冲突仲裁：投票 / LLM 裁决 / 规则优先)       │
└─────────────────────────────┬────────────────────────────────────┘
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│          Orchestration Layer (LangGraph 图编排)                  │
│  StateGraph (有向图定义) + durable execution                     │
│  ├── Checkpoint (SQLite / Redis 持久化)                         │
│  ├── SubGraph (子图调用 + 嵌套 Agent)                           │
│  └── Resume (从失败节点恢复执行)                                │
└─────────────────────────────┬────────────────────────────────────┘
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│            Chain Layer (LCEL 可组合链)                           │
│  PromptTemplate | LLM | OutputParser | RunnableSequence         │
│  MultimodalChain | RAGChain | ToolChain                         │
└─────────────────────────────┬────────────────────────────────────┘
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│          Reasoning Policy Layer (推理策略)                       │
│  ├── ReAct Loop (Think → Act → Observe → Think...)              │
│  ├── FunctionCalling (JSON Schema + repair + fallback)          │
│  └── Structured Planning (PlanStep schema + 依赖图)             │
└──────────┬───────────────────┬───────────────────────────────────┘
           ▼                   ▼
┌──────────────────┐ ┌──────────────────────────────────────────────┐
│  Knowledge Layer │ │         Tool Federation Layer                │
│  ├── VectorStore │ │  MCP Client → Tool Gateway → Local Adapter  │
│  ├── RAG Chain   │ │  ├── Qwen-Agent Tool Adapter                │
│  ├── Citation    │ │  ├── Web Search / Code Exec / Doc Parser     │
│  └── Multimodal  │ │  └── Custom Business Tools                  │
│      Retrieval   │ └──────────────────────────────────────────────┘
└──────────┬───────┘               │
           └───────────────┬───────┘
                           ▼
┌──────────────────────────────────────────────────────────────────┐
│                   Provider Layer                                 │
│  DashScopeProvider │ QwenAgentAdapter │ MockProvider            │
│  (text/image/audio/video/embedding)                             │
└─────────────────────────────┬────────────────────────────────────┘
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│             Observability & DevLLMOps Layer                      │
│  trace_id │ agent_id │ tool_call_id │ step_id │ state_version   │
│  ├── Structured Log (JSON)                                      │
│  ├── Trace Replay (step-by-step state replay)                   │
│  ├── Eval Framework (golden_set + metrics)                      │
│  ├── Regression CI (golden set diff)                            │
│  ├── Config & Prompt Versioning                                 │
│  └── Cost / Latency / Quality Metrics                           │
└──────────────────────────────────────────────────────────────────┘
```

---

## 4. 七步升级计划

| Step | 主题 | 核心交付物 | 关键依赖 |
|---|---|---|---|
| **Step 1** | 盘点 + 基线蓝图 | 本文档 + tests/phase2 骨架 | — |
| **Step 2** | Multi-Agent Runtime | `app/multiagent/` 下 Role/Team/Task/Handoff/Arbitration | Pydantic v2 |
| **Step 3** | 图编排 + LCEL | LangGraph StateGraph + LCEL Chain adapter | langgraph, langchain-core |
| **Step 4** | ReAct + FunctionCalling | ReAct policy + JSON Schema executor + repair | langchain-core |
| **Step 5** | Knowledge + Tool Federation | RAG chain + MCP Client + Tool Gateway | chromadb/faiss, mcp |
| **Step 6** | Qwen-Agent Adapter | QwenAgentFacade + GroupChatAdapter | qwen-agent（参考） |
| **Step 7** | DevLLMOps | Replay/Eval/Regression/Cost/PromptVersion | 已有基础设施 |

---

## 5. Phase 2 第一阶段支持场景

完成 Step 2-4 后，系统应支持以下场景：

1. **多角色协作研究任务**：Planner 分解任务 → Researcher 搜索 → Writer 撰写 → Critic 审核
2. **多模态内容分析流水线**：图片/视频输入 → 视觉分析 Agent → 摘要 Agent → 结构输出
3. **有状态多轮对话**：LangGraph 持久化会话 → 中断后 Resume 继续
4. **ReAct 工具调用**：思考-搜索-观察-思考-回答 循环

---

## 6. 暂不支持边界（Phase 2 范围外）

- ❌ 完整 MCP Server 部署（Step 5 仅做 Client 层适配）
- ❌ 分布式 Agent 调度（跨进程/跨机器）
- ❌ 真实向量数据库生产部署（Step 5 使用内存 FAISS）
- ❌ 细粒度 RBAC 权限控制
- ❌ 完整 LangSmith / Langfuse 生产级监控接入

---

## 7. 风险清单

| 风险 | 等级 | 缓解措施 |
|---|---|---|
| LangGraph API 版本不稳定 | 🟡 中 | 锁定版本，封装 adapter 隔离 |
| Qwen-Agent 与 Co-Sight 依赖冲突 | 🟡 中 | 使用 facade 隔离，不直接 import qwen_agent |
| Multi-Agent 协作死循环 | 🔴 高 | 强制 max_rounds 上限 + timeout 防护 |
| RAG 向量化质量不稳定 | 🟡 中 | golden_set 回归测试兜底 |
| MCP Server 超时 | 🟡 中 | 统一 retry + fallback 装饰器 |
| 现有 35 个测试被破坏 | 🟡 中 | Phase 2 新增模块独立 namespace，不改旧代码 |
