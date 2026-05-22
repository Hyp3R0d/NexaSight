"""
tests/multiagent/test_registry.py
=================================
Step 2 Mock 单测：覆盖 agent/team registry 注册与查找。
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
)
from app.multiagent.registry import AgentRegistry, TeamRegistry
from app.core.exceptions import (
    AgentNotFoundError,
    TeamNotFoundError,
    ComponentRegistrationError,
)


# ── AgentRegistry ─────────────────────────────────────────────────────────────

class TestAgentRegistry:

    def setup_method(self):
        self.registry = AgentRegistry()

    def test_register_agent(self):
        profile = AgentProfile(name="Planner", role=AgentRole.PLANNER)
        self.registry.register(profile)
        assert self.registry.count() == 1

    def test_register_duplicate_raises_error(self):
        profile = AgentProfile(name="Planner", role=AgentRole.PLANNER)
        self.registry.register(profile)
        with pytest.raises(ComponentRegistrationError):
            self.registry.register(profile)

    def test_get_agent(self):
        profile = AgentProfile(name="Planner", role=AgentRole.PLANNER)
        self.registry.register(profile)
        fetched = self.registry.get(profile.agent_id)
        assert fetched.name == "Planner"

    def test_get_nonexistent_agent_raises_error(self):
        with pytest.raises(AgentNotFoundError):
            self.registry.get("nonexistent-id")

    def test_unregister_agent(self):
        profile = AgentProfile(name="Planner", role=AgentRole.PLANNER)
        self.registry.register(profile)
        self.registry.unregister(profile.agent_id)
        assert self.registry.count() == 0

    def test_unregister_nonexistent_raises_error(self):
        with pytest.raises(AgentNotFoundError):
            self.registry.unregister("nonexistent-id")

    def test_update_agent(self):
        profile = AgentProfile(name="Planner", role=AgentRole.PLANNER)
        self.registry.register(profile)
        updated = AgentProfile(
            agent_id=profile.agent_id,
            name="PlannerV2",
            role=AgentRole.PLANNER,
            capabilities=[AgentCapability(name="advanced_planning")],
        )
        self.registry.update(updated)
        fetched = self.registry.get(profile.agent_id)
        assert fetched.name == "PlannerV2"

    def test_get_by_role(self):
        planner = AgentProfile(name="P1", role=AgentRole.PLANNER)
        researcher = AgentProfile(name="R1", role=AgentRole.RESEARCHER)
        planner2 = AgentProfile(name="P2", role=AgentRole.PLANNER)
        self.registry.register(planner)
        self.registry.register(researcher)
        self.registry.register(planner2)
        planners = self.registry.get_by_role(AgentRole.PLANNER)
        assert len(planners) == 2

    def test_get_by_capability(self):
        researcher = AgentProfile(
            name="R1",
            role=AgentRole.RESEARCHER,
            capabilities=[AgentCapability(name="web_search")],
        )
        planner = AgentProfile(
            name="P1",
            role=AgentRole.PLANNER,
            capabilities=[AgentCapability(name="task_decomposition")],
        )
        self.registry.register(researcher)
        self.registry.register(planner)
        searchers = self.registry.get_by_capability("web_search")
        assert len(searchers) == 1
        assert searchers[0].name == "R1"

    def test_find_capable_agents(self):
        researcher = AgentProfile(
            name="R1",
            role=AgentRole.RESEARCHER,
            capabilities=[
                AgentCapability(name="web_search"),
                AgentCapability(name="data_extraction"),
            ],
        )
        planner = AgentProfile(
            name="P1",
            role=AgentRole.PLANNER,
            capabilities=[AgentCapability(name="task_decomposition")],
        )
        self.registry.register(researcher)
        self.registry.register(planner)
        capable = self.registry.find_capable_agents(["web_search", "data_extraction"])
        assert len(capable) == 1
        assert capable[0].name == "R1"

    def test_find_capable_agents_auto_assignable_filter(self):
        researcher = AgentProfile(
            name="R1",
            role=AgentRole.RESEARCHER,
            capabilities=[AgentCapability(name="web_search")],
            auto_assignable=False,
        )
        self.registry.register(researcher)
        capable = self.registry.find_capable_agents(["web_search"], auto_assignable_only=True)
        assert len(capable) == 0
        capable_all = self.registry.find_capable_agents(["web_search"], auto_assignable_only=False)
        assert len(capable_all) == 1

    def test_list_all(self):
        for i in range(3):
            self.registry.register(AgentProfile(name=f"A{i}", role=AgentRole.EXECUTOR))
        assert len(self.registry.list_all()) == 3

    def test_clear(self):
        self.registry.register(AgentProfile(name="A1", role=AgentRole.EXECUTOR))
        self.registry.clear()
        assert self.registry.count() == 0


# ── TeamRegistry ──────────────────────────────────────────────────────────────

class TestTeamRegistry:

    def setup_method(self):
        self.registry = TeamRegistry()

    def test_register_team(self):
        team = AgentTeam(name="ResearchCrew", process=TeamProcess.SEQUENTIAL)
        self.registry.register(team)
        assert len(self.registry.list_all()) == 1

    def test_register_duplicate_raises_error(self):
        team = AgentTeam(name="ResearchCrew", process=TeamProcess.SEQUENTIAL)
        self.registry.register(team)
        with pytest.raises(ComponentRegistrationError):
            self.registry.register(team)

    def test_get_team(self):
        team = AgentTeam(name="ResearchCrew", process=TeamProcess.SEQUENTIAL)
        self.registry.register(team)
        fetched = self.registry.get(team.team_id)
        assert fetched.name == "ResearchCrew"

    def test_get_nonexistent_team_raises_error(self):
        with pytest.raises(TeamNotFoundError):
            self.registry.get("nonexistent-id")

    def test_unregister_team(self):
        team = AgentTeam(name="ResearchCrew")
        self.registry.register(team)
        self.registry.unregister(team.team_id)
        assert len(self.registry.list_all()) == 0

    def test_update_team(self):
        team = AgentTeam(name="ResearchCrew", process=TeamProcess.SEQUENTIAL)
        self.registry.register(team)
        updated = AgentTeam(
            team_id=team.team_id,
            name="ResearchCrewV2",
            process=TeamProcess.HIERARCHICAL,
        )
        self.registry.update(updated)
        fetched = self.registry.get(team.team_id)
        assert fetched.name == "ResearchCrewV2"

    def test_list_all(self):
        for i in range(2):
            self.registry.register(AgentTeam(name=f"Crew{i}"))
        assert len(self.registry.list_all()) == 2

    def test_clear(self):
        self.registry.register(AgentTeam(name="Crew1"))
        self.registry.clear()
        assert len(self.registry.list_all()) == 0