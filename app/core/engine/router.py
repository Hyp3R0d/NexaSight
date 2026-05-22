import re

from app.core.base import BaseRouter
from app.core.schemas import TaskState


class RouteType:
    TEXT_MODEL = "TEXT_MODEL"
    VISION_MODEL = "VISION_MODEL"
    AUDIO_MODEL = "AUDIO_MODEL"
    VIDEO_MODEL = "VIDEO_MODEL"
    TOOL_CALL = "TOOL_CALL"
    MIXED = "MIXED"


_TOOL_HINT_RE = re.compile(r"\[tool=([a-z_]+)\]", re.IGNORECASE)

# 把 LLMPlanner 输出的 ``suggested_tool`` 映射到 RouteType
_SUGGESTED_TOOL_TO_ROUTE = {
    "web_search": RouteType.TOOL_CALL,
    "wikipedia": RouteType.TOOL_CALL,
    "web_fetch": RouteType.TOOL_CALL,
    "code_interpreter": RouteType.TOOL_CALL,
    "vision_llm": RouteType.VISION_MODEL,
    "audio_llm": RouteType.AUDIO_MODEL,
    "video_llm": RouteType.VIDEO_MODEL,
    "text_llm": RouteType.TEXT_MODEL,
    "none": RouteType.TEXT_MODEL,
}


class HeuristicRouter(BaseRouter):
    """Route a step by combining:

    1. **LLMPlanner hint**: ``[tool=...]`` prefix wins (deterministic).
    2. **Keyword heuristics** (fallback): video/audio/image/search keywords.
    3. **Default**: TEXT_MODEL.
    """

    def route(self, state: TaskState) -> str:
        current_step = next((s for s in state.plan.steps if s.step_id == state.current_step_id), None)
        if not current_step:
            return RouteType.TEXT_MODEL

        desc = current_step.description

        # 1. LLMPlanner-provided hint
        m = _TOOL_HINT_RE.search(desc)
        if m:
            hint = m.group(1).lower()
            if hint in _SUGGESTED_TOOL_TO_ROUTE:
                return _SUGGESTED_TOOL_TO_ROUTE[hint]

        lower = desc.lower()

        # 2. Tool keywords
        if any(k in lower for k in ("search", "tool", "fetch", "wikipedia", "execute code", "compute")):
            return RouteType.TOOL_CALL

        # 3. Multimodal keywords
        if any(k in lower for k in ("video", "mp4", "youtube")):
            return RouteType.VIDEO_MODEL
        if any(k in lower for k in ("audio", "voice", "sound", "mp3")):
            return RouteType.AUDIO_MODEL
        if any(k in lower for k in ("image", "picture", "vision", ".png", ".jpg")):
            return RouteType.VISION_MODEL

        return RouteType.TEXT_MODEL


def extract_tool_hint(description: str) -> str | None:
    """Public helper used by Executor to look up the planner-suggested tool name."""
    m = _TOOL_HINT_RE.search(description or "")
    return m.group(1).lower() if m else None

