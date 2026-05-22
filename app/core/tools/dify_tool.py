"""Dify Workflow / Chat 调用客户端.

把 Dify 的 ``/v1/workflows/run`` 与 ``/v1/chat-messages`` 反向封装成可被 V2 Executor
直接调度的工具. 支持:

- ``response_mode="blocking"`` (默认): 阻塞拿全量结果.
- ``response_mode="streaming"``: 流式收集 ``answer`` / ``data`` chunks 后拼回.
- 透传 ``trace_id``: 通过 ``inputs["nexasight_trace_id"]`` 让 Dify 控制台一眼定位.

环境变量优先:
    DIFY_API_BASE          (e.g. http://localhost/v1)
    DIFY_APP_API_KEY       (e.g. app-xxxxxxx)
    DIFY_WORKFLOW_ID       (可选 — 当传给 /workflows/run 需要 workflow_id 区分时使用)
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

import requests

from app.core.schemas import ErrorInfo, ToolResult
from app.core.tools.base_tool import BaseTool


class DifyWorkflowTool(BaseTool):
    """调用 Dify 已发布 workflow 的工具."""

    name: str = "dify_workflow"
    description: str = (
        "Trigger a published Dify workflow. Provide `inputs` dict matching the workflow's start "
        "node schema; receive the workflow's final outputs. Use when the task matches an SOP "
        "captured in Dify Studio (e.g. standard RAG, weekly report generator)."
    )
    timeout_seconds: int = 600

    base_url: str = ""
    app_api_key: str = ""
    workflow_id: Optional[str] = None

    @classmethod
    def from_env(cls) -> "DifyWorkflowTool":
        return cls(
            base_url=os.getenv("DIFY_API_BASE", "http://localhost/v1"),
            app_api_key=os.getenv("DIFY_APP_API_KEY", ""),
            workflow_id=os.getenv("DIFY_WORKFLOW_ID") or None,
        )

    def run(  # type: ignore[override]
        self,
        inputs: Optional[Dict[str, Any]] = None,
        user: str = "nexasight-agent",
        response_mode: str = "blocking",
        trace_id: Optional[str] = None,
        **_: Any,
    ) -> ToolResult:
        if not self.app_api_key:
            return self._fail("DIFY_APP_API_KEY missing")
        url = f"{self.base_url.rstrip('/')}/workflows/run"
        payload: Dict[str, Any] = {
            "inputs": dict(inputs or {}),
            "user": user,
            "response_mode": response_mode,
        }
        if self.workflow_id:
            payload["workflow_id"] = self.workflow_id
        if trace_id:
            payload["inputs"]["nexasight_trace_id"] = trace_id
        headers = {
            "Authorization": f"Bearer {self.app_api_key}",
            "Content-Type": "application/json",
        }
        try:
            if response_mode == "streaming":
                return self._streaming(url, headers, payload)
            resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout_seconds)
            resp.raise_for_status()
            return ToolResult(tool_name=self.name, success=True, output=resp.json())
        except Exception as exc:  # noqa: BLE001
            return self._fail(f"dify workflow call failed: {exc!r}")

    def _streaming(self, url: str, headers: Dict[str, str], payload: Dict[str, Any]) -> ToolResult:
        events: list[Dict[str, Any]] = []
        chunks: list[str] = []
        try:
            with requests.post(
                url,
                headers=headers,
                json=payload,
                stream=True,
                timeout=self.timeout_seconds,
            ) as resp:
                resp.raise_for_status()
                for raw in resp.iter_lines(decode_unicode=True):
                    if not raw or not raw.startswith("data:"):
                        continue
                    body = raw[5:].strip()
                    if body == "[DONE]":
                        break
                    try:
                        obj = json.loads(body)
                    except json.JSONDecodeError:
                        continue
                    events.append(obj)
                    if "answer" in obj:
                        chunks.append(str(obj["answer"]))
        except Exception as exc:  # noqa: BLE001
            return self._fail(f"dify streaming failed: {exc!r}")
        return ToolResult(
            tool_name=self.name,
            success=True,
            output={"events": events, "answer": "".join(chunks)},
        )

    def _fail(self, msg: str) -> ToolResult:
        return ToolResult(
            tool_name=self.name,
            success=False,
            output=None,
            error=ErrorInfo(code="RECOVERABLE", message=msg),
        )


class DifyChatTool(DifyWorkflowTool):
    """复用 Dify 已发布的 ChatApp (类似 Conversation, 适合多轮交互)."""

    name: str = "dify_chat"
    description: str = "Send a single user message to a Dify ChatApp. Returns the assistant reply."

    def run(  # type: ignore[override]
        self,
        query: str = "",
        inputs: Optional[Dict[str, Any]] = None,
        conversation_id: Optional[str] = None,
        user: str = "nexasight-agent",
        response_mode: str = "blocking",
        **_: Any,
    ) -> ToolResult:
        if not self.app_api_key:
            return self._fail("DIFY_APP_API_KEY missing")
        url = f"{self.base_url.rstrip('/')}/chat-messages"
        payload: Dict[str, Any] = {
            "query": query,
            "inputs": dict(inputs or {}),
            "user": user,
            "response_mode": response_mode,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id
        headers = {
            "Authorization": f"Bearer {self.app_api_key}",
            "Content-Type": "application/json",
        }
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout_seconds)
            resp.raise_for_status()
            return ToolResult(tool_name=self.name, success=True, output=resp.json())
        except Exception as exc:  # noqa: BLE001
            return self._fail(f"dify chat call failed: {exc!r}")
