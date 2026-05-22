"""
app/multiagent/team.py
======================
NexaCrew — Multi-Agent 运行时协调器。

职责：
- 接收一个 NexaCrew schema（team 配置 + tasks）
- 按 TeamProcess 策略编排 agent 间的任务流
- 调用 TaskAssignmentPolicy 分配任务
- 调用 HandoffPolicy 处理移交
- 调用 ArbitrationPolicy 处理冲突
- 调用 HumanInTheLoopGate 拦截高风险动作
- 维护 TeamState（轮次、状态版本、结果汇总）
- 专为 LangGraph StateGraph 提供兼容接口（run / step）

重要约束：
- NexaCrew runtime 不持有 LLM 实例，不直接调用模型
- 所有模型调用通过 agent executor 回调注入（可 mock）
- 每轮执行后 state_version 自增（Observability）
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from app.core.exceptions import (
    ArbitrationError,
    HandoffError,
    TaskAssignmentError,
)
from app.multiagent.protocol import (
    ArbitrationPolicyFactory,
    DefaultHandoffPolicy,
    DefaultTaskAssignmentPolicy,
    HandoffPolicy,
    HumanInTheLoopGate,
    TaskAssignmentPolicy,
    default_human_gate,
)
from app.multiagent.schemas import (
    AgentProfile,
    AgentState,
    AgentStatus,
    AgentTask,
    AgentTeam,
    ArbitrationRequest,
    ArbitrationStrategy,
    ConflictingResult,
    HandoffRequest,
    HandoffTrigger,
    NexaCrew as NexaCrewSchema,
    TaskStatus,
    TeamProcess,
    TeamState,
)

logger = logging.getLogger(__name__)

# Type alias: the actual agent executor is a Callable injected from outside
AgentExecutorFn = Callable[[AgentTask, AgentState, Dict[str, Any]], Any]


class NexaCrew:
    """
    Multi-Agent 协调运行时。

    Usage:
        crew = NexaCrew(
            schema=my_crew_schema,
            agent_profiles=my_profiles,
            agent_executor=my_executor_fn,
        )
        result = crew.run()

    LangGraph 兼容接口:
        crew.step()  — 执行单轮，供 StateGraph node 调用
    """

    def __init__(
        self,
        schema: NexaCrewSchema,
        agent_profiles: List[AgentProfile],
        agent_executor: AgentExecutorFn,
        handoff_policy: Optional[HandoffPolicy] = None,
        assignment_policy: Optional[TaskAssignmentPolicy] = None,
        human_gate: Optional[HumanInTheLoopGate] = None,
        trace_id: Optional[str] = None,
    ) -> None:
        self._schema = schema
        self._profiles: Dict[str, AgentProfile] = {p.agent_id: p for p in agent_profiles}
        self._executor = agent_executor
        self._handoff_policy = handoff_policy or DefaultHandoffPolicy()
        self._assignment_policy = assignment_policy or DefaultTaskAssignmentPolicy()
        self._human_gate = human_gate or default_human_gate
        self._trace_id = trace_id or str(uuid.uuid4())

        # Initialize TeamState
        self._state = TeamState(
            team_id=schema.team.team_id,
            crew_id=schema.crew_id,
            agent_states={
                mid: AgentState(agent_id=mid, trace_id=self._trace_id)
                for mid in schema.team.member_ids
            },
            trace_id=self._trace_id,
        )
        # Pending tasks (copy, mutable)
        self._tasks: List[AgentTask] = [t.model_copy() for t in schema.tasks]

    # ── Public API ────────────────────────────────────────────────────────────

    def run(self) -> TeamState:
        """
        Execute the full crew collaboration until all tasks complete
        or max_rounds is reached.
        """
        max_rounds = self._schema.team.max_rounds
        process = self._schema.team.process

        logger.info(
            f"[NexaCrew] Starting crew '{self._schema.name}' "
            f"(process={process}, max_rounds={max_rounds}, trace_id={self._trace_id})"
        )

        while self._state.round_count < max_rounds:
            pending = self._get_pending_tasks()
            if not pending:
                logger.info("[NexaCrew] All tasks completed.")
                break

            if process == TeamProcess.SEQUENTIAL:
                self._run_sequential_round(pending[:1])  # One task per round
            elif process == TeamProcess.PARALLEL:
                self._run_sequential_round(pending)      # All in one "round"
            elif process == TeamProcess.HIERARCHICAL:
                self._run_hierarchical_round(pending)
            else:
                self._run_sequential_round(pending[:1])

            self._state.increment_version()

        self._state.status = "completed"
        self._state.completed_at = datetime.utcnow()
        self._state.final_output = self._collect_outputs()

        logger.info(
            f"[NexaCrew] Crew '{self._schema.name}' finished "
            f"in {self._state.round_count} rounds. "
            f"state_version={self._state.state_version}"
        )
        return self._state

    def step(self) -> TeamState:
        """
        Execute exactly one round (one task).
        Compatible with LangGraph StateGraph node interface.
        Returns updated TeamState.
        """
        pending = self._get_pending_tasks()
        if not pending:
            self._state.status = "completed"
            return self._state

        self._run_sequential_round(pending[:1])
        self._state.increment_version()
        return self._state

    def get_state(self) -> TeamState:
        return self._state

    # ── Internal Execution ────────────────────────────────────────────────────

    def _get_pending_tasks(self) -> List[AgentTask]:
        """Return tasks that are PENDING and have all dependencies satisfied."""
        completed_ids = {
            t.task_id for t in self._tasks if t.status == TaskStatus.COMPLETED
        }
        return [
            t for t in self._tasks
            if t.status == TaskStatus.PENDING
            and all(dep in completed_ids for dep in t.depends_on)
        ]

    def _run_sequential_round(self, tasks: List[AgentTask]) -> None:
        for task in tasks:
            self._execute_task(task)

    def _run_hierarchical_round(self, tasks: List[AgentTask]) -> None:
        """
        Coordinator agent decides task order + assignment.
        Fallback to sequential if no coordinator defined.
        """
        coordinator_id = self._schema.team.coordinator_id
        if coordinator_id and coordinator_id in self._profiles:
            # In a real system: LLM coordinator decides; here we just sort by priority
            tasks_sorted = sorted(tasks, key=lambda t: -t.priority)
            self._run_sequential_round(tasks_sorted[:1])
        else:
            self._run_sequential_round(tasks[:1])

    def _execute_task(self, task: AgentTask) -> None:
        """Assign, gate, execute, and record a single task."""
        # HITL gate check
        if not self._human_gate.check(task, self._schema.global_context):
            task.status = TaskStatus.CANCELLED
            logger.warning(f"[NexaCrew] Task '{task.task_id}' rejected by HITL gate.")
            return

        # Assign agent
        try:
            profile = self._assignment_policy.assign(
                task, list(self._profiles.values())
            )
        except (TaskAssignmentError, Exception) as e:
            logger.error(f"[NexaCrew] Task assignment failed for '{task.task_id}': {e}")
            task.status = TaskStatus.FAILED
            return

        agent_state = self._state.agent_states.get(profile.agent_id)
        if not agent_state:
            agent_state = AgentState(agent_id=profile.agent_id, trace_id=self._trace_id)
            self._state.agent_states[profile.agent_id] = agent_state

        task.assigned_agent_id = profile.agent_id
        task.status = TaskStatus.IN_PROGRESS
        agent_state.status = AgentStatus.BUSY
        agent_state.current_task_id = task.task_id

        logger.info(
            f"[NexaCrew] Executing task '{task.task_id}' via agent '{profile.name}' "
            f"(state_version={self._state.state_version})"
        )

        # Execute
        try:
            result = self._executor(task, agent_state, self._schema.global_context)
            task.output_data = {"result": result}
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            agent_state.status = AgentStatus.IDLE
            agent_state.completed_task_ids.append(task.task_id)
            self._state.task_results[task.task_id] = result
            logger.info(f"[NexaCrew] Task '{task.task_id}' completed.")
        except Exception as e:
            logger.error(f"[NexaCrew] Task '{task.task_id}' execution failed: {e}")
            task.status = TaskStatus.FAILED
            task.retry_count += 1
            agent_state.status = AgentStatus.FAILED
            agent_state.failed_task_ids.append(task.task_id)
            agent_state.error_count += 1

            if task.retry_count <= task.max_retries:
                task.status = TaskStatus.PENDING  # Allow retry
                logger.info(
                    f"[NexaCrew] Retrying task '{task.task_id}' "
                    f"({task.retry_count}/{task.max_retries})"
                )

    def _collect_outputs(self) -> Dict[str, Any]:
        """Aggregate all completed task outputs."""
        return {
            task_id: result
            for task_id, result in self._state.task_results.items()
        }

    # ── Handoff API ───────────────────────────────────────────────────────────

    def request_handoff(self, request: HandoffRequest) -> None:
        """
        Process an explicit handoff request from an agent.
        Finds target profile and validates via HandoffPolicy.
        """
        from_profile = self._profiles.get(request.from_agent_id)
        if not from_profile:
            raise HandoffError(f"From agent '{request.from_agent_id}' not in crew profiles.")

        target_profile: Optional[AgentProfile] = None
        if request.target_agent_id:
            target_profile = self._profiles.get(request.target_agent_id)
        elif request.target_role:
            candidates = [
                p for p in self._profiles.values()
                if p.role == request.target_role and p.auto_assignable
            ]
            if candidates:
                target_profile = candidates[0]

        result = self._handoff_policy.can_handoff(request, from_profile, target_profile)
        if not result.accepted:
            raise HandoffError(
                f"Handoff rejected: {result.rejection_reason}"
            )

        # Reassign the task
        task = next((t for t in self._tasks if t.task_id == request.task_id), None)
        if task and target_profile:
            task.assigned_agent_id = target_profile.agent_id
            task.status = TaskStatus.PENDING
            logger.info(
                f"[NexaCrew] Handoff accepted: task '{request.task_id}' "
                f"reassigned to '{target_profile.name}'"
            )

    # ── Arbitration API ───────────────────────────────────────────────────────

    def arbitrate(
        self,
        task_id: str,
        conflicting_results: List[ConflictingResult],
        strategy: Optional[ArbitrationStrategy] = None,
    ) -> Any:
        """
        Arbitrate between multiple conflicting agent results.
        Returns the winning result.
        """
        team_strategy = strategy or self._schema.team.arbitration_strategy
        policy = ArbitrationPolicyFactory.get(team_strategy)

        req = ArbitrationRequest(
            task_id=task_id,
            strategy=team_strategy,
            conflicting_results=conflicting_results,
            coordinator_agent_id=self._schema.team.coordinator_id,
        )
        arb_result = policy.arbitrate(req)

        logger.info(
            f"[NexaCrew] Arbitration for task '{task_id}': "
            f"winner={arb_result.winning_agent_id}, "
            f"strategy={arb_result.strategy_used}"
        )

        if arb_result.requires_human_review:
            logger.warning(
                f"[NexaCrew] Low confidence arbitration result for task '{task_id}' "
                f"— flagged for human review."
            )

        return arb_result.final_result
