"""V2 引擎内置原子工具包.

每个工具都遵循 ``BaseTool`` 协议: ``run(**kwargs) -> ToolResult``;
统一在外部异常发生时构造 ``RECOVERABLE`` 错误码, 由 ``DefaultExecutor``
触发 ``Planner.refine_plan`` 的回退路径.

工具语义白名单 (suggested_tool → impl):
    web_search       -> WebSearchTool
    wikipedia        -> WikipediaSearchTool
    web_fetch        -> WebFetchTool
    code_interpreter -> CodeInterpreterTool

注: 这些工具优先复用 NexaSight 主目录已有的实现 (官方 Co-Sight 的 SearchToolkit 等);
找不到时退化为基于标准库的简化版, 保证测试可在离线环境跑通.
"""
from .web_search import WebSearchTool, WikipediaSearchTool
from .web_fetch import WebFetchTool
from .code_interpreter import CodeInterpreterTool
from .registry import build_default_registry

__all__ = [
    "WebSearchTool",
    "WikipediaSearchTool",
    "WebFetchTool",
    "CodeInterpreterTool",
    "build_default_registry",
]
