"""ComfyUI 节点式工作流远程调度.

ComfyUI 暴露 ``/prompt`` 提交工作流, ``/history/{id}`` 拉历史, ``/ws`` 推执行事件.
本工具封装"提交 → 等待 → 取产出 URL"的同步语义, 隐藏轮询细节.

env:
    COMFYUI_BASE_URL                  (默认 http://127.0.0.1:8188)
    COMFYUI_DEFAULT_WORKFLOW           (默认 integrations/comfyui/sdxl_base.json)
    COMFYUI_TIMEOUT                    (默认 600s)
    COMFYUI_PERSIST_OUTPUTS            (可选, 如 oss://nexasight-output/comfy/{date}/)
"""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from app.core.schemas import ErrorInfo, ToolResult
from app.core.tools.base_tool import BaseTool


class ComfyUITool(BaseTool):
    name: str = "comfyui"
    description: str = (
        "Run a ComfyUI workflow on the configured GPU node and return generated image URLs. "
        "`workflow_template` selects a JSON template under integrations/comfyui/. "
        "`overrides` patches prompt/seed/steps/cfg/ckpt before submission."
    )
    timeout_seconds: int = 600

    base_url: str = ""
    poll_interval: float = 1.5

    @classmethod
    def from_env(cls) -> "ComfyUITool":
        return cls(
            base_url=os.getenv("COMFYUI_BASE_URL", "http://127.0.0.1:8188"),
            timeout_seconds=int(os.getenv("COMFYUI_TIMEOUT", "600")),
        )

    # --- public --------------------------------------------------------
    def run(  # type: ignore[override]
        self,
        workflow_template: Optional[str] = None,
        overrides: Optional[Dict[str, Any]] = None,
        client_id: Optional[str] = None,
        **_: Any,
    ) -> ToolResult:
        try:
            workflow = self._load_workflow(workflow_template)
        except FileNotFoundError as exc:
            return self._fail(f"workflow template not found: {exc}")
        if overrides:
            workflow = self._apply_overrides(workflow, overrides)
        prompt_payload = {
            "prompt": workflow,
            "client_id": client_id or f"nexasight-{uuid.uuid4().hex[:8]}",
        }
        try:
            submit = requests.post(
                f"{self.base_url.rstrip('/')}/prompt",
                json=prompt_payload,
                timeout=30,
            )
            submit.raise_for_status()
            prompt_id = submit.json().get("prompt_id")
            if not prompt_id:
                return self._fail(f"unexpected submit response: {submit.text[:200]}")
        except Exception as exc:  # noqa: BLE001
            return self._fail(f"comfyui submit failed: {exc!r}")

        result = self._wait(prompt_id)
        if isinstance(result, ToolResult):  # already a failure
            return result
        return ToolResult(
            tool_name=self.name,
            success=True,
            output={"prompt_id": prompt_id, "images": result},
        )

    # --- internals -----------------------------------------------------
    def _load_workflow(self, template: Optional[str]) -> Dict[str, Any]:
        if not template:
            template = os.getenv("COMFYUI_DEFAULT_WORKFLOW", "integrations/comfyui/sdxl_base.json")
        path = Path(template)
        if not path.exists():
            raise FileNotFoundError(str(path))
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def _apply_overrides(workflow: Dict[str, Any], overrides: Dict[str, Any]) -> Dict[str, Any]:
        """``overrides`` 使用 ComfyUI 节点 inputs 的扁平名 (positive_prompt / seed ...)."""
        for node_id, node in workflow.items():
            inputs = node.get("inputs") or {}
            for key, value in overrides.items():
                if key in inputs:
                    inputs[key] = value
        return workflow

    def _wait(self, prompt_id: str) -> List[str] | ToolResult:
        deadline = time.time() + self.timeout_seconds
        while time.time() < deadline:
            try:
                hist = requests.get(
                    f"{self.base_url.rstrip('/')}/history/{prompt_id}",
                    timeout=15,
                )
                hist.raise_for_status()
                data = hist.json() or {}
                entry = data.get(prompt_id)
                if entry:
                    outputs = entry.get("outputs") or {}
                    urls = self._collect_image_urls(outputs)
                    return urls
            except Exception:
                pass
            time.sleep(self.poll_interval)
        return self._fail(f"comfyui timeout after {self.timeout_seconds}s waiting prompt {prompt_id}")

    def _collect_image_urls(self, outputs: Dict[str, Any]) -> List[str]:
        urls: List[str] = []
        for _node_id, payload in outputs.items():
            for image in payload.get("images", []) or []:
                filename = image.get("filename")
                subfolder = image.get("subfolder", "")
                folder_type = image.get("type", "output")
                if not filename:
                    continue
                params = f"?filename={filename}&subfolder={subfolder}&type={folder_type}"
                urls.append(f"{self.base_url.rstrip('/')}/view{params}")
        return urls

    def _fail(self, msg: str) -> ToolResult:
        return ToolResult(
            tool_name=self.name,
            success=False,
            output=None,
            error=ErrorInfo(code="RECOVERABLE", message=msg),
        )
