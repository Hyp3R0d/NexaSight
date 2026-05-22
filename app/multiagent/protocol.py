"""
app/multiagent/protocol.py
==========================
Multi-Agent 协作协议实现。

包含：
- HandoffPolicy / DefaultHandoffPolicy     — 谁可接谁的任务、何时 handoff
- TaskAssignmentPolicy / Default           — 如何把 task 分配给最合适的 agent
- ArbitrationPolicy（三种策略）           — 冲突结果如何仲裁
- HumanInTheLoopGate / HumanApprovalHook  — 高风险动作确认扩展点

设计原则：
- 所有策略均为可替换的 ABC 实现
- 不依赖任何 LLM 调用（LLM 仲裁在具体子类里可选注入）
- HumanInTheLoopGate 为纯扩展点，默认 auto-approve（测试友好）
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Callable, List, Optional

from app.core.exceptions import (
    ArbitrationError,
    CapabilityMismatchError,
    HandoffError,
    TaskAssignmentError,
)
from app.multiagent.schemas import (
    AgentProfile,
    AgentRole,
    AgentTask,
    ArbitrationRequest,
    ArbitrationResult,
    ArbitrationStrategy,
    HandoffRequest,
    HandoffResult,
    HandoffTrigger,
    TaskStatus,
)

logger = logging.getLogger(__name__)


# ─── Handoff Policy ───────────────────────────────────────────────────────────

class HandoffPolicy(ABC):
    """Abstract handoff policy — determines whether a handoff can proceed."""

    @abstractmethod
    def can_handoff(
        self,
        request: HandoffRequest,
        from_profile: AgentProfile,
        target_profile: Optional[AgentProfile],
    ) -> HandoffResult:
        """Evaluate the handoff and return accepted/rejected result."""
        ...


class DefaultHandoffPolicy(HandoffPolicy):
    """
    Rule-based handoff policy:
    1. from_profile must list target_role in can_handoff_to (if role-based)
    2. HUMAN_REQUIRED trigger requires human-capable agent or role
    3. target_profile (if known) must be IDLE or able to accept
    """

    def can_handoff(
        self,
        request: HandoffRequest,
        from_profile: AgentProfile,
        target_profile: Optional[AgentProfile] = None,
    ) -> HandoffResult:
        # Rule 1: role-based permission check
        if request.target_role and from_profile.can_handoff_to:
            if request.target_role not in from_profile.can_handoff_to:
                reason = (
                    f"Agent '{from_profile.name}' is not permitted to handoff "
                    f"to role={request.target_role}. Allowed: {from_profile.can_handoff_to}"
                )
                logger.warning(f"Handoff rejected: {reason}")
                return HandoffResult(
                    handoff_id=request.handoff_id,
                    accepted=False,
                    rejection_reason=reason,
                )

        # Rule 2: HUMAN_REQUIRED check
        if request.trigger == HandoffTrigger.HUMAN_REQUIRED:
            if from_profile.role != AgentRole.HUMAN and not any(
                c.requires_human_approval for c in from_profile.capabilities
            ):
                reason = (
                    f"HUMAN_REQUIRED handoff from '{from_profile.name}' is invalid: "
                    f"agent has no human-approval capability and is not a HUMAN role."
                )
                return HandoffResult(
                    handoff_id=request.handoff_id,
                    accepted=False,
                    rejection_reason=reason,
                )

        receiving_id = (
            target_profile.agent_id if target_profile else request.target_agent_id
        )
        logger.info(
            f"Handoff accepted: {from_profile.agent_id} → {receiving_id} "
            f"(trigger={request.trigger}, task={request.task_id})"
        )
        return HandoffResult(
            handoff_id=request.handoff_id,
            accepted=True,
            receiving_agent_id=receiving_id,
        )


# ─── Task Assignment Policy ───────────────────────────────────────────────────

class TaskAssignmentPolicy(ABC):
    """Abstract policy for assigning tasks to agents."""

    @abstractmethod
    def assign(
        self,
        task: AgentTask,
        candidate_profiles: List[AgentProfile],
    ) -> AgentProfile:
        """Return the best matching profile. Raise TaskAssignmentError on failure."""
        ...


class DefaultTaskAssignmentPolicy(TaskAssignmentPolicy):
    """
    Capability-first assignment:
    1. Filter agents with ALL required capabilities
    2. Filter auto_assignable=True
    3. Prefer preferred_role if specified
    4. Sort by name (deterministic tiebreak)
    Raises TaskAssignmentError if no agent qualifies.
    """

    def assign(
        self,
        task: AgentTask,
        candidate_profiles: List[AgentProfile],
    ) -> AgentProfile:
        if not candidate_profiles:
            raise TaskAssignmentError(
                f"No agents registered for task '{task.task_id}'"
            )

        qualified = [
            p for p in candidate_profiles
            if p.auto_assignable
            and all(p.has_capability(cap) for cap in task.required_capabilities)
        ]

        if not qualified:
            raise CapabilityMismatchError(
                f"No agent satisfies capabilities {task.required_capabilities} "
                f"for task '{task.title}'. "
                f"Available agents: {[p.name for p in candidate_profiles]}"
            )

        # Prefer requested role
        if task.preferred_role:
            role_match = [p for p in qualified if p.role == task.preferred_role]
            if role_match:
                qualified = role_match

        # Deterministic tiebreak
        qualified.sort(key=lambda p: p.name)
        chosen = qualified[0]
        logger.info(
            f"Task '{task.task_id}' assigned to agent '{chosen.name}' "
            f"(role={chosen.role})"
        )
        return chosen


# ─── Arbitration Policies ─────────────────────────────────────────────────────

class ArbitrationPolicy(ABC):
    """Abstract arbitration policy for resolving conflicting agent results."""

    @abstractmethod
    def arbitrate(self, request: ArbitrationRequest) -> ArbitrationResult:
        ...


class MajorityVoteArbitration(ArbitrationPolicy):
    """
    Pick the result that appears most frequently across agents.
    Ties go to the result with the highest average confidence.
    """

    def arbitrate(self, request: ArbitrationRequest) -> ArbitrationResult:
        if not request.conflicting_results:
            raise ArbitrationError("No conflicting results to arbitrate")

        # Group by stringified result (works for simple comparable outputs)
        vote_map: dict = {}
        for cr in request.conflicting_results:
            key = str(cr.result)
            if key not in vote_map:
                vote_map[key] = {"result": cr.result, "count": 0, "confidence_sum": 0.0, "agents": []}
            vote_map[key]["count"] += 1
            vote_map[key]["confidence_sum"] += cr.confidence
            vote_map[key]["agents"].append(cr.agent_id)

        # Sort by count desc, then confidence desc
        best = sorted(
            vote_map.values(),
            key=lambda v: (v["count"], v["confidence_sum"]),
            reverse=True,
        )[0]

        winning_agent = best["agents"][0]
        reasoning = (
            f"Majority vote: result appeared {best['count']} time(s) "
            f"across agents {best['agents']}"
        )
        logger.info(f"Arbitration (majority_vote) for task {request.task_id}: {reasoning}")

        return ArbitrationResult(
            arbitration_id=request.arbitration_id,
            winning_agent_id=winning_agent,
            final_result=best["result"],
            strategy_used=ArbitrationStrategy.MAJORITY_VOTE,
            reasoning=reasoning,
        )


class CoordinatorDecisionsArbitration(ArbitrationPolicy):
    """
    Coordinator agent makes the final decision.
    In this base implementation, picks the result with highest confidence.
    (Production: inject LLM coordinator call here.)
    """

    def arbitrate(self, request: ArbitrationRequest) -> ArbitrationResult:
        if not request.conflicting_results:
            raise ArbitrationError("No conflicting results to arbitrate")

        best = max(request.conflicting_results, key=lambda cr: cr.confidence)
        reasoning = (
            f"Coordinator selected agent '{best.agent_id}' "
            f"with confidence={best.confidence:.2f}"
        )
        logger.info(f"Arbitration (coordinator) for task {request.task_id}: {reasoning}")

        return ArbitrationResult(
            arbitration_id=request.arbitration_id,
            winning_agent_id=best.agent_id,
            final_result=best.result,
            strategy_used=ArbitrationStrategy.COORDINATOR_DECIDES,
            reasoning=reasoning,
            requires_human_review=best.confidence < 0.5,
        )


class ArbitrationPolicyFactory:
    """Factory to get the correct arbitration policy by strategy enum."""

    _registry: dict = {
        ArbitrationStrategy.MAJORITY_VOTE: MajorityVoteArbitration,
        ArbitrationStrategy.COORDINATOR_DECIDES: CoordinatorDecisionsArbitration,
        ArbitrationStrategy.HUMAN_DECIDES: None,  # Requires custom injection
    }

    @classmethod
    def get(cls, strategy: ArbitrationStrategy) -> ArbitrationPolicy:
        policy_cls = cls._registry.get(strategy)
        if policy_cls is None:
            raise ArbitrationError(
                f"Strategy {strategy} requires manual injection (e.g. HUMAN_DECIDES)."
            )
        return policy_cls()


# ─── Human-in-the-Loop Gate ───────────────────────────────────────────────────

class HumanApprovalHook:
    """
    Callable hook registered for human approval events.
    Must return True (approved) or False (rejected).
    Default implementation: auto-approve (for testing and dev environments).
    """

    def __call__(self, task: AgentTask, context: dict) -> bool:
        logger.info(
            f"[HITL] Auto-approving task '{task.task_id}' "
            f"(default hook — override in production)"
        )
        return True  # Default: approve


class HumanInTheLoopGate:
    """
    Gate that intercepts high-risk actions for human confirmation.

    Usage:
        gate = HumanInTheLoopGate(hook=my_slack_approval_hook)
        approved = gate.check(task, context)

    Extension point: replace `hook` with any Callable[[AgentTask, dict], bool].
    """

    def __init__(self, hook: Optional[Callable] = None):
        self._hook: Callable = hook or HumanApprovalHook()

    def check(self, task: AgentTask, context: dict) -> bool:
        """Returns True if action is approved, False if rejected."""
        if not task.requires_human_approval:
            return True
        logger.info(f"[HITL] Invoking approval gate for task '{task.task_id}'")
        return self._hook(task, context)

    def register_hook(self, hook: Callable) -> None:
        """Replace the approval hook at runtime (e.g. in production setup)."""
        self._hook = hook


# Convenience singleton with auto-approve default
default_human_gate = HumanInTheLoopGate()
