"""
app/tools/schemas.py
====================
Unified tool abstractions for Local, MCP, and Qwen-Agent tools.
"""
from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel, Field

class ToolSpec(BaseModel):
    """Unified specification for any tool (Local/MCP/Qwen)."""
    name: str = Field(..., description="Tool name")
    description: str = Field(..., description="Tool description")
    parameters: Dict[str, Any] = Field(
        default_factory=dict, 
        description="JSON Schema of parameters"
    )
    source: str = Field(..., description="Origin: 'local', 'mcp', 'qwen'")
    requires_approval: bool = Field(default=False, description="If True, requires HITL")
    metadata: Dict[str, Any] = Field(default_factory=dict)

class ToolExecutionResult(BaseModel):
    """Unified execution result."""
    success: bool
    output: Any
    error: Optional[str] = None
    execution_time_ms: Optional[int] = None

class MCPServerConfig(BaseModel):
    """Configuration for an MCP server connection."""
    name: str
    command: str
    args: List[str] = Field(default_factory=list)
    env: Dict[str, str] = Field(default_factory=dict)
    whitelist_tools: List[str] = Field(
        default_factory=lambda: ["*"], 
        description="List of allowed tool names, or ['*'] for all"
    )
    disabled: bool = Field(default=False)
