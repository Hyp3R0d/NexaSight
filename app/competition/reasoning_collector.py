"""把 Co-Sight 执行过程聚合成 ``reasoning_trace`` 字符串.

策略:
1. 订阅 ``plan_report_event_manager`` 的 ``plan_process`` / ``plan_result`` 事件,
   按时间顺序累积每一步的 status / notes / tool_calls.
2. 同时支持手工 ``record_step()`` 注入 (供 V2 引擎/MCP 网关在没有 Plan 实例时使用).
3. ``render()`` 统一输出一段 numbered 文本, 符合赛事示例 ``"1. ..."`` 形式.

线程安全: 内部使用 ``threading.Lock``, 可在多步骤并发执行时安全收集.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class TraceEntry:
    seq: int
    timestamp: str
    kind: str  # plan_create / plan_process / tool_call / plan_result / manual
    title: str
    detail: str = ""
    status: Optional[str] = None
    tool_name: Optional[str] = None


class ReasoningCollector:
    def __init__(self, plan_id: str, *, source: str = "cosight"):
        self.plan_id = plan_id
        self.source = source
        self._entries: List[TraceEntry] = []
        self._lock = threading.Lock()
        self._seen_tool_calls: Dict[str, int] = {}
        self._final_summary: Optional[str] = None
        self._subscribed: bool = False
        # 缓存 Plan 第一次到达时的 title (避免每次 plan_process 都重复)
        self._known_title: Optional[str] = None

    # --- subscription ----------------------------------------------------
    def attach_to_event_manager(self) -> None:
        """订阅 plan_report_event_manager 以自动捕获 Co-Sight V1 执行轨迹."""
        if self._subscribed:
            return
        try:
            from app.cosight.task.plan_report_manager import plan_report_event_manager
        except ImportError:
            return  # V1 引擎不可用时直接放弃 (V2 路径下 record_step 即可)
        plan_report_event_manager.subscribe("plan_process", self.plan_id, self._on_plan_process)
        plan_report_event_manager.subscribe("plan_result", self.plan_id, self._on_plan_result)
        self._subscribed = True

    def detach_from_event_manager(self) -> None:
        if not self._subscribed:
            return
        try:
            from app.cosight.task.plan_report_manager import plan_report_event_manager
        except ImportError:
            return
        plan_report_event_manager.unsubscribe("plan_process", self.plan_id, self._on_plan_process)
        plan_report_event_manager.unsubscribe("plan_result", self.plan_id, self._on_plan_result)
        self._subscribed = False

    # --- callbacks -------------------------------------------------------
    def _on_plan_process(self, plan: Any) -> None:
        try:
            with self._lock:
                if self._known_title is None and getattr(plan, "title", ""):
                    self._known_title = plan.title
                    self._append_locked(
                        kind="plan_create",
                        title=f"创建任务计划: {plan.title}",
                        detail=getattr(plan, "format", lambda: "")() or "",
                    )
                # 扫描每个 step 当前 status / notes / tool_calls
                steps = list(getattr(plan, "steps", []) or [])
                statuses = getattr(plan, "step_statuses", {}) or {}
                notes_map = getattr(plan, "step_notes", {}) or {}
                tool_calls_map = getattr(plan, "step_tool_calls", {}) or {}
                for idx, step in enumerate(steps):
                    status = statuses.get(step)
                    note = (notes_map.get(step) or "").strip()
                    # 仅在状态变化或首次出现 in_progress/completed 时写入
                    if status in ("in_progress", "completed", "blocked") and self._should_record_status(idx, status):
                        self._append_locked(
                            kind="plan_process",
                            title=f"步骤 #{idx + 1} [{status}] {step}",
                            detail=note[:1200] if note else "",
                            status=status,
                        )
                    # 工具调用增量
                    self._merge_tool_calls_locked(idx, tool_calls_map.get(step) or [])
        except Exception as exc:  # 收集层不能反噬主流程
            self._append(
                kind="manual",
                title="[collector_warn] plan_process 解析失败",
                detail=repr(exc),
            )

    def _on_plan_result(self, plan: Any) -> None:
        try:
            result = getattr(plan, "result", "") or ""
            with self._lock:
                self._final_summary = str(result)
                self._append_locked(
                    kind="plan_result",
                    title="Final Plan Summary",
                    detail=str(result)[:2000],
                )
        except Exception as exc:
            self._append(
                kind="manual",
                title="[collector_warn] plan_result 解析失败",
                detail=repr(exc),
            )

    # --- manual hooks ----------------------------------------------------
    def record_step(self, title: str, detail: str = "", *, kind: str = "manual") -> None:
        self._append(kind=kind, title=title, detail=detail)

    def record_tool_call(self, tool_name: str, args: str, result: str | None = None) -> None:
        self._append(
            kind="tool_call",
            title=f"调用工具 {tool_name}",
            detail=f"args={args[:600]}\nresult={(result or '')[:1000]}",
            tool_name=tool_name,
        )

    # --- rendering -------------------------------------------------------
    @property
    def final_summary(self) -> Optional[str]:
        return self._final_summary

    def render(self, *, max_entries: int = 60, max_chars: int = 8000) -> str:
        with self._lock:
            entries = list(self._entries)
        if not entries:
            return ""
        if len(entries) > max_entries:
            head = entries[: max_entries // 2]
            tail = entries[-(max_entries - len(head)):]
            entries = head + [TraceEntry(
                seq=-1,
                timestamp="-",
                kind="manual",
                title=f"... 中间省略 {len(self._entries) - max_entries} 条 ...",
            )] + tail
        lines: List[str] = []
        for i, e in enumerate(entries, 1):
            prefix = f"{i}. [{e.timestamp}] [{e.kind}]"
            line = f"{prefix} {e.title}"
            if e.detail:
                trimmed = e.detail.replace("\n", " ⏎ ").strip()
                line += f"  ⇒ {trimmed}"
            lines.append(line)
        text = "\n".join(lines)
        if len(text) > max_chars:
            text = text[: max_chars - 50] + f"\n... [reasoning_trace truncated at {max_chars} chars] ..."
        return text

    # --- internal --------------------------------------------------------
    def _append(self, *, kind: str, title: str, detail: str = "", **kwargs) -> None:
        with self._lock:
            self._append_locked(kind=kind, title=title, detail=detail, **kwargs)

    def _append_locked(self, *, kind: str, title: str, detail: str = "", **kwargs) -> None:
        seq = len(self._entries) + 1
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S.%f")[:-3]
        self._entries.append(
            TraceEntry(
                seq=seq,
                timestamp=ts,
                kind=kind,
                title=title.strip(),
                detail=detail.strip(),
                status=kwargs.get("status"),
                tool_name=kwargs.get("tool_name"),
            )
        )

    def _should_record_status(self, idx: int, status: str) -> bool:
        key = f"__status_{idx}"
        prev = self._seen_tool_calls.get(key)
        if prev == status:
            return False
        self._seen_tool_calls[key] = status
        return True

    def _merge_tool_calls_locked(self, idx: int, calls: List[Dict[str, Any]]) -> None:
        seen_key = f"__tcs_{idx}"
        prev_count = self._seen_tool_calls.get(seen_key, 0)
        if not isinstance(prev_count, int):
            prev_count = 0
        if len(calls) <= prev_count:
            return
        for call in calls[prev_count:]:
            self._append_locked(
                kind="tool_call",
                title=f"步骤 #{idx + 1} 调用 {call.get('tool_name', '?')}",
                detail=(
                    f"args={str(call.get('tool_args', ''))[:500]}\n"
                    f"result={str(call.get('tool_result', '') or '')[:800]}"
                ),
                tool_name=call.get("tool_name"),
            )
        self._seen_tool_calls[seen_key] = len(calls)
