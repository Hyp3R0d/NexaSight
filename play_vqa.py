import os
import sys

# Setup PYTHONPATH
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ.setdefault("DASHSCOPE_API_KEY", os.environ.get("DASHSCOPE_API_KEY", ""))

from app.core.schemas import AgentRequest, TaskState
from app.core.engine.planner import DefaultPlanner
from app.core.engine.router import HeuristicRouter
from app.core.engine.executor import DefaultExecutor
from app.core.parsers.media_parsers import ImageParser
from app.core.engine.workflow import run_workflow

# Try real DashScope first, gracefully fall back to Mock
try:
    from app.core.models.dashscope_provider import DashScopeProvider
    provider = DashScopeProvider()
    print("[Provider] Using DashScopeProvider (real model)")
except Exception as e:
    from app.core.models.mock_provider import MockProvider
    provider = MockProvider()
    print(f"[Provider] Fallback to MockProvider (reason: {e})")

IMAGE_PATH = r"C:\Projects\ZTECompetition\test\picture\20260421-012257-0-49010ac5-f3b0-44cd-9524-eb98e5b94be61062387626.png"
QUESTION = "请详细描述这张图片的内容，包括：主体、场景、色彩、文字等所有可见信息。"

print(f"\n📷 图片路径: {IMAGE_PATH}")
print(f"❓ 问题: {QUESTION}\n")

# Parse image
parser = ImageParser()
ctx = parser.parse(source="local_file", input_data=IMAGE_PATH)

# Build request
req = AgentRequest(request_id="vqa_demo_1", task_description=f"vision analysis: {QUESTION}")

planner = DefaultPlanner(model_provider=provider)
router = HeuristicRouter()
executor = DefaultExecutor(model_provider=provider)

plan = planner.create_plan(req)
state = TaskState(plan_id=plan.plan_id, plan=plan)
state.global_context["user_image"] = ctx

# Run
response = run_workflow(req, planner, router, executor, pre_state=state)

print("\n" + "="*60)
print("🤖 Agent 理解结果：")
print("="*60)
print(response.final_answer or f"[Error] {response.error}")
