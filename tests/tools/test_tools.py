import pytest
from app.core.tools.base_tool import BaseTool
from app.core.tools.tool_manager import ToolManager
from app.core.schemas import ToolResult
from app.core.exceptions import ToolExecutionError

class DummyTool(BaseTool):
    name: str = "dummy_search"
    description: str = "Searches for dummy items."
    
    def run(self, **kwargs) -> ToolResult:
        return ToolResult(tool_name=self.name, success=True, output="Found")

def test_tool_manager_whitelisting():
    manager = ToolManager(whitelist=["allowed_tool"])
    
    dummy = DummyTool()
    
    with pytest.raises(ToolExecutionError) as exc:
        manager.register(dummy)
    assert "not whitelisted" in str(exc.value)

def test_tool_manager_wildcard():
    manager = ToolManager(whitelist=["*"])
    dummy = DummyTool()
    
    manager.register(dummy)
    fetched = manager.get_tool("dummy_search")
    assert fetched.name == "dummy_search"
