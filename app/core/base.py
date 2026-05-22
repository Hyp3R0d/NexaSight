from abc import ABC, abstractmethod
from typing import Any, List, Optional
from .schemas import (
    AgentRequest, AgentResponse, TaskPlan, ExecutionResult,
    ToolCall, ToolResult, TaskState, MemoryRecord
)

class BasePlanner(ABC):
    @abstractmethod
    def create_plan(self, request: AgentRequest) -> TaskPlan:
        pass

    @abstractmethod
    def refine_plan(self, current_plan: TaskPlan, feedback: Any) -> TaskPlan:
        pass

class BaseExecutor(ABC):
    @abstractmethod
    def execute_step(self, step_id: str, state: TaskState) -> ExecutionResult:
        pass

class BaseRouter(ABC):
    @abstractmethod
    def route(self, state: TaskState) -> str:
        """Determines the next path in the workflow."""
        pass

class BaseTool(ABC):
    name: str
    description: str

    @abstractmethod
    def run(self, call: ToolCall) -> ToolResult:
        pass

class BaseMemory(ABC):
    @abstractmethod
    def add_record(self, session_id: str, record: MemoryRecord) -> None:
        pass

    @abstractmethod
    def search(self, session_id: str, query: Any, top_k: int = 5) -> List[MemoryRecord]:
        pass
