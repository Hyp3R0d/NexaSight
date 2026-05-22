import pytest
from pydantic import ValidationError
from app.core.schemas import TaskPlan, PlanStep, ToolCall, ErrorInfo

def test_plan_step_creation():
    step = PlanStep(step_id="1", description="Test Step")
    assert step.step_id == "1"
    assert step.status == "pending"
    assert step.dependencies == []

def test_task_plan_validation():
    step = PlanStep(step_id="task_1", description="Research")
    plan = TaskPlan(plan_id="p1", objective="Do research", steps=[step])
    
    assert plan.plan_id == "p1"
    assert len(plan.steps) == 1
    assert plan.steps[0].step_id == "task_1"

def test_schema_validation_error():
    with pytest.raises(ValidationError):
        # Missing required fields like tool_name and arguments
        ToolCall()

def test_error_info_schema():
    err = ErrorInfo(code="ERR_01", message="Timeout")
    assert err.code == "ERR_01"
    assert err.details is None
