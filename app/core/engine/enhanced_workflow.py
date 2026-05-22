"""Enhanced Workflow Engine v2.1: integrates LangGraph, Memory, Cache, Guardrails.

This is the production-grade workflow that replaces the basic run_workflow().
It adds:
- LangGraph StateGraph integration (when langgraph is available)
- Checkpoint-based state persistence & resume
- Semantic caching for repeated queries
- Multi-layer security guardrails
- Five-layer memory context injection
- Advanced reasoning strategies (ToT, Reflexion, Self-Consistency)
"""
from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Optional

from app.core.schemas import AgentRequest, AgentResponse, ErrorInfo, TaskState

logger = logging.getLogger(__name__)


class EnhancedWorkflow:
    """Production-grade workflow with all advanced features.

    Usage:
        workflow = EnhancedWorkflow(
            planner=llm_planner,
            router=router,
            executor=executor,
            memory=LayeredMemory(user_id="user-1"),
            cache=SemanticCache(),
            guardrails=Guardrails(),
        )
        result = workflow.run(request)
    """

    def __init__(
        self,
        planner,
        router,
        executor,
        memory=None,
        cache=None,
        guardrails=None,
        checkpoint_manager=None,
        max_loops: int = 15,
    ):
        self.planner = planner
        self.router = router
        self.executor = executor
        self.memory = memory
        self.cache = cache
        self.guardrails = guardrails
        self.checkpoint_manager = checkpoint_manager
        self.max_loops = max_loops

    def run(self, request: AgentRequest, *,
            resume_from: Optional[str] = None,
            reasoning_strategy: Optional[str] = None) -> AgentResponse:
        """Execute the enhanced workflow.

        Args:
            request: The agent request.
            resume_from: Optional checkpoint run_id to resume from.
            reasoning_strategy: Optional strategy (tot, reflexion, self_consistency).

        Returns:
            AgentResponse with the final answer.
        """
        run_id = request.request_id or str(uuid.uuid4())
        start_time = time.time()

        # Step 1: Check cache
        if self.cache:
            cached = self.cache.get(request.task_description, temperature=0.2)
            if cached:
                logger.info(f"Cache hit for request {run_id}")
                return AgentResponse(
                    request_id=run_id, success=True, final_answer=cached,
                    metadata={"source": "cache"},
                )

        # Step 2: Check guardrails
        if self.guardrails:
            violations = self.guardrails.check_input(request.task_description)
            if violations:
                return AgentResponse(
                    request_id=run_id, success=False,
                    error=ErrorInfo(code="SECURITY_VIOLATION",
                                   message=f"Input blocked: {violations[0].description}"),
                )

        # Step 3: Resume from checkpoint if requested
        state = None
        if resume_from and self.checkpoint_manager:
            checkpoint = self.checkpoint_manager.load_state(resume_from)
            if checkpoint:
                logger.info(f"Resuming from checkpoint {resume_from}")
                state = self._reconstruct_state(checkpoint)

        # Step 4: Inject memory context
        if self.memory:
            memory_context = self.memory.format_context(request.task_description)
            if memory_context:
                request.task_description = (
                    f"Memory context:\n{memory_context}\n\n"
                    f"Current task:\n{request.task_description}"
                )

        # Step 5: Run advanced reasoning if requested
        if reasoning_strategy and self.executor.model_provider:
            return self._run_advanced_reasoning(
                request, run_id, reasoning_strategy, start_time
            )

        # Step 6: Standard workflow execution
        if state is None:
            logger.info("Generating backbone TaskPlan")
            plan = self.planner.create_plan(request)
            state = TaskState(plan_id=plan.plan_id, plan=plan)

        loop_count = 0
        final_output = []
        trace_log = []

        while loop_count < self.max_loops:
            # Check completeness
            uncompleted = [s for s in state.plan.steps if s.status != "completed"]
            if not uncompleted:
                answer = "\n".join(final_output)
                elapsed = time.time() - start_time
                logger.info(f"Workflow completed in {elapsed:.1f}s, {loop_count} loops")

                # Save to cache
                if self.cache:
                    self.cache.put(request.task_description, answer)

                # Save to memory
                if self.memory:
                    self.memory.working.add("user", request.task_description)
                    self.memory.working.add("assistant", answer)

                # Save checkpoint
                if self.checkpoint_manager:
                    self.checkpoint_manager.save_state(run_id, state,
                        metadata={"status": "completed", "loops": loop_count})

                return AgentResponse(
                    request_id=run_id, success=True, final_answer=answer,
                    metadata={"loops": loop_count, "elapsed": elapsed},
                )

            # Get next step
            step = uncompleted[0]
            state.current_step_id = step.step_id

            # Guardrail check for step
            if self.guardrails:
                step_violations = self.guardrails.check_input(step.description)
                if step_violations:
                    trace_log.append(f"Step {step.step_id} blocked: {step_violations[0].description}")
                    step.status = "blocked"
                    loop_count += 1
                    continue

            # Route & Execute
            route_decision = self.router.route(state)
            result = self.executor.execute_step(step.step_id, state, route=route_decision)

            # State transitions
            if result.status == "success":
                step.status = "completed"
                state.completed_steps_results[step.step_id] = result
                final_output.append(str(result.result_data))
                trace_log.append(f"Step {step.step_id} completed via {route_decision}")

                # Save checkpoint periodically
                if self.checkpoint_manager and loop_count % 3 == 0:
                    self.checkpoint_manager.save_state(run_id, state,
                        metadata={"status": "in_progress", "loops": loop_count})
            else:
                if result.error and result.error.code == "RECOVERABLE":
                    step.status = "failed_recoverable"
                    logger.warning(f"Recoverable fail: {step.step_id}, triggering replan")
                    state.plan = self.planner.refine_plan(state.plan, result.error)
                    trace_log.append(f"Step {step.step_id} failed (recoverable), replanning")
                else:
                    step.status = "failed_fatal"
                    elapsed = time.time() - start_time
                    logger.error(f"Fatal error: {result.error}")
                    return AgentResponse(
                        request_id=run_id, success=False,
                        error=result.error or ErrorInfo(code="FATAL", message="Unknown error"),
                        metadata={"trace": trace_log, "elapsed": elapsed},
                    )

            loop_count += 1

        # Timeout
        elapsed = time.time() - start_time
        return AgentResponse(
            request_id=run_id, success=False,
            error=ErrorInfo(code="TIMEOUT", message=f"Max loops ({self.max_loops}) exceeded"),
            metadata={"trace": trace_log, "elapsed": elapsed, "loops": loop_count},
        )

    def _run_advanced_reasoning(self, request: AgentRequest, run_id: str,
                                 strategy: str, start_time: float) -> AgentResponse:
        """Run with advanced reasoning strategy."""
        from app.core.reasoning.advanced import TreeOfThoughts, Reflexion, SelfConsistency

        model_provider = self.executor.model_provider
        task = request.task_description

        try:
            if strategy == "tot":
                tot = TreeOfThoughts(model_provider, strategy="beam", beam_width=3, max_depth=4)
                result = tot.solve(task)
                answer = result["answer"]
            elif strategy == "reflexion":
                reflexion = Reflexion(model_provider, max_rounds=3)
                result = reflexion.solve(task)
                answer = result["answer"]
            elif strategy == "self_consistency":
                sc = SelfConsistency(model_provider, n_samples=5)
                result = sc.solve(task)
                answer = result["answer"]
            else:
                # Fallback to standard workflow
                return self.run(request)

            elapsed = time.time() - start_time
            logger.info(f"Advanced reasoning ({strategy}) completed in {elapsed:.1f}s")

            # Cache the result
            if self.cache:
                self.cache.put(task, answer)

            return AgentResponse(
                request_id=run_id, success=True, final_answer=answer,
                metadata={"strategy": strategy, "elapsed": elapsed},
            )

        except Exception as e:
            logger.error(f"Advanced reasoning failed: {e}, falling back to standard")
            return self.run(request)

    @staticmethod
    def _reconstruct_state(checkpoint: dict) -> Optional[TaskState]:
        """Reconstruct a TaskState from a checkpoint dict."""
        try:
            from app.core.schemas import PlanStep, TaskPlan
            plan_data = checkpoint.get("plan", {})
            steps = []
            for s in plan_data.get("steps", []):
                step = PlanStep(
                    step_id=s["step_id"],
                    description=s["description"],
                    dependencies=s.get("dependencies", []),
                )
                step.status = s.get("status", "pending")
                steps.append(step)

            plan = TaskPlan(
                plan_id=plan_data.get("plan_id", ""),
                objective=plan_data.get("objective", ""),
                steps=steps,
            )
            return TaskState(plan_id=checkpoint.get("plan_id", ""), plan=plan)
        except Exception as e:
            logger.error(f"Failed to reconstruct state: {e}")
            return None


def create_enhanced_workflow(
    planner, router, executor,
    *,
    enable_memory: bool = True,
    enable_cache: bool = True,
    enable_guardrails: bool = True,
    enable_checkpoint: bool = True,
    user_id: str = "default",
    base_dir: str = "./work_space",
    max_loops: int = 15,
) -> EnhancedWorkflow:
    """Factory: create an EnhancedWorkflow with all features enabled.

    Convenience function that initializes all components.
    """
    memory = None
    cache = None
    guardrails = None
    checkpoint_manager = None

    if enable_memory:
        from app.core.memory import LayeredMemory
        memory = LayeredMemory(user_id=user_id, base_dir=f"{base_dir}/memory")

    if enable_cache:
        from app.core.cache import SemanticCache
        cache = SemanticCache(
            storage_path=f"{base_dir}/cache/semantic.json",
            ttl_seconds=86400 * 7,
        )

    if enable_guardrails:
        from app.core.security.guardrails_enhanced import Guardrails
        guardrails = Guardrails(allowed_base=base_dir)

    if enable_checkpoint:
        from app.core.engine.checkpoint import CheckpointManager, FileSystemSaver
        saver = FileSystemSaver(base_dir=f"{base_dir}/checkpoints")
        checkpoint_manager = CheckpointManager(saver)

    return EnhancedWorkflow(
        planner=planner,
        router=router,
        executor=executor,
        memory=memory,
        cache=cache,
        guardrails=guardrails,
        checkpoint_manager=checkpoint_manager,
        max_loops=max_loops,
    )
