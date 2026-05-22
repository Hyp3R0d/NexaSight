"""
app/orchestration/runtime.py
=============================
TeamRuntime: bridges NexaCrew (multi-agent coordinator) with LangGraph (graph runtime).

Responsibilities:
- Convert TeamState -> GraphState and vice versa
- Drive graph execution for a given team + tasks
- Handle handoff state transitions in the graph context
- Support both collaboration modes

This is the runtime that actually drives a NexaCrew through LangGraph.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.multiagent.schemas import (
    AgentProfile,
    AgentTeam,
    AgentTask,
    AgentState,
    AgentStatus,
    TeamState,
    TaskStatus,
    HandoffRequest,
    HandoffTrigger,
)
from app.multiagent.team import NexaCrew
from app.multiagent.registry import AgentRegistry
from app.orchestration.state import (
    GraphState,
    GraphPhase,
    CollaborationMode,
)
from app.orchestration.adapter import LangGraphAdapter

logger = logging.getLogger(__name__)


class TeamRuntime:
    """
    Runtime that drives a NexaCrew through the LangGraph orchestrator.
    Usage:
        runtime = TeamRuntime(crew=crew, adapter=adapter)
        result = runtime.run("Analyze this advertisement")
    """

    def __init__(
        self,
        crew: NexaCrew,
        adapter: Optional[LangGraphAdapter] = None,
        collaboration_mode: CollaborationMode = CollaborationMode.STATE_DRIVEN_HANDOFF,
    ):
        self.crew = crew
        self.adapter = adapter or LangGraphAdapter()
        self.collaboration_mode = collaboration_mode

    def run(
        self,
        request: str,
        tasks: Optional[List[AgentTask]] = None,
        trace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Execute the full graph pipeline for a given request.
        Returns the final synthesized result.
        """
        if tasks is None:
            tasks = []

        team_state = self.crew.initialize(tasks, trace_id=trace_id)
        member_ids = self.crew.team.member_ids

        graph_state = GraphState(
            original_request=request,
            original_request_id=team_state.team_id,
            trace_id=trace_id,
            routed_agents=member_ids,
            collaboration_mode=self.collaboration_mode,
            shared_context=team_state.shared_context,
            started_at=datetime.now(timezone.utc),
        )

        final_state = self.adapter.run(graph_state)

        return {
            "run_id": final_state.run_id,
            "phase": final_state.phase,
            "synthesized_result": final_state.synthesized_result,
            "agent_outputs": final_state.agent_outputs,
            "agent_errors": final_state.agent_errors,
            "completed_at": final_state.completed_at,
        }

    def resume_after_human(
        self,
        thread_id: str,
        approved: bool = True,
    ) -> Dict[str, Any]:
        """
        Resume graph execution after human-in-the-loop interrupt.
        """
        final_state = self.adapter.resume(thread_id, human_approved=approved)

        return {
            "run_id": final_state.run_id,
            "phase": final_state.phase,
            "synthesized_result": final_state.synthesized_result,
            "human_approved": final_state.human_approved,
        }

    def team_state_from_graph_state(
        self,
        graph_state: GraphState,
        team_state: TeamState,
    ) -> TeamState:
        """
        Convert GraphState back to TeamState for compatibility.
        """
        updates = {
            "shared_context": graph_state.shared_context,
            "current_round": graph_state.current_round,
            "state_version": graph_state.state_version,
        }

        if graph_state.human_pending_reason:
            updates["human_pending_reason"] = graph_state.human_pending_reason

        for agent_id, output in graph_state.agent_outputs.items():
            if agent_id in team_state.agent_states:
                team_state.agent_states[agent_id] = team_state.agent_states[
                    agent_id
                ].model_copy(update={
                    "status": AgentStatus.COMPLETED,
                    "last_output": output,
                })

        return team_state.model_copy(update=updates)