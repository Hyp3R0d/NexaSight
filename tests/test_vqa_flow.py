import pytest
from app.core.schemas import AgentRequest, TaskState
from app.core.engine.planner import DefaultPlanner
from app.core.engine.router import HeuristicRouter
from app.core.engine.executor import DefaultExecutor
from app.core.models.mock_provider import MockProvider
from app.core.parsers.media_parsers import ImageParser

def test_vqa_flow_with_mock():
    # 1. Provide Context
    img_parser = ImageParser()
    ctx = img_parser.parse(source="test", input_data="test_img.jpg")
    
    # 2. Setup
    provider = MockProvider()
    planner = DefaultPlanner(model_provider=provider)
    router = HeuristicRouter()
    executor = DefaultExecutor(model_provider=provider)
    
    req = AgentRequest(request_id="test_vqa", task_description="vision analysis: what is in this image")
    
    # 3. Build state
    plan = planner.create_plan(req)
    state = TaskState(plan_id=plan.plan_id, plan=plan)
    state.global_context["image"] = ctx
    
    # 4. Step 1 Execute
    # DefaultPlanner makes step_1 with: f"Analyze intent: {text}"
    # The heuristic router sees text and currently maps to VISION_MODEL because config has "vision" in req
    
    state.current_step_id = plan.steps[0].step_id
    route = router.route(state)
    assert route == "VISION_MODEL"
    
    result = executor.execute_step(plan.steps[0].step_id, state, route=route)
    assert result.status == "success"
    assert "Mock image evaluation" in str(result.result_data)
    assert "Citation" in str(result.result_data)
