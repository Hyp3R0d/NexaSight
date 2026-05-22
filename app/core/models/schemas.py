from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class ModelRequest(BaseModel):
    """Input structure for model generation."""
    system_prompt: Optional[str] = None
    messages: List[Dict[str, Any]] = Field(..., description="OpenAI-compatible messages format")
    temperature: float = 0.7
    max_tokens: int = 2000
    timeout: int = 60

class ModelResponse(BaseModel):
    """Standardized output structure for model output."""
    content: str
    raw_response: Dict[str, Any]
    usage: Dict[str, Any] = Field(default_factory=dict)
