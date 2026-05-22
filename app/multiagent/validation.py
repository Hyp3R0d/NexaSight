"""
app/multiagent/validation.py
============================
统一 schema 校验层：
- validate_agent_profile：AgentProfile 创建前的完整性校验
- validate_task_assignment：任务与 Agent 能力匹配校验
- validate_handoff_request：Handoff 请求合法性校验
- validate_team_composition：Team 成员组成校验

所有校验函数返回校验结果，不抛异常（异常由调用方决定是否抛出）。
"""
from __future__ import annotations

import logging
from typing import List, Optional, Tuple

from app.core.exceptions import (
    CapabilityMismatchError,
    HandoffError,
    TaskAssignmentError,
)
from app.multiagent.schemas import (
    AgentProfile,
    AgentRole,
    AgentTask,
    AgentTeam,
    HandoffRequest,
    HandoffTrigger,
    TaskStatus,
)

logger = logging.getLogger(__name__)


ValidationResult = Tuple[bool, Optional[str]]


def validate_agent_profile(profile: AgentProfile) -> ValidationResult:
    if not profile.name:
        return (False, "AgentProfile.name is required")
    if profile.role == AgentRole.CUSTOM and not profile.custom_role:
        return (False, "AgentProfile.custom_role must be set when role=CUSTOM")
    for cap in profile.capabilities:
        if not cap.name:
            return (False, f"AgentCapability.name is required (agent={profile.name})")
    return (True, None)


def validate_task_assignment(
    task: AgentTask,
    candidate_profiles: List[AgentProfile],
) -> ValidationResult:
    if not candidate_profiles:
        return (False, f"No candidate agents available for task '{task.task_id}'")

    qualified = [
        a for a in candidate_profiles
        if all(a.has_capability(cap) for cap in task.required_capabilities)
        and a.auto_assignable
    ]

    if not qualified:
        return (
            False,
            f"No agent satisfies all required capabilities for task '{task.title}': "
            f"{task.required_capabilities}. Available agents: "
            f"{[a.name for a in candidate_profiles]}",
        )

    if task.status == TaskStatus.IN_PROGRESS and not task.assigned_agent_id:
        return (False, f"IN_PROGRESS task '{task.task_id}' must have assigned_agent_id")

    return (True, None)


def validate_handoff_request(
    request: HandoffRequest,
    from_profile: AgentProfile,
) -> ValidationResult:
    if not request.target_role and not request.target_agent_id:
        return (False, "HandoffRequest must specify target_role or target_agent_id")

    if request.target_role and request.target_role not in from_profile.can_handoff_to:
        if from_profile.can_handoff_to:
            return (
                False,
                f"Agent '{from_profile.name}' (role={from_profile.role}) "
                f"is not permitted to handoff to role={request.target_role}. "
                f"Allowed handoff targets: {from_profile.can_handoff_to}",
            )

    if request.trigger == HandoffTrigger.HUMAN_REQUIRED:
        if not any(
            c.requires_human_approval for c in from_profile.capabilities
        ) and from_profile.role != AgentRole.HUMAN:
            return (
                False,
                f"Handoff trigger HUMAN_REQUIRED from agent '{from_profile.name}' "
                f"is invalid: agent has no human-approval-required capabilities "
                f"and is not a HUMAN role.",
            )

    return (True, None)


def validate_team_composition(
    team: AgentTeam,
    registered_profiles: List[AgentProfile],
) -> ValidationResult:
    registered_ids = {p.agent_id for p in registered_profiles}
    missing = [mid for mid in team.member_ids if mid not in registered_ids]
    if missing:
        return (
            False,
            f"Team '{team.name}' has unregistered members: {missing}. "
            f"Register all members before initializing.",
        )

    if team.process in ("sequential", "hierarchical") and not team.member_ids:
        return (False, f"Team '{team.name}' with process={team.process} must have members")

    if team.process == "hierarchical" and not team.coordinator_id:
        return (
            False,
            f"Team '{team.name}' with HIERARCHICAL process must have a coordinator_id",
        )

    if team.coordinator_id and team.coordinator_id not in team.member_ids:
        return (
            False,
            f"Team '{team.name}' coordinator_id '{team.coordinator_id}' "
            f"is not in member_ids list",
        )

    return (True, None)


def validate_task_dependencies(tasks: List[AgentTask]) -> ValidationResult:
    task_ids = {t.task_id for t in tasks}
    for task in tasks:
        for dep_id in task.depends_on:
            if dep_id not in task_ids:
                return (
                    False,
                    f"Task '{task.task_id}' depends on '{dep_id}' which does not exist "
                    f"in the task list",
                )

    for task in tasks:
        if task.task_id in task.depends_on:
            return (
                False,
                f"Task '{task.task_id}' has a circular self-dependency",
            )

    return (True, None)