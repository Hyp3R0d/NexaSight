import sys
import traceback
import os
sys.path.insert(0, './')

# Mock environment variables required for basic initialization
for key in ["API_KEY", "DASHSCOPE_API_KEY", "WORKSPACE_PATH", "BING_SEARCH_V2_SUBSCRIPTION_KEY"]:
    if key not in os.environ:
        os.environ[key] = f"mock_{key}"

# Mock browser_use module which requires Python 3.11 but environment is 3.10
from unittest.mock import MagicMock
sys.modules['browser_use'] = MagicMock()
for sub in ['browser', 'agent', 'llm', 'browser.browser', 'browser.context']:
    sys.modules[f'browser_use.{sub}'] = MagicMock()

try:
    from CoSight import CoSight
    from app.cosight.task.task_manager import TaskManager
    from app.cosight.agent.actor.task_actor_agent import TaskActorAgent
    from app.cosight.agent.planner.task_plannr_agent import TaskPlannerAgent
    from llm import llm_for_plan
except Exception as e:
    with open('debug_stack.txt', 'w', encoding='utf-8') as f:
        traceback.print_exc(file=f)
