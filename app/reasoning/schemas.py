"""
app/reasoning/schemas.py
========================
Structured schemas for ReAct reasoning loop.
Every intermediate step is a strict Pydantic model — no free-text pollution.

ReAct loop types:
- ReActThought: agent's reasoning/thinking output
- ReActAction: agent's decision to use a tool or subagent
- ReActObservation: result from executing the action
- ReActFinish: final answer output (ends the loop)

ReActStep wraps one (thought, action, observation) cycle.
ReActLoopState tracks the full multi-round state.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ReActActionType(str, Enum):
    """Type of action the agent chooses in a ReAct step."""
    TOOL_CALL = "tool_call"
    SUBAGENT_CALL = "subagent_call"
    FINISH = "finish"
    REPLAN = "replan"


class ReActThought(BaseModel):
    """Agent's reasoning/thinking output for one ReAct step."""
    thought_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content: str = Field(..., description="The reasoning content — why this action was chosen")
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    needs_more_info: bool = Field(default=False, description="Whether agent believes more info is needed")


class ReActAction(BaseModel):
    """Agent's decision to use a tool/subagent or finish."""
    action_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    action_type: ReActActionType = Field(...)
    tool_name: Optional[str] = None
    tool_arguments: Dict[str, Any] = Field(default_factory=dict)
    subagent_id: Optional[str] = None
    subagent_task: Optional[str] = None
    finish_answer: Optional[Any] = None
    replan_reason: Optional[str] = None

    @property
    def is_finish(self) -> bool:
        return self.action_type == ReActActionType.FINISH

    @property
    def is_replan(self) -> bool:
        return self.action_type == ReActActionType.REPLAN


class ReActObservation(BaseModel):
    """Result from executing an action (tool call or subagent call)."""
    observation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    action_id: str = Field(..., description="The action_id this observation corresponds to")
    success: bool = Field(default=True)
    output: Any = Field(..., description="The observation result — structured, never raw free text")
    error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ReActFinish(BaseModel):
    """Final answer output that ends the ReAct loop."""
    answer: Any = Field(..., description="The final answer — structured output")
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    reasoning_summary: str = Field(default="", description="Summary of the reasoning path")
    total_steps: int = Field(default=0, description="Total number of ReAct steps taken")
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ReActStep(BaseModel):
    """One complete Think-Act-Observe cycle."""
    step_number: int = Field(default=0, ge=0)
    thought: Optional[ReActThought] = None
    action: Optional[ReActAction] = None
    observation: Optional[ReActObservation] = None
    is_final: bool = Field(default=False, description="Whether this step produced a final answer")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ReActLoopState(BaseModel):
    """Full state tracking for a multi-round ReAct loop."""
    loop_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    task_description: str = Field(...)
    steps: List[ReActStep] = Field(default_factory=list)
    current_step_number: int = Field(default=0)
    max_steps: int = Field(default=10, ge=1)
    is_complete: bool = Field(default=False)
    final_answer: Optional[Any] = None
    total_thoughts: int = Field(default=0)
    total_actions: int = Field(default=0)
    total_observations: int = Field(default=0)
    error_history: List[str] = Field(default_factory=list)
    shared_context: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def add_step(self, step: ReActStep) -> "ReActLoopState":
        steps = list(self.steps) + [step]
        current = step.step_number + 1
        updates = {
            "steps": steps,
            "current_step_number": current,
        }
        if step.thought:
            updates["total_thoughts"] = self.total_thoughts + 1
        if step.action:
            updates["total_actions"] = self.total_actions + 1
        if step.observation:
            updates["total_observations"] = self.total_observations + 1
        if step.is_final and step.action and step.action.is_finish:
            updates["is_complete"] = True
            updates["final_answer"] = step.action.finish_answer
        return self.model_copy(update=updates)

    def should_continue(self) -> bool:
        """Whether the ReAct loop should continue."""
        if self.is_complete:
            return False
        if self.current_step_number >= self.max_steps:
            return False
        if len(self.error_history) >= 3:
            return False
        return True

    def add_error(self, error_msg: str) -> "ReActLoopState":
        errors = list(self.error_history) + [error_msg]
        return self.model_copy(update={"error_history": errors})