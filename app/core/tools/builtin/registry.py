"""默认 ToolRegistry 工厂.

把内置工具集合一次性挂到一个 ``ToolManager`` 上, 供 ``DefaultExecutor`` 取用.
"""
from __future__ import annotations

from typing import Iterable, Optional

from app.core.tools.base_tool import BaseTool
from app.core.tools.tool_manager import ToolManager

from .code_interpreter import CodeInterpreterTool
from .web_fetch import WebFetchTool
from .web_search import WebSearchTool, WikipediaSearchTool


def build_default_registry(
    extra_tools: Optional[Iterable[BaseTool]] = None,
    *,
    allow_all: bool = True,
) -> ToolManager:
    """构造装好所有内置工具的 ``ToolManager``.

    Args:
        extra_tools: 业务方追加的工具实例.
        allow_all: True 时 whitelist = ``["*"]`` (开发态推荐). 生产应显式枚举.
    """
    whitelist = ["*"] if allow_all else [
        "web_search",
        "wikipedia",
        "web_fetch",
        "code_interpreter",
    ]
    tm = ToolManager(whitelist=whitelist)
    tm.register(WebSearchTool())
    tm.register(WikipediaSearchTool())
    tm.register(WebFetchTool())
    tm.register(CodeInterpreterTool())
    for t in extra_tools or []:
        tm.register(t)
    return tm
