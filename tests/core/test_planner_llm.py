"""LLMPlanner JSON 解析 + Self-Consistency 投票 + 降级路径单元测试."""
from __future__ import annotations

from typing import List

import pytest

from app.core.engine.planner_llm import LLMPlanner
from app.core.models.base_provider import BaseModelProvider
from app.core.models.schemas import ModelRequest, ModelResponse
from app.core.schemas import AgentRequest


class _StubProvider(BaseModelProvider):
    def __init__(self, responses: List[str]):
        self.responses = list(responses)
        self.calls = 0

    def generate_text(self, request: ModelRequest) -> ModelResponse:
        out = self.responses[self.calls % len(self.responses)]
        self.calls += 1
        return ModelResponse(content=out, raw_response={})

    def understand_image(self, *_, **__):
        raise NotImplementedError

    def understand_audio(self, *_, **__):
        raise NotImplementedError

    def understand_video(self, *_, **__):
        raise NotImplementedError


VALID_PLAN = """```json
{
  "objective": "Find ZTE Wikipedia 2026 vs 2025 reference delta",
  "steps": [
    {"step_id": "s1", "description": "Look up the ZTE Wikipedia entry", "dependencies": [], "suggested_tool": "wikipedia"},
    {"step_id": "s2", "description": "Compute the delta in reference counts", "dependencies": ["s1"], "suggested_tool": "code_interpreter"},
    {"step_id": "s3", "description": "Produce the FINAL ANSWER", "dependencies": ["s2"], "suggested_tool": "text_llm"}
  ]
}
```"""


def test_parse_valid_json_strips_fences_and_tags_tools() -> None:
    provider = _StubProvider([VALID_PLAN])
    planner = LLMPlanner(model_provider=provider)
    plan = planner.create_plan(AgentRequest(request_id="r1", task_description="trivia"))
    assert plan is not None
    assert [s.step_id for s in plan.steps] == ["s1", "s2", "s3"]
    # 工具标记应该被注入到 description 前缀
    assert plan.steps[0].description.startswith("[tool=wikipedia]")
    assert plan.steps[1].description.startswith("[tool=code_interpreter]")
    assert plan.steps[2].description.startswith("[tool=text_llm]")
    assert plan.steps[1].dependencies == ["s1"]


def test_invalid_json_falls_back_to_default_plan() -> None:
    provider = _StubProvider(["I refuse to output JSON, here's prose instead."])
    planner = LLMPlanner(model_provider=provider, n_samples=1)
    plan = planner.create_plan(AgentRequest(request_id="r1", task_description="trivia"))
    # 父类 DefaultPlanner 生成 2 步骨架
    assert plan is not None and len(plan.steps) == 2


def test_self_consistency_picks_modal_length() -> None:
    # 3 个候选, 2 个 3 步, 1 个 2 步 -> 应取 3 步那批
    three_step = VALID_PLAN
    two_step = '{"objective": "x", "steps": [{"step_id":"s1","description":"a","dependencies":[],"suggested_tool":"text_llm"},{"step_id":"s2","description":"b","dependencies":["s1"],"suggested_tool":"text_llm"}]}'
    provider = _StubProvider([three_step, two_step, three_step])
    planner = LLMPlanner(model_provider=provider, n_samples=3)
    plan = planner.create_plan(AgentRequest(request_id="r1", task_description="trivia"))
    assert len(plan.steps) == 3


def test_provider_none_returns_mock_plan() -> None:
    planner = LLMPlanner(model_provider=None)
    plan = planner.create_plan(AgentRequest(request_id="r1", task_description="hi"))
    assert plan is not None and len(plan.steps) == 2
