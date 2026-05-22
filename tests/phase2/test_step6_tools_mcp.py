"""
Tests for Step 6: Tools, MCP Gateway, and Qwen-Agent Adapter
============================================================
"""
import pytest

from app.tools.schemas import MCPServerConfig, ToolExecutionResult
from app.tools.mcp_gateway import MCPGateway
from app.providers.qwen_adapter import QwenAgentAdapter

def test_qwen_adapter_discovery_and_execution():
    adapter = QwenAgentAdapter()
    tools = adapter.get_tools()
    
    # Should discover mock tools
    assert len(tools) == 2
    names = [t.name for t in tools]
    assert "qwen__code_interpreter" in names
    assert "qwen__image_gen" in names
    
    # Test execution
    res1 = adapter.execute_tool("qwen__code_interpreter", {"code": "print('hello')"})
    assert res1.success is True
    assert res1.output == "Code execution success"
    
    # Invalid tool
    res2 = adapter.execute_tool("qwen__unknown", {})
    assert res2.success is False
    assert "Tool not found" in res2.error

def test_mcp_gateway_discovery_and_whitelist():
    config1 = MCPServerConfig(
        name="local_file_server", 
        command="mock",
        whitelist_tools=["read_file"] # Write file is blocked
    )
    config2 = MCPServerConfig(
        name="web_server",
        command="mock",
        whitelist_tools=["*"] # All allowed
    )
    
    gateway = MCPGateway(configs=[config1, config2])
    tools = gateway.discover_tools()
    
    names = [t.name for t in tools]
    # 'write_file' should be blocked by whitelist
    assert "local_file_server__read_file" in names
    assert "local_file_server__write_file" not in names
    assert "web_server__search_web" in names

def test_mcp_gateway_execution():
    config = MCPServerConfig(name="web_server", command="mock")
    gateway = MCPGateway(configs=[config])
    gateway.discover_tools()
    
    res = gateway.execute_tool("web_server__search_web", {"query": "test"})
    assert res.success is True
    assert res.output == "Mock search results"
    
    # Unavailable server / missing tool
    res2 = gateway.execute_tool("unknown_server__tool", {})
    assert res2.success is False

def test_mcp_gateway_malformed_schema():
    config = MCPServerConfig(name="malformed_server", command="mock")
    gateway = MCPGateway(configs=[config])
    
    # Should not crash on malformed tools returned by MCP
    tools = gateway.discover_tools()
    assert len(tools) == 1
    assert tools[0].name == "malformed_server__bad_tool"
    # Should default parameters to empty dict
    assert tools[0].parameters == {}
