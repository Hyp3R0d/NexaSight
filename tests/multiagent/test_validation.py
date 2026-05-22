"""
tests/multiagent/test_validation.py
===================================
Step 2 Mock 单测：覆盖 schema 校验失败路径。
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.multiagent.schemas import (
    AgentRole,
    AgentCapability,
    AgentProfile,
    AgentTask,
    TaskStatus,
    AgentTeam,
    TeamProcess,
    HandoffRequest,
    HandoffTrigger,
)
from app.multiagent.validation import (
    validate_agent_profile,
    validate_task_assignment,
    validate_handoff_request,
    validate_team_composition,
    validate_task_dependencies,
)


class TestValidateAgentProfile:

    def test_valid_profile(self):
        profile = AgentProfile(name="AgentA", role=AgentRole.PLANNER)
        ok, msg = validate_agent_profile(profile)
        assert ok is True
        assert msg is None

    def test_custom_role_missing_name(self):
        profile = AgentProfile(name="AgentA", role=AgentRole.CUSTOM, custom_role="ad_analyzer")
        ok, msg = validate_agent_profile(profile)
        assert ok is True

    def test_capability_without_name(self):
        cap = AgentCapability(name="", description="Empty name")
        ok, msg = validate_agent_profile(
            AgentProfile(
                name="AgentWithEmptyCap",
                role=AgentRole.EXECUTOR,
                capabilities=[cap],
            )
        )
        assert ok is False


class TestValidateTaskAssignment:

    def test_valid_assignment(self):
        task = AgentTask(title="Search", description="Search", required_capabilities=["web_search"])
        agent = AgentProfile(
            name="Researcher",
            role=AgentRole.RESEARCHER,
            capabilities=[AgentCapability(name="web_search")],
        )
        ok, msg = validate_task_assignment(task, [agent])
        assert ok is True

    def test_no_candidates(self):
        task = AgentTask(title="Search", description="Search", required_capabilities=["web_search"])
        ok, msg = validate_task_assignment(task, [])
        assert ok is False
        assert "No candidate" in msg

    def test_capability_mismatch(self):
        task = AgentTask(title="Search", description="Search", required_capabilities=["web_search"])
        executor = AgentProfile(
            name="Executor",
            role=AgentRole.EXECUTOR,
            capabilities=[AgentCapability(name="code_execution")],
        )
        ok, msg = validate_task_assignment(task, [executor])
        assert ok is False
        assert "required capabilities" in msg

    def test_in_progress_without_agent_id(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            AgentTask(title="T", description="T", status=TaskStatus.IN_PROGRESS)


class TestValidateHandoffRequest:

    def test_valid_handoff(self):
        profile = AgentProfile(
            name="P",
            role=AgentRole.PLANNER,
            can_handoff_to={AgentRole.RESEARCHER},
        )
        req = HandoffRequest(
            from_agent_id=profile.agent_id,
            from_role=AgentRole.PLANNER,
            target_role=AgentRole.RESEARCHER,
            task_id="t1",
            trigger=HandoffTrigger.CAPABILITY_GAP,
            trigger_reason="Need search",
        )
        ok, msg = validate_handoff_request(req, profile)
        assert ok is True

    def test_handoff_no_target(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            HandoffRequest(
                from_agent_id="a1",
                from_role=AgentRole.PLANNER,
                task_id="t1",
                trigger=HandoffTrigger.EXPLICIT,
                trigger_reason="No target",
            )

    def test_handoff_blocked_role(self):
        profile = AgentProfile(
            name="P",
            role=AgentRole.PLANNER,
            can_handoff_to={AgentRole.RESEARCHER},
        )
        req = HandoffRequest(
            from_agent_id=profile.agent_id,
            from_role=AgentRole.PLANNER,
            target_role=AgentRole.WRITER,
            task_id="t1",
            trigger=HandoffTrigger.EXPLICIT,
            trigger_reason="Need writer",
        )
        ok, msg = validate_handoff_request(req, profile)
        assert ok is False
        assert "not permitted" in msg


class TestValidateTeamComposition:

    def test_valid_team(self):
        planner = AgentProfile(name="P", role=AgentRole.PLANNER)
        team = AgentTeam(
            name="Crew",
            member_ids=[planner.agent_id],
            process=TeamProcess.SEQUENTIAL,
        )
        ok, msg = validate_team_composition(team, [planner])
        assert ok is True

    def test_missing_member(self):
        team = AgentTeam(name="Crew", member_ids=["ghost-id"])
        ok, msg = validate_team_composition(team, [])
        assert ok is False
        assert "unregistered" in msg

    def test_hierarchical_without_coordinator(self):
        agent = AgentProfile(name="A", role=AgentRole.EXECUTOR)
        team = AgentTeam(name="Crew", process=TeamProcess.HIERARCHICAL, member_ids=[agent.agent_id])
        ok, msg = validate_team_composition(team, [agent])
        assert ok is False
        assert msg is not None and "coordinator_id" in msg

    def test_coordinator_not_in_members(self):
        agent1 = AgentProfile(name="A1", role=AgentRole.EXECUTOR)
        agent2 = AgentProfile(name="A2", role=AgentRole.COORDINATOR)
        team = AgentTeam(
            name="Crew",
            process=TeamProcess.HIERARCHICAL,
            member_ids=[agent1.agent_id],
            coordinator_id=agent2.agent_id,
        )
        ok, msg = validate_team_composition(team, [agent1, agent2])
        assert ok is False
        assert msg is not None and "not in member_ids" in msg


class TestValidateTaskDependencies:

    def test_valid_dependencies(self):
        t1 = AgentTask(title="T1", description="T1")
        t2 = AgentTask(title="T2", description="T2", depends_on=[t1.task_id])
        ok, msg = validate_task_dependencies([t1, t2])
        assert ok is True

    def test_missing_dependency(self):
        t1 = AgentTask(title="T1", description="T1", depends_on=["nonexistent"])
        ok, msg = validate_task_dependencies([t1])
        assert ok is False
        assert "does not exist" in msg

    def test_self_dependency(self):
        t1 = AgentTask(title="T1", description="T1")
        t1.depends_on = [t1.task_id]
        ok, msg = validate_task_dependencies([t1])
        assert ok is False
        assert "circular self-dependency" in msg