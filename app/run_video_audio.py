import argparse
import sys
from app.core.schemas import AgentRequest
from app.core.parsers.media_parsers import VideoParser, AudioParser
from app.core.engine.planner import DefaultPlanner
from app.core.engine.router import HeuristicRouter
from app.core.engine.executor import DefaultExecutor
from app.core.models.dashscope_provider import DashScopeProvider

def process_media(args):
    # 1. Parse File
    if args.type == "video":
        parser_inst = VideoParser()
        parser_inst.max_frames = args.frames
    else:
        parser_inst = AudioParser()

    try:
        ctx = parser_inst.parse(source="cli_input", input_data=args.file)
    except Exception as e:
        print(f"Failed to parse media: {e}")
        sys.exit(1)

    # 2. Setup Engine
    try:
        provider = DashScopeProvider()
    except Exception as e:
        print(f"Provider Error: {e}")
        provider = None
        
    planner = DefaultPlanner(model_provider=provider)
    router = HeuristicRouter()
    executor = DefaultExecutor(model_provider=provider)

    task_desc = f"{args.type} analysis: {args.question}"
    req = AgentRequest(request_id=f"{args.type}_req_1", task_description=task_desc)
    
    from app.core.schemas import TaskState
    plan = planner.create_plan(req)
    state = TaskState(plan_id=plan.plan_id, plan=plan)
    state.global_context["user_media"] = ctx
    
    # Run
    uncompleted_steps = [s for s in state.plan.steps if s.status != "completed"]
    if not uncompleted_steps:
        print("No steps to execute.")
        return
        
    step = uncompleted_steps[0]
    state.current_step_id = step.step_id
    route = router.route(state)
    result = executor.execute_step(step.step_id, state, route=route)
    
    print("\n--- Result ---")
    if result.status == "success":
        print(result.result_data)
    else:
        print(f"Error: {result.error}")

def main():
    parser = argparse.ArgumentParser(description="Co-Sight Video/Audio CLI")
    parser.add_argument("--type", choices=["video", "audio"], required=True, help="Input type")
    parser.add_argument("--file", required=True, help="Path to mp4 or mp3 file")
    parser.add_argument("--question", required=True, help="Question to ask")
    parser.add_argument("--frames", type=int, default=5, help="Number of frames to extract if video")
    
    args = parser.parse_args()
    process_media(args)

if __name__ == "__main__":
    main()
