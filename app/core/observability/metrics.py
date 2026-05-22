"""
app/core/observability/metrics.py
=================================
DevLLMOps Metrics Tracker.

Tracks latency, cost (tokens), success rate, and metadata versions
across the multi-agent system.
"""
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

class MetricEvent(BaseModel):
    trace_id: str
    run_id: str
    agent_id: Optional[str] = None
    task_id: Optional[str] = None
    event_type: str = Field(..., description="e.g., 'llm_call', 'tool_call', 'agent_step'")
    latency_ms: int = Field(default=0)
    tokens_prompt: int = Field(default=0)
    tokens_completion: int = Field(default=0)
    success: bool = Field(default=True)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class UsageTracker:
    """
    In-memory DevLLMOps metrics accumulator.
    In production, this would flush to Prometheus, Datadog, or LangSmith.
    """
    def __init__(self):
        self.events: List[MetricEvent] = []
        
    def record_event(self, event: MetricEvent) -> None:
        self.events.append(event)
        # Log structured JSON-like representation for log shippers
        logger.info(
            f"[Metric] trace_id={event.trace_id} event={event.event_type} "
            f"success={event.success} latency={event.latency_ms}ms "
            f"tokens={event.tokens_prompt + event.tokens_completion}"
        )

    def get_session_summary(self, trace_id: str) -> Dict[str, Any]:
        """Aggregate metrics for a specific trace."""
        session_events = [e for e in self.events if e.trace_id == trace_id]
        if not session_events:
            return {}
            
        total_latency = sum(e.latency_ms for e in session_events)
        total_prompt_tokens = sum(e.tokens_prompt for e in session_events)
        total_comp_tokens = sum(e.tokens_completion for e in session_events)
        successes = sum(1 for e in session_events if e.success)
        
        return {
            "trace_id": trace_id,
            "total_events": len(session_events),
            "total_latency_ms": total_latency,
            "total_tokens": total_prompt_tokens + total_comp_tokens,
            "success_rate": successes / len(session_events) if session_events else 0.0
        }

# Global tracker for simple mocking and local observability
global_tracker = UsageTracker()
