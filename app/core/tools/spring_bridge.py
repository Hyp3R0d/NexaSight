"""Spring AI <-> NexaSight 桥接.

提供两类能力:
1. ``SpringMCPClient``: 把 Spring AI 暴露的 MCP Server (``http://springapp/mcp``) 当 Tool 调用.
   适用场景: Java 微服务通过 Spring AI 的 ``McpServer`` 注解暴露了几个工具 (e.g.
   ``createJiraTicket``, ``queryErpInvoice``), NexaSight V2 Planner 把它们当作普通工具调度.
2. ``SpringBridgeTool``: 通用 HTTP POST 工具, 适配企业内已有 REST 风格 Java 微服务.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import requests

from app.core.schemas import ErrorInfo, ToolResult
from app.core.tools.base_tool import BaseTool


class SpringBridgeTool(BaseTool):
    """通用 HTTP 调用工具, 适配已有 SpringBoot REST 微服务."""

    name: str = "spring_bridge"
    description: str = (
        "Call a Spring Boot REST endpoint registered as an enterprise tool. "
        "Use for ERP / CRM / Jira / workflow APIs already wired into corporate auth."
    )
    timeout_seconds: int = 60

    base_url: str = ""
    auth_token: str = ""

    @classmethod
    def from_env(cls) -> "SpringBridgeTool":
        return cls(
            base_url=os.getenv("SPRING_BRIDGE_BASE_URL", ""),
            auth_token=os.getenv("SPRING_BRIDGE_TOKEN", ""),
        )

    def run(  # type: ignore[override]
        self,
        endpoint: str = "",
        method: str = "POST",
        json_body: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        **_: Any,
    ) -> ToolResult:
        if not self.base_url or not endpoint:
            return self._fail("base_url and endpoint required")
        url = self.base_url.rstrip("/") + "/" + endpoint.lstrip("/")
        headers = {"Content-Type": "application/json"}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        try:
            resp = requests.request(
                method.upper(),
                url,
                json=json_body,
                params=params,
                headers=headers,
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            return self._fail(f"spring bridge call failed: {exc!r}")
        try:
            payload: Any = resp.json()
        except ValueError:
            payload = resp.text
        return ToolResult(tool_name=self.name, success=True, output=payload)

    def _fail(self, msg: str) -> ToolResult:
        return ToolResult(
            tool_name=self.name,
            success=False,
            output=None,
            error=ErrorInfo(code="RECOVERABLE", message=msg),
        )


class SpringMCPClient(BaseTool):
    """轻量 MCP-over-HTTP 客户端, 把 Spring AI 暴露的 MCP Server 当 Tool 调用.

    协议简化版 (sufficient for Spring AI 1.0 spec):
      POST /mcp/tools/list  -> {"tools":[{"name","description","inputSchema"}, ...]}
      POST /mcp/tools/call  -> {"name", "arguments": {...}} -> {"content":[{"type":"text","text":...}]}
    """

    name: str = "spring_mcp"
    description: str = (
        "Invoke a tool exposed by a Spring AI MCP Server. `tool_name` selects the remote tool, "
        "`arguments` is the JSON body forwarded as-is."
    )
    mcp_url: str = ""
    auth_token: str = ""
    timeout_seconds: int = 60

    @classmethod
    def from_env(cls) -> "SpringMCPClient":
        return cls(
            mcp_url=os.getenv("SPRING_MCP_URL", ""),
            auth_token=os.getenv("SPRING_MCP_TOKEN", ""),
        )

    def list_remote_tools(self) -> List[Dict[str, Any]]:
        if not self.mcp_url:
            return []
        try:
            resp = requests.post(
                self.mcp_url.rstrip("/") + "/tools/list",
                json={},
                headers=self._headers(),
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            return resp.json().get("tools", []) or []
        except Exception:
            return []

    def run(self, tool_name: str = "", arguments: Optional[Dict[str, Any]] = None, **_: Any) -> ToolResult:  # type: ignore[override]
        if not self.mcp_url or not tool_name:
            return ToolResult(
                tool_name=self.name,
                success=False,
                output=None,
                error=ErrorInfo(code="RECOVERABLE", message="mcp_url and tool_name required"),
            )
        try:
            resp = requests.post(
                self.mcp_url.rstrip("/") + "/tools/call",
                json={"name": tool_name, "arguments": arguments or {}},
                headers=self._headers(),
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            return ToolResult(
                tool_name=self.name,
                success=False,
                output=None,
                error=ErrorInfo(code="RECOVERABLE", message=f"mcp tool call failed: {exc!r}"),
            )
        return ToolResult(tool_name=self.name, success=True, output=resp.json())

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.auth_token:
            h["Authorization"] = f"Bearer {self.auth_token}"
        return h
