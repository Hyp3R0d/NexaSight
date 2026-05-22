"""Competition Task Runner: executes tasks and generates result.jsonl.

Reads task definitions, executes them through the NexaSight engine,
and outputs results in the required JSONL format.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import time
import traceback
import uuid
from pathlib import Path
from typing import Any, Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.schemas import AgentRequest, AgentResponse
from app.core.observability.logger import get_trace_id, set_trace_id

logger = logging.getLogger(__name__)


class CompetitionRunner:
    """Runs competition tasks and generates result.jsonl output."""

    def __init__(self, engine, output_path: str = "result.jsonl"):
        """
        Args:
            engine: A callable that takes (task_description, request_id) and returns AgentResponse.
                    Or a CoSight instance with an execute() method.
            output_path: Path to write the result.jsonl file.
        """
        self.engine = engine
        self.output_path = Path(output_path)
        self.results: list[dict[str, Any]] = []

    def run_task(self, task_id: str, question: str, *,
                 attachments: Optional[list[str]] = None) -> dict[str, Any]:
        """Execute a single competition task.

        Args:
            task_id: Unique task identifier.
            question: The question/task text.
            attachments: Optional list of file paths or URLs to attach.

        Returns:
            Dict with task_id, Question, model_answer, reasoning_trace.
        """
        set_trace_id(task_id)
        logger.info(f"Running task {task_id}: {question[:100]}...")

        # Build the query with any attachments
        query = question
        if attachments:
            attachment_text = " ".join(attachments)
            query = f"{question}\n\nAttachments: {attachment_text}"

        start_time = time.time()
        reasoning_steps = []

        try:
            # Execute through the engine
            if hasattr(self.engine, 'execute'):
                # CoSight-style interface
                response = self.engine.execute(query, use_v2_engine=True)
            else:
                # Direct callable interface
                request = AgentRequest(
                    request_id=task_id,
                    task_description=query,
                )
                response = self.engine(request)

            elapsed = time.time() - start_time

            # Extract answer and reasoning
            if isinstance(response, AgentResponse):
                model_answer = response.final_answer or ""
                error_info = response.error.message if response.error and not response.success else None
            elif isinstance(response, str):
                model_answer = response
                error_info = None
            elif isinstance(response, dict):
                model_answer = response.get("answer", response.get("final_answer", str(response)))
                error_info = response.get("error")
            else:
                model_answer = str(response)
                error_info = None

            # Build reasoning trace from execution metadata
            reasoning_trace = self._build_reasoning_trace(
                response, reasoning_steps, elapsed, error_info
            )

            result = {
                "task_id": task_id,
                "Question": question,
                "model_answer": str(model_answer).strip(),
                "reasoning_trace": reasoning_trace,
            }

            logger.info(f"Task {task_id} completed in {elapsed:.1f}s: answer={model_answer[:80]}...")
            return result

        except Exception as e:
            elapsed = time.time() - start_time
            error_trace = traceback.format_exc()
            logger.error(f"Task {task_id} failed after {elapsed:.1f}s: {e}")

            result = {
                "task_id": task_id,
                "Question": question,
                "model_answer": f"Error: {str(e)}",
                "reasoning_trace": f"Task failed after {elapsed:.1f}s\nError: {str(e)}\n\nTraceback:\n{error_trace}",
            }
            return result

    def run_batch(self, tasks: list[dict[str, str]]) -> list[dict[str, Any]]:
        """Run multiple tasks in sequence.

        Args:
            tasks: List of dicts with keys: task_id, question, [attachments]

        Returns:
            List of result dicts.
        """
        results = []
        for i, task in enumerate(tasks):
            task_id = task.get("task_id", str(uuid.uuid4()))
            question = task["question"]
            attachments = task.get("attachments", [])

            logger.info(f"=== Task {i+1}/{len(tasks)}: {task_id} ===")
            result = self.run_task(task_id, question, attachments=attachments)
            results.append(result)
            self.results.append(result)

        return results

    def save_results(self, results: Optional[list[dict]] = None, append: bool = False):
        """Save results to result.jsonl.

        Args:
            results: Results to save (defaults to self.results).
            append: If True, append to existing file.
        """
        to_save = results or self.results
        if not to_save:
            logger.warning("No results to save")
            return

        mode = "a" if append else "w"
        with open(self.output_path, mode, encoding="utf-8") as f:
            for result in to_save:
                f.write(json.dumps(result, ensure_ascii=False) + "\n")

        logger.info(f"Saved {len(to_save)} results to {self.output_path}")

    @staticmethod
    def _build_reasoning_trace(response, reasoning_steps: list, elapsed: float,
                               error_info: Optional[str] = None) -> str:
        """Build a human-readable reasoning trace string."""
        parts = []

        if error_info:
            parts.append(f"Error: {error_info}")

        if reasoning_steps:
            for i, step in enumerate(reasoning_steps, 1):
                parts.append(f"{i}. {step}")

        parts.append(f"\nCompleted in {elapsed:.1f}s")

        # Extract trace_id for reference
        trace_id = get_trace_id()
        if trace_id:
            parts.append(f"Trace ID: {trace_id}")

        return "\n".join(parts) if parts else "No reasoning trace available."


def load_tasks_from_jsonl(path: str) -> list[dict[str, str]]:
    """Load tasks from a JSONL file with task_id and question fields."""
    tasks = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                data = json.loads(line)
                tasks.append({
                    "task_id": data.get("task_id", str(uuid.uuid4())),
                    "question": data["question"],
                    "attachments": data.get("attachments", []),
                })
    return tasks


def load_tasks_from_list(path: str) -> list[dict[str, str]]:
    """Load tasks from a plain text file (one question per line)."""
    tasks = []
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            line = line.strip()
            if line:
                tasks.append({
                    "task_id": str(uuid.uuid4()),
                    "question": line,
                })
    return tasks


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="NexaSight Competition Runner")
    parser.add_argument("--tasks", required=True, help="Path to tasks file (JSONL or TXT)")
    parser.add_argument("--output", default="result.jsonl", help="Output result.jsonl path")
    parser.add_argument("--format", choices=["jsonl", "txt"], default="auto",
                        help="Input file format (default: auto-detect)")
    parser.add_argument("--api-key", help="DashScope API key")
    args = parser.parse_args()

    # Set API key
    if args.api_key:
        os.environ["DASHSCOPE_API_KEY"] = args.api_key

    # Detect format
    fmt = args.format
    if fmt == "auto":
        fmt = "jsonl" if args.tasks.endswith(".jsonl") else "txt"

    # Load tasks
    if fmt == "jsonl":
        tasks = load_tasks_from_jsonl(args.tasks)
    else:
        tasks = load_tasks_from_list(args.tasks)

    logger.info(f"Loaded {len(tasks)} tasks from {args.tasks}")

    # Initialize engine
    from CoSight import CoSight
    engine = CoSight(None, None, None, None)

    # Run
    runner = CompetitionRunner(engine=engine, output_path=args.output)
    results = runner.run_batch(tasks)
    runner.save_results(results)

    # Summary
    success = sum(1 for r in results if not r["model_answer"].startswith("Error:"))
    print(f"\n=== Summary ===")
    print(f"Total tasks: {len(results)}")
    print(f"Successful: {success}")
    print(f"Failed: {len(results) - success}")
    print(f"Results saved to: {args.output}")
