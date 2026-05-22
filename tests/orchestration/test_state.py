"""
tests/orchestration/test_state.py
=================================
Step 3 Mock 单测：覆盖 GraphState 初始化、状态推进、版本管理。
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.orchestration.state import GraphState, GraphPhase, CollaborationMode


class TestGraphStateInit:

    def test_default_init(self):
        state = GraphState()
        assert state.phase == GraphPhase.INIT
        assert state.current_round == 0
        assert state.state_version == 0
        assert state.collaboration_mode == CollaborationMode.STATE_DRIVEN_HANDOFF
        assert state.agent_outputs == {}
        assert state.agent_errors == {}
        assert state.run_id is not None

    def test_init_with_request(self):
        state = GraphState(
            original_request="Analyze ad performance",
            original_request_id="req-001",
            routed_agents=["researcher-001", "analyst-001"],
        )
        assert state.original_request == "Analyze ad performance"
        assert len(state.routed_agents) == 2

    def test_init_with_collaboration_mode(self):
        state = GraphState(
            original_request="Test",
            collaboration_mode=CollaborationMode.SUBAGENT_AS_TOOL,
        )
        assert state.collaboration_mode == CollaborationMode.SUBAGENT_AS_TOOL

    def test_init_with_shared_context(self):
        state = GraphState(
            original_request="Test",
            shared_context={"query": "pCVR analysis"},
        )
        assert state.shared_context["query"] == "pCVR analysis"

    def test_init_with_multimodal_context(self):
        state = GraphState(
            original_request="Test",
            multimodal_context={"image_0": {"url": "http://example.com/ad.jpg"}},
        )
        assert "image_0" in state.multimodal_context

    def test_init_with_rag_context(self):
        state = GraphState(
            original_request="Test",
            rag_context={"retrieved_docs": ["doc1", "doc2"]},
        )
        assert len(state.rag_context["retrieved_docs"]) == 2

    def test_max_rounds_default(self):
        state = GraphState(original_request="Test")
        assert state.max_rounds == 20

    def test_human_pending_fields(self):
        state = GraphState(
            original_request="Test",
            human_pending_reason="Awaiting approval for deployment",
            human_approved=None,
        )
        assert state.human_pending_reason is not None
        assert state.human_approved is None


class TestGraphStateProgression:

    def test_increment_version(self):
        state = GraphState(original_request="Test")
        v2 = state.increment_version()
        assert v2.state_version == 1
        assert state.state_version == 0

    def test_is_complete_completed(self):
        state = GraphState(original_request="Test", phase=GraphPhase.COMPLETED)
        assert state.is_complete() is True

    def test_is_complete_failed(self):
        state = GraphState(original_request="Test", phase=GraphPhase.FAILED)
        assert state.is_complete() is True

    def test_is_complete_not_done(self):
        state = GraphState(original_request="Test", phase=GraphPhase.EXECUTING)
        assert state.is_complete() is False

    def test_has_pending_handoffs(self):
        state = GraphState(
            original_request="Test",
            pending_handoffs=[{"handoff_id": "h1"}],
        )
        assert state.has_pending_handoffs() is True

    def test_no_pending_handoffs(self):
        state = GraphState(original_request="Test")
        assert state.has_pending_handoffs() is False

    def test_has_pending_human_check(self):
        state = GraphState(
            original_request="Test",
            phase=GraphPhase.HUMAN_CHECK,
            human_approved=None,
        )
        assert state.has_pending_human_check() is True

    def test_no_pending_human_check(self):
        state = GraphState(original_request="Test", phase=GraphPhase.EXECUTING)
        assert state.has_pending_human_check() is False

    def test_phase_transitions(self):
        state = GraphState(original_request="Test", phase=GraphPhase.INIT)
        assert state.phase == GraphPhase.INIT

        state = state.model_copy(update={"phase": GraphPhase.PLANNING})
        assert state.phase == GraphPhase.PLANNING

        state = state.model_copy(update={"phase": GraphPhase.EXECUTING})
        assert state.phase == GraphPhase.EXECUTING

        state = state.model_copy(update={"phase": GraphPhase.COMPLETED})
        assert state.phase == GraphPhase.COMPLETED