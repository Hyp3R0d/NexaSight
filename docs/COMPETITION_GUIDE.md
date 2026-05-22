# NexaSight 赛题答题指南 (2026 中兴捧月 — 巧匠精英挑战赛 / 省赛)

> 面向「省赛 — 超级智能体开发」赛题, 围绕官方 ``省赛试题.xlsx`` (10 道 GAIA 风格英文研究题) 给出端到端答题流水线、目录结构与命令一览.

## 1. 三个后端的差异

| Backend | 用什么模型 | 用什么工具 | 联网要求 | 用途 |
|---|---|---|---|---|
| ``mock``           | 无 | 启发式占位 | 否 | 仅校验 JSONL 字段、断点续跑、收集器 |
| ``cosight_v1``     | DashScope/Qwen 全家桶 (4 个 LLM 通道) | 官方 Co-Sight SearchToolkit / DeepSearch / Tavily / Wiki / Code / Vision / Audio / Video | 是 | 比赛主答题 (与官方 GitHub Co-Sight 一致) |
| ``nexasight_v2``   | DashScope/Qwen (健康探测失败时自动降级 MockProvider) | V2 内置工具集 (WebSearch / Wikipedia / WebFetch / CodeInterpreter) | 部分 | 二开演示, 跑 LLMPlanner + Self-Consistency |

> 评审通常以 ``cosight_v1`` 后端的结果为准 (官方源码兼容).
> ``nexasight_v2`` 用于体现"自行扩充"价值: LLM Planner / 工具白名单 / 三框架集成层.

## 2. 一行命令

```bash
# 1. 准备 .env (或 export DASHSCOPE_API_KEY=sk-xxx)
# 2. 跑全套 (cosight_v1 为准, 断点续跑默认开启)
python run_competition.py \
    --xlsx "../中兴捧月星匠师巧匠精英挑战赛-超级智能体开发-省赛试题.xlsx" \
    --output result.jsonl \
    --backend cosight_v1 \
    -vv

# 3. 强制重跑指定题
python run_competition.py --xlsx ... --output result.jsonl \
    --backend cosight_v1 --only "ZTE Super Agent Challenge_task_id_5" --no-resume

# 4. 调试 JSONL 结构 (不烧 token)
python run_competition.py --xlsx ... --output result_mock.jsonl --backend mock
```

## 3. result.jsonl 字段定义 (对齐赛事示例)

```json
{
  "task_id": "ZTE Super Agent Challenge_task_id_1",          // 必填: 与赛题 xlsx 一一对应
  "model_answer": "egalitarian",                              // 必填: 抽取后的最终短答案
  "Question": "What is the increase in reference count ...",  // 可选: 原题, 便于评审核对
  "reasoning_trace": "1. [HH:MM:SS] [plan_create] ...",       // 可选: 推理轨迹 (评审加分项)
  "elapsed_seconds": 28.34,                                   // 内部追加, 不影响必选规则
  "status": "success | no_answer | error"                     // 内部追加
}
```

字段抽取规则参见 ``app/competition/answer_extractor.py``: 优先识别 ``FINAL ANSWER:`` / ``Answer:`` / ``\boxed{}`` / ``<answer>`` / Markdown 标记, 失败时退化为段末最后一非空行.

## 4. 推理轨迹 (reasoning_trace) 怎么来

``ReasoningCollector`` 自动订阅 ``plan_report_event_manager`` 的 ``plan_process`` / ``plan_result`` 事件, 实时累积每一步:
- 状态变化 (in_progress → completed / blocked)
- 工具调用 (tool_name + args + result 摘要)
- Final summary

输出形如:
```
1. [08:12:14] [plan_create] 创建任务计划: ZTE Wikipedia 引用增量统计
2. [08:12:18] [plan_process] 步骤 #1 [in_progress] Fetch ZTE Wikipedia 2025-01-01 revision
3. [08:12:25] [tool_call] 步骤 #1 调用 fetch_website_content  ⇒ args=...  result=...
4. [08:12:30] [plan_process] 步骤 #1 [completed] ...
...
N. [08:14:01] [plan_result] Final Plan Summary  ⇒ ...
```

最大长度受 ``render(max_chars=8000)`` 控制, 超出会截断保头尾.

## 5. 目录结构

```
NexaSight/
├── run_competition.py                  # 项目根入口
├── app/
│   ├── competition/                    # 本次新增: 赛题答题模块
│   │   ├── xlsx_loader.py              # 读 省赛试题.xlsx → CompetitionQuestion[]
│   │   ├── reasoning_collector.py      # 订阅 plan_report_event_manager → trace
│   │   ├── answer_extractor.py         # FINAL ANSWER / boxed / <answer> 抽取
│   │   ├── result_writer.py            # 原子追加 JSONL + upsert
│   │   ├── batch_runner.py             # 三个后端调度器, resume/only/max
│   │   └── __main__.py                 # CLI: python -m app.competition
│   ├── core/                           # V2 引擎
│   │   ├── engine/
│   │   │   ├── planner.py              # DefaultPlanner (mock 骨架)
│   │   │   ├── planner_llm.py          # 本次新增: 真实 LLM Planner + Self-Consistency
│   │   │   ├── router.py               # 本次新增: [tool=...] 显式标记 + 关键字启发式
│   │   │   ├── executor.py             # 本次重写: tool-aware + 工具调度 + 多模态分支
│   │   │   └── workflow.py             # Planner → Router → Executor 状态机循环
│   │   └── tools/
│   │       ├── builtin/                # 本次新增: 内置工具包
│   │       │   ├── web_search.py       # Tavily/Google/Wiki 兜底搜索
│   │       │   ├── web_fetch.py        # 指定 URL 取正文 (markdown 优先)
│   │       │   ├── code_interpreter.py # spawn-subprocess 沙箱
│   │       │   └── registry.py         # build_default_registry()
│   │       ├── dify_tool.py            # 本次新增: Dify Workflow/Chat 反向调用
│   │       ├── comfyui_tool.py         # 本次新增: ComfyUI /prompt 异步提交+轮询
│   │       └── spring_bridge.py        # 本次新增: Spring REST + Spring AI MCP 客户端
│   └── adapters/                       # 本次新增: 第三方框架反向集成
│       ├── openai_compat.py            # FastAPI: /v1/models, /v1/chat/completions, /v1/embeddings
│       └── dify_webhook.py             # FastAPI: /dify/run, /dify/run/stream
├── integrations/                       # 本次新增: 第三方 DSL/JSON/示例工程
│   ├── dify/standard_rag.yml           # Dify Workflow DSL (LLM 节点指向 NexaSight Bridge)
│   ├── comfyui/sdxl_base.json          # ComfyUI 基础 SDXL 文生图工作流
│   └── spring-ai-demo/                 # Spring Boot application.yml + Controller 示例
├── docs/
│   ├── COMPETITION_GUIDE.md            # 本文件
│   └── training_extracts/              # 本次新增: PPTX/PDF 抽取
│       ├── co-sight_dev_guide.md       # 二次开发指南文字版
│       └── co-sight_university_talk.md # 高校演讲文字版
├── scripts/
│   └── extract_training.py             # 本次新增: PPTX/PDF → markdown 抽取脚本
└── tests/
    ├── competition/test_batch_runner.py     # 13 用例
    ├── core/test_planner_llm.py             # 4 用例
    ├── core/test_executor_tools.py          # 12 用例
    └── adapters/                            # 13 用例 (集成工具 + OpenAI 兼容 + Dify Webhook)
```

## 6. 验证清单 (提交前)

```bash
# A. 跑完整测试 (核心 + 适配器 + 比赛模块)
python -m pytest tests/core/ tests/competition/ tests/adapters/ tests/engine/test_engine.py -q
# 期望: 54 passed (零失败)

# B. mock 后端跑全套, 校验 JSONL 行数与字段
python run_competition.py --xlsx "../中兴捧月星匠师巧匠精英挑战赛-超级智能体开发-省赛试题.xlsx" \
    --output result_mock.jsonl --backend mock --no-resume -vv
python -c "import json; lines=[json.loads(l) for l in open('result_mock.jsonl', encoding='utf-8')]; \
    assert all('task_id' in o and 'model_answer' in o for o in lines); print('OK', len(lines))"
# 期望: OK 10

# C. 真实后端跑 (需 DASHSCOPE_API_KEY)
python run_competition.py --xlsx ... --output result.jsonl --backend cosight_v1 -vv

# D. 打包源码 + result.jsonl + logs/ 为单一 zip 上传
```

## 7. 与官方源码 (Co-Sight-master) 的关系

- NexaSight 完整内嵌官方 ``app/cosight/`` (Plan / TaskActorAgent / TaskPlannerAgent / 各 toolkit), 即 ``cosight_v1`` 后端;
- ``app/core/`` 是 NexaSight 的"二次开发"层: 重新设计的 Planner/Router/Executor + 工具白名单 + ToolRegistry, 即 ``nexasight_v2`` 后端;
- ``app/competition/`` 是赛事专用流水线, 二者共用同一收集器/写入器.

ZTE 官方 README 的 14 节业务能力宣称 (Dify / ComfyUI / Spring AI 三栖) 现在已在 ``app/core/tools/{dify_tool,comfyui_tool,spring_bridge}.py`` 与 ``app/adapters/*`` 中真正落地, 而非仅文档承诺.
