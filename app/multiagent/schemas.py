"""
app/multiagent/schemas.py
=========================
Multi-Agent 核心数据结构定义。

包含：
- AgentRole / AgentCapability / AgentProfile / AgentState
- AgentTask / TaskStatus
- AgentTeam / NexaCrew (schema) / TeamProcess / TeamState
- HandoffRequest / HandoffResult / HandoffTrigger
- ArbitrationRequest / ArbitrationResult / ArbitrationStrategy / ConflictingResult
- ModalityType
"""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, model_validator


# ─── Enums ────────────────────────────────────────────────────────────────────

class ModalityType(str, Enum):
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    DOCUMENT = "document"
    CODE = "code"
    ANY = "any"


class AgentRole(str, Enum):
    PLANNER = "planner"
    RESEARCHER = "researcher"
    EXECUTOR = "executor"
    CRITIC = "critic"
    WRITER = "writer"
    COORDINATOR = "coordinator"
    HUMAN = "human"
    CUSTOM = "custom"


class AgentStatus(str, Enum):
    IDLE = "idle"
    BUSY = "busy"
    WAITING_HANDOFF = "waiting_handoff"
    WAITING_HUMAN = "waiting_human"
    FAILED = "failed"
    COMPLETED = "completed"


class TaskStatus(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    WAITING_DEPENDENCY = "waiting_dependency"
    WAITING_HUMAN = "waiting_human"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TeamProcess(str, Enum):
    SEQUENTIAL = "sequential"          # A → B → C
    HIERARCHICAL = "hierarchical"      # Coordinator dispatches
    ROUTER = "router"                  # LLM/Rule picks which agent
    PARALLEL = "parallel"              # All agents run concurrently
    HYBRID = "hybrid"                  # Mixed strategy


class HandoffTrigger(str, Enum):
    TASK_COMPLETED = "task_completed"
    CAPABILITY_MISMATCH = "capability_mismatch"
    CONFIDENCE_LOW = "confidence_low"
    HUMAN_REQUIRED = "human_required"
    EXPLICIT_REQUEST = "explicit_request"
    ERROR_RECOVERY = "error_recovery"


class ArbitrationStrategy(str, Enum):
    MAJORITY_VOTE = "majority_vote"
    COORDINATOR_DECIDES = "coordinator_decides"
    CONFIDENCE_WEIGHTED = "confidence_weighted"
    HUMAN_DECIDES = "human_decides"


# ─── Capability & Profile ─────────────────────────────────────────────────────

class AgentCapability(BaseModel):
    """Describes a single skill/modality an agent possesses."""
    name: str = Field(..., description="Capability identifier, e.g. 'vision_qa', 'web_search'")
    description: str = Field(default="")
    supported_modalities: List[ModalityType] = Field(default_factory=list)
    requires_human_approval: bool = Field(
        default=False,
        description="If True, activating this capability triggers a HITL gate"
    )
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AgentProfile(BaseModel):
    """Static identity + capability declaration for an agent."""
    agent_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    role: AgentRole
    custom_role: Optional[str] = Field(
        default=None,
        description="Used when role=CUSTOM"
    )
    description: str = Field(default="")
    capabilities: List[AgentCapability] = Field(default_factory=list)
    can_handoff_to: List[AgentRole] = Field(
        default_factory=list,
        description="Roles this agent is allowed to handoff to"
    )
    auto_assignable: bool = Field(
        default=True,
        description="If False, must be explicitly named in task assignment"
    )
    max_concurrent_tasks: int = Field(default=1, ge=1)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def has_capability(self, capability_name: str) -> bool:
        return any(c.name == capability_name for c in self.capabilities)

    def supports_modality(self, modality: ModalityType) -> bool:
        return any(
            modality in cap.supported_modalities or ModalityType.ANY in cap.supported_modalities
            for cap in self.capabilities
        )


class AgentState(BaseModel):
    """Mutable runtime state of a single agent instance."""
    agent_id: str
    status: AgentStatus = Field(default=AgentStatus.IDLE)
    current_task_id: Optional[str] = None
    completed_task_ids: List[str] = Field(default_factory=list)
    failed_task_ids: List[str] = Field(default_factory=list)
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Temporary working context for current task"
    )
    error_count: int = Field(default=0)
    trace_id: Optional[str] = None


# ─── Task ─────────────────────────────────────────────────────────────────────

class AgentTask(BaseModel):
    """A unit of work that can be assigned to an agent."""
    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    required_capabilities: List[str] = Field(default_factory=list)
    preferred_role: Optional[AgentRole] = None
    assigned_agent_id: Optional[str] = None
    depends_on: List[str] = Field(
        default_factory=list,
        description="task_ids this task must wait for"
    )
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    priority: int = Field(default=5, ge=1, le=10)
    input_data: Dict[str, Any] = Field(default_factory=dict)
    output_data: Optional[Dict[str, Any]] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    max_retries: int = Field(default=2, ge=0)
    retry_count: int = Field(default=0, ge=0)
    requires_human_approval: bool = Field(default=False)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_retry_limit(self) -> "AgentTask":
        if self.retry_count > self.max_retries:
            raise ValueError(
                f"retry_count ({self.retry_count}) exceeds max_retries ({self.max_retries})"
            )
        return self


# ─── Team / Crew ──────────────────────────────────────────────────────────────

class AgentTeam(BaseModel):
    """Schema-level team definition (static configuration)."""
    team_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str = Field(default="")
    member_ids: List[str] = Field(default_factory=list)
    coordinator_id: Optional[str] = Field(
        default=None,
        description="Required for HIERARCHICAL process"
    )
    process: TeamProcess = Field(default=TeamProcess.SEQUENTIAL)
    arbitration_strategy: ArbitrationStrategy = Field(
        default=ArbitrationStrategy.COORDINATOR_DECIDES
    )
    max_rounds: int = Field(
        default=10, ge=1,
        description="Max collaboration rounds before forced termination"
    )
    allow_parallel: bool = Field(default=False)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class NexaCrew(BaseModel):
    """
    Full crew definition: team config + task list.
    This is the schema companion to the NexaCrew runtime class in team.py.
    """
    crew_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    team: AgentTeam
    tasks: List[AgentTask] = Field(default_factory=list)
    global_context: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class TeamState(BaseModel):
    """Mutable runtime state for a team collaboration session."""
    team_id: str
    crew_id: Optional[str] = None
    agent_states: Dict[str, AgentState] = Field(default_factory=dict)
    task_results: Dict[str, Any] = Field(
        default_factory=dict,
        description="task_id -> result output"
    )
    round_count: int = Field(default=0)
    final_output: Optional[Any] = None
    status: str = Field(default="running")
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    trace_id: Optional[str] = None
    state_version: int = Field(default=0)

    def increment_version(self) -> None:
        self.state_version += 1
        self.round_count += 1


# ─── Handoff ──────────────────────────────────────────────────────────────────

class HandoffRequest(BaseModel):
    """Request from one agent to transfer control/task to another."""
    handoff_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    from_agent_id: str
    target_agent_id: Optional[str] = None
    target_role: Optional[AgentRole] = None
    task_id: str
    trigger: HandoffTrigger
    reason: str = Field(default="")
    context_snapshot: Dict[str, Any] = Field(
        default_factory=dict,
        description="Context to pass to receiving agent"
    )
    requires_human_confirmation: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    @model_validator(mode="after")
    def require_target(self) -> "HandoffRequest":
        if not self.target_agent_id and not self.target_role:
            raise ValueError("HandoffRequest must specify target_agent_id or target_role")
        return self


class HandoffResult(BaseModel):
    """Outcome of a handoff request."""
    handoff_id: str
    accepted: bool
    receiving_agent_id: Optional[str] = None
    rejection_reason: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ─── Arbitration ──────────────────────────────────────────────────────────────

class ConflictingResult(BaseModel):
    """A single agent's result in a disputed output set."""
    agent_id: str
    result: Any
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    reasoning: Optional[str] = None


class ArbitrationRequest(BaseModel):
    """Request arbitration when multiple agents produce conflicting results."""
    arbitration_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    task_id: str
    strategy: ArbitrationStrategy = Field(default=ArbitrationStrategy.COORDINATOR_DECIDES)
    conflicting_results: List[ConflictingResult] = Field(default_factory=list)
    coordinator_agent_id: Optional[str] = None
    context: Dict[str, Any] = Field(default_factory=dict)


class ArbitrationResult(BaseModel):
    """Result from arbitration process."""
    arbitration_id: str
    winning_agent_id: Optional[str] = None
    final_result: Any
    strategy_used: ArbitrationStrategy
    reasoning: str = Field(default="")
    requires_human_review: bool = Field(default=False)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
