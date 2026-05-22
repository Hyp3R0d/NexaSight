"""
tests/orchestration/test_nodes.py
=================================
Step 3 Mock 单测：覆盖 graph node 状态推进。
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.orchestration.state import GraphState, GraphPhase, CollaborationMode
from app.orchestration.nodes import (
    router_node,
    planner_node,
    team_dispatcher_node,
    subagent_executor_node,
    synthesis_node,
    human_check_node,
)


class TestRouterNode:

    def test_router_from_init_to_planning(self):
        state = GraphState(original_request="Analyze ad", phase=GraphPhase.INIT)
        result = router_node(state)
        assert result["phase"] == GraphPhase.PLANNING

    def test_router_to_dispatching(self):
        state = GraphState(
            original_request="Analyze ad",
            phase=GraphPhase.PLANNING,
            plan={"objective": "Analyze ad"},
        )
        result = router_node(state)
        assert result["phase"] == GraphPhase.DISPATCHING

    def test_router_to_executing(self):
        state = GraphState(
            original_request="Analyze ad",
            phase=GraphPhase.DISPATCHING,
            routed_agents=["researcher-001"],
        )
        result = router_node(state)
        assert result["phase"] == GraphPhase.EXECUTING

    def test_router_to_synthesis_when_all_done(self):
        state = GraphState(
            original_request="Analyze ad",
            phase=GraphPhase.EXECUTING,
            routed_agents=["researcher-001"],
            agent_outputs={"researcher-001": "done"},
        )
        result = router_node(state)
        assert result["phase"] == GraphPhase.SYNTHESIZING

    def test_router_to_human_check(self):
        state = GraphState(
            original_request="Analyze ad",
            phase=GraphPhase.HUMAN_CHECK,
            human_approved=None,
            human_pending_reason="Need approval",
        )
        result = router_node(state)
        assert result["phase"] == GraphPhase.HUMAN_CHECK

    def test_router_to_handoff(self):
        state = GraphState(
            original_request="Analyze ad",
            phase=GraphPhase.EXECUTING,
            pending_handoffs=[{"handoff_id": "h1"}],
        )
        result = router_node(state)
        assert result["phase"] == GraphPhase.HANDOFF

    def test_router_to_failed_no_request(self):
        state = GraphState(phase=GraphPhase.INIT, original_request="")
        result = router_node(state)
        assert result["phase"] == GraphPhase.FAILED


class TestPlannerNode:

    def test_planner_creates_plan(self):
        state = GraphState(original_request="Analyze this advertisement")
        result = planner_node(state)
        assert result["plan"] is not None
        assert result["phase"] == GraphPhase.DISPATCHING
        assert result["plan"]["objective"] == "Analyze this advertisement"


class TestTeamDispatcherNode:

    def test_dispatcher_with_existing_agents(self):
        state = GraphState(
            original_request="Test",
            routed_agents=["researcher-001", "analyst-001"],
        )
        result = team_dispatcher_node(state)
        assert result["phase"] == GraphPhase.EXECUTING
        assert "researcher-001" in result["routed_agents"]

    def test_dispatcher_no_agents_creates_default(self):
        state = GraphState(original_request="Test", routed_agents=[])
        result = team_dispatcher_node(state)
        assert "default_agent" in result["routed_agents"]
        assert result["phase"] == GraphPhase.EXECUTING


class TestSubagentExecutorNode:

    def test_executor_state_driven(self):
        state = GraphState(
            original_request="Test",
            phase=GraphPhase.EXECUTING,
            routed_agents=["researcher-001"],
            current_agent_id="researcher-001",
            collaboration_mode=CollaborationMode.STATE_DRIVEN_HANDOFF,
        )
        result = subagent_executor_node(state)
        assert "researcher-001" in result["agent_outputs"]
        output = result["agent_outputs"]["researcher-001"]
        assert output["mode"] == "state_driven_handoff"

    def test_executor_subagent_as_tool(self):
        state = GraphState(
            original_request="Test",
            phase=GraphPhase.EXECUTING,
            routed_agents=["researcher-001"],
            current_agent_id="researcher-001",
            collaboration_mode=CollaborationMode.SUBAGENT_AS_TOOL,
        )
        result = subagent_executor_node(state)
        output = result["agent_outputs"]["researcher-001"]
        assert output["mode"] == "subagent_as_tool"

    def test_executor_moves_to_synthesis_after_last_agent(self):
        state = GraphState(
            original_request="Test",
            phase=GraphPhase.EXECUTING,
            routed_agents=["researcher-001"],
            current_agent_id="researcher-001",
        )
        result = subagent_executor_node(state)
        assert result["phase"] == GraphPhase.SYNTHESIZING

    def test_executor_continues_to_next_agent(self):
        state = GraphState(
            original_request="Test",
            phase=GraphPhase.EXECUTING,
            routed_agents=["researcher-001", "analyst-001"],
            current_agent_id="researcher-001",
        )
        result = subagent_executor_node(state)
        assert result["phase"] != GraphPhase.SYNTHESIZING
        assert result["current_agent_id"] == "analyst-001"

    def test_executor_no_current_agent_picks_first_available(self):
        state = GraphState(
            original_request="Test",
            phase=GraphPhase.EXECUTING,
            routed_agents=["researcher-001"],
            current_agent_id=None,
        )
        result = subagent_executor_node(state)
        assert "researcher-001" in result["agent_outputs"]


class TestSynthesisNode:

    def test_synthesis_single_agent(self):
        state = GraphState(
            original_request="Test",
            agent_outputs={"researcher-001": "Research complete"},
        )
        result = synthesis_node(state)
        assert result["synthesized_result"] == "Research complete"
        assert result["phase"] == GraphPhase.COMPLETED
        assert result["completed_at"] is not None

    def test_synthesis_multiple_agents(self):
        state = GraphState(
            original_request="Test",
            agent_outputs={
                "researcher-001": "Research data",
                "analyst-001": "Analysis results",
            },
        )
        result = synthesis_node(state)
        assert result["synthesized_result"] is not None
        assert "combined_output" in result["synthesized_result"]
        assert result["phase"] == GraphPhase.COMPLETED

    def test_synthesis_no_outputs(self):
        state = GraphState(original_request="Test", agent_outputs={})
        result = synthesis_node(state)
        assert result["synthesized_result"] is None
        assert result["phase"] == GraphPhase.COMPLETED


class TestHumanCheckNode:

    def test_human_check_interrupt(self):
        state = GraphState(
            original_request="Test",
            human_pending_reason="Need approval for high-risk deployment",
        )
        result = human_check_node(state)
        assert result["human_approved"] is None
        assert result["human_pending_reason"] is not None

    def test_human_check_default_reason(self):
        state = GraphState(original_request="Test")
        result = human_check_node(state)
        assert "Awaiting human approval" in result["human_pending_reason"]