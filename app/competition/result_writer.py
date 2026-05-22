"""按赛事规范 (result.jsonl) 原子追加写入答案."""
from __future__ import annotations

import json
import os
import tempfile
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class ResultRecord:
    """对应赛事规范的一行 JSON.

    - ``task_id`` / ``model_answer``：必填
    - ``Question`` / ``reasoning_trace``：可选但强烈建议
    """

    task_id: str
    model_answer: str
    Question: Optional[str] = None
    reasoning_trace: Optional[str] = None
    # 评审之外的内部字段 (附加于行内但不影响必选规则)
    elapsed_seconds: Optional[float] = None
    status: str = "success"
    error: Optional[str] = None
    extras: Dict[str, str] = field(default_factory=dict)

    def to_jsonl_line(self) -> str:
        payload = {k: v for k, v in asdict(self).items() if v not in (None, "", {}, [])}
        return json.dumps(payload, ensure_ascii=False)


class ResultJSONLWriter:
    """线程安全的 JSONL 追加器.

    设计要点:
    - 追加写入: 每完成一道题立刻落盘, 避免长任务中途崩溃丢失结果.
    - 进程级锁: 内置 ``threading.Lock`` 防止并发题目交错写入.
    - 幂等覆写: 若 ``task_id`` 已在文件中存在, ``upsert`` 模式会重写整个文件.
    """

    def __init__(self, output_path: str | Path):
        self.path = Path(output_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    # --- public API ---------------------------------------------------
    def append(self, record: ResultRecord) -> None:
        line = record.to_jsonl_line()
        with self._lock, self.path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
            os.fsync(f.fileno())

    def upsert(self, record: ResultRecord) -> None:
        existing = self.load_existing()
        existing[record.task_id] = record
        self._atomic_dump(list(existing.values()))

    def load_existing(self) -> Dict[str, ResultRecord]:
        if not self.path.exists():
            return {}
        out: Dict[str, ResultRecord] = {}
        for raw in self.path.read_text(encoding="utf-8").splitlines():
            raw = raw.strip()
            if not raw:
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                continue
            tid = obj.get("task_id")
            if not tid:
                continue
            out[tid] = ResultRecord(
                task_id=tid,
                model_answer=obj.get("model_answer", ""),
                Question=obj.get("Question"),
                reasoning_trace=obj.get("reasoning_trace"),
                elapsed_seconds=obj.get("elapsed_seconds"),
                status=obj.get("status", "success"),
                error=obj.get("error"),
            )
        return out

    # --- internal -----------------------------------------------------
    def _atomic_dump(self, records: List[ResultRecord]) -> None:
        tmp_fd, tmp_path = tempfile.mkstemp(
            prefix=self.path.name + ".",
            suffix=".tmp",
            dir=str(self.path.parent),
        )
        try:
            with os.fdopen(tmp_fd, "w", encoding="utf-8") as tmp:
                for rec in records:
                    tmp.write(rec.to_jsonl_line() + "\n")
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(tmp_path, self.path)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
