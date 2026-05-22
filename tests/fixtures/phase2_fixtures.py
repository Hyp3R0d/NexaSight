"""
Shared fixtures for Phase 2 tests.
All external calls (LLM, VLM, MCP, Tools) are mocked here.
Real network calls are strictly prohibited in unit tests.
"""
from unittest.mock import MagicMock, patch
import pytest


# ── Model Provider Mocks ───────────────────────────────────────────────────────

@pytest.fixture
def mock_dashscope_provider():
    """Mock DashScopeProvider — no real network calls."""
    provider = MagicMock()
    provider.generate_text.return_value = MagicMock(
        content="Mock text response",
        raw_response={"model": "mock"},
        usage={"input_tokens": 10, "output_tokens": 20}
    )
    provider.understand_image.return_value = MagicMock(
        content="Mock image description",
        raw_response={"model": "mock"},
        usage={}
    )
    provider.understand_audio.return_value = MagicMock(
        content="Mock audio transcript",
        raw_response={"model": "mock"},
        usage={}
    )
    provider.understand_video.return_value = MagicMock(
        content="Mock video summary",
        raw_response={"model": "mock"},
        usage={}
    )
    return provider


@pytest.fixture
def mock_llm():
    """Generic LLM mock — returns predictable structured output."""
    llm = MagicMock()
    llm.invoke.return_value = MagicMock(content="Mock LLM output")
    llm.__or__ = lambda self, other: other  # Support LCEL pipe operator
    return llm


# ── Agent / Team Mocks ────────────────────────────────────────────────────────

@pytest.fixture
def sample_agent_request():
    """Minimal valid AgentRequest for smoke tests."""
    from app.core.schemas import AgentRequest
    return AgentRequest(
        request_id="test-req-001",
        task_description="Analyze the following image and summarize"
    )


@pytest.fixture
def sample_task_state(sample_agent_request):
    """Minimal TaskState with one pending step."""
    from app.core.schemas import TaskState, TaskPlan, PlanStep
    plan = TaskPlan(
        plan_id="plan-001",
        objective="Test objective",
        steps=[
            PlanStep(step_id="step_1", description="Step one", status="pending")
        ]
    )
    return TaskState(plan_id="plan-001", plan=plan)


# ── Tool / MCP Mocks ──────────────────────────────────────────────────────────

@pytest.fixture  
def mock_tool():
    """Mock tool with predictable output."""
    tool = MagicMock()
    tool.name = "mock_tool"
    tool.execute.return_value = {"result": "mock tool output", "success": True}
    return tool


@pytest.fixture
def mock_mcp_client():
    """Mock MCP client — simulates tool discovery and execution."""
    client = MagicMock()
    client.list_tools.return_value = [
        {"name": "web_search", "description": "Search the web"},
        {"name": "code_exec", "description": "Execute Python code"},
    ]
    client.call_tool.return_value = {"result": "mock mcp result"}
    return client
