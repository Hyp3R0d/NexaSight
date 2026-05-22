"""
Tests for Step 3: LangGraph Orchestration Layer
===============================================
验证 LangGraph 骨架能够进行 durable execution, checkpointing, interrupt, 和状态转换。
纯 mock 环境，无真实模型调用。
"""
import pytest
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.checkpoint.memory import MemorySaver

from app.core.schemas import AgentRequest
from app.orchestration.state import AgentGraphState
from app.orchestration.graph import compile_agent_graph

@pytest.fixture
def memory_saver():
    return MemorySaver()

@pytest.fixture
def agent_graph(memory_saver):
    return compile_agent_graph(checkpointer=memory_saver)

def test_graph_initialization(agent_graph):
    """Test graph structure and compilation."""
    assert agent_graph is not None
    # We can inspect the nodes and edges if necessary.

def test_state_message_reducer():
    """Test the custom reducer for messages appending."""
    from app.orchestration.state import merge_messages
    m1 = [HumanMessage(content="Hello")]
    m2 = [AIMessage(content="Hi")]
    
    assert merge_messages(m1, []) == m1
    assert merge_messages([], m2) == m2
    assert merge_messages(m1, m2) == m1 + m2

def test_graph_basic_run_no_interrupt(agent_graph):
    """Test a basic fast-path execution to END without interrupts."""
    req = AgentRequest(request_id="g-001", task_description="Simple test")
    
    config = {"configurable": {"thread_id": "thread-1"}}
    from app.multiagent.schemas import TeamState
    initial_state = {
        "request": req,
        "messages": [],
        "next_node": "",
        "interrupt_flag": False,
        "team_state": TeamState(team_id="team-1", status="completed", current_tasks={}, history=[]),
        "current_agent_id": None,
        "handoff_request": None,
        "error": None,
        "multimodal_context": {},
        "rag_context": {}
    }

    # First invoke will hit planner -> router -> team_dispatcher -> router -> synthesis -> END
    final_state = agent_graph.invoke(initial_state, config)
    
    # Verify we hit synthesis
    from langgraph.graph import END
    assert final_state.get("next_node") in ("END", END, "__end__")

def test_graph_human_interrupt_and_resume(agent_graph):
    """Test checkpointing, HITL interrupt, and resuming the graph."""
    req = AgentRequest(request_id="g-002", task_description="Interrupt test")
    
    config = {"configurable": {"thread_id": "thread-2"}}
    initial_state = {
        "request": req,
        "messages": [],
        "next_node": "",
        "interrupt_flag": True, # Force human_check node path in router
        "team_state": None,
        "current_agent_id": None,
        "handoff_request": None,
        "error": None,
        "multimodal_context": {},
        "rag_context": {}
    }

    # Run the graph. It should pause before "human_check" due to compile(interrupt_before=["human_check"])
    try:
        agent_graph.invoke(initial_state, config)
    except Exception as e:
        # Depending on langgraph version, it might raise GraphInterrupt or just stop.
        pass
        
    state = agent_graph.get_state(config)
    
    # Check if we are suspended at human_check
    assert "human_check" in state.next
    
    # Now resume by updating the state or just invoking again
    # We update the state to remove the interrupt flag to allow the node to finish and router to pick another path
    agent_graph.update_state(config, {"interrupt_flag": False})
    
    # Resume execution
    final_state = agent_graph.invoke(None, config)
    
    # Ensure it completes
    from langgraph.graph import END
    assert final_state.get("next_node") in ("END", END, "__end__")
    
def test_graph_handoff_routing(agent_graph):
    """Test state-driven handoff routing."""
    from app.multiagent.schemas import HandoffRequest, HandoffTrigger
    
    req = AgentRequest(request_id="g-003", task_description="Handoff test")
    handoff = HandoffRequest(
        from_agent_id="agentA", 
        target_agent_id="agentB", 
        task_id="t1", 
        trigger=HandoffTrigger.TASK_COMPLETED
    )
    
    config = {"configurable": {"thread_id": "thread-3"}}
    initial_state = {
        "request": req,
        "messages": [],
        "next_node": "",
        "interrupt_flag": False,
        "team_state": None,
        "current_agent_id": None,
        "handoff_request": handoff, # Triggers team_dispatcher routing
        "error": None,
        "multimodal_context": {},
        "rag_context": {}
    }

    final_state = agent_graph.invoke(initial_state, config)
    from langgraph.graph import END
    assert final_state.get("next_node") in ("END", END, "__end__")

def test_graph_error_recovery(agent_graph):
    """Test what happens when an error is injected."""
    from app.core.schemas import ErrorInfo
    req = AgentRequest(request_id="g-004", task_description="Error test")
    
    config = {"configurable": {"thread_id": "thread-4"}}
    initial_state = {
        "request": req,
        "messages": [],
        "next_node": "",
        "interrupt_flag": False,
        "team_state": None,
        "current_agent_id": None,
        "handoff_request": None,
        "error": ErrorInfo(code="FATAL", message="Test crash"), 
        "multimodal_context": {},
        "rag_context": {}
    }

    final_state = agent_graph.invoke(initial_state, config)
    
    # If it is a BaseModel, access via .code; if Dict, access via ["code"]
    err = final_state.get("error")
    if isinstance(err, dict):
        assert err["code"] == "FATAL"
    else:
        assert err.code == "FATAL"
