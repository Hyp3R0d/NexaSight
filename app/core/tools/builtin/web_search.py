"""Web / Wikipedia 搜索工具."""
from __future__ import annotations

from typing import Any, ClassVar

from app.core.schemas import ErrorInfo, ToolResult
from app.core.tools.base_tool import BaseTool


class _BaseSearchTool(BaseTool):
    """Provide common ``ToolResult`` plumbing for search-like tools."""

    def _ok(self, payload: Any) -> ToolResult:
        return ToolResult(tool_name=self.name, success=True, output=payload)

    def _fail(self, msg: str, code: str = "RECOVERABLE") -> ToolResult:
        return ToolResult(
            tool_name=self.name,
            success=False,
            output=None,
            error=ErrorInfo(code=code, message=msg),
        )


class WebSearchTool(_BaseSearchTool):
    """通用 Web 搜索; 优先 Tavily, 次选 Bing/Baidu/DuckDuckGo (官方 SearchToolkit), 兜底 None."""

    name: str = "web_search"
    description: str = (
        "Search the public web for short factual queries. "
        "Returns a list of {title, url, snippet}. Use for current events, names, identifiers."
    )

    DEFAULT_TOPK: ClassVar[int] = 5

    def run(self, query: str, top_k: int = DEFAULT_TOPK, **_: Any) -> ToolResult:  # type: ignore[override]
        if not query or not str(query).strip():
            return self._fail("empty query")
        # 1. Tavily
        try:
            from app.cosight.tool.deep_search.searchers.tavily_search import TavilySearch

            res = TavilySearch().search(str(query), max_results=top_k)
            if res:
                return self._ok(res)
        except Exception:
            pass
        # 2. NexaSight 内置 SearchToolkit (google / bing / baidu / duckduckgo 取决于环境)
        try:
            from app.cosight.tool.search_toolkit import SearchToolkit

            tk = SearchToolkit()
            for fn_name in ("search_google", "tavily_search", "search_wiki"):
                fn = getattr(tk, fn_name, None)
                if fn is None:
                    continue
                try:
                    res = fn(str(query))
                    if res:
                        return self._ok(res)
                except Exception:
                    continue
        except Exception:
            pass
        return self._fail(
            "no search backend available (need TAVILY_API_KEY / GOOGLE_API_KEY or NexaSight SearchToolkit)"
        )


class WikipediaSearchTool(_BaseSearchTool):
    """轻量 Wikipedia 检索, 直接用 ``wikipedia`` 库."""

    name: str = "wikipedia"
    description: str = (
        "Search English Wikipedia. Returns the first matching article's summary, "
        "URL, and references count when available. Best for biographical, geographical, "
        "or company facts (e.g. ZTE corporation revisions)."
    )

    def run(self, query: str, sentences: int = 4, **_: Any) -> ToolResult:  # type: ignore[override]
        if not query or not str(query).strip():
            return self._fail("empty query")
        try:
            import wikipedia
        except ImportError:
            return self._fail("wikipedia package not installed")
        try:
            page = wikipedia.page(str(query), auto_suggest=True)
        except Exception as exc:  # disambiguation / page-not-found / network
            try:
                hits = wikipedia.search(str(query), results=5)
            except Exception:
                hits = []
            return self._fail(f"page lookup failed: {exc!r}; candidates={hits}")
        try:
            summary = wikipedia.summary(page.title, sentences=sentences)
        except Exception:
            summary = (page.content or "")[:800]
        references = []
        try:
            references = list(page.references or [])
        except Exception:
            pass
        return self._ok(
            {
                "title": page.title,
                "url": page.url,
                "summary": summary,
                "references_count": len(references),
                "categories": list(page.categories)[:20] if hasattr(page, "categories") else [],
            }
        )
