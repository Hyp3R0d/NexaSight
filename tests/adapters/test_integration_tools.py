"""离线测试: 三大集成工具 (Dify / ComfyUI / Spring) 在网络不可达时返回 RECOVERABLE."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.tools.comfyui_tool import ComfyUITool
from app.core.tools.dify_tool import DifyChatTool, DifyWorkflowTool
from app.core.tools.spring_bridge import SpringBridgeTool, SpringMCPClient


def test_dify_workflow_requires_api_key() -> None:
    tool = DifyWorkflowTool(base_url="http://localhost/v1", app_api_key="")
    res = tool.run(inputs={"query": "ping"})
    assert not res.success and res.error and "DIFY_APP_API_KEY" in res.error.message


def test_dify_chat_requires_api_key() -> None:
    res = DifyChatTool(base_url="http://localhost/v1", app_api_key="").run(query="hi")
    assert not res.success and "DIFY_APP_API_KEY" in res.error.message


def test_dify_network_failure_is_recoverable(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_, **__):
        raise RuntimeError("simulated network drop")

    monkeypatch.setattr("app.core.tools.dify_tool.requests.post", boom)
    res = DifyWorkflowTool(base_url="http://nowhere/v1", app_api_key="app-xxx").run(inputs={"q": 1})
    assert not res.success and res.error and "dify workflow call failed" in res.error.message


def test_comfyui_missing_workflow(tmp_path: Path) -> None:
    tool = ComfyUITool(base_url="http://127.0.0.1:8188")
    res = tool.run(workflow_template=str(tmp_path / "missing.json"))
    assert not res.success and "not found" in res.error.message


def test_comfyui_apply_overrides_in_memory() -> None:
    workflow = {
        "1": {"inputs": {"seed": 0, "steps": 10, "positive_prompt": "old"}},
        "2": {"inputs": {"cfg": 1.0}},
    }
    patched = ComfyUITool._apply_overrides(  # type: ignore[attr-defined]
        workflow,
        {"seed": 42, "positive_prompt": "new", "cfg": 7.5, "ignored": True},
    )
    assert patched["1"]["inputs"]["seed"] == 42
    assert patched["1"]["inputs"]["positive_prompt"] == "new"
    assert patched["2"]["inputs"]["cfg"] == 7.5


def test_comfyui_submit_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    wf_path = tmp_path / "wf.json"
    wf_path.write_text(json.dumps({"1": {"inputs": {"seed": 0}}}), encoding="utf-8")

    def boom(*_, **__):
        raise RuntimeError("connection refused")

    monkeypatch.setattr("app.core.tools.comfyui_tool.requests.post", boom)
    res = ComfyUITool(base_url="http://nowhere").run(workflow_template=str(wf_path))
    assert not res.success and "submit failed" in res.error.message


def test_spring_bridge_requires_base_url() -> None:
    res = SpringBridgeTool().run(endpoint="x")
    assert not res.success and "base_url and endpoint required" in res.error.message


def test_spring_mcp_requires_url() -> None:
    res = SpringMCPClient().run(tool_name="createTicket")
    assert not res.success


def test_spring_mcp_list_tools_swallows_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_, **__):
        raise RuntimeError("dns")

    monkeypatch.setattr("app.core.tools.spring_bridge.requests.post", boom)
    assert SpringMCPClient(mcp_url="http://nowhere/mcp").list_remote_tools() == []
