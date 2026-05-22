"""
app/reasoning/tool_registry.py
==============================
Tool registry for ReAct executor: maps tool/subagent names to callable handlers.

Design:
- ReActTool: describes a tool/subagent that ReAct can invoke
- ReActToolRegistry: maps tool names to ReActTool instances
- create_default_tool_registry: factory for basic mock tools

Constraints:
- Tools are callable, not just descriptions
- Error handling: tool call errors trigger re-planning in the ReAct loop
- Integration with Step 2/3: subagent-as-tool mode connects here
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class ReActTool(BaseModel):
    """A tool or subagent that the ReAct executor can invoke."""
    name: str = Field(..., description="Unique tool name")
    description: str = Field(default="", description="What this tool does")
    action_type: str = Field(default="tool_call", description="tool_call or subagent_call")
    parameters_schema: Dict[str, Any] = Field(
        default_factory=dict,
        description="Expected parameters schema (JSON-schema-like)",
    )
    is_dangerous: bool = Field(default=False, description="Whether this tool needs human approval")
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ReActToolRegistry:
    """
    Registry of available tools/subagents for the ReAct executor.

    Each registered tool has:
    - A ReActTool description (name, description, parameters)
    - An optional callable handler (for mock/testing or production execution)

    If no handler is registered, the tool is "available but unimplemented"
    (returns a structured mock observation).
    """

    def __init__(self):
        self._tools: Dict[str, ReActTool] = {}
        self._handlers: Dict[str, Callable[..., Any]] = {}

    def register(
        self,
        tool: ReActTool,
        handler: Optional[Callable[..., Any]] = None,
    ) -> None:
        """Register a tool with optional execution handler."""
        self._tools[tool.name] = tool
        if handler is not None:
            self._handlers[tool.name] = handler
        logger.info(f"ReActToolRegistry: registered tool '{tool.name}' (type={tool.action_type})")

    def unregister(self, tool_name: str) -> None:
        """Remove a tool from the registry."""
        self._tools.pop(tool_name, None)
        self._handlers.pop(tool_name, None)

    def get(self, tool_name: str) -> Optional[ReActTool]:
        """Get tool description by name."""
        return self._tools.get(tool_name)

    def get_handler(self, tool_name: str) -> Optional[Callable[..., Any]]:
        """Get tool handler by name."""
        return self._handlers.get(tool_name)

    def list_tools(self) -> List[ReActTool]:
        """List all registered tools."""
        return list(self._tools.values())

    def has_tool(self, tool_name: str) -> bool:
        """Check if a tool is registered."""
        return tool_name in self._tools

    def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        """
        Execute a tool by name with given arguments.
        If no handler is registered, returns a mock observation.
        """
        tool = self.get(tool_name)
        if tool is None:
            raise ValueError(f"Tool '{tool_name}' is not registered in ReActToolRegistry")

        handler = self.get_handler(tool_name)
        if handler is not None:
            try:
                result = handler(**arguments)
                logger.info(f"ReActToolRegistry: executed tool '{tool_name}' successfully")
                return result
            except Exception as e:
                logger.warning(f"ReActToolRegistry: tool '{tool_name}' execution failed: {e}")
                return {"error": str(e), "success": False}

        # No handler — return mock observation
        logger.info(f"ReActToolRegistry: tool '{tool_name}' has no handler, returning mock observation")
        return {
            "mock_result": f"Mock output from tool '{tool_name}'",
            "arguments_received": arguments,
            "success": True,
        }

    def get_tool_descriptions_for_prompt(self) -> str:
        """Format tool descriptions for inclusion in ReAct prompt."""
        lines = []
        for tool in self._tools.values():
            params = ", ".join(
                f"{k}: {v}" for k, v in tool.parameters_schema.items()
            ) if tool.parameters_schema else "none"
            lines.append(f"- {tool.name}({params}): {tool.description}")
        return "\n".join(lines)

    def clear(self) -> None:
        """Clear all registered tools (for testing)."""
        self._tools.clear()
        self._handlers.clear()


def create_default_tool_registry() -> ReActToolRegistry:
    """
    Create a default tool registry with basic mock tools.
    Used for testing and initial development.
    """
    registry = ReActToolRegistry()

    registry.register(
        ReActTool(
            name="web_search",
            description="Search the web for information",
            action_type="tool_call",
            parameters_schema={"query": "string"},
        ),
        handler=lambda query: {"results": f"Search results for: {query}", "success": True},
    )

    registry.register(
        ReActTool(
            name="code_execute",
            description="Execute a code snippet",
            action_type="tool_call",
            parameters_schema={"code": "string", "language": "string"},
        ),
        handler=lambda code, language="python": {"output": f"Executed {language} code", "success": True},
    )

    registry.register(
        ReActTool(
            name="data_analysis",
            description="Analyze data and produce statistics",
            action_type="tool_call",
            parameters_schema={"data_source": "string", "analysis_type": "string"},
        ),
    )

    registry.register(
        ReActTool(
            name="subagent_delegate",
            description="Delegate task to a sub-agent",
            action_type="subagent_call",
            parameters_schema={"agent_id": "string", "task": "string"},
        ),
    )

    return registry