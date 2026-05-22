import logging
from typing import Optional
from app.core.schemas import AgentRequest, AgentResponse, ErrorInfo, TaskState
from app.core.engine.planner import DefaultPlanner
from app.core.engine.router import HeuristicRouter
from app.core.engine.executor import DefaultExecutor

logger = logging.getLogger(__name__)

def run_workflow(request: AgentRequest, planner: DefaultPlanner, router: HeuristicRouter, executor: DefaultExecutor, max_loops: int = 15, pre_state: Optional[TaskState] = None) -> AgentResponse:
    """Core state machine looping Planner -> Router -> Executor execution cycle."""
    
    if pre_state:
        state = pre_state
    else:
        logger.info("Generating backbone TaskPlan")
        plan = planner.create_plan(request)
        state = TaskState(plan_id=plan.plan_id, plan=plan)
    
    loop_count = 0
    final_output = []
    
    while loop_count < max_loops:
        # Check completeness
        uncompleted_steps = [s for s in state.plan.steps if s.status != "completed"]
        if not uncompleted_steps:
            logger.info("All plan steps successfully completed.")
            return AgentResponse(request_id=request.request_id, success=True, final_answer="\n".join(final_output))
            
        # Get next step prioritizing 0th
        step = uncompleted_steps[0]
        state.current_step_id = step.step_id
        
        # Route
        route_decision = router.route(state)
        
        # Execute
        result = executor.execute_step(step.step_id, state, route=route_decision)
        
        # State transitions
        if result.status == "success":
            step.status = "completed"
            state.completed_steps_results[step.step_id] = result
            final_output.append(str(result.result_data))
        else:
            if result.error and result.error.code == "RECOVERABLE":
                step.status = "failed_recoverable"
                logger.warning(f"Recoverable fail during {step.step_id}, trigging replan.")
                state.plan = planner.refine_plan(state.plan, result.error)
            else:
                step.status = "failed_fatal"
                logger.error(f"Fatal error aborting workflow: {result.error}")
                return AgentResponse(request_id=request.request_id, success=False, final_answer=None, error=result.error)
                
        loop_count += 1

    return AgentResponse(
        request_id=request.request_id,
        success=False,
        final_answer=None,
        error=ErrorInfo(code="TIMEOUT", message="Max workflow execution loops exceeded")
    )
