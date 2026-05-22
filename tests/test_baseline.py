import unittest
import os
import sys

# Add the project root to python path to run tests easily
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Mock environment variables required for basic initialization
for key in ["API_KEY", "DASHSCOPE_API_KEY", "WORKSPACE_PATH", "BING_SEARCH_V2_SUBSCRIPTION_KEY"]:
    if key not in os.environ:
        os.environ[key] = f"mock_{key}"

# Mock browser_use module which requires Python 3.11 but environment is 3.10
from unittest.mock import MagicMock
sys.modules['browser_use'] = MagicMock()
for sub in ['browser', 'agent', 'llm', 'browser.browser', 'browser.context']:
    sys.modules[f'browser_use.{sub}'] = MagicMock()

class TestCosightBaseline(unittest.TestCase):
    def test_imports(self):
        """Minimal smoke test - verify core components can be imported."""
        try:
            from CoSight import CoSight
            from app.cosight.task.task_manager import TaskManager
            from app.cosight.agent.actor.task_actor_agent import TaskActorAgent
            from app.cosight.agent.planner.task_plannr_agent import TaskPlannerAgent
            from llm import llm_for_plan
            import_ok = True
        except ImportError as e:
            import_ok = False
            self.fail(f"Failed to import core modules: {e}")
        except Exception as e:
            import_ok = False
            self.fail(f"Failed during initialization: {e}")
        
        self.assertTrue(import_ok)

if __name__ == '__main__':
    unittest.main()
