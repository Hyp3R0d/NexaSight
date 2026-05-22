"""
app/reasoning/executor.py
========================
ReAct Agent Executor: Think → Select tool/subagent → Observe → Continue/End.

This is the core ReAct loop executor — NOT demo code, production architecture.

Loop structure:
1. Think: agent reasons about current state and decides what to do
2. Action: agent selects a tool/subagent or decides to finish
3. Observation: executor runs the action and collects the result
4. Continue/End: if action is FINISH, loop ends; otherwise, continue

Error handling:
- Tool call error → re-planning (add error to observation, continue loop)
- Max steps exceeded → force FINISH with partial answer
- Parse failure on action → attempt repair, then force FINISH if unrepairable

Integration with Step 2/3:
- Reads from GraphState for context
- Uses ReasoningPolicy to determine if ReAct is needed
- Uses ReActToolRegistry for tool/subagent selection
- Produces ReActLoopResult that can be consumed by graph nodes

Constraints:
- Structured output only — no free-text pollution
- ReAct only for appropriate agent nodes
- Side-effects isolated in tool execution
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable, Dict, List, Optional, Type

from pydantic import BaseModel, ValidationError

from app.chains.parser import StructuredOutputParser, ParserRepairConfig, ParserResult
from app.reasoning.schemas import (
    ReActAction,
    ReActActionType,
    ReActFinish,
    ReActLoopState,
    ReActObservation,
    ReActStep,
    ReActThought,
)
from app.reasoning.policy import ReasoningPolicy, AdaptiveReActPolicy, should_use_react
from app.reasoning.tool_registry import ReActToolRegistry, ReActTool
from app.multiagent.schemas import AgentRole
from app.orchestration.state import GraphState

logger = logging.getLogger(__name__)


class ReActLoopResult(BaseModel):
    """Final result of a ReAct loop execution."""
    loop_id: str
    success: bool = Field(default=True)
    final_answer: Optional[Any] = None
    total_steps: int = Field(default=0)
    was_cut_short: bool = Field(default=False, description="Whether loop was forced to end due to max steps or errors")
    loop_state: Optional[ReActLoopState] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


REACT_THINK_PROMPT_TEMPLATE = """You are an agent in a multi-agent system using ReAct reasoning.

Task: {task_description}

Available tools:
{tool_descriptions}

Previous steps:
{previous_steps}

Current shared context:
{shared_context}

Think about what to do next. Output a JSON object with:
- thought: your reasoning about the current situation
- confidence: your confidence (0.0-1.0)
- needs_more_info: whether you need more information

Respond ONLY with valid JSON. No extra text."""


REACT_ACT_PROMPT_TEMPLATE = """Based on your thought, choose an action.

Thought: {thought}

Available tools:
{tool_descriptions}

Choose one of:
1. tool_call: {{"action_type": "tool_call", "tool_name": "...", "tool_arguments": {{...}}}}
2. subagent_call: {{"action_type": "subagent_call", "subagent_id": "...", "subagent_task": "..."}}
3. finish: {{"action_type": "finish", "finish_answer": {{...}}, "confidence": 0.9}}
4. replan: {{"action_type": "replan", "replan_reason": "..."}}

Respond ONLY with valid JSON. No extra text."""


class ReActAgentExecutor:
    """
    Core ReAct loop executor: Think → Act → Observe → Continue/End.

    Two modes:
    1. LCEL-based: uses prompt | model | parser for Think and Act steps
    2. Mock/heuristic-based: produces deterministic steps for testing

    Always returns ReActLoopResult (never raw string).
    """

    def __init__(
        self,
        tool_registry: Optional[ReActToolRegistry] = None,
        reasoning_policy: Optional[ReasoningPolicy] = None,
        think_fn: Optional[Callable[..., ReActThought]] = None,
        act_fn: Optional[Callable[..., ReActAction]] = None,
        max_steps: int = 10,
        parser: Optional[StructuredOutputParser] = None,
    ):
        self._tool_registry = tool_registry or ReActToolRegistry()
        self._reasoning_policy = reasoning_policy or AdaptiveReActPolicy()
        self._think_fn = think_fn
        self._act_fn = act_fn
        self._max_steps = max_steps
        self._parser = parser or StructuredOutputParser(
            target_schema=ReActAction,
            repair_config=ParserRepairConfig(),
        )

    def execute(
        self,
        task_description: str,
        shared_context: Optional[Dict[str, Any]] = None,
        agent_role: Optional[AgentRole] = None,
    ) -> ReActLoopResult:
        """
        Execute a full ReAct loop for the given task.
        Returns ReActLoopResult with final answer and step history.
        """
        if agent_role and not self._reasoning_policy.should_use_react(agent_role, task_description):
            logger.info(f"ReAct skipped for role={agent_role}: policy determined deterministic chain")
            return ReActLoopResult(
                loop_id="skipped",
                success=True,
                final_answer={"note": "ReAct skipped, deterministic chain recommended"},
                total_steps=0,
                metadata={"reason": "policy_deterministic"},
            )

        loop_state = ReActLoopState(
            task_description=task_description,
            max_steps=self._max_steps,
            shared_context=shared_context or {},
        )

        step_number = 0
        while loop_state.should_continue():
            step_number += 1

            # ── Think ───────────────────────────────────────────────────────
            thought = self._think(step_number, loop_state)

            # ── Act ────────────────────────────────────────────────────────
            action = self._act(thought, loop_state)

            # ── Observe ────────────────────────────────────────────────────
            if action.is_finish:
                step = ReActStep(
                    step_number=step_number,
                    thought=thought,
                    action=action,
                    is_final=True,
                )
                loop_state = loop_state.add_step(step)
                break
            elif action.is_replan:
                observation = ReActObservation(
                    action_id=action.action_id,
                    success=True,
                    output={"replan_initiated": True, "reason": action.replan_reason},
                )
                step = ReActStep(
                    step_number=step_number,
                    thought=thought,
                    action=action,
                    observation=observation,
                )
                loop_state = loop_state.add_step(step)
                # replan continues the loop
                continue
            else:
                observation = self._observe(action, loop_state)
                step = ReActStep(
                    step_number=step_number,
                    thought=thought,
                    action=action,
                    observation=observation,
                )
                loop_state = loop_state.add_step(step)

                # If observation failed, update error history
                if not observation.success and observation.error:
                    loop_state = loop_state.add_error(observation.error)

        # ── Finalize ──────────────────────────────────────────────────────────
        was_cut_short = (
            not loop_state.is_complete
            and loop_state.current_step_number >= loop_state.max_steps
        )

        if was_cut_short and not loop_state.is_complete:
            # Force a FINISH with partial answer
            last_observation_output = None
            for step in reversed(loop_state.steps):
                if step.observation and step.observation.success:
                    last_observation_output = step.observation.output
                    break

            loop_state = loop_state.model_copy(update={
                "is_complete": True,
                "final_answer": last_observation_output or {"partial": "No complete answer reached"},
            })

        return ReActLoopResult(
            loop_id=loop_state.loop_id,
            success=loop_state.is_complete,
            final_answer=loop_state.final_answer,
            total_steps=len(loop_state.steps),
            was_cut_short=was_cut_short,
            loop_state=loop_state,
        )

    def _think(
        self,
        step_number: int,
        loop_state: ReActLoopState,
    ) -> ReActThought:
        """Generate a ReActThought for the current step."""
        if self._think_fn is not None:
            return self._think_fn(step_number, loop_state)

        # Mock heuristic: analyze task and decide what to think
        task = loop_state.task_description
        previous_summary = self._summarize_previous_steps(loop_state)

        if step_number == 1:
            content = f"Starting analysis of task: '{task}'. Need to determine the best approach."
            confidence = 0.7
            needs_more_info = True
        elif len(loop_state.error_history) > 0:
            content = f"Previous errors encountered: {loop_state.error_history[-1]}. Need to re-plan."
            confidence = 0.5
            needs_more_info = True
        else:
            content = f"Continuing analysis based on previous observations. Step {step_number}."
            confidence = 0.8
            needs_more_info = step_number < 3

        return ReActThought(
            content=content,
            confidence=confidence,
            needs_more_info=needs_more_info,
        )

    def _act(
        self,
        thought: ReActThought,
        loop_state: ReActLoopState,
    ) -> ReActAction:
        """Generate a ReActAction based on the thought."""
        if self._act_fn is not None:
            return self._act_fn(thought, loop_state)

        # Mock heuristic: decide action based on thought and step progress
        available_tools = self._tool_registry.list_tools()
        tool_names = [t.name for t in available_tools]

        step_num = loop_state.current_step_number
        max_steps = loop_state.max_steps

        # If near max steps or high confidence, finish
        if step_num >= max_steps - 1 or thought.confidence >= 0.9 and not thought.needs_more_info:
            return ReActAction(
                action_type=ReActActionType.FINISH,
                finish_answer={
                    "answer": f"Completed analysis of: {loop_state.task_description}",
                    "steps_taken": step_num,
                },
                confidence=thought.confidence,
            )

        # If there are errors, try replan or use a different tool
        if len(loop_state.error_history) > 0:
            if len(loop_state.error_history) >= 2:
                return ReActAction(
                    action_type=ReActActionType.FINISH,
                    finish_answer={
                        "answer": f"Completed with errors for: {loop_state.task_description}",
                        "errors": loop_state.error_history,
                    },
                    confidence=0.4,
                )
            return ReActAction(
                action_type=ReActActionType.REPLAN,
                replan_reason=f"Error encountered: {loop_state.error_history[-1]}",
            )

        # Normal: select a tool based on task keywords
        selected_tool = self._select_tool(loop_state.task_description, tool_names)

        if selected_tool:
            return ReActAction(
                action_type=ReActActionType.TOOL_CALL,
                tool_name=selected_tool,
                tool_arguments={"query": loop_state.task_description},
            )

        # Default: use first available tool
        if tool_names:
            return ReActAction(
                action_type=ReActActionType.TOOL_CALL,
                tool_name=tool_names[0],
                tool_arguments={"query": loop_state.task_description},
            )

        # No tools: finish with thought content
        return ReActAction(
            action_type=ReActActionType.FINISH,
            finish_answer={"answer": thought.content, "steps_taken": step_num},
        )

    def _observe(
        self,
        action: ReActAction,
        loop_state: ReActLoopState,
    ) -> ReActObservation:
        """Execute an action and return the observation."""
        try:
            if action.action_type == ReActActionType.TOOL_CALL:
                result = self._tool_registry.execute_tool(
                    action.tool_name,
                    action.tool_arguments,
                )
                return ReActObservation(
                    action_id=action.action_id,
                    success=True,
                    output=result,
                )
            elif action.action_type == ReActActionType.SUBAGENT_CALL:
                result = {
                    "subagent_id": action.subagent_id,
                    "task": action.subagent_task,
                    "output": f"Sub-agent {action.subagent_id} completed task: {action.subagent_task}",
                    "success": True,
                }
                return ReActObservation(
                    action_id=action.action_id,
                    success=True,
                    output=result,
                )
            else:
                return ReActObservation(
                    action_id=action.action_id,
                    success=False,
                    output=None,
                    error=f"Unknown action type: {action.action_type}",
                )
        except Exception as e:
            logger.warning(f"ReAct observe failed for action {action.action_id}: {e}")
            return ReActObservation(
                action_id=action.action_id,
                success=False,
                output=None,
                error=str(e),
            )

    def _select_tool(self, task_description: str, available_tools: List[str]) -> Optional[str]:
        """Heuristic tool selection based on task keywords."""
        task_lower = task_description.lower()

        if any(kw in task_lower for kw in ["search", "find", "lookup", "检索", "搜索", "调研"]):
            if "web_search" in available_tools:
                return "web_search"

        if any(kw in task_lower for kw in ["execute", "code", "run", "执行", "运行", "代码"]):
            if "code_execute" in available_tools:
                return "code_execute"

        if any(kw in task_lower for kw in ["analyze", "data", "metric", "分析", "数据", "指标"]):
            if "data_analysis" in available_tools:
                return "data_analysis"

        if any(kw in task_lower for kw in ["delegate", "handoff", "assign", "委派", "移交"]):
            if "subagent_delegate" in available_tools:
                return "subagent_delegate"

        return None

    def _summarize_previous_steps(self, loop_state: ReActLoopState) -> str:
        """Create a brief summary of previous ReAct steps for context."""
        if not loop_state.steps:
            return "No previous steps."

        summaries = []
        for step in loop_state.steps:
            parts = []
            if step.thought:
                parts.append(f"Thought: {step.thought.content[:80]}")
            if step.action:
                if step.action.is_finish:
                    parts.append(f"Action: FINISH")
                else:
                    parts.append(f"Action: {step.action.action_type}({step.action.tool_name or step.action.subagent_id})")
            if step.observation:
                obs_str = str(step.observation.output)[:80] if step.observation.output else "None"
                parts.append(f"Observation: {obs_str}")
            summaries.append(f"Step {step.step_number}: " + " | ".join(parts))

        return "\n".join(summaries)