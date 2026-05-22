"""Executor + builtin tools 集成测试 (离线): 验证路由命中 / 参数推断 / 失败回退."""
from __future__ import annotations

from typing import Any

import pytest

from app.core.engine.executor import ArgInferer, DefaultExecutor
from app.core.engine.router import HeuristicRouter, RouteType, extract_tool_hint
from app.core.schemas import (
    AgentRequest,
    ErrorInfo,
    PlanStep,
    TaskPlan,
    TaskState,
    ToolResult,
)
from app.core.tools.base_tool import BaseTool
from app.core.tools.tool_manager import ToolManager


# --- router ----------------------------------------------------------------
@pytest.mark.parametrize(
    "desc, expected",
    [
        ("[tool=web_search] Find ZTE Wikipedia URL", RouteType.TOOL_CALL),
        ("[tool=text_llm] Summarize prior results", RouteType.TEXT_MODEL),
        ("Please VIDEO analyze this clip", RouteType.VIDEO_MODEL),
        ("Compute 2+2", RouteType.TOOL_CALL),  # "compute" keyword
        ("Just say hello", RouteType.TEXT_MODEL),
    ],
)
def test_router_dispatches(desc: str, expected: str) -> None:
    plan = TaskPlan(plan_id="p", objective="o", steps=[PlanStep(step_id="s1", description=desc)])
    state = TaskState(plan_id="p", plan=plan, current_step_id="s1")
    assert HeuristicRouter().route(state) == expected


def test_extract_tool_hint() -> None:
    assert extract_tool_hint("[tool=wikipedia] foo") == "wikipedia"
    assert extract_tool_hint("plain text") is None


# --- ArgInferer ------------------------------------------------------------
def test_arg_inferer_code() -> None:
    desc = "[tool=code_interpreter]\nHere is the code:\n```python\nprint(1+1)\n```"
    state = _empty_state()
    assert ArgInferer.infer("code_interpreter", desc, state) == {"code": "print(1+1)"}


def test_arg_inferer_url_from_desc() -> None:
    state = _empty_state()
    desc = "[tool=web_fetch] fetch https://example.com/page for me"
    args = ArgInferer.infer("web_fetch", desc, state)
    assert args["url"] == "https://example.com/page"


def test_arg_inferer_wiki_query() -> None:
    state = _empty_state()
    desc = "[tool=wikipedia] wikipedia article about ZTE Corporation"
    args = ArgInferer.infer("wikipedia", desc, state)
    assert "ZTE Corporation" in args["query"]


# --- Executor + ToolRegistry integration ----------------------------------
class _EchoTool(BaseTool):
    name: str = "echo_search"
    description: str = "Test tool that echoes its query."

    def run(self, query: str = "", **_: Any) -> ToolResult:  # type: ignore[override]
        return ToolResult(tool_name=self.name, success=True, output={"echo": query})


class _FailingTool(BaseTool):
    name: str = "always_fail"
    description: str = "Test tool that fails."

    def run(self, **_: Any) -> ToolResult:  # type: ignore[override]
        return ToolResult(
            tool_name=self.name,
            success=False,
            output=None,
            error=ErrorInfo(code="RECOVERABLE", message="planned failure"),
        )


def _make_registry(*tools: BaseTool) -> ToolManager:
    tm = ToolManager(whitelist=["*"])
    for t in tools:
        tm.register(t)
    return tm


def _empty_state() -> TaskState:
    return TaskState(plan_id="p", plan=TaskPlan(plan_id="p", objective="o", steps=[]))


def test_executor_dispatches_tool_call() -> None:
    tm = _make_registry(_EchoTool())
    plan = TaskPlan(
        plan_id="p",
        objective="o",
        steps=[PlanStep(step_id="s1", description="[tool=echo_search] hello world")],
    )
    state = TaskState(plan_id="p", plan=plan, current_step_id="s1")
    executor = DefaultExecutor(tool_registry=tm)
    res = executor.execute_step("s1", state, route=RouteType.TOOL_CALL)
    assert res.status == "success"
    assert res.result_data["tool"] == "echo_search"
    assert res.result_data["output"] == {"echo": "hello world"}


def test_executor_tool_failure_is_recoverable() -> None:
    tm = _make_registry(_FailingTool())
    plan = TaskPlan(
        plan_id="p",
        objective="o",
        steps=[PlanStep(step_id="s1", description="[tool=always_fail] x")],
    )
    state = TaskState(plan_id="p", plan=plan, current_step_id="s1")
    res = DefaultExecutor(tool_registry=tm).execute_step("s1", state, route=RouteType.TOOL_CALL)
    assert res.status == "error" and res.error and res.error.code == "RECOVERABLE"


def test_executor_unknown_tool_raises_recoverable() -> None:
    tm = _make_registry(_EchoTool())
    plan = TaskPlan(
        plan_id="p",
        objective="o",
        steps=[PlanStep(step_id="s1", description="[tool=mystery_tool] x")],
    )
    state = TaskState(plan_id="p", plan=plan, current_step_id="s1")
    res = DefaultExecutor(tool_registry=tm).execute_step("s1", state, route=RouteType.TOOL_CALL)
    assert res.status == "error" and res.error and res.error.code == "RECOVERABLE"
