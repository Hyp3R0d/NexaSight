"""抓取单个 URL 的正文 (markdown 优先), 用于"已经知道 URL, 想读全文"的场景."""
from __future__ import annotations

from typing import Any

from app.core.schemas import ErrorInfo, ToolResult
from app.core.tools.base_tool import BaseTool


class WebFetchTool(BaseTool):
    name: str = "web_fetch"
    description: str = (
        "Fetch a known URL and return readable text (markdown when convertible). "
        "Use after a search step has pinpointed the candidate URL. NOT for blind crawling."
    )

    def run(self, url: str, max_chars: int = 6000, **_: Any) -> ToolResult:  # type: ignore[override]
        if not url or not str(url).startswith(("http://", "https://")):
            return ToolResult(
                tool_name=self.name,
                success=False,
                output=None,
                error=ErrorInfo(code="RECOVERABLE", message=f"invalid url: {url!r}"),
            )
        # 优先复用官方 NexaSight 的 fetch_website_content (会做 readability + html2markdown)
        try:
            from app.cosight.tool.scrape_website_toolkit import fetch_website_content  # type: ignore

            text = fetch_website_content(str(url))
            if text:
                return self._truncate_ok(text, max_chars)
        except Exception:
            pass
        # 兜底: 纯 requests + markdownify
        try:
            import requests

            resp = requests.get(str(url), timeout=15, headers={"User-Agent": "NexaSight/1.0"})
            resp.raise_for_status()
        except Exception as exc:
            return ToolResult(
                tool_name=self.name,
                success=False,
                output=None,
                error=ErrorInfo(code="RECOVERABLE", message=f"fetch failed: {exc!r}"),
            )
        try:
            from markdownify import markdownify

            body = markdownify(resp.text)
        except Exception:
            body = resp.text
        return self._truncate_ok(body, max_chars)

    def _truncate_ok(self, text: str, max_chars: int) -> ToolResult:
        if len(text) > max_chars:
            text = text[:max_chars] + f"\n... [truncated at {max_chars} chars]"
        return ToolResult(tool_name=self.name, success=True, output=text)
