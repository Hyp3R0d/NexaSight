# 前端接口覆盖矩阵 (Frontend API Coverage Matrix)

本文档列出了 Co-Sight Phase 2 后端能力与前端页面、API 的对应关系及覆盖状态。

## 1. 基础对话
| 功能 | 前端页面/组件 | 后端接口 | Method | 请求参数 | 响应字段 | E2E 测试 | 状态 |
|---|---|---|---|---|---|---|---|
| 普通文本任务提交 | TaskSubmitPanel | `/api/tasks` | POST | `{"task_description": "..."}` | `task_id`, `status` | E2E-Task | Missing |
| 任务状态查询 | AgentTimeline | `/api/tasks/{task_id}` | GET | URL param | `status`, `result`, `error` | E2E-Task | Missing |

## 2. 多模态任务
| 功能 | 前端页面/组件 | 后端接口 | Method | 请求参数 | 响应字段 | E2E 测试 | 状态 |
|---|---|---|---|---|---|---|---|
| 图片问答 | Multimodal Lab | `/api/multimodal/image` | POST | `FormData: image, prompt` | `result`, `trace_id` | E2E-Image | Missing |
| 音频理解 | Multimodal Lab | `/api/multimodal/audio` | POST | `FormData: audio, prompt` | `result`, `trace_id` | E2E-Audio | Missing |
| 视频理解 | Multimodal Lab | `/api/multimodal/video` | POST | `FormData: video, prompt` | `result`, `trace_id` | E2E-Video | Missing |

## 3. Multi-Agent
| 功能 | 前端页面/组件 | 后端接口 | Method | 请求参数 | 响应字段 | E2E 测试 | 状态 |
|---|---|---|---|---|---|---|---|
| Team 运行 | Multi-Agent Console | `/api/teams/{team_id}/run` | POST | `{"task": "..."}` | `run_id`, `status` | E2E-Team | Missing |
| Team 列表 | Multi-Agent Console | `/api/teams` | GET | 无 | `teams[]` | E2E-Team | Missing |
| Agent 列表 | Multi-Agent Console | `/api/agents` | GET | 无 | `agents[]` | E2E-Team | Missing |

## 4. Graph Runtime & Trace
| 功能 | 前端页面/组件 | 后端接口 | Method | 请求参数 | 响应字段 | E2E 测试 | 状态 |
|---|---|---|---|---|---|---|---|
| Trace 列表 | GraphTraceViewer | `/api/traces` | GET | 无 | `traces[]` | E2E-Trace | Missing |
| Trace 详情 | GraphTraceViewer | `/api/traces/{trace_id}` | GET | URL param | `events[]`, `latency` | E2E-Trace | Missing |
| Replay 触发 | GraphTraceViewer | `/api/traces/{trace_id}/replay` | POST| `{"checkpoint_id": "..."}` | `status` | E2E-Trace | Missing |
| Resume 执行 | AgentTimeline | `/api/tasks/{task_id}/resume` | POST| `{"action": "approve"}` | `status` | E2E-Trace | Missing |

## 5. RAG / Memory
| 功能 | 前端页面/组件 | 后端接口 | Method | 请求参数 | 响应字段 | E2E 测试 | 状态 |
|---|---|---|---|---|---|---|---|
| 知识上传 | RAGSearchPanel | `/api/rag/ingest` | POST | `{"text": "..."}` | `success` | E2E-RAG | Missing |
| 检索测试 | RAGSearchPanel | `/api/rag/search` | POST | `{"query": "..."}` | `chunks[]` | E2E-RAG | Missing |
| Session Memory | MemoryPanel | `/api/memory/session/{session_id}`| GET | URL param | `variables{}` | E2E-RAG | Missing |

## 6. Tools / MCP / Qwen-Agent
| 功能 | 前端页面/组件 | 后端接口 | Method | 请求参数 | 响应字段 | E2E 测试 | 状态 |
|---|---|---|---|---|---|---|---|
| 工具列表 | ToolCallPanel | `/api/tools` | GET | 无 | `tools[]` | E2E-Tools | Missing |
| 调用测试 | ToolCallPanel | `/api/tools/{tool_name}/invoke`| POST | `{"parameters": {}}`| `success`, `output` | E2E-Tools | Missing |

## 7. Eval & DevLLMOps
| 功能 | 前端页面/组件 | 后端接口 | Method | 请求参数 | 响应字段 | E2E 测试 | 状态 |
|---|---|---|---|---|---|---|---|
| 获取评估集 | EvalRunner | `/api/eval/suites` | GET | 无 | `suites[]` | E2E-Eval | Missing |
| 运行评估 | EvalRunner | `/api/eval/run` | POST | `{"suite_id": "..."}` | `metrics{}` | E2E-Eval | Missing |

## 8. 系统配置
| 功能 | 前端页面/组件 | 后端接口 | Method | 请求参数 | 响应字段 | E2E 测试 | 状态 |
|---|---|---|---|---|---|---|---|
| 健康检查 | HealthStatusCard | `/api/health` | GET | 无 | `status`, `version` | E2E-Sys | Missing |
| 能力检查 | HealthStatusCard | `/api/capabilities`| GET | 无 | `features[]` | E2E-Sys | Missing |
