"""
app/multiagent — NexaCrew Multi-Agent Runtime
==============================================
Core abstractions for Role / Agent / Team / Task / Handoff / Arbitration.

This package establishes the "Crew-like" multi-agent foundation
that Co-Sight owns and maintains independently.
"""
from app.multiagent.schemas import (
    AgentRole,
    AgentCapability,
    AgentProfile,
    AgentState,
    AgentStatus,
    AgentTask,
    TaskStatus,
    AgentTeam,
    NexaCrew as NexaCrewSchema,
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
from app.multiagent.protocol import (
    HandoffPolicy,
    DefaultHandoffPolicy,
    TaskAssignmentPolicy,
    DefaultTaskAssignmentPolicy,
    ArbitrationPolicy,
    MajorityVoteArbitration,
    CoordinatorDecisionsArbitration,
    ArbitrationPolicyFactory,
    HumanInTheLoopGate,
    HumanApprovalHook,
    default_human_gate,
)
from app.multiagent.registry import (
    AgentRegistry,
    TeamRegistry,
    get_agent_registry,
    get_team_registry,
)
from app.multiagent.team import NexaCrew

__all__ = [
    "AgentRole", "AgentCapability", "AgentProfile", "AgentState", "AgentStatus",
    "AgentTask", "TaskStatus", "AgentTeam", "NexaCrewSchema", "TeamProcess",
    "TeamState", "HandoffRequest", "HandoffResult", "HandoffTrigger",
    "ArbitrationRequest", "ArbitrationResult", "ArbitrationStrategy",
    "ConflictingResult", "ModalityType",
    "HandoffPolicy", "DefaultHandoffPolicy",
    "TaskAssignmentPolicy", "DefaultTaskAssignmentPolicy",
    "ArbitrationPolicy", "MajorityVoteArbitration",
    "CoordinatorDecisionsArbitration", "ArbitrationPolicyFactory",
    "HumanInTheLoopGate", "HumanApprovalHook", "default_human_gate",
    "AgentRegistry", "TeamRegistry",
    "get_agent_registry", "get_team_registry",
    "NexaCrew",
]