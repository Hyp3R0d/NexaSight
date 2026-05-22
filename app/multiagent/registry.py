"""
app/multiagent/registry.py
==========================
AgentRegistry / TeamRegistry — 全局单例注册表。

职责：
- AgentRegistry: 注册、查找、列举 AgentProfile
- TeamRegistry:  注册、查找、列举 AgentTeam

设计：
- 单例通过模块级函数 get_agent_registry() / get_team_registry() 获取
- 不可变性保护：registered 后不允许静默覆盖（需 force=True）
- 线程安全：使用简单 dict（单进程场景足够；分布式时替换为 Redis 适配层）
"""
from __future__ import annotations

import logging
import threading
from typing import Dict, List, Optional

from app.core.exceptions import ComponentRegistrationError, TeamCompositionError
from app.multiagent.schemas import AgentProfile, AgentRole, AgentTeam

logger = logging.getLogger(__name__)

_lock = threading.Lock()


class AgentRegistry:
    """Thread-safe registry for AgentProfile instances."""

    def __init__(self) -> None:
        self._profiles: Dict[str, AgentProfile] = {}

    def register(self, profile: AgentProfile, force: bool = False) -> None:
        """
        Register an agent profile.
        Raises ComponentRegistrationError if already registered (unless force=True).
        """
        with _lock:
            if profile.agent_id in self._profiles and not force:
                raise ComponentRegistrationError(
                    f"Agent '{profile.agent_id}' (name='{profile.name}') is already registered. "
                    f"Use force=True to overwrite."
                )
            self._profiles[profile.agent_id] = profile
            logger.info(f"AgentRegistry: registered agent '{profile.name}' (id={profile.agent_id})")

    def get(self, agent_id: str) -> AgentProfile:
        """Get a profile by agent_id. Raises KeyError if not found."""
        try:
            return self._profiles[agent_id]
        except KeyError:
            raise KeyError(f"Agent '{agent_id}' not found in registry.")

    def find_by_role(self, role: AgentRole) -> List[AgentProfile]:
        """Return all profiles with the given role."""
        return [p for p in self._profiles.values() if p.role == role]

    def find_by_capability(self, capability_name: str) -> List[AgentProfile]:
        """Return all profiles that have the given capability."""
        return [p for p in self._profiles.values() if p.has_capability(capability_name)]

    def list_all(self) -> List[AgentProfile]:
        return list(self._profiles.values())

    def unregister(self, agent_id: str) -> None:
        with _lock:
            self._profiles.pop(agent_id, None)
            logger.info(f"AgentRegistry: unregistered agent '{agent_id}'")

    def clear(self) -> None:
        """Clear all registrations (useful in tests)."""
        with _lock:
            self._profiles.clear()

    def __len__(self) -> int:
        return len(self._profiles)

    def __contains__(self, agent_id: str) -> bool:
        return agent_id in self._profiles


class TeamRegistry:
    """Thread-safe registry for AgentTeam instances."""

    def __init__(self) -> None:
        self._teams: Dict[str, AgentTeam] = {}

    def register(self, team: AgentTeam, force: bool = False) -> None:
        """
        Register a team. Validates that coordinator_id is in member_ids
        for HIERARCHICAL teams.
        """
        # Basic structural validation
        if team.process.value == "hierarchical" and not team.coordinator_id:
            raise TeamCompositionError(
                f"Team '{team.name}' has HIERARCHICAL process but no coordinator_id."
            )
        if team.coordinator_id and team.coordinator_id not in team.member_ids:
            raise TeamCompositionError(
                f"Team '{team.name}' coordinator_id '{team.coordinator_id}' "
                f"is not in member_ids."
            )

        with _lock:
            if team.team_id in self._teams and not force:
                raise ComponentRegistrationError(
                    f"Team '{team.team_id}' (name='{team.name}') is already registered."
                )
            self._teams[team.team_id] = team
            logger.info(f"TeamRegistry: registered team '{team.name}' (id={team.team_id})")

    def get(self, team_id: str) -> AgentTeam:
        try:
            return self._teams[team_id]
        except KeyError:
            raise KeyError(f"Team '{team_id}' not found in registry.")

    def find_by_name(self, name: str) -> Optional[AgentTeam]:
        for team in self._teams.values():
            if team.name == name:
                return team
        return None

    def list_all(self) -> List[AgentTeam]:
        return list(self._teams.values())

    def unregister(self, team_id: str) -> None:
        with _lock:
            self._teams.pop(team_id, None)

    def clear(self) -> None:
        with _lock:
            self._teams.clear()

    def __len__(self) -> int:
        return len(self._teams)

    def __contains__(self, team_id: str) -> bool:
        return team_id in self._teams


# ─── Module-level singletons ──────────────────────────────────────────────────

_agent_registry: Optional[AgentRegistry] = None
_team_registry: Optional[TeamRegistry] = None


def get_agent_registry() -> AgentRegistry:
    """Return the global AgentRegistry singleton."""
    global _agent_registry
    if _agent_registry is None:
        _agent_registry = AgentRegistry()
    return _agent_registry


def get_team_registry() -> TeamRegistry:
    """Return the global TeamRegistry singleton."""
    global _team_registry
    if _team_registry is None:
        _team_registry = TeamRegistry()
    return _team_registry
