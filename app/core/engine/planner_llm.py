"""基于真实 LLM 的 Planner.

设计要点
========
- **结构化输出契约**: 让 LLM 严格输出 ``{"objective", "steps": [{"step_id", "description", "dependencies", "suggested_tool"}]}``
  形式的 JSON, 由 ``_parse_plan_json`` 解析为 ``TaskPlan``.
- **降级策略**: 任意一步失败 (网络异常 / JSON 解析失败 / LLM 调用 timeout) 都会回落到
  ``DefaultPlanner._extract_mock_plan`` 生成的 2 步骨架, 保证 workflow 永远拿得到 Plan.
- **Self-Consistency 多投票** (可选): ``n_samples > 1`` 时取多份 plan, 按"步骤数最常见"投票.
- **refine_plan 沿用父类**: 错误修复时插入 recovery step (与赛事 GAIA 风格题目恢复策略一致).
- **可观测**: 关键决策点写 ``observability.logger`` 结构化日志, trace_id 自动随 contextvar 透传.
"""
from __future__ import annotations

import json
import re
import uuid
from collections import Counter
from typing import Any, Dict, List, Optional

from app.core.engine.planner import DefaultPlanner
from app.core.models.schemas import ModelRequest
from app.core.observability.logger import logger
from app.core.schemas import (
    AgentRequest,
    ErrorInfo,
    PlanStep,
    TaskPlan,
)

PLAN_SYSTEM_PROMPT = """You are the *Planner* of NexaSight, an enterprise multimodal agent.
You receive a user task and produce a minimal directed task plan in **strict JSON only**.

Rules:
1. Output JSON ONLY. No prose. No code fences. No commentary.
2. Each step has: step_id (s1/s2/...), description, dependencies (list of prior step_ids), suggested_tool.
3. suggested_tool ∈ {"text_llm", "vision_llm", "audio_llm", "video_llm", "web_search", "web_fetch", "wikipedia", "code_interpreter", "none"}.
4. 3–7 steps. The LAST step MUST be a final-answer synthesizer using "text_llm".
5. Steps must be expressed in the same natural language as the user task.

Schema:
{
  "objective": "<short restatement>",
  "steps": [
    {"step_id": "s1", "description": "...", "dependencies": [], "suggested_tool": "web_search"},
    ...
  ]
}
"""

PLAN_USER_PROMPT_TEMPLATE = """User task:
\"\"\"
{task}
\"\"\"

Produce the JSON plan now. Remember: JSON only, no prose, no fences."""


class LLMPlanner(DefaultPlanner):
    """LLM 驱动的 Planner; 失败时静默回落到父类的 mock plan."""

    def __init__(
        self,
        model_provider=None,
        *,
        n_samples: int = 1,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ):
        super().__init__(model_provider=model_provider)
        self.n_samples = max(1, n_samples)
        self.temperature = temperature
        self.max_tokens = max_tokens

    # --- public API ------------------------------------------------------
    def create_plan(self, request: AgentRequest) -> TaskPlan:
        if self.model_provider is None:
            logger.info("LLMPlanner: model_provider is None, fallback to mock plan")
            return super().create_plan(request)

        candidates: List[TaskPlan] = []
        for i in range(self.n_samples):
            try:
                plan = self._generate_one(request, attempt=i)
                if plan is not None:
                    candidates.append(plan)
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"LLMPlanner sample #{i} failed: {exc!r}")

        if not candidates:
            logger.warning("LLMPlanner: all samples failed, fallback to mock plan")
            return super().create_plan(request)

        return self._vote(candidates) if len(candidates) > 1 else candidates[0]

    # --- internal generation --------------------------------------------
    def _generate_one(self, request: AgentRequest, *, attempt: int) -> Optional[TaskPlan]:
        req = ModelRequest(
            system_prompt=PLAN_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": PLAN_USER_PROMPT_TEMPLATE.format(task=request.task_description)}],
            temperature=self.temperature + 0.1 * attempt,  # 后续采样适度提温, 增加多样性
            max_tokens=self.max_tokens,
        )
        resp = self.model_provider.generate_text(req)
        raw = (resp.content or "").strip()
        logger.info(f"LLMPlanner sample #{attempt} raw_len={len(raw)}")
        return self._parse_plan_json(raw, objective_hint=request.task_description)

    # --- parsing ---------------------------------------------------------
    @staticmethod
    def _parse_plan_json(raw: str, *, objective_hint: str) -> Optional[TaskPlan]:
        # 去掉 ```json ... ``` 包装
        cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip(), flags=re.IGNORECASE | re.MULTILINE)
        # 尝试找到首个 { ... } 块, 兜底容忍前后冗余
        match = re.search(r"\{[\s\S]*\}", cleaned)
        if not match:
            return None
        try:
            data: Dict[str, Any] = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
        steps_raw = data.get("steps") or []
        if not isinstance(steps_raw, list) or not steps_raw:
            return None
        steps: List[PlanStep] = []
        seen_ids: set[str] = set()
        for i, item in enumerate(steps_raw, 1):
            if not isinstance(item, dict):
                continue
            step_id = str(item.get("step_id") or f"s{i}").strip() or f"s{i}"
            if step_id in seen_ids:
                step_id = f"{step_id}_{i}"
            seen_ids.add(step_id)
            description = str(item.get("description") or "").strip()
            if not description:
                continue
            deps = item.get("dependencies") or []
            if not isinstance(deps, list):
                deps = []
            suggested_tool = str(item.get("suggested_tool") or "").strip().lower() or None
            step = PlanStep(
                step_id=step_id,
                description=description,
                dependencies=[str(d) for d in deps],
            )
            if suggested_tool:
                # PlanStep 没有 suggested_tool 字段, 借用 tool_calls 里 None 已不便; 直接挂在 description 前缀
                step.tool_calls = None  # 后续 executor 自由决策
                step.description = f"[tool={suggested_tool}] {step.description}"
            steps.append(step)
        if not steps:
            return None
        objective = str(data.get("objective") or objective_hint).strip() or objective_hint
        return TaskPlan(plan_id=str(uuid.uuid4()), objective=objective, steps=steps)

    # --- self-consistency voting ----------------------------------------
    @staticmethod
    def _vote(candidates: List[TaskPlan]) -> TaskPlan:
        """简单众数: 取步骤数最常见的那份; 数量并列时取靠前样本."""
        lengths = [len(c.steps) for c in candidates]
        most_common_len, _ = Counter(lengths).most_common(1)[0]
        for c in candidates:
            if len(c.steps) == most_common_len:
                return c
        return candidates[0]

    # --- refine_plan: 沿用父类的 recovery step 插入逻辑, 但写入更详细的 description --
    def refine_plan(self, current_plan: TaskPlan, feedback: ErrorInfo) -> TaskPlan:
        refined = super().refine_plan(current_plan, feedback)
        # 给 recovery step 增加 LLM 友好的失败修复提示
        for step in refined.steps:
            if step.step_id.startswith("recovery_"):
                step.description = (
                    "[tool=text_llm] Diagnose & recover: " + step.description
                )
        return refined
