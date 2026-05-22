"""
app/reasoning/policy.py
=======================
ReAct policy layer: determines which nodes use ReAct vs deterministic chain.

Design:
- ReasoningPolicy: abstract interface
- DeterministicOnlyPolicy: all nodes use deterministic chains (no ReAct)
- AdaptiveReActPolicy: selects ReAct for appropriate nodes based on task characteristics
- should_use_react: convenience function for quick policy check

Constraints:
- ReAct only for appropriate agent nodes (not all)
- Policy decisions are explicit, not implicit
- Integration with Step 2/3: reads from AgentProfile / GraphState
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Set

from app.multiagent.schemas import AgentRole, AgentProfile
from app.orchestration.state import GraphPhase

logger = logging.getLogger(__name__)

REACT_ELIGIBLE_ROLES: Set[AgentRole] = {
    AgentRole.EXECUTOR,
    AgentRole.RESEARCHER,
    AgentRole.ANALYST,
    AgentRole.PLANNER,
}

DETERMINISTIC_ONLY_ROLES: Set[AgentRole] = {
    AgentRole.COORDINATOR,
    AgentRole.WRITER,
    AgentRole.CRITIC,
    AgentRole.HUMAN,
}


class ReasoningPolicy(ABC):
    """Abstract interface for deciding whether a node should use ReAct."""

    @abstractmethod
    def should_use_react(
        self,
        agent_role: AgentRole,
        task_description: Optional[str] = None,
        phase: Optional[GraphPhase] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Determine whether the given agent node should use ReAct reasoning.

        Returns:
            True if ReAct is appropriate, False if deterministic chain should be used.
        """
        ...

    @abstractmethod
    def get_reasoning_type(
        self,
        agent_role: AgentRole,
        task_description: Optional[str] = None,
    ) -> str:
        """Return 'react' or 'deterministic' for the given agent role."""
        ...


class DeterministicOnlyPolicy(ReasoningPolicy):
    """
    All nodes use deterministic chains.
    Useful for testing, simple workflows, or when ReAct is not yet needed.
    """

    def should_use_react(
        self,
        agent_role: AgentRole,
        task_description: Optional[str] = None,
        phase: Optional[GraphPhase] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> bool:
        return False

    def get_reasoning_type(
        self,
        agent_role: AgentRole,
        task_description: Optional[str] = None,
    ) -> str:
        return "deterministic"


class AdaptiveReActPolicy(ReasoningPolicy):
    """
    Adaptive policy: selects ReAct for roles that benefit from iterative reasoning,
    and deterministic chains for roles that produce structured output directly.

    Decision logic:
    1. EXECUTOR, RESEARCHER, ANALYST, PLANNER → ReAct (they need tool calls, iteration)
    2. COORDINATOR, WRITER, CRITIC → deterministic (they produce structured output)
    3. CUSTOM → check custom_role metadata
    4. Phase override: HUMAN_CHECK → always deterministic
    5. Task override: if task description contains ReAct keywords → override to ReAct

    This policy is NOT a static mapping — it adapts based on context.
    """

    REACT_KEYWORDS: list = [
        "step by step", "reasoning", "figure out", "solve", "calculate",
        "推理", "分步", "解决", "计算", "逐步",
        "what if", "hypothesis", "experiment",
    ]

    def should_use_react(
        self,
        agent_role: AgentRole,
        task_description: Optional[str] = None,
        phase: Optional[GraphPhase] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> bool:
        # Phase override: human check always deterministic
        if phase == GraphPhase.HUMAN_CHECK:
            return False

        # Base role mapping
        if agent_role in REACT_ELIGIBLE_ROLES:
            base = True
        elif agent_role in DETERMINISTIC_ONLY_ROLES:
            base = False
        else:
            # CUSTOM role: check metadata
            base = False
            if context and context.get("requires_react", False):
                base = True

        # Task override: if task description suggests iterative reasoning
        if task_description and base is False:
            desc_lower = task_description.lower()
            for kw in self.REACT_KEYWORDS:
                if kw in desc_lower:
                    return True

        return base

    def get_reasoning_type(
        self,
        agent_role: AgentRole,
        task_description: Optional[str] = None,
    ) -> str:
        if self.should_use_react(agent_role, task_description):
            return "react"
        return "deterministic"


def should_use_react(
    agent_role: AgentRole,
    policy: Optional[ReasoningPolicy] = None,
    task_description: Optional[str] = None,
    phase: Optional[GraphPhase] = None,
) -> bool:
    """Convenience function: check if a role should use ReAct with given policy."""
    policy = policy or AdaptiveReActPolicy()
    return policy.should_use_react(agent_role, task_description, phase)