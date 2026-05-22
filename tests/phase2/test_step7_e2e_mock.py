"""
Tests for Step 7: End-to-End Mock Integration and DevLLMOps
===========================================================
"""
import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.core.schemas import AgentRequest
from app.core.observability.metrics import global_tracker, MetricEvent
from app.core.observability.replay import GraphReplayManager
from app.orchestration.graph import compile_agent_graph

# We will test the full integrated path: 
# Router -> Team Dispatcher -> Subagent Executor -> Synthesis
# We will use the agent_graph we built in Step 3.

@pytest.fixture
def agent_graph():
    # We use a memory saver for replay capability
    return compile_agent_graph(checkpointer=MemorySaver())

@pytest.fixture
def replay_manager(agent_graph):
    return GraphReplayManager(agent_graph)

def test_e2e_happy_path(agent_graph):
    """Test a full successful path and trace tracking."""
    req = AgentRequest(request_id="e2e-001", task_description="Full integration test")
    
    config = {"configurable": {"thread_id": "thread-e2e-1"}}
    initial_state = {
        "request": req,
        "messages": [],
        "next_node": "",
        "interrupt_flag": False,
        "team_state": None,
        "current_agent_id": None,
        "handoff_request": None,
        "error": None,
        "multimodal_context": {},
        "rag_context": {}
    }
    
    # 1. First execution
    # It routes through planner -> router -> team_dispatcher -> subagent -> synthesis -> END
    # Note: Because the nodes in Step 3 are basic pure functions that return "next_node",
    # this will zip through the graph rapidly.
    final_state = agent_graph.invoke(initial_state, config)
    
    assert final_state["next_node"] == "END"

def test_telemetry_metrics_tracking():
    """Verify that DevLLMOps metrics accumulate properly."""
    trace_id = "trace-e2e-2"
    
    # Simulate events from the graph
    global_tracker.record_event(MetricEvent(
        trace_id=trace_id, run_id="run-1", event_type="llm_call",
        latency_ms=1500, tokens_prompt=100, tokens_completion=50, success=True
    ))
    global_tracker.record_event(MetricEvent(
        trace_id=trace_id, run_id="run-1", event_type="tool_call",
        latency_ms=300, success=False
    ))
    
    summary = global_tracker.get_session_summary(trace_id)
    assert summary["total_events"] == 2
    assert summary["total_latency_ms"] == 1800
    assert summary["total_tokens"] == 150
    assert summary["success_rate"] == 0.5

def test_replay_functionality(agent_graph, replay_manager):
    """Test LangGraph checkpointer history and replay capabilities."""
    req = AgentRequest(request_id="e2e-003", task_description="Replay test")
    config = {"configurable": {"thread_id": "thread-replay-1"}}
    
    initial_state = {
        "request": req,
        "messages": [],
        "next_node": "",
        "interrupt_flag": True, # Force a pause at human_check
        "team_state": None,
        "current_agent_id": None,
        "handoff_request": None,
        "error": None,
        "multimodal_context": {},
        "rag_context": {}
    }
    
    # Run until interrupted
    try:
        agent_graph.invoke(initial_state, config)
    except Exception:
        pass
        
    # Fetch history
    history = replay_manager.get_state_history("thread-replay-1")
    # LangGraph MemorySaver will have saved state snapshots.
    assert len(history) > 0
    
    # Get the latest checkpoint
    latest_checkpoint_id = history[0]["state_id"]
    
    # We fork and replay by removing the interrupt_flag
    # In a real scenario, this allows "human approval" or "state correction"
    state_updates = {"interrupt_flag": False}
    
    final_state = replay_manager.fork_and_replay(
        thread_id="thread-replay-1",
        checkpoint_id=latest_checkpoint_id,
        state_updates=state_updates
    )
    
    assert final_state["next_node"] == "END"
