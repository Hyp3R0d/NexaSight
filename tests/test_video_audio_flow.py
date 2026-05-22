import pytest
from app.core.schemas import AgentRequest, TaskState
from app.core.engine.planner import DefaultPlanner
from app.core.engine.router import HeuristicRouter
from app.core.engine.executor import DefaultExecutor
from app.core.models.mock_provider import MockProvider
from app.core.parsers.media_parsers import AudioParser, VideoParser

def test_audio_flow_with_mock():
    audio_parser = AudioParser()
    ctx = audio_parser.parse(source="test", input_data="test_audio.mp3")
    
    provider = MockProvider()
    planner = DefaultPlanner(model_provider=provider)
    router = HeuristicRouter()
    executor = DefaultExecutor(model_provider=provider)
    
    req = AgentRequest(request_id="test_audio", task_description="voice analysis: translate this audio")
    
    plan = planner.create_plan(req)
    state = TaskState(plan_id=plan.plan_id, plan=plan)
    state.global_context["audio"] = ctx
    
    state.current_step_id = plan.steps[0].step_id
    route = router.route(state)
    assert route == "AUDIO_MODEL"
    
    result = executor.execute_step(plan.steps[0].step_id, state, route=route)
    if result.status != "success":
        print(f"DEBUG AUDIO ERROR: {result.error}")
    assert result.status == "success"
    assert "Mock audio transcript." in str(result.result_data)

def test_video_flow_with_mock():
    video_parser = VideoParser()
    ctx = video_parser.parse(source="test", input_data="test_video.mp4")
    
    provider = MockProvider()
    planner = DefaultPlanner(model_provider=provider)
    router = HeuristicRouter()
    executor = DefaultExecutor(model_provider=provider)
    
    req = AgentRequest(request_id="test_video", task_description="video analysis: track the car")
    
    plan = planner.create_plan(req)
    state = TaskState(plan_id=plan.plan_id, plan=plan)
    state.global_context["video"] = ctx
    
    state.current_step_id = plan.steps[0].step_id
    route = router.route(state)
    assert route == "VIDEO_MODEL"
    
    result = executor.execute_step(plan.steps[0].step_id, state, route=route)
    if result.status != "success":
        print(f"DEBUG AUDIO ERROR: {result.error}")
    assert result.status == "success"
    assert "Mock video evaluation" in str(result.result_data)
