import pytest
from app.core.base import BasePlanner, BaseTool
from app.core.schemas import AgentRequest, TaskPlan, ToolCall, ToolResult

def test_base_tool_instantiation():
    class MyTool(BaseTool):
        name = "my_tool"
        description = "Test tool"
        def run(self, call: ToolCall) -> ToolResult:
            return ToolResult(tool_name=self.name, success=True, output=call.arguments)
    
    t = MyTool()
    req = ToolCall(tool_name="my_tool", arguments={"input": 1})
    res = t.run(req)
    assert res.success is True
    assert res.output == {"input": 1}

def test_incomplete_tool_instantiation():
    class IncompleteTool(BaseTool):
        pass
    
    with pytest.raises(TypeError):
        # TypeError: Can't instantiate abstract class IncompleteTool with abstract method run
        t = IncompleteTool()
