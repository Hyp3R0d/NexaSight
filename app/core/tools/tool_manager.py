from typing import Dict, List, Optional
from app.core.exceptions import ToolExecutionError
from app.core.tools.base_tool import BaseTool

class ToolManager:
    """
    Registry evaluating tool bindings against a dynamic security whitelist.
    """
    def __init__(self, whitelist: Optional[List[str]] = None):
        # Empty whitelist implies strict block initially, unless defined as '*'
        self.whitelist = whitelist if whitelist is not None else []
        self._tools: Dict[str, BaseTool] = {}
        
    def register(self, tool: BaseTool) -> None:
        """Validates and securely registers a tool mapping."""
        if not self._is_allowed(tool.name):
            raise ToolExecutionError(f"Security Policy Block: Tool '{tool.name}' is not whitelisted.")
            
        self._tools[tool.name] = tool
        
    def get_tool(self, name: str) -> BaseTool:
        if name not in self._tools:
            raise ToolExecutionError(f"Tool '{name}' is unmapped or blocked by registry.")
        return self._tools[name]
        
    def _is_allowed(self, tool_name: str) -> bool:
        if "*" in self.whitelist:
            return True
        return tool_name in self.whitelist
