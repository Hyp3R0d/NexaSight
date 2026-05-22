import json
import uuid
from typing import Any
from app.core.base import BasePlanner
from app.core.schemas import AgentRequest, TaskPlan, PlanStep, ToolCall, ErrorInfo

class DefaultPlanner(BasePlanner):
    """
    Standard Planner capable of breaking down AgentRequest into Sequential PlanSteps.
    In a real system, you would call `self.model_provider.generate_text` with the request
    and parse the JSON into TaskPlan. Here we provide a deterministic logic structure map.
    """
    
    def __init__(self, model_provider=None):
        self.model_provider = model_provider

    def _extract_mock_plan(self, text: str) -> TaskPlan:
        # A mock conversion of intent into a 2 step plan for testability
        return TaskPlan(
            plan_id=str(uuid.uuid4()),
            objective=text,
            steps=[
                PlanStep(step_id="step_1", description=f"Analyze intent: {text}"),
                PlanStep(step_id="step_2", description="Summarize results", dependencies=["step_1"])
            ]
        )

    def create_plan(self, request: AgentRequest) -> TaskPlan:
        """First-pass generation of the backbone execution plan."""
        # Here normally we'd build a dynamic prompt and call the LLM:
        # response = self.model_provider.generate_text(...)
        # parse_json(response) -> TaskPlan
        # For abstraction testing and baseline, we map directly:
        
        return self._extract_mock_plan(request.task_description)

    def refine_plan(self, current_plan: TaskPlan, feedback: ErrorInfo) -> TaskPlan:
        """Dynamically injects replanning steps when encountering recoverable errors."""
        recovery_step = PlanStep(
            step_id=f"recovery_{uuid.uuid4().hex[:6]}",
            description=f"Fixing error: {feedback.message} (Code: {feedback.code})",
            dependencies=[]
        )
        # Prepend the recovery step before uncompleted steps
        uncompleted = [s for s in current_plan.steps if s.status != "completed"]
        new_plan = TaskPlan(
            plan_id=current_plan.plan_id,
            objective=current_plan.objective,
            steps=[s for s in current_plan.steps if s.status == "completed"] + [recovery_step] + uncompleted
        )
        return new_plan
