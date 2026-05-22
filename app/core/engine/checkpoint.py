"""LangGraph Checkpoint: file-based state persistence & resume.

Provides a FileSystemSaver compatible with LangGraph's Checkpointer interface,
plus a simple CheckpointManager for the V2 engine's TaskState.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Optional


class FileSystemSaver:
    """File-based checkpoint storage for LangGraph state persistence.

    Stores checkpoints as JSON files under a configurable directory.
    Each run gets its own subdirectory keyed by thread_id / run_id.
    """

    def __init__(self, base_dir: str = "./work_space/checkpoints"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _run_dir(self, thread_id: str) -> Path:
        d = self.base_dir / thread_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def save(self, thread_id: str, checkpoint: dict[str, Any], *, metadata: Optional[dict] = None) -> str:
        """Save a checkpoint snapshot. Returns the checkpoint file path."""
        run_dir = self._run_dir(thread_id)
        ts = int(time.time() * 1000)
        path = run_dir / f"checkpoint_{ts}.json"
        data = {"checkpoint": checkpoint, "metadata": metadata or {}, "saved_at": ts}
        path.write_text(json.dumps(data, ensure_ascii=False, default=str), encoding="utf-8")
        # Also write a "latest" pointer
        (run_dir / "latest.json").write_text(json.dumps(data, ensure_ascii=False, default=str), encoding="utf-8")
        return str(path)

    def load_latest(self, thread_id: str) -> Optional[dict[str, Any]]:
        """Load the most recent checkpoint for a given thread."""
        latest = self._run_dir(thread_id) / "latest.json"
        if not latest.exists():
            return None
        data = json.loads(latest.read_text(encoding="utf-8"))
        return data.get("checkpoint")

    def list_checkpoints(self, thread_id: str) -> list[dict[str, Any]]:
        """List all checkpoints for a thread, sorted by timestamp."""
        run_dir = self._run_dir(thread_id)
        checkpoints = []
        for f in sorted(run_dir.glob("checkpoint_*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            checkpoints.append({
                "path": str(f),
                "saved_at": data.get("saved_at"),
                "metadata": data.get("metadata", {}),
            })
        return checkpoints

    def load(self, thread_id: str, checkpoint_id: str) -> Optional[dict[str, Any]]:
        """Load a specific checkpoint by its checkpoint_id (filename without extension)."""
        path = self._run_dir(thread_id) / f"{checkpoint_id}.json"
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return data.get("checkpoint")

    def delete(self, thread_id: str, checkpoint_id: str) -> bool:
        """Delete a specific checkpoint."""
        path = self._run_dir(thread_id) / f"{checkpoint_id}.json"
        if path.exists():
            path.unlink()
            return True
        return False


class CheckpointManager:
    """High-level checkpoint manager for the V2 engine TaskState.

    Wraps FileSystemSaver with TaskState serialization/deserialization.
    """

    def __init__(self, saver: Optional[FileSystemSaver] = None):
        self.saver = saver or FileSystemSaver()

    def save_state(self, run_id: str, state, *, metadata: Optional[dict] = None) -> str:
        """Serialize and save a TaskState."""
        checkpoint = self._serialize_state(state)
        return self.saver.save(run_id, checkpoint, metadata=metadata)

    def load_state(self, run_id: str) -> Optional[dict]:
        """Load and return the raw checkpoint dict. Caller must reconstruct TaskState."""
        return self.saver.load_latest(run_id)

    @staticmethod
    def _serialize_state(state) -> dict[str, Any]:
        """Convert TaskState to a JSON-serializable dict."""
        from app.core.schemas import TaskState
        if not isinstance(state, TaskState):
            return {"raw": str(state)}

        return {
            "plan_id": state.plan_id,
            "plan": {
                "plan_id": state.plan.plan_id if state.plan else None,
                "objective": state.plan.objective if state.plan else None,
                "steps": [
                    {
                        "step_id": s.step_id,
                        "description": s.description,
                        "dependencies": list(s.dependencies) if s.dependencies else [],
                        "status": s.status,
                        "tool_calls": s.tool_calls,
                    }
                    for s in state.plan.steps
                ] if state.plan and state.plan.steps else [],
            },
            "completed_steps_results": {
                k: {
                    "status": v.status,
                    "result_data": str(v.result_data)[:2000] if v.result_data else None,
                    "error": {"code": v.error.code, "message": v.error.message} if v.error else None,
                }
                for k, v in state.completed_steps_results.items()
            },
            "current_step_id": state.current_step_id,
            "global_context": {k: str(v)[:1000] for k, v in state.global_context.items()},
            "error_history": [
                {"code": e.code, "message": e.message} for e in state.error_history
            ],
            "metadata": {
                "saved_at": time.time(),
                "total_steps": len(state.plan.steps) if state.plan else 0,
                "completed_steps": len(state.completed_steps_results),
            },
        }
