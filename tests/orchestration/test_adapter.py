"""
tests/orchestration/test_adapter.py
====================================
Step 3 Mock 单测：覆盖 LangGraph adapter 的 checkpoint/resume/interrupt/subagent 路径。
"""
import os
import sys
import pytest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.orchestration.state import GraphState, GraphPhase, CollaborationMode
from app.orchestration.adapter import LangGraphAdapter
from langgraph.checkpoint.memory import MemorySaver


# ── Graph State Initialization ────────────────────────────────────────────────

class TestGraphStateInitViaAdapter:

    def test_adapter_creates_graph(self):
        adapter = LangGraphAdapter()
        assert adapter.graph is not None

    def test_adapter_with_custom_checkpointer(self):
        checkpointer = MemorySaver()
        adapter = LangGraphAdapter(checkpointer=checkpointer)
        assert adapter.checkpointer is checkpointer

    def test_run_simple_request(self):
        adapter = LangGraphAdapter()
        state = GraphState(
            original_request="Analyze this advertisement",
            routed_agents=["researcher-001"],
            collaboration_mode=CollaborationMode.STATE_DRIVEN_HANDOFF,
        )
        result = adapter.run(state)
        assert result.phase == GraphPhase.COMPLETED
        assert result.synthesized_result is not None

    def test_run_multiple_agents(self):
        adapter = LangGraphAdapter()
        state = GraphState(
            original_request="Multi-agent analysis",
            routed_agents=["researcher-001", "analyst-001"],
        )
        result = adapter.run(state)
        assert result.phase == GraphPhase.COMPLETED
        assert len(result.agent_outputs) == 2

    def test_run_subagent_as_tool_mode(self):
        adapter = LangGraphAdapter()
        state = GraphState(
            original_request="Tool-based execution",
            routed_agents=["executor-001"],
            collaboration_mode=CollaborationMode.SUBAGENT_AS_TOOL,
        )
        result = adapter.run(state)
        assert result.phase == GraphPhase.COMPLETED
        output = result.agent_outputs["executor-001"]
        assert output["mode"] == "subagent_as_tool"


# ── Checkpoint Save / Restore ────────────────────────────────────────────────

class TestCheckpointMechanism:

    def test_checkpoint_persists_state(self):
        adapter = LangGraphAdapter()
        state = GraphState(
            original_request="Checkpoint test",
            routed_agents=["researcher-001"],
        )
        result = adapter.run(state)
        thread_id = result.run_id

        saved = adapter.get_state(thread_id)
        assert saved is not None
        assert saved.run_id == result.run_id
        assert saved.phase == result.phase

    def test_checkpoint_history_available(self):
        adapter = LangGraphAdapter()
        state = GraphState(
            original_request="History test",
            routed_agents=["researcher-001"],
        )
        result = adapter.run(state)
        history = adapter.get_checkpoint_history(result.run_id)
        assert len(history) > 0

    def test_get_state_nonexistent_thread(self):
        adapter = LangGraphAdapter()
        saved = adapter.get_state("nonexistent-thread")
        assert saved is None


# ── Subagent Call Paths ──────────────────────────────────────────────────────

class TestSubagentCallPaths:

    def test_subagent_as_tool_execution(self):
        adapter = LangGraphAdapter()
        state = GraphState(
            original_request="Test subagent-as-tool",
            routed_agents=["agent-001"],
            collaboration_mode=CollaborationMode.SUBAGENT_AS_TOOL,
        )
        result = adapter.run(state)
        output = result.agent_outputs["agent-001"]
        assert output["mode"] == "subagent_as_tool"
        assert "result" in output

    def test_state_driven_handoff_execution(self):
        adapter = LangGraphAdapter()
        state = GraphState(
            original_request="Test state-driven",
            routed_agents=["agent-001"],
            collaboration_mode=CollaborationMode.STATE_DRIVEN_HANDOFF,
        )
        result = adapter.run(state)
        output = result.agent_outputs["agent-001"]
        assert output["mode"] == "state_driven_handoff"


# ── Handoff Path ─────────────────────────────────────────────────────────────

class TestHandoffPath:

    def test_handoff_transition_in_graph(self):
        adapter = LangGraphAdapter()
        state = GraphState(
            original_request="Handoff test",
            routed_agents=["researcher-001"],
            pending_handoffs=[{"handoff_id": "h1", "from": "researcher-001"}],
        )
        result = adapter.run(state)
        assert result.phase == GraphPhase.COMPLETED


# ── Interrupt / Resume Path ──────────────────────────────────────────────────

class TestInterruptResume:

    def test_human_check_interrupt_and_resume(self):
        adapter = LangGraphAdapter()
        state = GraphState(
            original_request="High-risk operation",
            routed_agents=["executor-001"],
            phase=GraphPhase.HUMAN_CHECK,
            human_pending_reason="Needs approval for deployment",
            human_approved=None,
        )
        config = {"configurable": {"thread_id": state.run_id}}

        result = adapter.run(state)
        assert result.human_pending_reason is not None

        resumed = adapter.resume(state.run_id, human_approved=True)
        assert resumed.phase in (GraphPhase.COMPLETED, GraphPhase.SYNTHESIZING)

    def test_human_check_rejection(self):
        adapter = LangGraphAdapter()
        state = GraphState(
            original_request="Rejected operation",
            routed_agents=["executor-001"],
            phase=GraphPhase.HUMAN_CHECK,
            human_pending_reason="Needs approval",
            human_approved=None,
        )
        result = adapter.run(state)

        resumed = adapter.resume(state.run_id, human_approved=False)
        assert resumed.phase in (GraphPhase.COMPLETED, GraphPhase.FAILED)


# ── Error Recovery Path ──────────────────────────────────────────────────────

class TestErrorRecovery:

    def test_failed_state_recovery(self):
        adapter = LangGraphAdapter()
        state = GraphState(original_request="", phase=GraphPhase.INIT)
        result = adapter.run(state)
        assert result.phase == GraphPhase.FAILED

    def test_run_with_dict_input(self):
        adapter = LangGraphAdapter()
        input_dict = {
            "original_request": "Dict input test",
            "routed_agents": ["agent-001"],
        }
        result = adapter.run(input_dict)
        assert result.phase == GraphPhase.COMPLETED