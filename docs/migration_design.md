# Co-Sight 向工业级多模态 Agent 系统的改造迁移设计与实施清单

## 1. 当前基线能力盘点 (Co-Sight)
- **任务定义与拆解**: `TaskPlannerAgent` 负责规划，`Plan` 控制任务拆解过程。
- **调度循环**: `CoSight.py` 中的 `execute` 和 `execute_steps` 提供了基于 Python Threading Queue 的执行模型。
- **基本组件**: 已经包含了 `Planner`, `Actor`, `Tool` 等逻辑划分布局。
- **缺陷分析**: 
  - 调度器逻辑与任务队列强耦合，可观测性和恢复能力不足。
  - 大量使用原生字典或字符串传参，缺少 Schema 级别类型约束。
  - 针对长任务(Deep Research等)无 Checkpoint 落地机制。
  - 多模态支持较浅，仅使用独立的 vision_llm。

## 2. 参考基线能力盘点 (OmAgent)
- **引擎层 (`engine`)**: 提供图驱动编排引擎，节点之间的状态转换可溯源。
- **组件抽象 (`advanced_components` & `models`)**: 精细抽象 Client 与 Component 边界，支持多模态 Native 推理。
- **内存层 (`memories`)**: 将状态信息序列化或存活期隔离。
- **错误管理与可解释性 (`utils`)**: 具有统一错误码设计与 tracing 能力。

## 3. 两者差异矩阵
| 特性维度 | Co-Sight当前现状 | OmAgent参考水平 | Co-Sight改造目标 (工业级要求) |
|---|---|---|---|
| **架构基础** | 线程并发与 Queue 同步传递结果 | 基于编排节点的 Graph 架构 | 引入轻量级 State Machine 驱动流转机制 |
| **结构化输出** | 弱约束或自定义正则表达式提取 | Pydantic Schema 强约束 | 全面引入 `pydantic` 与 Validator，并增加报错重试兜底 |
| **状态持久化** | 进程内内存，挂掉即丢失 | 完整组件支持 | 增加 State 检查点 (Checkpoint)，支持任务级可恢复部署 |
| **多模态与 LLM** | 独立散装 API | 原生跨模态支持 | 引入统一的阿里云百炼 DashScope 调度层，统一多模态输入中间层表示 |
| **可观测性** | Langfuse 简单打点 | 结构化日志+Trace | 细粒度步骤耗时，成本预算控制，标准化本地 Log 与 Trace |

## 4. 架构保留与新增策略
### 建议保留的 Co-Sight 模块
- **入口规范**: `CoSight.py` 的对外的函数签名，保障原有接口可用。
- **基本目录骨架**: `app`, `config`, `tools` 等结构无需大规模变化，直接在其基础添加。
- **现有测试用例业务逻辑 (如有)**: 尽量保证原有的 Prompt 不被大规模颠覆。

### 需要新增的核心模块
- **State 包**: 用于隔离工作流中间数据结构。
- **DashScope Adapter**: 为多模态工具打造标准的阿里云百炼接口层。
- **Checkpoint Manager**: 用于在任务每完成一个 Step 时，落盘结构化状态（如 JSON 或 SQLite）。
- **Schema 定义包**: 使用 Pydantic 定义 `Plan`, `ToolResult`, `State`.

### 不建议直接照搬 OmAgent 的部分
- 不照搬 OmAgent 庞大的分布式或重型 Docker Compose 依赖，维持 Co-Sight 轻量易用的 Python 级别独立性。
- 不复制 OmAgent 中的 UI 实现，重用 Co-Sight 的 Gradio/FastAPI 端或做极简改造。

## 5. 分阶段实施路线图
**Phase 1: 基础设施骨架与基线建设 (当前完成)**
- 完成目录盘点与设计路线输出。
- 构建 `tests` 目录与最小 smoke test 作为回归验证。

**Phase 2: 领域定义与 Schema 化改造**
- 使用 Pydantic/TypedDict 重写 Co-Sight 中传递的核心数据类 (如 Plan)。
- 建立专门的 State 对象替代全局传递，隔离数据与控制流。

**Phase 3: DashScope 统一适配与多模态扩展**
- 接入统一大模型适配层，强制使用系统环境变量 `DASHSCOPE_API_KEY`，弃用硬编码配置。
- 支持文本、图片等组合数据输入抽象格式（如 `<image>+text` 映射到 DashScope Messages）。

**Phase 4: 可观测性与状态流转改造**
- 集成结构化 Logging 和基于 State 回调的 Checkpoint。
- 在 TaskActor 中添加针对 Schema Parse Error 的带策略退让失败兜底。

**Phase 5: 工具系统与 Chaos Testing 验证**
- 改造原版 Tools，使其严格接受 Schema。
- 实现包括 Mock DashScope Fail, Timeout 场景在内的各种边界单元测试。

## 6. 第一阶段实施边界
- **支持场景**: 不更改原有业务，通过 Smoke 测试梳理代码。
- **不支持场景**: 暂不大规模重写业务逻辑；由于只是预研底座，不新增功能按钮或工具。

## 7. 目标系统的高层架构草图
```
[User Request] 
      │ 
      ▼
【Co-Sight Scheduler (State Machine base / Workflow)】
      │            ├── Checkpointer (Save State)
      ▼            └── Trace Logger (Langfuse/Local)
【State Container】 <---- Shared Context ----> [Tool Execution]
      │
      ├─> Planner Agent (Breakdown Task -> Pydantic Schema)
      │      └─ DashScope MultiModal LLM Adapter
      │
      ├─> Router / Evaluator (Self-Reflect / Route to tools)
      │
      └─> Actor Agent (Executes -> Structured Result)
             └─ Exception Fallback / Parse Recovery
```
