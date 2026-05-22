"""V2 Executor: tool-aware + multimodal-aware step runner.

升级要点 (vs. 之前的 mock 版本):
- 当 Router 返回 ``TOOL_CALL`` 时, 通过 ``ToolManager.get_tool(name)`` 真正调度
  内置工具 (``web_search`` / ``wikipedia`` / ``web_fetch`` / ``code_interpreter`` ...).
- 工具调用所需参数由 ``ArgInferer`` 从步骤描述启发式抽出
  (URL / wikipedia 词条名 / Python 代码块 / 普通查询串).
- 多模态分支沿用 model_provider 的 understand_*; 路由失配时退化为纯文本.
- 任意未被识别的工具 / 失败 -> ``RECOVERABLE`` 错误, 触发 Planner replan.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional

from app.core.base import BaseExecutor
from app.core.engine.router import RouteType, extract_tool_hint
from app.core.exceptions import ToolExecutionError
from app.core.models.schemas import ModelRequest
from app.core.schemas import ErrorInfo, ExecutionResult, TaskState, ToolCall

logger = logging.getLogger(__name__)

_CODE_FENCE_RE = re.compile(r"```(?:python)?\s*([\s\S]+?)```", re.IGNORECASE)
_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_WIKI_QUERY_RE = re.compile(r"wikipedia\s*(?:article|page|entry)?\s*(?:on|for|about|of|:)?\s*([\w\s\-'\.,]+)", re.IGNORECASE)


class DefaultExecutor(BaseExecutor):
    """Tool-aware multimodal step executor."""

    def __init__(self, model_provider=None, tool_registry=None):
        self.model_provider = model_provider
        self.tool_registry = tool_registry

    # ------------------------------------------------------------------
    def execute_step(self, step_id: str, state: TaskState, route: str = RouteType.TEXT_MODEL) -> ExecutionResult:
        step = next((s for s in state.plan.steps if s.step_id == step_id), None)
        if not step:
            return self._fatal(f"step_id '{step_id}' not in plan")

        try:
            logger.info("executor.step step=%s route=%s desc=%s", step_id, route, step.description[:120])

            if route == RouteType.TOOL_CALL:
                output = self._dispatch_tool(step.description, state)
            elif route == RouteType.VISION_MODEL:
                output = self._dispatch_vision(step.description, state)
            elif route == RouteType.AUDIO_MODEL:
                output = self._dispatch_audio(step.description, state)
            elif route == RouteType.VIDEO_MODEL:
                output = self._dispatch_video(step.description, state)
            else:
                output = self._dispatch_text(step.description, state)

            return ExecutionResult(status="success", result_data=output)

        except ToolExecutionError as tee:
            logger.warning("executor.recoverable step=%s err=%s", step_id, tee)
            return self._recoverable(str(tee))
        except Exception as exc:  # noqa: BLE001
            logger.exception("executor.fatal step=%s", step_id)
            return self._fatal(f"{type(exc).__name__}: {exc}")

    # ------------------------------------------------------------------
    # Tool dispatch
    # ------------------------------------------------------------------
    def _dispatch_tool(self, description: str, state: TaskState) -> Any:
        if not self.tool_registry:
            # 向后兼容: 旧测试 / 极简联调环境没注册任何工具时, 退化为模拟字符串输出
            # (保留 "Simulated Tool output for: ..." 前缀, 维持 baseline 测试契约).
            return f"Simulated Tool output for: {description}"

        tool_name = extract_tool_hint(description) or self._guess_tool_from_desc(description)
        if not tool_name:
            raise ToolExecutionError(f"Cannot infer tool for step: {description[:80]}")

        try:
            tool = self.tool_registry.get_tool(tool_name)
        except ToolExecutionError:
            raise ToolExecutionError(f"unknown or unregistered tool: {tool_name}")

        args = ArgInferer.infer(tool_name, description, state)
        logger.info("executor.tool name=%s args_keys=%s", tool_name, list(args.keys()))
        result = tool.run(**args)
        if not result.success:
            err_msg = (result.error.message if result.error else "tool returned non-success")
            raise ToolExecutionError(f"tool '{tool_name}' failed: {err_msg}")
        return {
            "tool": tool_name,
            "args": args,
            "output": result.output,
        }

    # ------------------------------------------------------------------
    # Modality dispatch (uses model_provider)
    # ------------------------------------------------------------------
    def _dispatch_text(self, description: str, state: TaskState) -> str:
        if not self.model_provider:
            return f"Simulated Text output for: {description}"
        # 把之前已完成步骤的输出作为简化上下文塞进 system
        prior = self._format_prior_results(state)
        req = ModelRequest(
            system_prompt=(
                "You are NexaSight's executor. Use the prior step outputs (if any) to answer "
                "the current step concisely. If the step asks for a final answer, prefix it with "
                "'FINAL ANSWER:'."
            ),
            messages=[
                {"role": "user", "content": f"Prior step results:\n{prior}\n\nCurrent step:\n{description}"},
            ],
            temperature=0.2,
        )
        resp = self.model_provider.generate_text(req)
        return resp.content

    def _dispatch_vision(self, description: str, state: TaskState) -> str:
        if not self.model_provider:
            return f"[mock-vision] {description}"
        images = self._collect_fragments(state, modality="image")
        urls_in_desc = _URL_RE.findall(description)
        images = list({*images, *urls_in_desc})
        if not images:
            return self._dispatch_text(description, state)
        req = ModelRequest(messages=[{"role": "user", "content": description}], temperature=0.2)
        return self.model_provider.understand_image(req, images).content

    def _dispatch_audio(self, description: str, state: TaskState) -> str:
        if not self.model_provider:
            return f"[mock-audio] {description}"
        audios = self._collect_fragments(state, modality="audio")
        if not audios:
            return self._dispatch_text(description, state)
        req = ModelRequest(messages=[{"role": "user", "content": description}], temperature=0.2)
        return self.model_provider.understand_audio(req, audios).content

    def _dispatch_video(self, description: str, state: TaskState) -> str:
        if not self.model_provider:
            return f"[mock-video] {description}"
        videos = self._collect_fragments(state, modality="video") or self._collect_fragments(state, modality="image")
        if not videos:
            return self._dispatch_text(description, state)
        req = ModelRequest(messages=[{"role": "user", "content": description}], temperature=0.2)
        return self.model_provider.understand_video(req, videos).content

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _collect_fragments(state: TaskState, modality: str) -> list[str]:
        urls: list[str] = []
        for ctx in state.global_context.values():
            fragments = getattr(ctx, "fragments", None)
            if not fragments:
                continue
            for f in fragments:
                if getattr(f, "modality", None) == modality:
                    urls.append(str(f.content))
        return urls

    @staticmethod
    def _format_prior_results(state: TaskState) -> str:
        if not state.completed_steps_results:
            return "(none)"
        chunks: list[str] = []
        for sid, res in state.completed_steps_results.items():
            payload = res.result_data
            if isinstance(payload, (dict, list)):
                payload = json.dumps(payload, ensure_ascii=False)[:1200]
            else:
                payload = str(payload)[:1200]
            chunks.append(f"- {sid}: {payload}")
        return "\n".join(chunks)

    @staticmethod
    def _guess_tool_from_desc(description: str) -> Optional[str]:
        d = description.lower()
        if "wikipedia" in d or "wiki" in d:
            return "wikipedia"
        if "```" in d or "python code" in d or "compute" in d or "calculate" in d:
            return "code_interpreter"
        if _URL_RE.search(description):
            return "web_fetch"
        if "search" in d:
            return "web_search"
        return None

    @staticmethod
    def _recoverable(msg: str) -> ExecutionResult:
        return ExecutionResult(status="error", result_data=None, error=ErrorInfo(code="RECOVERABLE", message=msg))

    @staticmethod
    def _fatal(msg: str) -> ExecutionResult:
        return ExecutionResult(status="error", result_data=None, error=ErrorInfo(code="FATAL", message=msg))


class ArgInferer:
    """Turn a natural-language step description into kwargs for a specific tool.

    Heuristic — never throws; missing pieces fall back to passing the entire
    description as the dominant arg (query / url / code).
    """

    @staticmethod
    def infer(tool_name: str, description: str, state: TaskState) -> dict[str, Any]:
        if tool_name == "code_interpreter":
            return {"code": ArgInferer._extract_code(description)}
        if tool_name == "web_fetch":
            url = ArgInferer._extract_url(description, state)
            return {"url": url or description.strip()}
        if tool_name == "wikipedia":
            return {"query": ArgInferer._extract_wiki_query(description)}
        if tool_name == "web_search":
            return {"query": ArgInferer._strip_tool_hint(description).strip()}
        return {"query": ArgInferer._strip_tool_hint(description).strip()}

    @staticmethod
    def _extract_code(description: str) -> str:
        m = _CODE_FENCE_RE.search(description)
        if m:
            return m.group(1).strip()
        # 若没有代码块, 把整段作为代码送出
        return ArgInferer._strip_tool_hint(description).strip()

    @staticmethod
    def _extract_url(description: str, state: TaskState) -> Optional[str]:
        m = _URL_RE.search(description)
        if m:
            return m.group(0).rstrip(".,;)")
        # 兜底: 从已完成步骤里找 URL (例如 web_search 结果)
        for res in state.completed_steps_results.values():
            blob = json.dumps(res.result_data, ensure_ascii=False) if not isinstance(res.result_data, str) else res.result_data
            m2 = _URL_RE.search(blob)
            if m2:
                return m2.group(0).rstrip(".,;)")
        return None

    @staticmethod
    def _extract_wiki_query(description: str) -> str:
        clean = ArgInferer._strip_tool_hint(description)
        m = _WIKI_QUERY_RE.search(clean)
        if m:
            return m.group(1).strip()
        return clean.strip()

    @staticmethod
    def _strip_tool_hint(description: str) -> str:
        return re.sub(r"\[tool=[a-z_]+\]\s*", "", description, flags=re.IGNORECASE)
