"""沙箱内执行小段 Python 代码, 用于数值计算、单位换算、字符串处理.

安全约束 (best-effort, NOT a real sandbox):
    - 限制最大执行时长 (signal.SIGALRM 仅 POSIX 可用; Windows 用 threading 超时降级).
    - 禁止导入 os.system / subprocess / socket 等高危模块的非白名单符号.
    - 仅允许 stdout 捕获作为输出.

更严的隔离请使用项目根目录 ``app/cosight/tool/interpreters/subprocess_interpreter.py``,
该模块自带 subprocess + 资源限制.
"""
from __future__ import annotations

import io
import multiprocessing as mp
import textwrap
import traceback
from contextlib import redirect_stderr, redirect_stdout
from typing import Any

from app.core.schemas import ErrorInfo, ToolResult
from app.core.tools.base_tool import BaseTool

_FORBIDDEN_TOKENS = (
    "subprocess",
    "socket",
    "__import__",
    "os.system",
    "os.popen",
    "open(\"/etc",
    "shutil.rmtree",
)


def _run_in_subprocess(code: str, queue: "mp.Queue[Any]") -> None:
    """在子进程内执行用户代码, 把 (status, payload) 放回队列."""
    import builtins as _b  # noqa: F401  pylint: disable=unused-import

    buf_out = io.StringIO()
    buf_err = io.StringIO()
    try:
        with redirect_stdout(buf_out), redirect_stderr(buf_err):
            exec(compile(code, "<nexasight-code>", "exec"), {"__name__": "__sandbox__"})
        queue.put((True, {"stdout": buf_out.getvalue(), "stderr": buf_err.getvalue()}))
    except Exception:  # noqa: BLE001
        queue.put((False, {
            "stdout": buf_out.getvalue(),
            "stderr": buf_err.getvalue(),
            "traceback": traceback.format_exc(limit=4),
        }))


class CodeInterpreterTool(BaseTool):
    name: str = "code_interpreter"
    description: str = (
        "Run a short Python snippet (single file, stdout captured) for arithmetic, "
        "string parsing, JSON munging. NOT for I/O, network or filesystem mutation. "
        "Always print() the final value."
    )
    timeout_seconds: int = 15

    def run(self, code: str, timeout: int | None = None, **_: Any) -> ToolResult:  # type: ignore[override]
        code = textwrap.dedent(str(code or "")).strip()
        if not code:
            return self._fail("empty code")
        for token in _FORBIDDEN_TOKENS:
            if token in code:
                return self._fail(f"forbidden token detected: {token!r}")

        timeout_s = int(timeout or self.timeout_seconds)
        # 用 spawn 防止继承父进程的全局状态
        ctx = mp.get_context("spawn")
        queue: "mp.Queue[Any]" = ctx.Queue(maxsize=1)
        proc = ctx.Process(target=_run_in_subprocess, args=(code, queue))
        proc.start()
        proc.join(timeout=timeout_s)
        if proc.is_alive():
            proc.terminate()
            proc.join(timeout=2)
            return self._fail(f"timeout after {timeout_s}s")
        try:
            ok, payload = queue.get_nowait()
        except Exception:
            return self._fail("subprocess produced no output (likely OOM or crash)")
        if not ok:
            return self._fail(
                "execution error\n"
                + (payload.get("traceback") or "")
                + "\nSTDERR:\n"
                + (payload.get("stderr") or ""),
            )
        return ToolResult(tool_name=self.name, success=True, output=payload)

    def _fail(self, msg: str) -> ToolResult:
        return ToolResult(
            tool_name=self.name,
            success=False,
            output=None,
            error=ErrorInfo(code="RECOVERABLE", message=msg),
        )
