import argparse
import sys
from app.core.schemas import AgentRequest
from app.core.parsers.media_parsers import ImageParser, TextParser
from app.core.engine.planner import DefaultPlanner
from app.core.engine.router import HeuristicRouter
from app.core.engine.executor import DefaultExecutor
from app.core.engine.workflow import run_workflow
from app.core.models.dashscope_provider import DashScopeProvider

def main():
    parser = argparse.ArgumentParser(description="Co-Sight VQA CLI Endpoint")
    parser.add_argument("--image", required=True, help="Path to image file or URL")
    parser.add_argument("--question", required=True, help="Question to ask about the image")
    args = parser.parse_args()

    # 1. Parse Image
    img_parser = ImageParser()
    try:
        ctx = img_parser.parse(source="cli_input", input_data=args.image)
    except Exception as e:
        print(f"Failed to parse image: {e}")
        sys.exit(1)

    # 2. Setup Engine
    try:
        provider = DashScopeProvider()
    except Exception as e:
        print(f"Provider Error: {e}")
        # Normally sys.exit(1), but we keep running if user wants to see error fallback simulation
        provider = None
        
    planner = DefaultPlanner(model_provider=provider)
    router = HeuristicRouter()
    executor = DefaultExecutor(model_provider=provider)

    # 3. Formulate Request
    req = AgentRequest(
        request_id="vqa_req_1",
        task_description=f"vision task: analyze this image and answer: {args.question}"
    )
    
    # Normally we load state and set explicit context. Here we pass via workflow setup or manual state mutation.
    # We will hook into the planner to inject global context.
    
    # Hack for demo script: manual workflow bootup
    from app.core.schemas import TaskState
    plan = planner.create_plan(req)
    state = TaskState(plan_id=plan.plan_id, plan=plan)
    state.global_context["user_image"] = ctx
    
    # Run the loop iteratively
    loop_count = 0
    final_output = []
    
    while loop_count < 15:
        uncompleted_steps = [s for s in state.plan.steps if s.status != "completed"]
        if not uncompleted_steps:
            break
            
        step = uncompleted_steps[0]
        state.current_step_id = step.step_id
        route = router.route(state)
        result = executor.execute_step(step.step_id, state, route=route)
        
        if result.status == "success":
            step.status = "completed"
            state.completed_steps_results[step.step_id] = result
            final_output.append(str(result.result_data))
        else:
            if result.error and result.error.code == "RECOVERABLE":
                step.status = "failed_recoverable"
                state.plan = planner.refine_plan(state.plan, result.error)
            else:
                print(f"Fatal error: {result.error}")
                break
        loop_count += 1

    print("\n--- VQA Result ---")
    print("\n".join(final_output))

if __name__ == "__main__":
    main()
