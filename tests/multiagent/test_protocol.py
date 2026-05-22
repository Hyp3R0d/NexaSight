"""
tests/multiagent/test_protocol.py
=================================
Step 2 Mock 单测：覆盖 handoff 协议、arbitration 逻辑、human-in-the-loop。
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.multiagent.schemas import (
    AgentRole,
    AgentCapability,
    AgentProfile,
    AgentTask,
    TaskStatus,
    HandoffRequest,
    HandoffTrigger,
    ArbitrationRequest,
    ArbitrationResult,
    ArbitrationStrategy,
    ConflictingResult,
)
from app.multiagent.protocol import (
    DefaultHandoffPolicy,
    DefaultTaskAssignmentPolicy,
    MajorityVoteArbitration,
    CoordinatorDecisionsArbitration,
    ArbitrationPolicyFactory,
    HumanInTheLoopGate,
)
from app.core.exceptions import (
    HandoffError,
    CapabilityMismatchError,
    TaskAssignmentError,
    HumanApprovalRequiredError,
    ArbitrationError,
)


# ── Fixtures ───────────────────────────────────────────────────────────────────

def _make_planner():
    return AgentProfile(
        name="PlannerAgent",
        role=AgentRole.PLANNER,
        capabilities=[AgentCapability(name="task_decomposition")],
        can_handoff_to={AgentRole.RESEARCHER, AgentRole.EXECUTOR},
    )

def _make_researcher():
    return AgentProfile(
        name="ResearcherAgent",
        role=AgentRole.RESEARCHER,
        capabilities=[AgentCapability(name="web_search"), AgentCapability(name="data_extraction")],
        accept_from_roles={AgentRole.PLANNER, AgentRole.COORDINATOR},
    )

def _make_executor():
    return AgentProfile(
        name="ExecutorAgent",
        role=AgentRole.EXECUTOR,
        capabilities=[AgentCapability(name="code_execution")],
    )

def _make_human():
    return AgentProfile(
        name="HumanApprover",
        role=AgentRole.HUMAN,
        capabilities=[AgentCapability(name="final_approval", requires_human_approval=True)],
    )


# ── Handoff Protocol ──────────────────────────────────────────────────────────

class TestDefaultHandoffPolicy:

    def setup_method(self):
        self.policy = DefaultHandoffPolicy()
        self.planner = _make_planner()
        self.researcher = _make_researcher()

    def test_valid_handoff_to_researcher(self):
        request = HandoffRequest(
            from_agent_id=self.planner.agent_id,
            from_role=AgentRole.PLANNER,
            target_role=AgentRole.RESEARCHER,
            task_id="task-001",
            trigger=HandoffTrigger.CAPABILITY_GAP,
            trigger_reason="Need web search",
        )
        result = self.policy.validate(request, self.planner, [self.researcher])
        assert result.accepted is True
        assert result.accepting_agent_id == self.researcher.agent_id

    def test_handoff_rejected_no_candidates(self):
        request = HandoffRequest(
            from_agent_id=self.planner.agent_id,
            from_role=AgentRole.PLANNER,
            target_role=AgentRole.RESEARCHER,
            task_id="task-001",
            trigger=HandoffTrigger.CAPABILITY_GAP,
            trigger_reason="Need web search",
        )
        result = self.policy.validate(request, self.planner, [])
        assert result.accepted is False
        assert result.rejection_reason is not None

    def test_handoff_blocked_by_can_handoff_to(self):
        writer = AgentProfile(
            name="WriterAgent",
            role=AgentRole.WRITER,
            capabilities=[AgentCapability(name="writing")],
        )
        request = HandoffRequest(
            from_agent_id=self.planner.agent_id,
            from_role=AgentRole.PLANNER,
            target_role=AgentRole.WRITER,
            task_id="task-001",
            trigger=HandoffTrigger.EXPLICIT,
            trigger_reason="Need writer",
        )
        with pytest.raises(HandoffError):
            self.policy.validate(request, self.planner, [writer])

    def test_handoff_to_specific_agent(self):
        request = HandoffRequest(
            from_agent_id=self.planner.agent_id,
            from_role=AgentRole.PLANNER,
            target_agent_id=self.researcher.agent_id,
            task_id="task-001",
            trigger=HandoffTrigger.TASK_COMPLETE,
            trigger_reason="Done planning",
        )
        result = self.policy.validate(request, self.planner, [self.researcher])
        assert result.accepted is True

    def test_handoff_candidate_not_auto_assignable(self):
        researcher_manual = AgentProfile(
            name="ManualResearcher",
            role=AgentRole.RESEARCHER,
            capabilities=[AgentCapability(name="web_search")],
            accept_from_roles={AgentRole.PLANNER},
            auto_assignable=False,
        )
        request = HandoffRequest(
            from_agent_id=self.planner.agent_id,
            from_role=AgentRole.PLANNER,
            target_role=AgentRole.RESEARCHER,
            task_id="task-001",
            trigger=HandoffTrigger.CAPABILITY_GAP,
            trigger_reason="Need web search",
        )
        result = self.policy.validate(request, self.planner, [researcher_manual])
        assert result.accepted is False

    def test_handoff_restricted_accept_from(self):
        researcher = AgentProfile(
            name="SelectiveResearcher",
            role=AgentRole.RESEARCHER,
            capabilities=[AgentCapability(name="web_search")],
            accept_from_roles={AgentRole.COORDINATOR},
        )
        request = HandoffRequest(
            from_agent_id=self.planner.agent_id,
            from_role=AgentRole.PLANNER,
            target_role=AgentRole.RESEARCHER,
            task_id="task-001",
            trigger=HandoffTrigger.CAPABILITY_GAP,
            trigger_reason="Need web search",
        )
        result = self.policy.validate(request, self.planner, [researcher])
        assert result.accepted is False


# ── Task Assignment ────────────────────────────────────────────────────────────

class TestDefaultTaskAssignmentPolicy:

    def setup_method(self):
        self.policy = DefaultTaskAssignmentPolicy()
        self.researcher = _make_researcher()
        self.executor = _make_executor()

    def test_assign_task_to_capable_agent(self):
        task = AgentTask(
            title="Search news",
            description="Search for latest tech news",
            required_capabilities=["web_search"],
        )
        result = self.policy.assign(task, [self.researcher, self.executor])
        assert result.agent_id == self.researcher.agent_id

    def test_assign_fails_no_candidates(self):
        task = AgentTask(title="Search", description="Search", required_capabilities=["web_search"])
        with pytest.raises(TaskAssignmentError):
            self.policy.assign(task, [])

    def test_assign_fails_capability_mismatch(self):
        task = AgentTask(
            title="Search news",
            description="Search",
            required_capabilities=["web_search"],
        )
        with pytest.raises(CapabilityMismatchError):
            self.policy.assign(task, [self.executor])

    def test_assign_prefers_higher_capacity(self):
        strong_researcher = AgentProfile(
            name="StrongResearcher",
            role=AgentRole.RESEARCHER,
            capabilities=[AgentCapability(name="web_search")],
            max_concurrent_tasks=5,
        )
        weak_researcher = AgentProfile(
            name="WeakResearcher",
            role=AgentRole.RESEARCHER,
            capabilities=[AgentCapability(name="web_search")],
            max_concurrent_tasks=1,
        )
        task = AgentTask(title="Search", description="Search", required_capabilities=["web_search"])
        result = self.policy.assign(task, [strong_researcher, weak_researcher])
        assert result.name == "StrongResearcher"


# ── Arbitration ────────────────────────────────────────────────────────────────

class TestMajorityVoteArbitration:

    def setup_method(self):
        self.policy = MajorityVoteArbitration()

    def test_majority_vote_winner(self):
        req = ArbitrationRequest(
            task_id="task-001",
            conflicting_results=[
                ConflictingResult(agent_id="a1", role=AgentRole.RESEARCHER, result="Answer A", confidence=0.8),
                ConflictingResult(agent_id="a2", role=AgentRole.ANALYST, result="Answer A", confidence=0.9),
                ConflictingResult(agent_id="a3", role=AgentRole.EXECUTOR, result="Answer B", confidence=0.95),
            ],
        )
        result = self.policy.arbitrate(req)
        assert result.winning_agent_id == "a2"
        assert result.strategy_used == ArbitrationStrategy.MAJORITY_VOTE
        assert result.vote_breakdown is not None

    def test_majority_vote_tie_breaks_by_confidence(self):
        req = ArbitrationRequest(
            task_id="task-002",
            conflicting_results=[
                ConflictingResult(agent_id="a1", role=AgentRole.RESEARCHER, result="A", confidence=0.6),
                ConflictingResult(agent_id="a2", role=AgentRole.ANALYST, result="B", confidence=0.9),
            ],
        )
        result = self.policy.arbitrate(req)
        assert result.winning_agent_id == "a1"
        assert result.vote_breakdown == {"A": 1, "B": 1}

    def test_wrong_strategy_raises_error(self):
        req = ArbitrationRequest(
            task_id="task-001",
            strategy=ArbitrationStrategy.COORDINATOR_DECIDES,
            conflicting_results=[
                ConflictingResult(agent_id="a1", role=AgentRole.RESEARCHER, result="A"),
                ConflictingResult(agent_id="a2", role=AgentRole.ANALYST, result="B"),
            ],
        )
        with pytest.raises(ArbitrationError):
            self.policy.arbitrate(req)


class TestCoordinatorDecisionsArbitration:

    def setup_method(self):
        self.policy = CoordinatorDecisionsArbitration()

    def test_coordinator_picks_highest_confidence(self):
        req = ArbitrationRequest(
            task_id="task-001",
            conflicting_results=[
                ConflictingResult(agent_id="a1", role=AgentRole.RESEARCHER, result="A", confidence=0.6),
                ConflictingResult(agent_id="a2", role=AgentRole.ANALYST, result="B", confidence=0.95),
            ],
        )
        result = self.policy.arbitrate(req)
        assert result.winning_agent_id == "a2"
        assert result.strategy_used == ArbitrationStrategy.COORDINATOR_DECIDES


class TestArbitrationPolicyFactory:

    def test_get_majority_vote(self):
        policy = ArbitrationPolicyFactory.get(ArbitrationStrategy.MAJORITY_VOTE)
        assert isinstance(policy, MajorityVoteArbitration)

    def test_get_coordinator_decides(self):
        policy = ArbitrationPolicyFactory.get(ArbitrationStrategy.COORDINATOR_DECIDES)
        assert isinstance(policy, CoordinatorDecisionsArbitration)

    def test_unsupported_strategy_raises_error(self):
        with pytest.raises(ArbitrationError):
            ArbitrationPolicyFactory.get(ArbitrationStrategy.LLM_JUDGE)

    def test_register_custom_strategy(self):
        from app.multiagent.protocol import ArbitrationPolicy

        class FirstWinsArbitration(ArbitrationPolicy):
            def arbitrate(self, request):
                cr = request.conflicting_results[0]
                return ArbitrationResult(
                    arbitration_id=request.arbitration_id,
                    task_id=request.task_id,
                    winning_agent_id=cr.agent_id,
                    final_result=cr.result,
                    strategy_used=ArbitrationStrategy.FIRST_WINS,
                )

        ArbitrationPolicyFactory.register(ArbitrationStrategy.FIRST_WINS, FirstWinsArbitration())
        policy = ArbitrationPolicyFactory.get(ArbitrationStrategy.FIRST_WINS)
        assert isinstance(policy, FirstWinsArbitration)


# ── Human-in-the-Loop ──────────────────────────────────────────────────────────

class TestHumanInTheLoopGate:

    def test_no_hook_raises_error(self):
        gate = HumanInTheLoopGate()
        with pytest.raises(HumanApprovalRequiredError):
            gate.request_approval("deploy_to_production", {"task_id": "task-001"})

    def test_approve_with_hook(self):
        gate = HumanInTheLoopGate(hook=lambda action, ctx: True)
        result = gate.request_approval("safe_action", {})
        assert result is True

    def test_reject_with_hook(self):
        gate = HumanInTheLoopGate(hook=lambda action, ctx: False)
        result = gate.request_approval("risky_action", {"risk_level": "high"})
        assert result is False

    def test_set_hook_after_creation(self):
        gate = HumanInTheLoopGate()
        with pytest.raises(HumanApprovalRequiredError):
            gate.request_approval("test", {})
        gate.set_hook(lambda action, ctx: True)
        result = gate.request_approval("test", {})
        assert result is True