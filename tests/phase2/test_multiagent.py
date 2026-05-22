"""
Tests for Step 2: Crew-like Multi-Agent Runtime and Protocol
"""
import pytest
from app.core.exceptions import (
    CapabilityMismatchError,
    ComponentRegistrationError,
    HandoffError,
    TaskAssignmentError,
    TeamCompositionError,
)
from app.multiagent.schemas import (
    AgentCapability,
    AgentProfile,
    AgentRole,
    AgentState,
    AgentTask,
    AgentTeam,
    ArbitrationRequest,
    ArbitrationStrategy,
    ConflictingResult,
    HandoffRequest,
    HandoffTrigger,
    ModalityType,
    NexaCrew as NexaCrewSchema,
    TaskStatus,
    TeamProcess,
)
from app.multiagent.protocol import (
    DefaultHandoffPolicy,
    DefaultTaskAssignmentPolicy,
    MajorityVoteArbitration,
    CoordinatorDecisionsArbitration,
    HumanInTheLoopGate,
)
from app.multiagent.registry import AgentRegistry, TeamRegistry
from app.multiagent.team import NexaCrew

# ─── Mocks ────────────────────────────────────────────────────────────────────

def mock_agent_executor(task: AgentTask, state: AgentState, context: dict):
    """Mock executor for NexaCrew."""
    return f"Result for {task.task_id} by {state.agent_id}"

# ─── Tests ────────────────────────────────────────────────────────────────────

def test_agent_profile_creation():
    cap = AgentCapability(name="vision", supported_modalities=[ModalityType.IMAGE])
    profile = AgentProfile(name="VisionBot", role=AgentRole.RESEARCHER, capabilities=[cap])
    assert profile.has_capability("vision")
    assert profile.supports_modality(ModalityType.IMAGE)
    assert not profile.supports_modality(ModalityType.AUDIO)

def test_registry_operations():
    registry = AgentRegistry()
    profile = AgentProfile(name="TestBot", role=AgentRole.EXECUTOR)
    
    registry.register(profile)
    assert registry.get(profile.agent_id) == profile
    assert profile.agent_id in registry
    assert len(registry) == 1
    
    with pytest.raises(ComponentRegistrationError):
        registry.register(profile)
        
    registry.register(profile, force=True) # Should not raise
    registry.unregister(profile.agent_id)
    assert len(registry) == 0

def test_team_registry_hierarchical_validation():
    registry = TeamRegistry()
    team = AgentTeam(
        name="HierarchicalTeam",
        process=TeamProcess.HIERARCHICAL,
        member_ids=["agent1", "agent2"]
        # Missing coordinator_id
    )
    with pytest.raises(TeamCompositionError):
        registry.register(team)

    team.coordinator_id = "agent3" # Not in members
    with pytest.raises(TeamCompositionError):
        registry.register(team)

def test_task_assignment_success():
    policy = DefaultTaskAssignmentPolicy()
    cap = AgentCapability(name="code")
    profile = AgentProfile(name="Coder", role=AgentRole.EXECUTOR, capabilities=[cap])
    task = AgentTask(title="Write code", description="Write hello world", required_capabilities=["code"])
    
    assigned = policy.assign(task, [profile])
    assert assigned == profile

def test_task_assignment_capability_mismatch():
    policy = DefaultTaskAssignmentPolicy()
    profile = AgentProfile(name="Writer", role=AgentRole.WRITER)
    task = AgentTask(title="Write code", description="Write hello world", required_capabilities=["code"])
    
    with pytest.raises(CapabilityMismatchError):
        policy.assign(task, [profile])

def test_task_assignment_no_agents():
    policy = DefaultTaskAssignmentPolicy()
    task = AgentTask(title="Write code", description="...")
    with pytest.raises(TaskAssignmentError):
        policy.assign(task, [])

def test_handoff_policy():
    policy = DefaultHandoffPolicy()
    from_profile = AgentProfile(name="A", role=AgentRole.RESEARCHER, can_handoff_to=[AgentRole.WRITER])
    target_profile = AgentProfile(name="B", role=AgentRole.WRITER)
    
    # Valid handoff
    req = HandoffRequest(from_agent_id=from_profile.agent_id, target_role=AgentRole.WRITER, task_id="t1", trigger=HandoffTrigger.TASK_COMPLETED)
    res = policy.can_handoff(req, from_profile, target_profile)
    assert res.accepted

    # Invalid role handoff
    req2 = HandoffRequest(from_agent_id=from_profile.agent_id, target_role=AgentRole.CRITIC, task_id="t1", trigger=HandoffTrigger.TASK_COMPLETED)
    res2 = policy.can_handoff(req2, from_profile, target_profile)
    assert not res2.accepted

def test_arbitration_majority_vote():
    policy = MajorityVoteArbitration()
    req = ArbitrationRequest(
        task_id="t1",
        conflicting_results=[
            ConflictingResult(agent_id="a1", result="A"),
            ConflictingResult(agent_id="a2", result="B"),
            ConflictingResult(agent_id="a3", result="A")
        ]
    )
    res = policy.arbitrate(req)
    assert res.final_result == "A"
    assert res.strategy_used == ArbitrationStrategy.MAJORITY_VOTE

def test_arbitration_coordinator():
    policy = CoordinatorDecisionsArbitration()
    req = ArbitrationRequest(
        task_id="t1",
        conflicting_results=[
            ConflictingResult(agent_id="a1", result="A", confidence=0.4),
            ConflictingResult(agent_id="a2", result="B", confidence=0.9),
        ]
    )
    res = policy.arbitrate(req)
    assert res.final_result == "B"
    assert res.winning_agent_id == "a2"

def test_nexacrew_sequential_run():
    cap = AgentCapability(name="do_work")
    profile = AgentProfile(name="Worker", role=AgentRole.EXECUTOR, capabilities=[cap])
    team = AgentTeam(name="TestTeam", member_ids=[profile.agent_id], process=TeamProcess.SEQUENTIAL)
    task1 = AgentTask(title="T1", description="desc", required_capabilities=["do_work"])
    task2 = AgentTask(title="T2", description="desc", required_capabilities=["do_work"], depends_on=[task1.task_id])
    
    schema = NexaCrewSchema(name="TestCrew", team=team, tasks=[task1, task2])
    
    crew = NexaCrew(schema=schema, agent_profiles=[profile], agent_executor=mock_agent_executor)
    final_state = crew.run()
    
    assert final_state.status == "completed"
    assert len(final_state.task_results) == 2
    assert final_state.task_results[task1.task_id] == f"Result for {task1.task_id} by {profile.agent_id}"

def test_nexacrew_handoff():
    p1 = AgentProfile(name="P1", role=AgentRole.RESEARCHER, can_handoff_to=[AgentRole.WRITER])
    p2 = AgentProfile(name="P2", role=AgentRole.WRITER)
    team = AgentTeam(name="T1", member_ids=[p1.agent_id, p2.agent_id])
    task = AgentTask(title="T1", description="desc")
    schema = NexaCrewSchema(name="C1", team=team, tasks=[task])
    
    crew = NexaCrew(schema=schema, agent_profiles=[p1, p2], agent_executor=mock_agent_executor)
    
    req = HandoffRequest(from_agent_id=p1.agent_id, target_role=AgentRole.WRITER, task_id=task.task_id, trigger=HandoffTrigger.TASK_COMPLETED)
    crew.request_handoff(req)
    
    # Check if task was reassigned
    pending_task = [t for t in crew._tasks if t.task_id == task.task_id][0]
    assert pending_task.assigned_agent_id == p2.agent_id
