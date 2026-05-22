"""Dify 反向调用 NexaSight 的 Webhook 入口.

Dify 在工作流中可以"Webhook 节点"把请求打到 NexaSight, 由 NexaSight 跑 V2 计算图后回填.
这里提供两个端点:

- ``POST /dify/run``           接收 Dify Webhook, 把 ``inputs.query`` 当 task_description 跑 V2.
- ``POST /dify/run/stream``    SSE 流式回放 (chunks 同 OpenAI 流式格式).

启动:
    uvicorn app.adapters.dify_webhook:app --host 0.0.0.0 --port 8001
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional
from uuid import uuid4

try:
    from fastapi import FastAPI, Header, HTTPException, Request
    from fastapi.responses import StreamingResponse
    from pydantic import BaseModel
except ImportError:  # pragma: no cover
    raise SystemExit("fastapi is required; install via `pip install fastapi uvicorn`")

from app.core.engine.executor import DefaultExecutor
from app.core.engine.planner_llm import LLMPlanner
from app.core.engine.router import HeuristicRouter
from app.core.engine.workflow import run_workflow
from app.core.models.dashscope_provider import DashScopeProvider
from app.core.models.mock_provider import MockProvider
from app.core.observability.logger import set_trace_id
from app.core.schemas import AgentRequest, TaskState
from app.core.tools.builtin import build_default_registry


app = FastAPI(title="NexaSight Dify Webhook", version="1.0.0")


class DifyWebhookPayload(BaseModel):
    inputs: Dict[str, Any] = {}
    user: Optional[str] = None
    conversation_id: Optional[str] = None
    response_mode: str = "blocking"


def _check_auth(authorization: Optional[str]) -> None:
    expected = os.getenv("DIFY_WEBHOOK_TOKEN")
    if not expected:
        return
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    if authorization.split(" ", 1)[1].strip() != expected:
        raise HTTPException(status_code=401, detail="Invalid bearer token")


def _run(query: str, trace_id: str) -> str:
    set_trace_id(trace_id)
    try:
        provider = DashScopeProvider()
    except Exception:
        provider = MockProvider()
    planner = LLMPlanner(model_provider=provider)
    executor = DefaultExecutor(model_provider=provider, tool_registry=build_default_registry())
    router = HeuristicRouter()
    req = AgentRequest(request_id=trace_id, task_description=query)
    plan = planner.create_plan(req)
    state = TaskState(plan_id=trace_id, plan=plan)
    response = run_workflow(req, planner, router, executor, pre_state=state)
    return str(response.final_answer or "")


@app.post("/dify/run")
def run_blocking(payload: DifyWebhookPayload, authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    _check_auth(authorization)
    query = str(payload.inputs.get("query") or payload.inputs.get("nexasight_query") or "")
    if not query:
        raise HTTPException(status_code=400, detail="inputs.query is required")
    trace_id = payload.inputs.get("nexasight_trace_id") or f"dify-{uuid4().hex[:8]}"
    answer = _run(query, trace_id=trace_id)
    return {
        "task_id": trace_id,
        "workflow_run_id": trace_id,
        "data": {
            "status": "succeeded",
            "outputs": {"answer": answer},
            "trace_id": trace_id,
        },
    }


@app.post("/dify/run/stream")
def run_streaming(payload: DifyWebhookPayload, authorization: Optional[str] = Header(default=None)):
    _check_auth(authorization)
    query = str(payload.inputs.get("query") or "")
    if not query:
        raise HTTPException(status_code=400, detail="inputs.query is required")
    trace_id = payload.inputs.get("nexasight_trace_id") or f"dify-{uuid4().hex[:8]}"

    def gen():
        try:
            answer = _run(query, trace_id=trace_id)
        except Exception as exc:  # noqa: BLE001
            yield "data: " + json.dumps({"event": "error", "message": str(exc)}) + "\n\n"
            yield "data: [DONE]\n\n"
            return
        step = 256
        for i in range(0, len(answer), step):
            yield "data: " + json.dumps({
                "event": "message",
                "task_id": trace_id,
                "answer": answer[i : i + step],
            }, ensure_ascii=False) + "\n\n"
        yield "data: " + json.dumps({"event": "workflow_finished", "task_id": trace_id}) + "\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")
