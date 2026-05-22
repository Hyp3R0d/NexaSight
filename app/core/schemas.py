from typing import Any, Dict, List, Optional, Union
import uuid
from pydantic import BaseModel, Field
from datetime import datetime

class ErrorInfo(BaseModel):
    """Captures standardized failure traces."""
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    stack_trace: Optional[str] = None

class MultimodalFragment(BaseModel):
    """Handles multimodal data mapping."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    modality: str = Field(..., description="e.g., 'text', 'image', 'audio', 'video'")
    source: str = Field(default="unknown")
    content: Union[str, bytes] = Field(..., description="The content or URL")
    metadata: Dict[str, Any] = Field(default_factory=dict)
    confidence: Optional[float] = None
    traceable_reference: Optional[str] = None

class UnifiedContext(BaseModel):
    """A collection of multimodal fragments representing a single atomic input context."""
    fragments: List[MultimodalFragment] = Field(default_factory=list)

class ToolCall(BaseModel):
    """Call definition for a specific tool."""
    tool_name: str
    arguments: Dict[str, Any]

class ToolResult(BaseModel):
    """Standardized tool result structure."""
    tool_name: str
    success: bool
    output: Any
    error: Optional[ErrorInfo] = None

class PlanStep(BaseModel):
    """Typed representation of a single atomic task step."""
    step_id: str
    description: str
    dependencies: List[str] = Field(default_factory=list)
    tool_calls: Optional[List[ToolCall]] = None
    status: str = Field(default="pending")

class TaskPlan(BaseModel):
    """Typed representation of a full task plan."""
    plan_id: str
    objective: str
    steps: List[PlanStep] = Field(default_factory=list)

class ExecutionResult(BaseModel):
    """Result of an execution node."""
    status: str
    result_data: Any
    error: Optional[ErrorInfo] = None

class TaskState(BaseModel):
    """Persistent tracking tracking across steps."""
    plan_id: str
    plan: Optional[TaskPlan] = None
    current_step_id: Optional[str] = None
    global_context: Dict[str, Any] = Field(default_factory=dict)
    completed_steps_results: Dict[str, ExecutionResult] = Field(default_factory=dict)

class Checkpoint(BaseModel):
    """Saved state of task state for resumed execution."""
    checkpoint_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    state: TaskState

class MemoryRecord(BaseModel):
    """Abstract storage structure for context memory."""
    record_id: str
    content: UnifiedContext
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    tags: List[str] = Field(default_factory=list)

class AgentRequest(BaseModel):
    """Unified external IO definition for inputs."""
    request_id: str
    task_description: str
    context: Optional[UnifiedContext] = None

class AgentResponse(BaseModel):
    """Unified external IO definition for outputs."""
    request_id: str
    success: bool
    final_answer: Any
    error: Optional[ErrorInfo] = None
