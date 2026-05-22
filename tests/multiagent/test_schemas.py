"""
tests/multiagent/test_schemas.py
================================
Step 2 Mock 单测：覆盖 agent/team/task 对象构造与 schema 校验。
"""
import os
import sys
import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.multiagent.schemas import (
    AgentRole,
    AgentCapability,
    AgentProfile,
    AgentState,
    AgentStatus,
    AgentTask,
    TaskStatus,
    AgentTeam,
    TeamProcess,
    TeamState,
    HandoffRequest,
    HandoffResult,
    HandoffTrigger,
    ArbitrationRequest,
    ArbitrationResult,
    ArbitrationStrategy,
    ConflictingResult,
    ModalityType,
)


# ── AgentCapability ────────────────────────────────────────────────────────────

class TestAgentCapability:

    def test_create_basic_capability(self):
        cap = AgentCapability(name="web_search", description="Search the web")
        assert cap.name == "web_search"
        assert cap.capability_id is not None
        assert cap.confidence_threshold == 0.7
        assert cap.requires_human_approval is False

    def test_create_high_risk_capability(self):
        cap = AgentCapability(
            name="delete_database",
            description="Drop database tables",
            requires_human_approval=True,
            confidence_threshold=0.9,
        )
        assert cap.requires_human_approval is True
        assert cap.confidence_threshold == 0.9

    def test_capability_with_modalities(self):
        cap = AgentCapability(
            name="image_understanding",
            modalities=[ModalityType.IMAGE, ModalityType.TEXT],
        )
        assert ModalityType.IMAGE in cap.modalities

    def test_invalid_confidence_threshold(self):
        with pytest.raises(ValidationError):
            AgentCapability(name="test", confidence_threshold=1.5)
        with pytest.raises(ValidationError):
            AgentCapability(name="test", confidence_threshold=-0.1)


# ── AgentProfile ───────────────────────────────────────────────────────────────

class TestAgentProfile:

    def test_create_planner_profile(self):
        profile = AgentProfile(
            name="MasterPlanner",
            role=AgentRole.PLANNER,
            capabilities=[
                AgentCapability(name="task_decomposition"),
                AgentCapability(name="plan_refinement"),
            ],
        )
        assert profile.role == AgentRole.PLANNER
        assert len(profile.capabilities) == 2
        assert profile.has_capability("task_decomposition")
        assert not profile.has_capability("nonexistent")

    def test_custom_role_requires_custom_role_name(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            AgentProfile(name="CustomAgent", role=AgentRole.CUSTOM)

    def test_custom_role_with_name(self):
        profile = AgentProfile(name="CustomAgent", role=AgentRole.CUSTOM, custom_role="ad_analyzer")
        assert profile.custom_role == "ad_analyzer"

    def test_accept_from_roles_default_empty(self):
        profile = AgentProfile(name="AgentA", role=AgentRole.EXECUTOR)
        assert profile.can_accept_from(AgentRole.PLANNER) is True
        assert profile.can_accept_from(AgentRole.RESEARCHER) is True

    def test_accept_from_roles_restricted(self):
        profile = AgentProfile(
            name="AgentA",
            role=AgentRole.EXECUTOR,
            accept_from_roles={AgentRole.COORDINATOR},
        )
        assert profile.can_accept_from(AgentRole.COORDINATOR) is True
        assert profile.can_accept_from(AgentRole.PLANNER) is False

    def test_handoff_to_roles(self):
        profile = AgentProfile(
            name="AgentA",
            role=AgentRole.RESEARCHER,
            can_handoff_to={AgentRole.WRITER, AgentRole.CRITIC},
        )
        assert AgentRole.WRITER in profile.can_handoff_to

    def test_auto_assignable_default(self):
        profile = AgentProfile(name="AgentA", role=AgentRole.EXECUTOR)
        assert profile.auto_assignable is True

    def test_max_concurrent_tasks(self):
        profile = AgentProfile(name="AgentA", role=AgentRole.EXECUTOR, max_concurrent_tasks=3)
        assert profile.max_concurrent_tasks == 3

    def test_missing_name_raises_error(self):
        with pytest.raises(ValidationError):
            AgentProfile(role=AgentRole.PLANNER)


# ── AgentState ─────────────────────────────────────────────────────────────────

class TestAgentState:

    def test_create_default_state(self):
        state = AgentState(agent_id="agent-001")
        assert state.status == AgentStatus.IDLE
        assert state.current_task_id is None
        assert state.error_count == 0
        assert state.completed_task_ids == []

    def test_create_executing_state(self):
        state = AgentState(
            agent_id="agent-001",
            status=AgentStatus.EXECUTING,
            current_task_id="task-001",
        )
        assert state.status == AgentStatus.EXECUTING

    def test_runtime_metadata(self):
        state = AgentState(
            agent_id="agent-001",
            runtime_metadata={"langgraph_node": "subagent_executor"},
        )
        assert state.runtime_metadata["langgraph_node"] == "subagent_executor"


# ── AgentTask ──────────────────────────────────────────────────────────────────

class TestAgentTask:

    def test_create_basic_task(self):
        task = AgentTask(title="Search web", description="Search for latest news")
        assert task.task_id is not None
        assert task.status == TaskStatus.PENDING
        assert task.priority == 0

    def test_create_task_with_dependencies(self):
        task = AgentTask(
            title="Write report",
            description="Compile findings into report",
            depends_on=["task-search-001"],
            required_capabilities=["writing"],
        )
        assert task.depends_on == ["task-search-001"]

    def test_in_progress_task_requires_agent_id(self):
        with pytest.raises(ValidationError):
            AgentTask(
                title="Test",
                description="Test",
                status=TaskStatus.IN_PROGRESS,
            )

    def test_in_progress_task_with_agent_id(self):
        task = AgentTask(
            title="Test",
            description="Test",
            status=TaskStatus.IN_PROGRESS,
            assigned_agent_id="agent-001",
        )
        assert task.assigned_agent_id == "agent-001"

    def test_high_risk_task(self):
        task = AgentTask(
            title="Deploy production",
            description="Push to production",
            high_risk=True,
        )
        assert task.high_risk is True

    def test_task_priority(self):
        task = AgentTask(title="Critical", description="Critical task", priority=10)
        assert task.priority == 10

    def test_expected_output_schema(self):
        task = AgentTask(
            title="Analyze",
            description="Data analysis",
            expected_output_schema='{"type": "object", "properties": {"score": {"type": "number"}}}',
        )
        assert task.expected_output_schema is not None


# ── AgentTeam ──────────────────────────────────────────────────────────────────

class TestAgentTeam:

    def test_create_sequential_team(self):
        team = AgentTeam(
            name="ResearchCrew",
            process=TeamProcess.SEQUENTIAL,
            member_ids=["planner-001", "researcher-001", "writer-001"],
        )
        assert team.process == TeamProcess.SEQUENTIAL
        assert len(team.member_ids) == 3

    def test_create_hierarchical_team(self):
        team = AgentTeam(
            name="HierCrew",
            process=TeamProcess.HIERARCHICAL,
            member_ids=["coord-001", "exec-001"],
            coordinator_id="coord-001",
        )
        assert team.coordinator_id == "coord-001"

    def test_default_max_rounds(self):
        team = AgentTeam(name="TestCrew")
        assert team.max_rounds == 20

    def test_team_id_auto_generated(self):
        team = AgentTeam(name="TestCrew")
        assert team.team_id is not None


# ── TeamState ──────────────────────────────────────────────────────────────────

class TestTeamState:

    def test_create_initial_team_state(self):
        state = TeamState(team_id="team-001")
        assert state.status == "pending"
        assert state.tasks == []
        assert state.current_round == 0
        assert state.state_version == 0

    def test_get_pending_tasks(self):
        tasks = [
            AgentTask(title="T1", description="Task 1", status=TaskStatus.PENDING),
            AgentTask(title="T2", description="Task 2", status=TaskStatus.COMPLETED),
        ]
        state = TeamState(team_id="team-001", tasks=tasks)
        pending = state.get_pending_tasks()
        assert len(pending) == 1
        assert pending[0].title == "T1"

    def test_get_completed_tasks(self):
        tasks = [
            AgentTask(title="T1", description="Task 1", status=TaskStatus.COMPLETED),
            AgentTask(title="T2", description="Task 2", status=TaskStatus.PENDING),
        ]
        state = TeamState(team_id="team-001", tasks=tasks)
        completed = state.get_completed_tasks()
        assert len(completed) == 1

    def test_is_complete(self):
        tasks = [
            AgentTask(title="T1", description="Task 1", status=TaskStatus.COMPLETED),
            AgentTask(title="T2", description="Task 2", status=TaskStatus.CANCELLED),
        ]
        state = TeamState(team_id="team-001", tasks=tasks)
        assert state.is_complete() is True

    def test_is_not_complete(self):
        tasks = [
            AgentTask(title="T1", description="Task 1", status=TaskStatus.COMPLETED),
            AgentTask(title="T2", description="Task 2", status=TaskStatus.PENDING),
        ]
        state = TeamState(team_id="team-001", tasks=tasks)
        assert state.is_complete() is False

    def test_increment_version(self):
        state = TeamState(team_id="team-001")
        state_v2 = state.increment_version()
        assert state_v2.state_version == 1
        assert state.state_version == 0

    def test_get_task_by_id(self):
        task = AgentTask(title="T1", description="Task 1")
        state = TeamState(team_id="team-001", tasks=[task])
        found = state.get_task_by_id(task.task_id)
        assert found is not None
        assert found.title == "T1"

    def test_get_task_by_id_not_found(self):
        state = TeamState(team_id="team-001")
        assert state.get_task_by_id("nonexistent") is None

    def test_human_pending_reason(self):
        state = TeamState(team_id="team-001", human_pending_reason="Awaiting approval for deployment")
        assert state.human_pending_reason is not None


# ── Handoff ────────────────────────────────────────────────────────────────────

class TestHandoffRequestAndResult:

    def test_create_handoff_request_with_target_role(self):
        req = HandoffRequest(
            from_agent_id="agent-001",
            from_role=AgentRole.PLANNER,
            target_role=AgentRole.RESEARCHER,
            task_id="task-001",
            trigger=HandoffTrigger.CAPABILITY_GAP,
            trigger_reason="Planner cannot search web",
        )
        assert req.target_role == AgentRole.RESEARCHER
        assert req.trigger == HandoffTrigger.CAPABILITY_GAP

    def test_create_handoff_request_with_target_agent(self):
        req = HandoffRequest(
            from_agent_id="agent-001",
            from_role=AgentRole.PLANNER,
            target_agent_id="agent-002",
            task_id="task-001",
            trigger=HandoffTrigger.TASK_COMPLETE,
            trigger_reason="Task done, pass to next",
        )
        assert req.target_agent_id == "agent-002"

    def test_handoff_request_without_target_raises_error(self):
        with pytest.raises(ValidationError):
            HandoffRequest(
                from_agent_id="agent-001",
                from_role=AgentRole.PLANNER,
                task_id="task-001",
                trigger=HandoffTrigger.EXPLICIT,
                trigger_reason="No target",
            )

    def test_handoff_result_accepted(self):
        result = HandoffResult(
            handoff_id="h-001",
            accepted=True,
            accepting_agent_id="agent-002",
        )
        assert result.accepted is True

    def test_handoff_result_rejected(self):
        result = HandoffResult(
            handoff_id="h-001",
            accepted=False,
            rejection_reason="No suitable agent found",
        )
        assert result.rejection_reason is not None


# ── Arbitration ────────────────────────────────────────────────────────────────

class TestArbitration:

    def test_create_arbitration_request(self):
        req = ArbitrationRequest(
            task_id="task-001",
            conflicting_results=[
                ConflictingResult(agent_id="a1", role=AgentRole.RESEARCHER, result="Answer A"),
                ConflictingResult(agent_id="a2", role=AgentRole.ANALYST, result="Answer B"),
            ],
        )
        assert len(req.conflicting_results) == 2
        assert req.strategy == ArbitrationStrategy.MAJORITY_VOTE

    def test_arbitration_request_min_2_results(self):
        with pytest.raises(ValidationError):
            ArbitrationRequest(
                task_id="task-001",
                conflicting_results=[
                    ConflictingResult(agent_id="a1", role=AgentRole.RESEARCHER, result="A"),
                ],
            )

    def test_arbitration_result(self):
        result = ArbitrationResult(
            arbitration_id="arb-001",
            task_id="task-001",
            winning_agent_id="a1",
            final_result="Answer A",
            strategy_used=ArbitrationStrategy.MAJORITY_VOTE,
            vote_breakdown={"Answer A": 2, "Answer B": 1},
        )
        assert result.winning_agent_id == "a1"
        assert result.vote_breakdown is not None