from abc import ABC, abstractmethod
from typing import Any, Dict
from pydantic import BaseModel, Field
from app.core.schemas import ToolResult, ErrorInfo

class BaseTool(ABC, BaseModel):
    """
    Abstract Protocol defining standard constraints for agent execution tools.
    """
    name: str = Field(..., description="Unique name mapping for ToolRegistry")
    description: str = Field(..., description="Prompt-ready description exposing API purpose")
    is_high_risk: bool = Field(default=False, description="Flag for sensitive operations req human approval")
    is_idempotent: bool = Field(default=True, description="Safety flag denoting replayability")
    timeout_seconds: int = Field(default=30)
    
    @abstractmethod
    def run(self, **kwargs) -> ToolResult:
        """
        Target operation endpoint. Must catch local exceptions and strictly 
        build valid ToolResult or recoverable ErrorInfo instances.
        """
        pass
        
    def require_human_intervention(self, context_msg: str) -> bool:
        """Stub handler for extension point: prompt user directly for override if risky."""
        # For an industrial agent, this would connect to the notification event queue.
        return True
