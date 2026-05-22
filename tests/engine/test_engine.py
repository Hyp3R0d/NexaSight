import pytest
from app.core.schemas import AgentRequest, TaskState, ExecutionResult, ErrorInfo
from app.core.exceptions import ToolExecutionError
from app.core.engine.planner import DefaultPlanner
from app.core.engine.router import HeuristicRouter
from app.core.engine.executor import DefaultExecutor
from app.core.engine.workflow import run_workflow

class ErrorInjectingExecutor(DefaultExecutor):
    """Mock Executor that throws an error on the very first tool call."""
    def __init__(self):
        super().__init__()
        self.error_thrown = False
        
    def execute_step(self, step_id: str, state: TaskState, route: str) -> ExecutionResult:
        if not self.error_thrown:
            self.error_thrown = True
            return ExecutionResult(
                status="error", 
                result_data=None, 
                error=ErrorInfo(code="RECOVERABLE", message="Network glitch test error")
            )
        # Proceed normally
        return super().execute_step(step_id, state, route)

def test_workflow_end_to_end():
    req = AgentRequest(request_id="test_id_100", task_description="Search for some image of a cat")
    planner = DefaultPlanner()
    router = HeuristicRouter()
    executor = DefaultExecutor()

    response = run_workflow(req, planner, router, executor)
    
    # Assert successful loop completion
    assert response.success is True
    assert "Simulated Tool output for: Analyze intent" in response.final_answer
    assert "Simulated Text output for: Summarize" in response.final_answer

def test_workflow_replan_on_error():
    req = AgentRequest(request_id="test_replan_101", task_description="Fetch an image")
    planner = DefaultPlanner()
    router = HeuristicRouter()
    executor = ErrorInjectingExecutor()
    
    response = run_workflow(req, planner, router, executor)
    
    assert response.success is True
    # Verify replanning appended the recovery step.
    assert "Fixing error: Network glitch" in response.final_answer
