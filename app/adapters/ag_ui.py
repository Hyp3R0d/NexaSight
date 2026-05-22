"""AG-UI Adapter: SSE event stream for Agent-UI protocol.

Provides an SSE (Server-Sent Events) endpoint for real-time streaming
of agent events to frontend applications (React, Vue, etc.).

Events:
- thinking: Agent is processing/planning
- tool_call: Agent is calling a tool
- tool_result: Tool call completed
- step_complete: A plan step completed
- final_answer: Final response ready
- error: Error occurred
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any, AsyncGenerator, Optional

logger = logging.getLogger(__name__)


class AGUIEvent:
    """Standard AG-UI event."""

    def __init__(self, event_type: str, data: dict[str, Any],
                 run_id: Optional[str] = None):
        self.event_type = event_type
        self.data = data
        self.run_id = run_id or str(uuid.uuid4())
        self.timestamp = time.time()

    def to_sse(self) -> str:
        """Format as SSE message."""
        return (
            f"event: {self.event_type}\n"
            f"id: {self.run_id}\n"
            f"data: {json.dumps(self.data, ensure_ascii=False)}\n\n"
        )

    @classmethod
    def thinking(cls, run_id: str, message: str) -> "AGUIEvent":
        return cls("thinking", {"message": message}, run_id)

    @classmethod
    def tool_call(cls, run_id: str, tool_name: str, args: dict) -> "AGUIEvent":
        return cls("tool_call", {"tool": tool_name, "args": args}, run_id)

    @classmethod
    def tool_result(cls, run_id: str, tool_name: str, result: str) -> "AGUIEvent":
        return cls("tool_result", {"tool": tool_name, "result": result}, run_id)

    @classmethod
    def step_complete(cls, run_id: str, step_id: str, result: str) -> "AGUIEvent":
        return cls("step_complete", {"step_id": step_id, "result": result}, run_id)

    @classmethod
    def final_answer(cls, run_id: str, answer: str) -> "AGUIEvent":
        return cls("final_answer", {"answer": answer}, run_id)

    @classmethod
    def error(cls, run_id: str, error: str) -> "AGUIEvent":
        return cls("error", {"error": error}, run_id)


class AGUIAdapter:
    """Adapter that wraps an agent execution with AG-UI event streaming.

    Usage with FastAPI:
        from fastapi import FastAPI
        from fastapi.responses import StreamingResponse

        app = FastAPI()
        adapter = AGUIAdapter(engine)

        @app.post("/agent/run")
        async def run_agent(request: AgentRequest):
            return StreamingResponse(
                adapter.stream(request),
                media_type="text/event-stream"
            )
    """

    def __init__(self, engine):
        """
        Args:
            engine: Agent engine with an execute(task, request_id) method.
        """
        self.engine = engine

    async def stream(self, task: str, request_id: Optional[str] = None) -> AsyncGenerator[str, None]:
        """Stream agent events as SSE."""
        run_id = request_id or str(uuid.uuid4())

        # Send initial thinking event
        yield AGUIEvent.thinking(run_id, "Starting task planning...").to_sse()

        try:
            # Execute through the engine
            if hasattr(self.engine, 'execute'):
                result = self.engine.execute(task, request_id=run_id)
            else:
                result = self.engine(task, run_id)

            # Send final answer
            answer = self._extract_answer(result)
            yield AGUIEvent.final_answer(run_id, answer).to_sse()

        except Exception as e:
            logger.error(f"AGUI execution error: {e}")
            yield AGUIEvent.error(run_id, str(e)).to_sse()

        yield AGUIEvent("done", {"run_id": run_id}, run_id).to_sse()

    @staticmethod
    def _extract_answer(result) -> str:
        """Extract the final answer from various result types."""
        if isinstance(result, str):
            return result
        if hasattr(result, 'final_answer'):
            return result.final_answer or ""
        if isinstance(result, dict):
            return result.get("answer", result.get("final_answer", str(result)))
        return str(result)
