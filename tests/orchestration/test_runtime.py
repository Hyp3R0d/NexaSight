"""
tests/orchestration/test_runtime.py
====================================
Step 3 Mock 单测：覆盖 TeamRuntime 桥接 NexaCrew + LangGraph。
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.multiagent.schemas import (
    AgentRole,
    AgentCapability,
    AgentProfile,
    AgentTeam,
    TeamProcess,
    AgentTask,
    TaskStatus,
    TeamState,
    AgentStatus,
)
from app.multiagent.registry import AgentRegistry, TeamRegistry
from app.multiagent.team import NexaCrew
from app.orchestration.state import CollaborationMode
from app.orchestration.adapter import LangGraphAdapter
from app.orchestration.runtime import TeamRuntime


def _build_crew():
    registry = AgentRegistry()
    planner = AgentProfile(
        name="Planner",
        role=AgentRole.PLANNER,
        capabilities=[AgentCapability(name="task_decomposition")],
    )
    researcher = AgentProfile(
        name="Researcher",
        role=AgentRole.RESEARCHER,
        capabilities=[AgentCapability(name="web_search")],
    )
    for p in [planner, researcher]:
        registry.register(p)

    team = AgentTeam(
        name="TestCrew",
        process=TeamProcess.SEQUENTIAL,
        member_ids=[planner.agent_id, researcher.agent_id],
    )
    crew = NexaCrew(team=team, agent_registry=registry)
    return crew, planner, researcher


class TestTeamRuntime:

    def test_runtime_run_with_request(self):
        crew, planner, researcher = _build_crew()
        adapter = LangGraphAdapter()
        runtime = TeamRuntime(crew=crew, adapter=adapter)

        result = runtime.run("Analyze this advertisement")
        assert result["phase"] in ("completed", "failed")
        assert "run_id" in result
        assert "synthesized_result" in result

    def test_runtime_run_state_driven(self):
        crew, planner, researcher = _build_crew()
        adapter = LangGraphAdapter()
        runtime = TeamRuntime(
            crew=crew,
            adapter=adapter,
            collaboration_mode=CollaborationMode.STATE_DRIVEN_HANDOFF,
        )

        result = runtime.run("State-driven test")
        assert result["phase"] in ("completed", "failed")

    def test_runtime_run_subagent_as_tool(self):
        crew, planner, researcher = _build_crew()
        adapter = LangGraphAdapter()
        runtime = TeamRuntime(
            crew=crew,
            adapter=adapter,
            collaboration_mode=CollaborationMode.SUBAGENT_AS_TOOL,
        )

        result = runtime.run("Subagent-as-tool test")
        assert result["phase"] in ("completed", "failed")

    def test_runtime_team_state_conversion(self):
        crew, planner, researcher = _build_crew()
        tasks = [
            AgentTask(title="Search", description="Search web", required_capabilities=["web_search"]),
        ]
        team_state = crew.initialize(tasks)
        from app.orchestration.state import GraphState, GraphPhase

        graph_state = GraphState(
            original_request="Test",
            routed_agents=[planner.agent_id, researcher.agent_id],
            agent_outputs={researcher.agent_id: "Search results found"},
            shared_context={"query": "test"},
        )

        runtime = TeamRuntime(crew=crew, adapter=LangGraphAdapter())
        updated_team_state = runtime.team_state_from_graph_state(graph_state, team_state)
        assert updated_team_state.shared_context["query"] == "test"
        assert updated_team_state.agent_states[researcher.agent_id].status == AgentStatus.COMPLETED

    def test_runtime_with_trace_id(self):
        crew, planner, researcher = _build_crew()
        adapter = LangGraphAdapter()
        runtime = TeamRuntime(crew=crew, adapter=adapter)

        result = runtime.run("Test with trace", trace_id="trace-001")
        assert result["run_id"] is not None