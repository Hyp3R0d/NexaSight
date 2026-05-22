# NexaSight Phase 2 最终验收报告

## 1. 新增能力清单 (Phase 2 全景图)
本次二期升级将原本脆弱的单 Agent 线性工作流，成功改造为了 **企业级 Multi-Agent 平台**。
- **LangGraph 编排底座**：引入 StateGraph 和持久化 Checkpoint 机制，系统获得中断/恢复 (HITL)、状态时空回放能力。
- **Team / Role 抽象**：NexaCrew 运行时支持 Sequential / Hierarchical / Parallel 的协作协议，Agent 可以执行动态 Handoff 与冲突仲裁 (Arbitration)。
- **LCEL 与 ReAct 双轨制**：基于 LCEL 搭建 Deterministic Chain (用于分发、汇总)；基于 ReAct 搭建具有试错重试能力的推理循环（用于工具调度）。
- **统一工具联邦 (MCP + Qwen-Agent)**：系统打通了 MCP Gateway 以接入标准外部工具生态，并以防腐层 (Facade) 的形式将 Qwen-Agent 的独有能力作为内部算力整合。
- **统一 RAG 与多模态知识**：将文本、音视频分析结果均包装为 `MultimodalChunk` 进行统一检索，为回答加上强制 `Citation` (溯源)。
- **DevLLMOps 闭环**：添加 `UsageTracker` 和 `GraphReplayManager`，建立结构化成本跟踪和执行链追溯。

---

## 2. 关键架构决策 (ADR)
1. **纯节点与外部回调分离**：
   LangGraph 中的节点（如 `subagent_executor`）被设计为**绝对纯净函数**，模型和工具的实际调用在注入的 `ReActAgentExecutor` 中发生。这保障了图本身的可测性和异常恢复能力。
2. **Parser-Driven Schema Repair**：
   摒弃了“放任 LLM 自由输出再解析”的模式，核心节点全部采用 `create_structured_chain`。该模块能在 JSON 失效、带代码块、多余逗号时触发 Regex Repair；彻底无法解析时会把异常注回 Scratchpad 让 ReAct 自己重规划。
3. **隔离 Qwen-Agent 污染**：
   没有直接把 Qwen-Agent 的类混入核心系统。我们实现了 `QwenAgentAdapter`，将其能力“降维”转化为 Co-Sight 自有的 `ToolSpec`，这样就算未来中兴换底座模型或更换 Provider，系统内核无需改动一行代码。

---

## 3. 测试清单
系统在 `tests/phase2/` 目录下增加了多维度的 Mock 单测：
- `test_phase2_smoke.py` (20 tests)：基础 schema 的完整性与模块加载。
- `test_multiagent.py` (8 tests)：Role 注册、团队任务分配、Handoff 策略、以及仲裁测试。
- `test_orchestration.py` (5 tests)：LangGraph 节点的合并、中断 (interrupt) 与状态分发。
- `test_step4_reasoning.py` (5 tests)：LCEL 路由准确性、Parser 的修补路径、ReAct 在工具报错后的自我反思重调用。
- `test_step5_knowledge.py` (4 tests)：多模态 Chunk 组合、检索器低置信度防御、Citation 拼装。
- `test_step7_e2e_mock.py` (3 tests)：端到端图执行路径，以及 DevLLMOps 指标累加测试、Replay Fork 恢复。

---

## 4. 已知边界
1. **LangGraph State 容量限制**：
   我们保留了 `messages` 和 `rag_context` 在 Graph State 中。如果在极深的多轮协作中累积数百条消息，`MemorySaver` 序列化会变慢。生产环境需要引入 `MessageTrim` 或改为 SQLite Saver。
2. **RAG Reranker 为空占位**：
   目前我们打通了 RAG 管道，但针对检索的二次排序 (Rerank) 只提供了代码卡槽未提供具体深度模型，在生产环境下需填入如 bge-reranker。
3. **MCP 鉴权缺失**：
   我们在网关实现了工具级别的白名单 (Whitelist)，但 MCP 服务器的 Oauth 身份穿透尚未实现。

---

## 5. 下一阶段建议 (Phase 3 展望)
在通过了大赛验收和演示后，下一阶段可直接向商业化/产业级迈进：
1. **前端可视化支持 (Studio UI)**：基于当前的 Graph State，可以很容易搭建一个类似 Coze / Dify 的连线配置面板。
2. **关系型数据库持久化**：将 `TeamRegistry` 和 `LongTermMemory` 从内存切换到 PostgreSQL/Redis。
3. **流式输出穿透 (Streaming)**：把 LCEL 链中底层的 `astream` 钩子一直穿透到 Web 端，提升大型图运行时的用户等待体验。
