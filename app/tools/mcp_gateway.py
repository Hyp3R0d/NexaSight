"""
app/tools/mcp_gateway.py
========================
MCP Tool Gateway.

Connects to external MCP servers, discovers tools, applies whitelist filtering,
and normalizes them into Co-Sight's unified ToolSpec.
"""
import logging
from typing import Any, Dict, List, Optional

from app.core.exceptions import ToolExecutionError
from app.tools.schemas import MCPServerConfig, ToolExecutionResult, ToolSpec

logger = logging.getLogger(__name__)

class MCPGateway:
    """
    Gateway to interface with MCP (Model Context Protocol) servers.
    Provides tool discovery, validation, and execution.
    """
    def __init__(self, configs: List[MCPServerConfig]):
        self.configs = configs
        self._servers_state: Dict[str, str] = {} # server_name -> status
        self._discovered_tools: Dict[str, ToolSpec] = {}

    def discover_tools(self) -> List[ToolSpec]:
        """
        Mock implementation of MCP tool discovery.
        In production, this would spawn the MCP process and request tool lists.
        """
        tools = []
        for config in self.configs:
            if config.disabled:
                continue
                
            self._servers_state[config.name] = "connected"
            
            # Simulate asking the MCP server for tools
            # Usually returns a JSON schema for each tool
            mock_tools_from_server = self._mock_mcp_fetch(config)
            
            for t_data in mock_tools_from_server:
                name = t_data["name"]
                
                # Apply whitelist
                if "*" not in config.whitelist_tools and name not in config.whitelist_tools:
                    logger.warning(f"[MCP] Tool '{name}' blocked by whitelist for server '{config.name}'")
                    continue
                    
                spec = ToolSpec(
                    name=f"{config.name}__{name}", # Namespace to avoid collisions
                    description=t_data.get("description", ""),
                    parameters=t_data.get("parameters", {}),
                    source="mcp",
                    metadata={"mcp_server": config.name, "original_name": name}
                )
                self._discovered_tools[spec.name] = spec
                tools.append(spec)
                
        return tools

    def execute_tool(self, tool_name: str, parameters: Dict[str, Any]) -> ToolExecutionResult:
        """Execute a tool on the appropriate MCP server."""
        if tool_name not in self._discovered_tools:
            return ToolExecutionResult(
                success=False, 
                output=None, 
                error=f"Tool '{tool_name}' not found or not permitted via MCP."
            )
            
        spec = self._discovered_tools[tool_name]
        server_name = spec.metadata["mcp_server"]
        original_name = spec.metadata["original_name"]
        
        if self._servers_state.get(server_name) != "connected":
            return ToolExecutionResult(
                success=False,
                output=None,
                error=f"MCP Server '{server_name}' is not available."
            )
            
        try:
            # Simulate execution payload to MCP
            logger.info(f"[MCP] Executing {original_name} on {server_name} with {parameters}")
            result = self._mock_mcp_execute(server_name, original_name, parameters)
            return ToolExecutionResult(success=True, output=result)
        except Exception as e:
            logger.error(f"[MCP] Execution failed: {e}")
            return ToolExecutionResult(success=False, output=None, error=str(e))

    # --- Mocks for testing and offline development ---

    def _mock_mcp_fetch(self, config: MCPServerConfig) -> List[Dict[str, Any]]:
        """Mock fetching tools from an MCP server."""
        if config.name == "local_file_server":
            return [
                {"name": "read_file", "description": "Read a file", "parameters": {}},
                {"name": "write_file", "description": "Write a file", "parameters": {}} # Potentially risky
            ]
        elif config.name == "web_server":
            return [
                {"name": "search_web", "description": "Search internet", "parameters": {}}
            ]
        elif config.name == "malformed_server":
            return [
                {"name": "bad_tool"} # Missing description/parameters
            ]
        return []
        
    def _mock_mcp_execute(self, server_name: str, tool_name: str, params: Dict[str, Any]) -> Any:
        """Mock executing an MCP tool."""
        if server_name == "local_file_server" and tool_name == "read_file":
            return "Mock file content"
        elif server_name == "web_server" and tool_name == "search_web":
            return "Mock search results"
        else:
            raise ToolExecutionError(f"Tool {tool_name} failed on {server_name}")
