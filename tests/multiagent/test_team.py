"""
tests/multiagent/test_team.py
=============================
Step 2 Mock 单测：覆盖 NexaCrew 协调器的 initialize / handoff / arbitration / aggregate。
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.multiagent.schemas import (
    AgentRole,
    AgentCapability,
    AgentProfile,
    AgentStatus,
    AgentTask,
    TaskStatus,
    AgentTeam,
    TeamProcess,
    TeamState,
    HandoffRequest,
    HandoffTrigger,
    ArbitrationRequest,
    ArbitrationStrategy,
    ConflictingResult,
)
from app.multiagent.registry import AgentRegistry, TeamRegistry
from app.multiagent.team import NexaCrew
from app.core.exceptions import AgentNotFoundError


# ── Fixtures ───────────────────────────────────────────────────────────────────

def _build_registry_with_agents():
    registry = AgentRegistry()
    planner = AgentProfile(
        name="Planner",
        role=AgentRole.PLANNER,
        capabilities=[AgentCapability(name="task_decomposition")],
        can_handoff_to={AgentRole.RESEARCHER, AgentRole.EXECUTOR, AgentRole.HUMAN},
    )
    researcher = AgentProfile(
        name="Researcher",
        role=AgentRole.RESEARCHER,
        capabilities=[AgentCapability(name="web_search"), AgentCapability(name="data_extraction")],
        accept_from_roles={AgentRole.PLANNER},
    )
    executor = AgentProfile(
        name="Executor",
        role=AgentRole.EXECUTOR,
        capabilities=[AgentCapability(name="code_execution")],
    )
    critic = AgentProfile(
        name="Critic",
        role=AgentRole.CRITIC,
        capabilities=[AgentCapability(name="quality_review")],
    )
    for p in [planner, researcher, executor, critic]:
        registry.register(p)
    return registry, planner, researcher, executor, critic


def _build_team(registry, planner, researcher, executor, critic):
    team = AgentTeam(
        name="ResearchCrew",
        process=TeamProcess.SEQUENTIAL,
        member_ids=[planner.agent_id, researcher.agent_id, executor.agent_id, critic.agent_id],
    )
    team_registry = TeamRegistry()
    team_registry.register(team)
    return team, team_registry


# ── NexaCrew Initialize ───────────────────────────────────────────────────────

class TestNexaCrewInitialize:

    def test_initialize_with_tasks(self):
        registry, planner, researcher, executor, critic = _build_registry_with_agents()
        team, team_registry = _build_team(registry, planner, researcher, executor, critic)
        crew = NexaCrew(team=team, agent_registry=registry, team_registry=team_registry)

        tasks = [
            AgentTask(
                title="Plan research",
                description="Break down the research objective",
                required_capabilities=["task_decomposition"],
            ),
            AgentTask(
                title="Search data",
                description="Search web for relevant data",
                required_capabilities=["web_search"],
            ),
        ]
        state = crew.initialize(tasks)
        assert state.team_id == team.team_id
        assert state.status == "running"
        assert len(state.agent_states) == 4
        assert len(state.tasks) == 2

    def test_initialize_auto_assigns_tasks(self):
        registry, planner, researcher, executor, critic = _build_registry_with_agents()
        team, team_registry = _build_team(registry, planner, researcher, executor, critic)
        crew = NexaCrew(team=team, agent_registry=registry, team_registry=team_registry)

        tasks = [
            AgentTask(
                title="Search",
                description="Search web",
                required_capabilities=["web_search"],
            ),
        ]
        state = crew.initialize(tasks)
        search_task = state.tasks[0]
        assert search_task.assigned_agent_id == researcher.agent_id
        assert search_task.status == TaskStatus.ASSIGNED

    def test_initialize_unregistered_member_raises_error(self):
        registry = AgentRegistry()
        team = AgentTeam(
            name="BadCrew",
            member_ids=["nonexistent-agent"],
        )
        crew = NexaCrew(team=team, agent_registry=registry)
        with pytest.raises(AgentNotFoundError):
            crew.initialize([])


# ── NexaCrew Handoff ──────────────────────────────────────────────────────────

class TestNexaCrewHandoff:

    def test_successful_handoff(self):
        registry, planner, researcher, executor, critic = _build_registry_with_agents()
        team, team_registry = _build_team(registry, planner, researcher, executor, critic)
        crew = NexaCrew(team=team, agent_registry=registry)

        tasks = [
            AgentTask(
                title="Plan",
                description="Plan task",
                required_capabilities=["task_decomposition"],
                assigned_agent_id=planner.agent_id,
            ),
        ]
        state = crew.initialize(tasks)

        handoff_req = HandoffRequest(
            from_agent_id=planner.agent_id,
            from_role=AgentRole.PLANNER,
            target_role=AgentRole.RESEARCHER,
            task_id=state.tasks[0].task_id,
            trigger=HandoffTrigger.TASK_COMPLETE,
            trigger_reason="Planning done, need research",
        )
        result = crew.process_handoff(handoff_req, state)
        assert result.accepted is True
        assert result.accepting_agent_id == researcher.agent_id

    def test_handoff_updates_task_assignment(self):
        registry, planner, researcher, executor, critic = _build_registry_with_agents()
        team, team_registry = _build_team(registry, planner, researcher, executor, critic)
        crew = NexaCrew(team=team, agent_registry=registry)

        task = AgentTask(
            title="Plan",
            description="Plan task",
            assigned_agent_id=planner.agent_id,
            status=TaskStatus.IN_PROGRESS,
        )
        state = crew.initialize([task])

        handoff_req = HandoffRequest(
            from_agent_id=planner.agent_id,
            from_role=AgentRole.PLANNER,
            target_role=AgentRole.RESEARCHER,
            task_id=state.tasks[0].task_id,
            trigger=HandoffTrigger.CAPABILITY_GAP,
            trigger_reason="Need web search",
        )
        crew.process_handoff(handoff_req, state)

        updated_task = state.get_task_by_id(state.tasks[0].task_id)
        assert updated_task.assigned_agent_id == researcher.agent_id

    def test_handoff_no_candidates_rejected(self):
        registry, planner, researcher, executor, critic = _build_registry_with_agents()
        team, team_registry = _build_team(registry, planner, researcher, executor, critic)
        crew = NexaCrew(team=team, agent_registry=registry)

        task = AgentTask(title="Plan", description="Plan task", assigned_agent_id=planner.agent_id)
        state = crew.initialize([task])

        handoff_req = HandoffRequest(
            from_agent_id=planner.agent_id,
            from_role=AgentRole.PLANNER,
            target_role=AgentRole.HUMAN,
            task_id=state.tasks[0].task_id,
            trigger=HandoffTrigger.HUMAN_REQUIRED,
            trigger_reason="Need human review",
        )
        result = crew.process_handoff(handoff_req, state)
        assert result.accepted is False


# ── NexaCrew Arbitration ──────────────────────────────────────────────────────

class TestNexaCrewArbitration:

    def test_arbitration_majority_vote(self):
        registry, planner, researcher, executor, critic = _build_registry_with_agents()
        team, team_registry = _build_team(registry, planner, researcher, executor, critic)
        crew = NexaCrew(team=team, agent_registry=registry)

        task = AgentTask(title="Research", description="Research topic", assigned_agent_id=researcher.agent_id)
        state = crew.initialize([task])

        arb_req = ArbitrationRequest(
            task_id=state.tasks[0].task_id,
            strategy=ArbitrationStrategy.MAJORITY_VOTE,
            conflicting_results=[
                ConflictingResult(agent_id=researcher.agent_id, role=AgentRole.RESEARCHER, result="A"),
                ConflictingResult(agent_id=executor.agent_id, role=AgentRole.EXECUTOR, result="A"),
            ],
        )
        arb_result = crew.arbitrate(arb_req, state)
        assert arb_result.strategy_used == ArbitrationStrategy.MAJORITY_VOTE

    def test_arbitration_coordinator_decides(self):
        registry, planner, researcher, executor, critic = _build_registry_with_agents()
        team = AgentTeam(
            name="HierCrew",
            process=TeamProcess.HIERARCHICAL,
            member_ids=[planner.agent_id, researcher.agent_id, executor.agent_id],
            coordinator_id=planner.agent_id,
            arbitration_strategy=ArbitrationStrategy.COORDINATOR_DECIDES,
        )
        crew = NexaCrew(team=team, agent_registry=registry)

        task = AgentTask(title="T1", description="T1")
        state = crew.initialize([task])

        arb_req = ArbitrationRequest(
            task_id=state.tasks[0].task_id,
            strategy=ArbitrationStrategy.COORDINATOR_DECIDES,
            conflicting_results=[
                ConflictingResult(agent_id=researcher.agent_id, role=AgentRole.RESEARCHER, result="Answer A", confidence=0.7),
                ConflictingResult(agent_id=executor.agent_id, role=AgentRole.EXECUTOR, result="Answer B", confidence=0.9),
            ],
        )
        arb_result = crew.arbitrate(arb_req, state)
        assert arb_result.winning_agent_id == executor.agent_id
        assert len(state.arbitration_history) == 1


# ── NexaCrew Aggregate ────────────────────────────────────────────────────────

class TestNexaCrewAggregate:

    def test_aggregate_results(self):
        registry, planner, researcher, executor, critic = _build_registry_with_agents()
        team, team_registry = _build_team(registry, planner, researcher, executor, critic)
        crew = NexaCrew(team=team, agent_registry=registry)

        completed_task = AgentTask(
            title="Search",
            description="Search web",
            status=TaskStatus.COMPLETED,
            result="Found relevant articles",
        )
        pending_task = AgentTask(
            title="Write",
            description="Write report",
            status=TaskStatus.PENDING,
        )
        state = crew.initialize([])
        state.tasks = [completed_task, pending_task]

        results = crew.aggregate_results(state)
        assert len(results) == 1
        assert results[completed_task.task_id] == "Found relevant articles"


# ── Illegal Task Assignment ───────────────────────────────────────────────────

class TestIllegalTaskAssignment:

    def test_assign_task_to_nonexistent_agent(self):
        registry = AgentRegistry()
        team = AgentTeam(name="EmptyCrew", member_ids=["ghost-agent"])
        crew = NexaCrew(team=team, agent_registry=registry)
        with pytest.raises(AgentNotFoundError):
            crew.initialize([])