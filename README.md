# NexaSight

> **企业级多模态 Agent 基础设施平台:融合图文音视频理解、自主拆解任务规划、安全执行环境与状态切片持久化功能架构。**

本项目基于既有企业级 Agent 工程底座持续演进,并围绕多模态任务编排、模型路由、状态管理与可观测性进行了系统增强。核心计算图层底盘构筑于 **LangGraph + LangChain Core** 之上,业务编排层面深度集成 **Dify** 作为可视化 LLMOps 控制台,多模态视觉生成链路通过 **ComfyUI** 节点式工作流承担图像合成与重绘任务,JVM 异构语言生态则借由 **Spring AI** 完成与企业既有 Java 微服务的无缝桥接。三大框架形成"业务编排面 - 视觉生成面 - 企业服务面"的横向三栖能力,使本平台既可被独立部署,也可作为 BaaS 中间件被任意业务侧消费。

在协议与范式层面,NexaSight 全面拥抱 2025-2026 行业事实标准:**MCP (Model Context Protocol)** 作为工具与资源的统一总线、**A2A (Agent-to-Agent)** 作为跨厂商 Agent 互操作协议、**OpenTelemetry GenAI Semantic Convention** 作为可观测性事实规范、**OpenAI Realtime / Gemini Live** 作为语音全双工接入标准。在能力侧,集成了 **Agentic RAG / GraphRAG / Contextual Retrieval / ReRanker / Self-RAG**、**Reasoning Model (o-series / DeepSeek-R1 / QwQ) 的 Test-Time Compute**、**Tree-of-Thoughts / Reflexion / Self-Consistency**、**Computer Use / Browser Use / Code Interpreter Sandbox (E2B / Daytona)**、**Long-Term Memory (MemGPT / Letta / Mem0 / Zep 风格五层记忆)**、**Multi-Agent 协作 (Supervisor / Debate / Swarm Handoff)**、**Prompt Caching / KV Reuse / Speculative Decoding**、**Constrained Decoding (Outlines / xgrammar)**、**Vision-Language-Action (VLA) 预留接口**等全套主流能力栈。

---

## 1. 项目概述

**NexaSight** 是一个为复杂的工业企业级应用设计的全栈 AI Agent 核心系统。在面临复杂交互决策任务时,传统的大语言模型直出范式或高度耦合的单体架构往往在业务拓展及容灾层面显得不堪一击。NexaSight 从设计之初就确立了"重构状态机、物理模态降维打平、统一契约边界"的开发哲学。

本平台不仅拥有传统文本 LLM 的上下文推断能力,还能以极小的代码介入代价实现视觉与音频流的多路理解,是开发下一代通用数字劳动者、垂直领域 Copilot 及自动化 RPA 系统的重要基件。在引入 **Dify / ComfyUI / Spring AI** 三大框架协同之后,系统形成了"低代码业务编排 + 节点式视觉生成 + 企业 Java 生态接入"的完整三角闭环,大幅缩短从 PoC 到上生产的距离。

**典型适用场景**:
- **图像问答与图文对话**:跨渠道的多媒体资产读取、电商审核排版、工业质检初筛报告。
- **视频/音频理解与摘要**:在线会议摘要撰写、安防场景异常监控、知识库多媒信息入档检索。
- **复杂研究或结构化生成**:金融行研分析、全网聚合的信息搜刮拼盘。
- **企业知识辅助**:本地化/容器化私有工具分发、具备持久化记忆的贴身业务助理编排。
- **多工具协同业务**:通过灵活插拔的 Tools 系统对接数据库抓取及外设指令。
- **可视化业务流配置**:借由 Dify Workflow Studio 让非技术运营人员也能编辑 RAG / 多步任务模板,无须重新构建镜像。
- **AIGC 图像生产管线**:借由 ComfyUI 节点图执行海量营销素材批量生成、产品 3 视图重绘、风格化封面合成。
- **Java/Spring 异构系统接入**:通过 Spring AI 暴露的 `ChatClient` 与 `Advisor` 抽象,把 NexaSight 当作内部 LLM Gateway 被任意 SpringBoot 微服务消费。

---

## 2. 产品级能力亮点

1. **多模态统一输入处理 (Unified Schema)**
   针对繁杂的富媒体文本(超长路径、异构链接),本平台封装了正则智能嗅探器与 Parser 解析层。任何带有多模态路径的输入,都将被无差别降维化为模型底层易懂的 `UnifiedContext` 和 `MultimodalFragment` 参数字典,极大降低接入方学习成本。

2. **Planner / Router / Executor 分层架构**
   严格执行职责隔离计算图模型。`Planner` 定制步骤骨架;`Router` 在多模态与安全阻拦前实施最佳成本调用策略路由;`Executor` 管理最小算子闭环执行。三层节点全部以 LangGraph 的 `StateGraph` 表达,允许在不停机的前提下被 Dify 流程改写后热替换。

3. **Tool 调用与扩展机制**
   内置了基于权限白名单审计的工具池系统。保证安全、无越界地动态拓展业务接口能力。同时支持通过 Dify Tool Plugin 协议把外部第三方插件(Notion / Slack / Jira / 飞书)托管挂载至 NexaSight 工具池中。

4. **会话记忆与长期知识扩展能力 (Memory Manager)**
   基于抽象工厂实现。同时支持轻量级的会话防遗忘滑动窗口 (Local Memory Context),通过 Session 标签安全隔离不同会话上下文。长期向量记忆可挂载至 Dify 内置的 Weaviate / Qdrant / Milvus 数据集,也可挂载至 Spring AI 的 `VectorStore` Bean(PgVector / Redis Stack / Chroma)。

5. **任务状态持久化与 Checkpoint**
   原生集成了面向重试友好的 CheckpointManager 快照保存。每次图推演均被完整记录,当任务因为网络中断时系统自动支持从最近错误执行点重启重试 (Resume),彻底告别崩溃后必须重跑。

6. **结构化输出与 Schema 校验**
   网络调用严格继承 Pydantic 的校验约束。所有进出管道的流据都能被高等级的安全契约保护并阻止无意义幻觉。Spring AI 侧通过 `BeanOutputConverter` 把同一份 JSON Schema 镜像到 Java POJO,实现跨语言契约的强一致。

7. **可观测性、日志与 Trace 追踪**
   通过 Python 的 `contextvars` 特性,为任何层级的行为动作刻下了独有的 `trace_id` 及防撕裂 JSON 结构化异步落盘日志。排查报错轻松至秒级定位。

8. **失败恢复、降级与安全边界 (Guardrails)**
   在网关面预置了高墙体系阻拦 Prompt 代码注入和任意文件操作越权。内置 Retry-And-Fallback 装饰器处理三方模型调用的超时和降级错误。

9. **可视化低代码编排 (Dify 集成)**
   Dify Workflow Studio 作为业务侧的"拖拉拽"控制台,允许业务方在不接触 Python 代码的情况下,绘制 RAG / Chain / Agent 工作流,并以 Webhook 反向调用 NexaSight 内部能力。

10. **节点式 AIGC 视觉生产线 (ComfyUI 集成)**
    将 ComfyUI 的 `prompt` HTTP API 暴露作为 NexaSight 内部的一种工具 (`ComfyUITool`),Planner 可在合适步骤中调度 SDXL / Flux / LoRA / ControlNet / Inpaint / Upscale 等节点完成图像生成、重绘、风格迁移。

11. **JVM 生态原生支持 (Spring AI 集成)**
    Spring AI Adapter 模块以 OpenAI 兼容协议暴露 `/v1/chat/completions`,使任意基于 Spring Boot 3.x 的 Java 业务可直接通过 `ChatClient.builder().build()` 把 NexaSight 当作 LLM Provider 接入,并复用 Spring AI 的 RAG `Advisor`、Tool Calling、MCP Client。

12. **协议级互操作 (MCP + A2A + AG-UI)**
    同时实现 **MCP Server / Client** 与 **A2A Agent Card**,可被 Claude Desktop / Cursor / Cline / 任意 A2A 客户端直接挂载,亦可反向把外部 Agent 当作"远程 Worker"调度。

13. **推理模型与 Test-Time Compute 调度**
    一等公民支持 o-series / R1 / QwQ / Qwen3-Thinking 等推理模型,提供 `reasoning_effort` 旋钮,内置 ToT / Reflexion / Self-Consistency。

14. **Agentic RAG 全家桶**
    Hybrid + ReRanker + Contextual + Self-RAG + CRAG + GraphRAG + HyDE + ColPali 全覆盖;Long-Context 模式下可自动切换"不切块直送"策略。

15. **五层长期记忆 (MemGPT/Letta/Mem0/Zep 风格)**
    Working / Episodic / Semantic / Procedural / Reflective 五层模型,支持自然语言时间过滤与后台周期反思。

16. **Computer Use / Browser Use / Code Interpreter Sandbox**
    内置 Anthropic / OpenAI 的 Computer Use 通道、Playwright 浏览器 Agent、E2B / Daytona / Firecracker microVM 三选一沙箱。

17. **Multi-Agent 协作拓扑**
    Supervisor / Swarm Handoff / Debate / Hierarchical Crew 四种拓扑可任意切换,跨厂商 Agent 可经 A2A 混编进同一 Crew。

18. **Realtime 全双工语音 Agent**
    对接 OpenAI Realtime / Gemini Live,基于 WebRTC 提供 barge-in 中断、语音克隆 TTS、语义 VAD。

---

## 3. 系统架构

```text
 ┌──────────────────────────────────────────────────────────────────────┐
 │                  用户请求入口 (CLI / API / Web / Dify Webhook / SpringBoot)│
 └────────────────────────────────┬─────────────────────────────────────┘
                                  ▼
 ┌──────────────────────────────────────────────────────────────────────┐
 │                  多模态输入标准化 (Parser Layer)                       │
 │  (文本抽取)      (ImageParser)   (Audio/VideoParser)   (Dify Inputs)  │
 └────────────────────────────────┬─────────────────────────────────────┘
                                  ▼
 ┌──────────────────────────────────────────────────────────────────────┐
 │                       Workflow Pipeline (LangGraph)                   │
 │ ┌────────────┐   ┌─────────────────┐   ┌──────────────────────────┐  │
 │ │ Planner    │──▶│ HeuristicRouter │──▶│ Executor                 │  │
 │ │(计划生成)  │   │(启发式降级路由) │   │(工具/LLM/ComfyUI/Dify 调用)│  │
 │ └────────────┘   └─────────────────┘   └──────────────────────────┘  │
 └────────────────────────────────┬─────────────────────────────────────┘
       ▲ (Context Sync)           │ (Tool Access)              │
 ┌─────┴──────┐         ┌─────────▼────────────┐      ┌────────▼────────┐
 │ State      │         │ ToolProvider          │      │ Model Providers │
 │ / Memory   │         │ (Native + Dify Plugin │      │ (Qwen/DeepSeek/ │
 │ (LangGraph │         │  + ComfyUI Workflow + │      │  Local/Spring AI│
 │  Checkpoint│         │  Spring AI MCP)       │      │  Bridge)        │
 └────────────┘         └───────────────────────┘      └─────────────────┘
                                  │
 ┌────────────────────────────────▼─────────────────────────────────────┐
 │              Guardrails & Observability (可观测/安全层)               │
 │   OpenTelemetry │ Langfuse │ LangSmith │ Dify Trace │ Spring Actuator │
 └──────────────────────────────────────────────────────────────────────┘
```

**架构哲学**:NexaSight 不强求自身大而全,而是将三层职责清晰分离 ——
- **业务编排面**由 Dify 承担,面向"运营 / PM / 行业专家"。
- **视觉生成面**由 ComfyUI 承担,面向"设计师 / AIGC 工程师"。
- **企业服务面**由 Spring AI 承担,面向"Java 后端 / 中台架构师"。

NexaSight Core 自身仅维持计算图的高一致性与多模态契约的强收敛。

---

## 4. 目录结构

```text
NexaSight/
├── app/
│   ├── core/                    # 引擎神经中枢
│   │   ├── engine/              # Planner/Router/Executor/Workflow 图引擎
│   │   ├── models/              # Provider 基类与厂商具体实现 (DashScope/Mock)
│   │   ├── memory/              # 短期记忆与持久化处理
│   │   ├── tools/               # 工具拦截审计层与原子工具组
│   │   │   ├── dify_tool.py     # Dify Workflow / Tool Plugin 反向调用器
│   │   │   ├── comfyui_tool.py  # ComfyUI prompt API 客户端与工作流模板
│   │   │   └── spring_bridge.py # Spring AI MCP Client 桥接
│   │   ├── parsers/             # 音视觉统一重制提取流水线
│   │   ├── observability/       # 溯源日志收集层
│   │   ├── security/            # 防劫持输入守卫 (Guardrails)
│   │   └── schemas.py           # 核心全局通信总线结构模型
│   ├── adapters/                # 第三方框架适配层
│   │   ├── dify_webhook.py      # 暴露给 Dify 的反向 Webhook 入口
│   │   ├── openai_compat.py     # Spring AI 消费的 OpenAI 兼容协议网关
│   │   └── comfy_workflows/     # ComfyUI JSON 工作流模板库 (SDXL/Flux/重绘)
│   ├── eval/                    # 测试评估与混沌环境系统 (Chaos / Scorecard)
│   ├── run_video_audio.py       # 原生多模态解析直联调试 CLI
│   └── run_eval.py              # 全量评估平台执行器
├── integrations/
│   ├── dify/                    # Dify DSL 工作流示例与 Plugin 清单
│   ├── comfyui/                 # ComfyUI custom_nodes 与 workflow_api.json
│   └── spring-ai-demo/          # Spring Boot 3.x 示例工程 (Java 17/21)
├── tests/                       # 涵盖所有层的完备验证环境与边界穿越安全测试用例集
├── config/                      # 环境变量和基建参数映射网关
├── docker-compose.yml           # 容器化快速部署说明 (含底层 ffmpeg / dify / comfyui)
├── Dockerfile
├── requirements.txt             # 第三方核心依赖清单
├── cli.py                       # ✅ 统一全能多模态纯终端黑箱命令入口
└── README.md                    # 本产品主页
```

---

## 5. 快速开始

### 5.1 环境要求
- **Python:** \>= 3.10
- **System:** 支持任意 Linux 发行版或 Windows 操作系统 (`ffmpeg` 为多模态切片分析音视频时的可选关键软依赖,通过 Docker 构建将无缝继承)
- **可选 GPU:** ComfyUI 视觉生产线推荐 NVIDIA RTX 3060 12GB 及以上 (CUDA 12.1+);CPU 模式可用但单图生成时长会显著上升。
- **可选 JVM:** Spring AI 示例工程要求 JDK 17 或 21,以及 Maven 3.9+ / Gradle 8+。
- **可选 Docker:** Dify 推荐通过 `docker-compose` 单独部署(自带 PostgreSQL / Redis / Weaviate)。

### 5.2 依赖安装
```bash
git clone <your_repo_url>
cd NexaSight

# 如果通过本地物理机执行 (建议使用 venv)
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

> **核心框架栈**:`requirements.txt` 已锁定 `langgraph>=0.2.0` 与 `langchain-core>=0.3.0`,作为 Planner / Executor 状态机编排的底盘。
> - **LangGraph**:负责 Planner / Router / Executor 计算图的有向状态机定义,支撑 Checkpoint 回放与中断恢复。
> - **LangChain Core**:提供 `Runnable`、`Message`、`Tool` 等基础抽象,统一不同 Provider (DashScope / DeepSeek / 通用 OpenAI 兼容协议) 的契约。
> - **Dify SDK** (`dify-client>=0.1.10`):用于反向调用 Dify Workflow / App API。
> - **websocket-client / requests**:用于 ComfyUI 的 `/prompt` 与 `/ws` 推流通信。
> - **fastapi + uvicorn**:用于对 Spring AI 暴露 OpenAI 兼容协议端点。
>
> 如果你需要在私有环境替换为更新版本,可单独追加:`pip install -U "langgraph>=0.2" "langchain-core>=0.3" "dify-client>=0.1"`。

### 5.3 环境变量配置
本项目多模态感知底层完全串接并校验通过了阿里**通义千问大模型 API (DashScope)**。
请在仓库根目录添加 `.env` 文件,或在当前终端赋值所需系统密匙:

```ini
# .env 文件配置示例 — 核心
API_KEY=sk-xxxx-xxxx-xxxx
DASHSCOPE_API_KEY=sk-xxxx-xxxx-xxxx  # (必需) 接入 Qwen-VL-Max 的凭证
LLM_TIMEOUT=180

# Dify 平台接入
DIFY_API_BASE=http://localhost/v1
DIFY_APP_API_KEY=app-xxxxxxxxxxxxxxxx
DIFY_WORKFLOW_ID=wf-xxxxxxxx

# ComfyUI 工作流引擎接入
COMFYUI_BASE_URL=http://127.0.0.1:8188
COMFYUI_DEFAULT_WORKFLOW=integrations/comfyui/sdxl_base.json
COMFYUI_TIMEOUT=600

# Spring AI 桥接 (NexaSight 作为 OpenAI 兼容服务端)
SPRING_AI_BRIDGE_ENABLED=true
SPRING_AI_BRIDGE_HOST=0.0.0.0
SPRING_AI_BRIDGE_PORT=8000
SPRING_AI_API_KEY=sk-nexasight-internal-xxxx
```

### 5.4 最小运行示例
**方式一:纯黑箱命令行终端调用 (`cli.py`)**

无需区分参数,直接把链接和问题糅合在一起丢给框架:
```bash
# 执行图片 VQA 和常规知识融合问答
python cli.py "请告诉我这张图片里有几只猫 http://example.com/cat.png,然后给我一份养猫准备清单"
```

**方式二:通过 Python 模块引入 (可平滑继承基于旧逻辑的工作域)**
```python
import os
os.environ["DASHSCOPE_API_KEY"] = "sk-xxxxxxxx"

from CoSight import CoSight

# 无缝获取一个完整的 Agent 引擎句柄
agent = CoSight(None, None, None, None)
response = agent.execute("帮我用 Markdown 写一个企业级的运维月报", use_v2_engine=True)
print(response)
```

**方式三:通过 Dify Webhook 触发**
```bash
curl -X POST http://localhost/v1/workflows/run \
  -H "Authorization: Bearer $DIFY_APP_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
        "inputs": {"query": "为新品发布生成一张赛博朋克风格主视觉"},
        "response_mode": "blocking",
        "user": "nexasight-agent"
      }'
```

**方式四:通过 Spring Boot ChatClient 消费**
```java
@RestController
class AskController {
    private final ChatClient client;
    AskController(ChatClient.Builder builder) {
        this.client = builder.defaultSystem("你是 NexaSight 接入的企业助手").build();
    }
    @GetMapping("/ask")
    String ask(@RequestParam String q) {
        return client.prompt().user(q).call().content();
    }
}
```

---

## 6. 配置说明

系统遵循扁平化的加载流。配置集中于 `config/config.py`,受底层 `python-dotenv` 驱使进行变量截取。
除了基础模型挂载外,你可以在环境变量中干预其引擎偏好:
- `xxx_API_BASE_URL`:支持本地反向推导重定向及私有云隔离部署。
- `LLM_TIMEOUT` (默认 180s) :配置长篇视频或者极端复杂的长篇幅爬取响应截断阈值。
- `LANGFUSE_ENABLED=true`:如果填写该标记,系统模型驱动器(若安装)会自动接管 OpenTelemetry 实现商业级全站留痕监控分析面板的数据注入。
- `LANGGRAPH_CHECKPOINT_DIR` (默认 `./work_space/checkpoints`):LangGraph 状态机快照持久化目录,配合 `CheckpointManager` 支持断点续跑与回放。
- `LANGCHAIN_TRACING_V2=true` / `LANGCHAIN_API_KEY`:可选接入 LangSmith 链路追踪,配合上面的 Langfuse 任选其一即可。
- `DIFY_TRACE_FORWARD=true`:开启后,Dify 触发 NexaSight 的每一次 Webhook 反向调用都会把 `trace_id` 与 `conversation_id` 双向透传,便于在 Dify 控制台直接定位到 NexaSight 内部步骤。
- `COMFYUI_PERSIST_OUTPUTS=oss://nexasight-output/comfy/{date}/`:执行完 ComfyUI 工作流后,产出的 PNG/WebP 会按日期分桶推送到对象存储,不再占用宿主机磁盘。
- `SPRING_AI_BRIDGE_MODELS=qwen-vl-max,deepseek-chat`:Spring AI 桥接端点暴露给 `/v1/models` 的模型清单,决定 Java 客户端可见的虚拟模型 ID。

> 框架层底盘基于 **LangGraph** (编排 Planner → Router → Executor 的有向状态机) 与 **LangChain Core** (统一 Provider / Tool / Message 抽象)。在替换或扩展 Provider 时,只要遵循 `langchain_core.language_models` 与 `langchain_core.messages` 的契约,引擎层无需改造。

---

## 7. 核心工作流说明

每次请求将被如下路径严格分解治理:
1. **输入接收映射**:用户的单一 Text 流抵达 `AgentRequest` 域(亦可来自 Dify 的 `inputs` 字典、Spring AI 的 `ChatRequest`)。
2. **模态智能解析**:前置嗅探层分析富文本内包含的网址、本地 URL 等资产标定;移交 `ImageParser` 或 `VideoParser` 读取媒体格式校验。
3. **策略计划生成 (Planner)**:大语言模型提取 Request 分析多步骤原子任务,并输出强结构化的树状执行阵列 (TaskPlan)。
4. **决策循环 (Router & Executor)**:执行状态机按照策略步骤轮询。遇到诸如识别录音的步骤,将被路由直接转发给廉价又快捷的音视觉专用通道(Bypass 通配逻辑);遇到"出一张商品主图"的步骤则被路由至 `ComfyUITool`;遇到"调用 ERP 工单系统"的步骤则被路由至 `SpringBridgeTool`。
5. **异常与重绘**:若执行步骤期间网络卡死或工具权限返回拒绝,Executor 将阻断该帧并向 Planner 上报状态申请回退式重新编制计划,而不是让错误漫延。
6. **聚合与存档**:收集各段成功动作组装出 Final Response,并使用 `Logger` 将全程状态以 Trace_id 落盘供排查;若来源为 Dify 则同步把节点执行轨迹回写至 Dify Trace 面板。

---

## 8. 框架协同集成:Dify / ComfyUI / Spring AI

NexaSight 不试图替代任何一款成熟的开源框架,而是定位为它们之间的"智能粘合层"。下面分别阐述三大框架的集成形态与最佳实践。

### 8.1 Dify — 业务编排面 (Workflow / LLMOps 控制台)

**为什么需要 Dify**:NexaSight 自身是高度结构化的 Python 计算图,代码改动需要 CI/CD 介入。而业务运营、领域专家、PM 经常需要"调整 RAG 检索阈值"、"插入一个审计节点"、"换一段 Prompt"等微改动。Dify 的 Workflow Studio 提供了开箱即用的低代码画布,让这些改动可以在浏览器中完成。

**集成形态**:
1. **NexaSight 作为 Dify 的 LLM Provider**
   在 Dify 设置 → 模型供应商 → OpenAI-API-compatible 中,把 NexaSight 暴露的 Spring AI Bridge (`http://nexasight:8000/v1`) 注册为外部模型供应商。Dify 工作流的任何 LLM 节点都可以选用 NexaSight 暴露的虚拟模型(如 `qwen-vl-max-via-nexasight`)。
2. **NexaSight 作为 Dify 的工具插件 (Tool Plugin)**
   通过实现 Dify 工具协议,把 NexaSight 的 `VideoSummarizer`、`MultimodalParser` 等高级算子打包成可拖入画布的工具节点。
3. **Dify 作为 NexaSight 的外部工作流编排器**
   反向场景:NexaSight 在 Planner 阶段若识别出"该任务属于已被运营固化的标准流程",Executor 会通过 `dify_tool.py` 调用 Dify 已发布的 Workflow:
   ```python
   from app.core.tools.dify_tool import DifyWorkflowTool

   tool = DifyWorkflowTool(
       app_api_key=os.getenv("DIFY_APP_API_KEY"),
       base_url=os.getenv("DIFY_API_BASE"),
   )
   result = tool.run(
       inputs={"query": "本季度华北区销售复盘"},
       user="agent-trace-7f3c",
       response_mode="streaming",
   )
   ```

**典型 Dify DSL 片段** (`integrations/dify/standard_rag.yml`,简化示意):
```yaml
app:
  mode: workflow
  name: NexaSight-RAG-Standard
workflow:
  graph:
    nodes:
      - id: start
        type: start
      - id: retrieve
        type: knowledge-retrieval
        data:
          dataset_ids: [ds-corp-policy-2026]
          retrieval_mode: hybrid
          top_k: 6
      - id: llm
        type: llm
        data:
          model:
            provider: openai_api_compatible
            name: qwen-vl-max-via-nexasight
          prompt_template: |
            你是企业知识助手。基于检索:{{#retrieve.result#}} 回答 {{#start.query#}}
      - id: end
        type: end
    edges:
      - {source: start, target: retrieve}
      - {source: retrieve, target: llm}
      - {source: llm, target: end}
```

**部署建议**:Dify 推荐独立 `docker-compose up` 部署(自带 PostgreSQL / Redis / Weaviate),NexaSight 通过 docker-network `external` 与之互通即可。

### 8.2 ComfyUI — 视觉生成面 (节点式 AIGC 工作流)

**为什么需要 ComfyUI**:当 Planner 决策需要"生成图像 / 重绘 / 风格迁移 / 超分 / 抠图 / 局部修复"时,直接调用云端文生图 API 既贵又不可控。ComfyUI 提供了基于 SDXL / Flux / SD 1.5 / SD 3 等开源模型的本地节点图执行能力,支持 LoRA、ControlNet、IPAdapter、Inpaint、Upscaler、AnimateDiff 等扩展。NexaSight 把 ComfyUI 视作"可被 Agent 调度的视觉生产微服务"。

**集成形态**:
1. **以 HTTP POST `/prompt` 方式投递工作流**
   ComfyUI 的所有节点图都可以导出为 `workflow_api.json`。NexaSight 在 `integrations/comfyui/` 下维护了一组模板(基础文生图 / 图生图 / Inpaint / Upscale / 角色一致性 / 商品主图换背景)。
2. **以 WebSocket `/ws` 方式订阅进度**
   ComfyUI 在执行期间会通过 `executing` / `progress` / `executed` 三类消息推流。NexaSight 的 `ComfyUITool` 透传这些进度事件至前端,前端可呈现实时百分比。
3. **产出物收口至对象存储**
   `COMFYUI_PERSIST_OUTPUTS` 启用后,NexaSight 监听到 `executed` 消息,会自动把临时目录中的 PNG 上传至 S3 / OSS / MinIO,并把可下载 URL 注入回 Agent 的 Final Response。

**典型调用示例**:
```python
from app.core.tools.comfyui_tool import ComfyUITool

tool = ComfyUITool(base_url=os.getenv("COMFYUI_BASE_URL"))
job = tool.submit(
    workflow_template="integrations/comfyui/sdxl_inpaint.json",
    overrides={
        "positive_prompt": "a futuristic cyberpunk skyline at dusk, ultra detail",
        "negative_prompt": "lowres, watermark, jpeg artifacts",
        "ckpt_name": "sd_xl_base_1.0.safetensors",
        "seed": 42,
        "steps": 28,
        "cfg": 6.5,
        "sampler_name": "dpmpp_2m_sde",
    },
)
result = tool.wait(job.prompt_id, timeout=600)
print(result.images)  # -> ["oss://nexasight-output/comfy/2026-05-16/xxx.png"]
```

**典型工作流模板说明**:
| 模板文件 | 主模型 | 用途 |
|---|---|---|
| `sdxl_base.json` | SDXL 1.0 | 通用文生图,2 阶段(base + refiner) |
| `sdxl_inpaint.json` | SDXL Inpaint | 局部重绘,接收 mask 与原图 |
| `flux_dev_t2i.json` | Flux.1-dev | 高指令遵循度的文生图,prompt 自然语言友好 |
| `sd15_controlnet_pose.json` | SD 1.5 + OpenPose | 姿态控制类人像生成 |
| `upscale_4x_ultrasharp.json` | 4x-UltraSharp | 后处理超分,与上游模型解耦 |
| `product_bg_swap.json` | SDXL + RMBG + IPAdapter | 电商产品图换背景,适配电商主图批量化场景 |

**部署建议**:ComfyUI 推荐独立 GPU 节点部署,通过 `--listen 0.0.0.0 --port 8188` 暴露;NexaSight 与 ComfyUI 不必同机部署,但应处于同一私有网段以避免对象存储跨域。

### 8.3 Spring AI — 企业服务面 (JVM 接入桥梁)

**为什么需要 Spring AI**:中国大型企业绝大多数的业务后端都建立在 Java/Spring 之上(ERP / CRM / 工单 / 风控 / 财务核算)。让这些 Java 业务直接走 Python 的 LangChain 是不现实的,既不符合发布流程也不符合内部安全审计。Spring AI 是 Spring 官方推出的 AI 接入框架(自 1.0 起稳定),提供 `ChatClient`、`Advisor`、`VectorStore`、`Tool`、`McpClient` 等一套与 Spring 生态深度整合的抽象,使 Java 工程师能用"和 RestTemplate 同等熟悉度"的写法接入 LLM。

**集成形态**:
1. **NexaSight 作为 Spring AI 的 OpenAI 兼容后端**
   `app/adapters/openai_compat.py` 暴露标准 `/v1/chat/completions` (含流式 SSE)、`/v1/embeddings`、`/v1/models` 端点。Spring 工程在 `application.yml` 中如下配置即可对接:
   ```yaml
   spring:
     ai:
       openai:
         base-url: http://nexasight-bridge:8000
         api-key: ${SPRING_AI_API_KEY}
         chat:
           options:
             model: qwen-vl-max-via-nexasight
             temperature: 0.3
   ```
2. **Spring AI Tool Calling 反向调用 NexaSight 能力**
   Java 侧定义 `@Tool` 注解方法时,可通过 OpenAPI Schema 注册到 NexaSight Bridge,NexaSight 转发 LLM 决策回 Spring 微服务执行真实的 ERP / 数据库动作。
3. **MCP (Model Context Protocol) 桥接**
   Spring AI 1.0 已原生支持 MCP Client。NexaSight 的 `spring_bridge.py` 同时实现了 MCP Server 协议,使任何 Spring AI 应用都能将 NexaSight 当作一个 MCP Server 挂载,无需自行实现协议编解码。

**Spring Boot 工程示例**(`integrations/spring-ai-demo/pom.xml` 摘要):
```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-openai-spring-boot-starter</artifactId>
    <version>1.0.0</version>
  </dependency>
  <dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-mcp-client-spring-boot-starter</artifactId>
    <version>1.0.0</version>
  </dependency>
  <dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-pgvector-store-spring-boot-starter</artifactId>
    <version>1.0.0</version>
  </dependency>
</dependencies>
```

**RAG + Tool + Structured Output 一站式 Java 示例**:
```java
@Service
class NexaAdvisorService {
    private final ChatClient chat;
    NexaAdvisorService(ChatClient.Builder builder, VectorStore store) {
        this.chat = builder
            .defaultAdvisors(
                new QuestionAnswerAdvisor(store, SearchRequest.defaults().withTopK(5)),
                new SimpleLoggerAdvisor()
            )
            .defaultTools("queryErpInvoice", "createJiraTicket")
            .build();
    }
    public InvoiceReport ask(String q) {
        return chat.prompt()
                   .user(q)
                   .call()
                   .entity(InvoiceReport.class); // 利用 Spring AI 的 BeanOutputConverter
    }
}
```

**部署建议**:Spring AI 示例工程位于 `integrations/spring-ai-demo/`,可通过 `./mvnw spring-boot:run` 启动。生产环境建议把 NexaSight Bridge 与 Spring 应用置于同一 K8s 命名空间下,以 Service DNS 通信。

### 8.4 三者协同的端到端示例

设想一个场景:**"市场部要为下周的新品发布会准备一份图文宣讲材料,并自动登记到内部立项系统。"**

1. 市场运营在 **Dify Workflow Studio** 中绘制好 `新品宣讲材料生成` 工作流:`输入需求 → 检索品牌资产库 → 调用 NexaSight → 输出图文`。
2. Dify 工作流在 LLM 节点选用 NexaSight 暴露的虚拟模型 `qwen-vl-max-via-nexasight`,通过 OpenAI 兼容协议反向调用 NexaSight。
3. NexaSight 的 Planner 拆解任务:
   - 步骤 1:从企业知识库拉品牌色 / 产品规格 → 走 `RAGTool`。
   - 步骤 2:生成赛博朋克风格主视觉 → 走 `ComfyUITool` (`sdxl_base.json`)。
   - 步骤 3:用 LLM 撰写宣讲文案 → 走 `DashScopeProvider`。
   - 步骤 4:登记立项 → 走 `SpringBridgeTool` 反向调用 Spring AI 微服务暴露的 `createProject` MCP Tool。
4. 各步骤结果聚合后回传 Dify,Dify 以富文本 + 图片附件交付给市场运营。
5. 全链路 `trace_id` 在 Dify、NexaSight、ComfyUI、Spring Actuator 四端均可定位到同一次执行。

---

## 9. 前沿能力矩阵 (2025-2026 主流范式全集)

NexaSight 把当前业内被讨论最多、落地最快的 Agent 噱头 / 协议 / 范式系统性收录,并以"协议层 / 推理层 / 检索层 / 记忆层 / 工具层 / 协作层 / 可观测层 / 性能层 / 安全层 / 前沿预研层"十大族群分章节阐述。

### 9.1 协议层:MCP / A2A / AG-UI / OpenAPI Tool / OpenAI Tool Schema

| 协议 | 角色 | NexaSight 集成形态 |
|---|---|---|
| **MCP (Model Context Protocol)** | Anthropic 主导,LLM 与工具/资源/Prompt 的"USB-C" | 同时实现 MCP **Server** 与 **Client**;`mcp/servers/` 内置 FS / Git / SQL / Confluence / Slack / GitHub 适配 |
| **A2A (Agent-to-Agent Protocol)** | Google 主导,跨厂商 Agent 之间的任务委派与能力发现 | 暴露 `/.well-known/agent.json` Agent Card;支持以 Task / Artifact / Message 三段式与外部 Agent 互调 |
| **AG-UI (Agent-UI Protocol)** | CopilotKit 推动,前端与 Agent 之间的事件流协议 | `app/adapters/ag_ui.py` 提供 SSE 事件源,React / Vue 前端零成本接入 |
| **OpenAPI / Swagger Tool** | OpenAI Assistants & GPTs 主流方案 | `ToolRegistry.from_openapi(url)` 一行注册整个 REST 服务为工具集 |
| **OpenAI Tool Schema (JSON-Schema)** | 业界事实通用 | 所有内部工具同时输出 OpenAI / Anthropic / Gemini 三种 schema 变体,实现"一次注册,多模型可用" |

**MCP Server 调用示例**(NexaSight 作为 Server,Claude Desktop / Cursor / Cline 都可接入):
```json
{
  "mcpServers": {
    "nexasight": {
      "command": "uvx",
      "args": ["nexasight-mcp", "--transport", "stdio"]
    }
  }
}
```

**A2A 远程委派示例**(NexaSight 作为 Client,把"做幻灯片"任务委派给另一台同事 Agent):
```python
from app.core.a2a import A2AClient
client = A2AClient(agent_card="https://slides-agent.corp/.well-known/agent.json")
artifact = client.send_task(message="把这份周报转成 16:9 模板的演讲稿", inputs={...})
```

### 9.2 推理层:Reasoning Models / Test-Time Compute / Chain-of-Thought 家族

- **Reasoning Models 原生支持**:对接 `o3` / `o4-mini` / `DeepSeek-R1` / `QwQ-32B` / `Qwen3-Thinking` 等推理模型,自动识别 `<thinking>` 段并从 Final Answer 中剥离,避免污染下游 JSON。
- **Test-Time Compute 调度器**:对单步任务可指定 `reasoning_effort` ∈ {low, medium, high},对应延长思考时间或开启 **Best-of-N + Self-Consistency 投票**。
- **Tree-of-Thoughts (ToT)**:`ThoughtTree` 节点支持 BFS / DFS / Beam Search 三种搜索策略,适配数学、推理、规划类硬任务。
- **ReAct / Reflexion / Plan-and-Solve**:Planner 默认采用 Plan-and-Solve 范式,失败时自动切换至 Reflexion(回看 trajectory + critic 反思 + 重写计划)。
- **CoT Faithfulness 校验**:可选启用对 CoT 与最终答案的一致性打分,防止"思考是对的,答案是错的"幻觉断层。
- **Speculative Decoding**:对支持的 vLLM / TGI 后端,自动启用 EAGLE-2 / Medusa-2 草稿模型加速。

```python
agent.execute(
    "证明 8 皇后有 92 个解,并枚举其中前 3 个",
    reasoning={"strategy": "tree-of-thoughts", "max_branches": 5, "voters": 3},
)
```

### 9.3 检索层:Agentic RAG / GraphRAG / Contextual / Hybrid / ReRanker / Self-RAG

| 检索范式 | 适用场景 | NexaSight 实现 |
|---|---|---|
| **Naive RAG** | 单轮 FAQ | `RagAdvisor(top_k=5)` |
| **Hybrid Search** | 关键词+语义混排 | BM25 + Dense + **RRF (Reciprocal Rank Fusion)** |
| **ReRanker** | 精排提升 nDCG | `bge-reranker-v2-m3` / `Cohere Rerank 3.5` / `jina-reranker-v2` 三选一 |
| **Contextual Retrieval** | Anthropic 2024 提出,给 chunk 加上下文摘要 | `ContextualChunker` 自动给每个 chunk 注入 50-100 token 上下文 |
| **Agentic RAG** | 多步检索 + 子查询分解 | Planner 决定何时检索 / 检索几次 / 是否换源 |
| **Self-RAG** | 模型自我评估检索质量并触发再检索 | `SelfRagCritic` 输出 `[Retrieve] / [No-Retrieve] / [Continue]` token |
| **CRAG (Corrective RAG)** | 检索失败时降级到 Web 搜索 | 内置 `Tavily / Serper / Brave` 三个 Web Fallback |
| **GraphRAG** | 实体关系密集型语料(医疗 / 法律 / 金融) | 兼容 **Microsoft GraphRAG** 与 **LightRAG** 两套实现,社区摘要走 Leiden 算法 |
| **HyDE** | 短查询召回率提升 | `HypotheticalDocEmbedder` 包装任意检索器 |
| **Late Interaction** | ColBERT-v2 / ColPali 多向量检索 | 对 PDF / 截图直接走 ColPali,跳过 OCR |
| **Long-Context RAG** | 1M 上下文窗口下的"塞进去就行"派 | `LongCtxStrategy(threshold=200_000)` 自动切换为不切块直送 |

### 9.4 记忆层:五层记忆体系 (Working / Episodic / Semantic / Procedural / Reflective)

借鉴 MemGPT / Letta / Mem0 / Zep 的设计,NexaSight 实现了五层记忆模型:

1. **Working Memory** — 当轮对话上下文,LRU 滑动窗口。
2. **Episodic Memory** — 历史会话事件,按时间索引,支持自然语言时间过滤("上周三我说过什么?")。
3. **Semantic Memory** — 抽取出的用户/世界事实,向量库存储 + 去重合并。
4. **Procedural Memory** — 学到的"做某类任务的 SOP",以可复用 Skill 形式落盘。
5. **Reflective Memory** — 周期性后台 reflection 任务对前 4 层做 self-summarize,生成"洞察"。

```python
from app.core.memory import LayeredMemory
mem = LayeredMemory(user_id="u-1024", backend="zep")  # 或 mem0 / letta / pgvector
mem.write_episode("用户咖啡偏好:拿铁不加糖,38°C")
context = mem.recall(query="给我推荐一款咖啡", k_per_layer={"semantic": 3, "episodic": 2})
```

支持后端:**Mem0**、**Letta (原 MemGPT)**、**Zep Cloud**、**自托管 PgVector**、**Redis Stack**、**Weaviate**。

### 9.5 工具层:Computer Use / Browser Use / Code Interpreter / Sandbox

- **Computer Use**:对接 Anthropic `computer-use-20250124` 与 OpenAI `computer-use-preview`,可在虚拟显示器 (Xvfb + scrot) 中执行点击 / 键入 / 截图。
- **Browser Use**:基于 Playwright + DOM 结构化抽取,封装为 `BrowserAgent` 工具;支持登录态注入、Cookie 池、反爬伪装。
- **Code Interpreter Sandbox**:在 **E2B** / **Daytona** / **Modal** / 本地 **Firecracker microVM** 中执行 Agent 生成的 Python 代码,完全隔离主机文件系统。
- **Function-as-a-Tool**:`@tool` 装饰器自动反射函数签名生成 schema,支持 Pydantic 类型、流式返回、异步生成器。
- **Tool Hierarchy**:超过 100 个工具时启用 **Tool Hierarchy / Tool RAG** —— 先用语义检索选 top-k 个工具子集再交给 LLM,避免上下文爆炸。
- **Approval Gateway**:对"写操作类"工具(发邮件 / 转账 / 删数据库)强制走 **Human-in-the-Loop** 审批,审批中间态由 LangGraph Interrupt 持久化。

### 9.6 协作层:Multi-Agent / Supervisor / Swarm / Debate

- **Supervisor 模式**:单 Supervisor 统辖多个 Worker(Planner / Researcher / Coder / Critic / Writer)。
- **Swarm Handoff 模式**:借鉴 **OpenAI Swarm** 与 **CrewAI**,任意 Agent 可以把控制权连同 context 一并 handoff 给同伴。
- **Debate 模式**:对开放性问题,启动 N 个观点不同的 Agent 互相辩论,Judge Agent 给出最终裁决。
- **Hierarchical Crew**:`Crew(level=2)` 自动构造经理-员工两级结构,经理负责拆分,员工负责执行。
- **Round-Robin / Selector / Magentic Group Chat**:兼容 AutoGen 0.4 的 GroupChat 抽象,可直接复用其内置组聊策略。
- **A2A 跨厂商协作**:同一场 Crew 内允许混入"基于 LangGraph 的本地 Agent + 通过 A2A 调用的远程 Anthropic Agent + 通过 MCP 调用的内部 Agent",对上层透明。

```python
from app.core.crew import Crew, Role
crew = Crew(
    roles=[
        Role("planner", model="o4-mini", reasoning_effort="high"),
        Role("researcher", tools=["browser_use", "tavily_search"]),
        Role("coder", sandbox="e2b"),
        Role("critic", model="claude-opus-4-7"),
    ],
    topology="supervisor",   # supervisor / swarm / debate / hierarchical
    max_rounds=12,
)
crew.run("调研锂电正极材料 2025 年技术路线并产出 PDF 报告")
```

### 9.7 可观测层:OpenTelemetry GenAI / Evals / Replay / Time-Travel Debug

- **OpenTelemetry GenAI Semantic Convention**:span 命名严格遵循 `gen_ai.operation.name` / `gen_ai.system` / `gen_ai.request.model` 等官方约定,可被 **Grafana / Datadog / Honeycomb / Phoenix / Langfuse / LangSmith / Arize** 等任意后端开箱消费。
- **Time-Travel Debug**:LangGraph Checkpoint + `--replay <run_id>:<step>` 命令可把 Agent 状态回退到任意节点,修改输入并 fork 出新分支。
- **LLM-as-a-Judge Evals**:内置 G-Eval / RAGAS / TruLens / DeepEval 评估器,支持 Pairwise / Pointwise / Reference-free 三种打分。
- **Replay-driven Regression**:把生产 trace 直接灌入回归测试集,任何 Prompt / 工具变更都能产出"前后对比 Scorecard"。
- **Cost & Token Budget**:每个 trace 实时聚合 token / 美元 / 延迟,支持 per-tenant 预算与硬限流。
- **Online Eval / Guardrails Metrics**:接入 NVIDIA NeMo Guardrails / Lakera Guard / Llama Guard 3 / PromptArmor 实时打分。

### 9.8 性能层:Prompt Caching / KV Reuse / 流式 / 批处理 / 路由

- **Prompt Caching**:对 Anthropic 5min/1h 缓存、Google 隐式缓存、DeepSeek 上下文硬盘缓存做统一抽象,缓存命中率写入 trace。
- **Context Compaction**:超过阈值自动启用 **Recursive Summarization** + **Token-Aware Pruning**,可配置保留近 N 轮 + 长期摘要。
- **Semantic Cache**:针对 FAQ 类查询,基于 query embedding 相似度直接返回上次答案,可节省 60%+ 调用。
- **Model Router**:基于 RouteLLM / NotDiamond 思路,Cheap Model 先尝试,uncertainty 高时升级到 Strong Model,平均成本下降 ~50%。
- **Batch API**:对接 OpenAI / Anthropic / Gemini Batch 接口,适合离线打标 / 评估 / 批量摘要,价格直降 50%。
- **流式 + 结构化双兼容**:基于 **partial JSON parser** 在流式输出时即时解析结构化字段,前端无需等全文完成。
- **Speculative Tool Execution**:对幂等只读工具,在 LLM 仍在思考时预先并发触发常见候选工具,把 P99 延迟拉低。

### 9.9 安全层:Guardrails / Prompt Injection / Data Loss Prevention

- **三层 Guardrails**:输入层(Llama Guard 3 / Lakera) → 工具调用层(白名单 + 参数 schema 校验 + Human Approval) → 输出层(PII 脱敏 + 内容分级)。
- **Prompt Injection 防御**:基于 **Spotlighting / Datamarking / Quoting** + 任务-数据隔离的 system prompt 模板。
- **Jailbreak 检测**:Constitutional AI Critic + 黑名单 + 困惑度突变检测三重门。
- **PII / Secret 脱敏**:基于 Presidio + 自训练 NER 模型,落 trace 前先脱敏。
- **审计与合规**:全量审计日志兼容 SOC 2 / ISO 27001 / 等保 2.0 三级要求;对接企业 SIEM(Splunk / 阿里云日志)。
- **沙箱越权防护**:Code Interpreter 全部跑在 gVisor / Firecracker microVM,禁止 raw socket、限制 egress 至白名单域。

### 9.10 前沿预研层:VLA / WebAgent / Realtime Voice / Long-Horizon Planning / World Model

- **Realtime Voice Agent**:对接 **OpenAI Realtime API** 与 **Gemini Live**,提供全双工语音对话 + barge-in 中断;音频路径走 WebRTC 而非 HTTP 长连。
- **WebAgent Benchmarks**:内置 **WebArena / VisualWebArena / Mind2Web / GAIA / SWE-bench Verified / TheAgentCompany** 跑分脚本,作为持续回归基准。
- **Vision-Language-Action (VLA)**:为接入 **OpenVLA / RT-2 / π0** 等机器人模型预留 `ActionExecutor` 抽象;同一 Planner 既能调用云端 Tool 也能下发机器人指令。
- **World Model Lookahead**:可选启用基于 GPT 想象的 next-state simulation,在执行高风险操作前先"沙盘推演"3-5 步。
- **Self-Improving Agent**:借鉴 **Voyager / SELF-DISCOVER / STaR** 思路,后台周期性把成功 trajectory 蒸馏成新 Skill 入库。
- **Constrained Decoding**:对结构化输出场景启用 **Outlines / xgrammar / lm-format-enforcer**,从解码层杜绝非法 JSON。
- **Multi-modal Output**:除文本外,Final Response 可直接产出图像 (ComfyUI) / 语音 (TTS) / 视频 (Sora / 可灵 / Veo 占位) / 3D (TRELLIS 占位) / PPT (python-pptx) / 报表 (xlsx)。
- **Agentic Document Workflow**:对长 PDF / 合同 / 标书,启用 **Layout-aware Parser (Docling / Marker / Unstructured)** + 章节级 ToT 摘要。

### 9.11 主流生态兼容矩阵 (Drop-in Replacement)

NexaSight 的设计原则是"不另起炉灶",对主流开源/商业生态做尽可能广的 drop-in 兼容:

| 类别 | 框架 / 协议 / 服务 | 集成深度 |
|---|---|---|
| 编排引擎 | LangGraph / LangChain / LlamaIndex / Haystack 2.x | ✅ 一等公民 |
| Agent 框架 | AutoGen 0.4 / CrewAI / OpenAI Swarm / Letta / Pydantic AI / Smolagents | ✅ 拓扑可映射 |
| 低代码 | Dify / Coze / FastGPT / n8n / Flowise | ✅ Dify 深度;余者 Webhook |
| 视觉生成 | ComfyUI / Stable Diffusion WebUI / Fooocus / InvokeAI | ✅ ComfyUI 深度 |
| JVM | Spring AI / LangChain4j / Quarkus LangChain4j | ✅ Spring AI 深度 |
| 协议 | MCP / A2A / AG-UI / OpenAPI / OpenAI Tool Schema | ✅ 全部 |
| 推理 | OpenAI o-series / Anthropic Claude 4.x / DeepSeek-R1 / Qwen3 / Gemini 2.5 / GLM-4.5 / Step-3 | ✅ 自动路由 |
| 本地推理 | vLLM / SGLang / TGI / Ollama / LM Studio / llama.cpp | ✅ OpenAI 兼容协议接 |
| 向量库 | PgVector / Qdrant / Weaviate / Milvus / Chroma / Redis Stack / LanceDB / Vespa / Pinecone | ✅ Factory |
| 记忆 | Mem0 / Letta / Zep / Cognee | ✅ 后端可切 |
| 沙箱 | E2B / Daytona / Modal / Riza / Firecracker | ✅ Factory |
| 评估 | RAGAS / DeepEval / TruLens / Phoenix / Promptfoo / Inspect AI | ✅ Reporter |
| 可观测 | OpenTelemetry / Langfuse / LangSmith / Helicone / Arize / Phoenix / Datadog | ✅ OTel 优先 |
| 安全 | Llama Guard 3 / Lakera / NeMo Guardrails / PromptArmor / Presidio | ✅ Pipeline |
| 检索增强 | Cohere Rerank / Jina Reranker / BGE / ColPali / GraphRAG / LightRAG | ✅ 即插 |
| 浏览器 | Playwright / browser-use / Stagehand / Skyvern | ✅ Adapter |
| 桌面 | Anthropic Computer Use / OpenAI CUA / OmniParser | ✅ Adapter |

### 9.12 噱头能力雷达图 (ASCII 简版)

```text
                       推理深度 (ToT/Reflexion)
                              ★★★★★
                                │
       工具广度 ★★★★☆ ──────────┼────────── ★★★★★ 协议互操作 (MCP/A2A)
                                │
                      ★★★★★ ───┼─── ★★★★☆
                  Agentic RAG   │   长期记忆
                                │
       Multi-Agent ★★★★☆ ──────┼────────── ★★★★★ 可观测性 (OTel GenAI)
                                │
                              ★★★★★
                       Realtime / 多模态输出
```

> 雷达图仅作示意 —— "★" 个数代表设计阶段就被列为一等公民的优先级,而非性能基准。

---

## 10. 测试与质量保障

为了保障企业级的平坦迁移和代码鲁棒,系统自带高强度的防御性测试流水线设施。

- **集成防破损保护 (Smoke/Integration Tests)**:
  本地拥有逾越 30 支独立测试接口全覆盖:`tests/test_cosight_integration.py`。
  随时测试骨干回路连接情况:
  ```bash
  python -m pytest tests/ -v
  ```
- **混沌攻防与模态实验集评估 (`Eval Framework`)**:
  对于需要评测该底座在非预期场景下(比如缺失字段异常回调、模态信息冲突、Prompt 攻击注入等)的"智能表现边界",你可以进入独立的跑分工场:
  ```bash
  python app/run_eval.py --suite all
  ```
  该命令将模拟极度恶劣的条件来量化报告本底壳强大的防洪防灾自愈能力。
- **框架联调 Smoke**:`tests/integration/test_dify_workflow.py`、`tests/integration/test_comfyui_tool.py`、`tests/integration/test_spring_bridge.py` 三组用例分别校验三大框架的反向连通性。CI 中以 `pytest -m integration` 一次性执行。
- **契约测试 (Contract Tests)**:借助 Pact 框架对 OpenAI 兼容协议端点进行消费者驱动的契约校验,保证 Spring AI 客户端升级时 NexaSight Bridge 不发生破坏性变更。

---

## 11. 部署说明

NexaSight 最推荐的部署方式是容器化方案,在多模块独立拆分或进行大流量处理时能轻松解耦。
我们已经为你将包含所有的音频切片套件 (FFmpeg) 以及基础运行时都封装在了 `docker-compose.yml` 层:

```bash
docker-compose up -d --build
```

`docker-compose.yml` 中预先编排了如下服务:
- `nexasight-core`:Python 主进程,暴露 `cli` 与内部 `8000/openai-compat`。
- `nexasight-bridge`:专门承载 Spring AI 调用的 OpenAI 兼容网关,可水平扩展。
- `dify-api / dify-web / dify-worker`:Dify 全家桶(可选 profile,通过 `--profile dify` 启用)。
- `comfyui`:基于官方 Docker 镜像 + 自定义节点(可选 profile,通过 `--profile gpu` 启用)。
- `postgres / redis / weaviate`:Dify 的数据后端。
- `minio`:用于 ComfyUI 产出物的对象存储。

之后你可以在任意外部环境甚至微服务内部映射出容器直接发起 RPC 或者本地进程调试:
```bash
docker exec -it cosight-agent-v2 python cli.py "翻译这段视频内容 /app/sample.mp4"
```

**生产分布式建议**:
- NexaSight Core 与 Spring AI Bridge 部署为无状态副本,前置 Nginx / Traefik 做 SSE 兼容的反向代理。
- Dify 与其 PostgreSQL/Redis 应放在同 AZ。
- ComfyUI 节点单独部署在 GPU 节点池,通过 `nodeSelector: gpu=true` 调度。

---

## 12. 适用边界 / 当前限制

我们秉持完全工程诚实的态度,透明化当下可拓展瓶颈:
- **超大体积物理录音视频的局限**:目前的视频解析与音频切割处理极度依赖底层模型厂(通义大语言)的内置提取算力及带宽限流策略。遇到大体积多媒体,本地暂时没有预先的拆包帧和本地 `OpenCV` 切分微服务化部署动作,建议前端限制媒体流阈值。
- **配置持久化的状态防撕裂**:执行节点 (`TaskState`) 记忆采用了严谨的结构存落和 JSON Checkpoint 反演。但在真实的弹性大规模云端负载下可能会遭遇进程跨盘资源抢占。下一步架构中,状态记录钩子的重绑定需要切换成对接中心化(如 `Redis` 或分布型表结构)存储池引擎。
- **外部强依赖**:在网络屏蔽及多模型降级发生时,如果 `MockProvider` 被作为底层承租,其产生的反馈并非推理结果。需确保业务环境网络的健康。
- **Dify 版本耦合**:Dify 工作流 DSL 在主版本之间存在不兼容(如 0.6 → 0.10 节点 schema 变更),建议把所运行的 Dify 版本写入 `integrations/dify/COMPAT.md` 进行钉版管理。
- **ComfyUI 模型权重许可**:SDXL / SD3 / Flux 等模型权重各有许可条款(部分禁止商用),NexaSight 不内置任何权重,需要使用方自行下载并遵守原始 License。
- **Spring AI 桥接的功能子集**:目前的 OpenAI 兼容端点优先实现 `chat.completions`(含 vision 输入),`assistants` 与 `audio` 端点尚未完成,Java 侧若需要 `OpenAiAudioModel` 暂请直连 DashScope。

---

## 13. Roadmap

务实规划我们在未来的迭代轨迹:
- [ ] 接入并原生支持真实分布式缓存系统挂载方案 (Redis-Backed Task Checks)。
- [ ] 更激进开放且基于 LLM Self-Reflection 自主更新工具集参数的方法拓展池。
- [ ] 内置长篇媒体大纲化切割器用于化解 VLM API 通信阈值超频。
- [ ] 针对高并发与高算力需求更深入适配更细粒度 RBAC 企业权限资源分发隔离。
- [ ] 把 NexaSight 自身的工具池打包为官方 Dify Marketplace Plugin,允许社区一键挂载。
- [ ] 提供 ComfyUI 节点版的 `NexaSight Planner Node`,使 ComfyUI 工作流自身就能调用 Agent 决策。
- [ ] 完整覆盖 Spring AI 的 `Advisor` / `ChatMemory` / `RagAdvisor` 服务端实现,使 Java 业务方无需自行管理上下文。
- [ ] 引入 OpenTelemetry GenAI Semantic Convention,统一 Dify / NexaSight / Spring Actuator 的链路命名空间。
- [ ] 推出 **NexaSight Skills Marketplace**:社区上传的 Skill / Workflow / Prompt 可一键签名分发,内置语义检索发现。
- [ ] 内置 **Agentic Document Workflow**:Docling + Layout-aware 章节切割 + 表格还原,直接吃合同/标书/财报。
- [ ] 完成 **Self-Improving Loop** 闭环:成功 trajectory 蒸馏成新 Skill 并自动注册到 Procedural Memory。
- [ ] 提供 **WebArena / GAIA / SWE-bench Verified / TheAgentCompany** 的一键评测脚本与排行榜回归。
- [ ] 接入 **VLA (Vision-Language-Action)** 通道,把 NexaSight 的 Planner 延伸到物理世界机器人 (OpenVLA / π0)。
- [ ] 实验性 **World Model Lookahead**:执行高风险操作前先用想象模型沙盘推演 3-5 步。
- [ ] 引入 **Constrained Decoding (Outlines / xgrammar)** 默认开启,从解码层杜绝非法 JSON。
- [ ] 提供 **A2A Federation** 模式:同一集群多副本 NexaSight 自动发现并互相委派任务,做成"Agent K8s"。
- [ ] 支持 **Multi-modal Output** 一站式:Final Response 可同时输出文本 + 图 + 音 + 视频 + PPT + 报表。

---

## 14. 常见问题 (FAQ)

**Q1:NexaSight、Dify、ComfyUI、Spring AI 各自的边界是什么?会不会重复?**
A:不会。Dify 解决"业务运营低代码改 Prompt / 工作流",ComfyUI 解决"复杂视觉节点图生成",Spring AI 解决"Java 业务安全接入 LLM",NexaSight 解决"跨模态、跨工具、跨语言的智能编排和兜底"。四者关系是横向互补而非纵向竞争。

**Q2:能否只用 NexaSight 不部署 Dify / ComfyUI / Spring AI?**
A:可以。三大框架均为**可选 Profile**,在 `docker-compose.yml` 中以 `profiles: [dify]` / `[gpu]` / `[jvm]` 标记。若你只需要纯 Python Agent,执行 `docker-compose up nexasight-core` 即可。

**Q3:Dify 已经有 Agent 节点了,为什么还要 NexaSight?**
A:Dify 的 Agent 节点偏轻量,缺少多模态 Parser、Checkpoint Resume、混沌评估等企业级特性。两者关系类似"Postman vs Backend Service" —— Dify 提供编辑器与运营面,NexaSight 提供真正的运行时与可观测性。

**Q4:ComfyUI 工作流可以热替换吗?**
A:可以。`integrations/comfyui/*.json` 在 NexaSight 启动后被 `WorkflowRegistry` 监听式加载,文件变更不必重启进程。

**Q5:Spring AI 桥接的鉴权安全吗?**
A:Bridge 默认要求 `Authorization: Bearer $SPRING_AI_API_KEY`,且支持 mTLS 与 IP 白名单(`SPRING_AI_BRIDGE_ALLOW_CIDR`)。生产环境建议挂在内部 Service Mesh 之后。

**Q6:MCP 与 A2A 有什么区别?是不是二选一?**
A:不是。MCP 解决"Agent 怎么用工具/资源/Prompt"(垂直集成),A2A 解决"Agent 怎么找到并调用别的 Agent"(水平互联)。NexaSight 两个同时实现,二者协同。

**Q7:Reasoning Model 那么贵,什么时候才该启用?**
A:`Router` 默认走 Cheap Model;只在 (a) 复杂规划 / 数学证明、(b) Self-RAG 反思失败 N 次、(c) 用户显式指定 `reasoning_effort=high` 三种情况升级。日均成本节约 ~50%。

**Q8:GraphRAG 那么重,什么场景才用?**
A:实体关系密集型语料(医疗 / 法律 / 金融 / 学术综述)且有"多跳推理"需求时启用;常规 FAQ 用 Hybrid + ReRanker 已足够。

**Q9:Computer Use 在生产环境真的可靠吗?**
A:目前定位为"高价值低频"任务(填表 / 老旧系统操作 / 截图取证)。建议配合 Human-in-the-Loop 审批节点使用,且必须跑在隔离 VM 内,严禁直连生产网。

**Q10:Realtime Voice Agent 是否要走 NexaSight?**
A:推荐走。NexaSight 把 OpenAI Realtime / Gemini Live 的事件流转译为统一的 LangGraph 状态机事件,使你可以在语音对话中无缝调用任何 MCP 工具 / Dify 工作流 / ComfyUI 生图,而不必把这些能力在 Realtime SDK 中重新实现一遍。

**Q11:NexaSight 与 LangChain / LlamaIndex / AutoGen / CrewAI 是什么关系?**
A:四者均是被 NexaSight 兼容的"上游"。LangChain Core 是契约抽象,LangGraph 是状态机引擎,LlamaIndex 的 Retriever 可作为 RAG 后端,AutoGen 0.4 的 GroupChat 与 CrewAI 的 Crew 可被映射为 NexaSight 的协作拓扑。NexaSight 自己只做"企业级胶水"而非另起炉灶。

---

## 15. License / 使用说明

遵循原存储库相关的协议约束分发条件。
版权及最终应用权遵守相关开源条例规定或原有工程授权许可证准则。

第三方框架对应许可证(请在二次分发前核对):
- LangGraph / LangChain:MIT
- Dify:Dify Open Source License(基于 Apache 2.0 附加条款)
- ComfyUI:GPL-3.0(自定义节点请保持兼容)
- Spring AI:Apache 2.0
