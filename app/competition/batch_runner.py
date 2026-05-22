"""赛题批量答题主调度器.

设计要点:
- **三种执行后端**:
  * ``cosight_v1``: 调用官方 Co-Sight 引擎 (需 LLM api_key, 出真实答案).
  * ``nexasight_v2``: 调用 NexaSight V2 计算图 (新引擎, 接 DashScope).
  * ``mock``: 用启发式占位生成器, 仅校验 JSONL 结构 + 流程联通性.
- **断点续跑**: 读取已有 result.jsonl, 默认跳过已答 task_id (``--resume`` 模式).
- **失败隔离**: 单题异常被吞掉并记入 ``status="error"`` 的占位行, 不阻断后续题目.
- **可观测**: 每题写入独立 reasoning_trace, 同时把进度打到 logger.
"""
from __future__ import annotations

import logging
import os
import time
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional

from .answer_extractor import extract_model_answer
from .reasoning_collector import ReasoningCollector
from .result_writer import ResultJSONLWriter, ResultRecord
from .xlsx_loader import CompetitionQuestion, load_competition_xlsx

logger = logging.getLogger(__name__)

Backend = str  # "cosight_v1" | "nexasight_v2" | "mock"


@dataclass
class BatchRunConfig:
    xlsx_path: Path
    output_path: Path
    log_dir: Path
    backend: Backend = "cosight_v1"
    resume: bool = True
    max_questions: Optional[int] = None
    only_task_ids: Optional[List[str]] = None
    workspace_root: Optional[Path] = None
    # 每题硬超时 (秒); 0 表示禁用 (依赖底层 LLM timeout).
    per_task_timeout: float = 0.0
    extras: Dict[str, str] = field(default_factory=dict)


class BatchRunner:
    """根据 BatchRunConfig 跑完整套题."""

    def __init__(self, config: BatchRunConfig):
        self.config = config
        self.writer = ResultJSONLWriter(config.output_path)
        config.log_dir.mkdir(parents=True, exist_ok=True)

    # --- public ----------------------------------------------------------
    def run(self) -> List[ResultRecord]:
        questions = load_competition_xlsx(self.config.xlsx_path)
        if self.config.only_task_ids:
            wanted = set(self.config.only_task_ids)
            questions = [q for q in questions if q.task_id in wanted]
        if self.config.max_questions is not None:
            questions = questions[: self.config.max_questions]

        existing: Dict[str, ResultRecord] = self.writer.load_existing() if self.config.resume else {}
        executed: List[ResultRecord] = []

        logger.info(
            "batch_runner.start total=%d backend=%s output=%s resume=%s",
            len(questions),
            self.config.backend,
            self.config.output_path,
            self.config.resume,
        )

        for i, q in enumerate(questions, 1):
            if self.config.resume and q.task_id in existing:
                rec = existing[q.task_id]
                logger.info("[%d/%d] skip existing task=%s", i, len(questions), q.task_id)
                executed.append(rec)
                continue

            logger.info("[%d/%d] running task=%s", i, len(questions), q.task_id)
            rec = self._run_one(q)
            self.writer.append(rec)
            executed.append(rec)

        logger.info(
            "batch_runner.done answered=%d errors=%d",
            sum(1 for r in executed if r.status == "success"),
            sum(1 for r in executed if r.status != "success"),
        )
        return executed

    # --- per-task --------------------------------------------------------
    def _run_one(self, q: CompetitionQuestion) -> ResultRecord:
        started = time.time()
        plan_id = f"plan_{q.task_id}_{int(started)}_{uuid.uuid4().hex[:6]}"
        collector = ReasoningCollector(plan_id=plan_id, source=self.config.backend)
        try:
            collector.attach_to_event_manager()
            collector.record_step("接收题目", q.question[:600], kind="manual")
            raw_answer = self._invoke_backend(q, plan_id, collector)
            answer = extract_model_answer(raw_answer)
            elapsed = time.time() - started
            return ResultRecord(
                task_id=q.task_id,
                model_answer=answer or "[UNANSWERED]",
                Question=q.question,
                reasoning_trace=collector.render(),
                elapsed_seconds=round(elapsed, 3),
                status="success" if answer else "no_answer",
            )
        except Exception as exc:  # noqa: BLE001
            elapsed = time.time() - started
            tb = traceback.format_exc(limit=4)
            collector.record_step("执行异常", f"{type(exc).__name__}: {exc}\n{tb}", kind="manual")
            logger.exception("task %s failed", q.task_id)
            return ResultRecord(
                task_id=q.task_id,
                model_answer="[ERROR]",
                Question=q.question,
                reasoning_trace=collector.render(),
                elapsed_seconds=round(elapsed, 3),
                status="error",
                error=f"{type(exc).__name__}: {exc}",
            )
        finally:
            collector.detach_from_event_manager()

    # --- backend dispatch -----------------------------------------------
    def _invoke_backend(self, q: CompetitionQuestion, plan_id: str, collector: ReasoningCollector) -> str:
        backend = self.config.backend
        if backend == "mock":
            return self._invoke_mock(q, collector)
        if backend == "cosight_v1":
            return self._invoke_cosight_v1(q, plan_id, collector)
        if backend == "nexasight_v2":
            return self._invoke_nexasight_v2(q, plan_id, collector)
        raise ValueError(f"未知 backend: {backend}")

    # --- backend implementations ----------------------------------------
    def _invoke_mock(self, q: CompetitionQuestion, collector: ReasoningCollector) -> str:
        """启发式占位答案 (用于校验流程, 不会被赛事评审通过)."""
        collector.record_step(
            "mock 后端", "未启用真实 LLM, 仅返回占位答案以验证 JSONL 流水线", kind="manual"
        )
        # 简单地把题目首尾词凑成答案占位, 方便定位
        words = [w for w in q.question.split() if w.isalpha()]
        head = words[0] if words else "MOCK"
        tail = words[-1] if words else "ANSWER"
        return f"FINAL ANSWER: [MOCK]{head}-{tail}"

    def _invoke_cosight_v1(self, q: CompetitionQuestion, plan_id: str, collector: ReasoningCollector) -> str:
        """调用官方 Co-Sight V1 引擎."""
        # 延迟导入: 项目根目录不在 sys.path 时, 让 mock 仍可运行.
        from CoSight import CoSight  # type: ignore[import-not-found]
        from llm import (  # type: ignore[import-not-found]
            llm_for_act,
            llm_for_plan,
            llm_for_tool,
            llm_for_vision,
        )

        workspace = self._workspace_for(q.task_id)
        cosight = CoSight(
            llm_for_plan,
            llm_for_act,
            llm_for_tool,
            llm_for_vision,
            work_space_path=str(workspace),
            message_uuid=plan_id,
        )
        # CoSight.execute 自身会启动 V1 流水线, 期间 plan_report_event_manager 会被推送.
        # 默认 use_v2_engine=True 在 CoSight 中会走 V2 路径; 这里强制 V1.
        return cosight.execute(q.question, output_format="", use_v2_engine=False)

    def _invoke_nexasight_v2(self, q: CompetitionQuestion, plan_id: str, collector: ReasoningCollector) -> str:
        """调用 NexaSight V2 计算图 (LLM Planner + 真实工具 + DashScope/Mock)."""
        from app.core.engine.executor import DefaultExecutor
        from app.core.engine.planner import DefaultPlanner
        from app.core.engine.planner_llm import LLMPlanner
        from app.core.engine.router import HeuristicRouter
        from app.core.engine.workflow import run_workflow
        from app.core.models.dashscope_provider import DashScopeProvider
        from app.core.models.mock_provider import MockProvider
        from app.core.observability.logger import set_trace_id
        from app.core.schemas import AgentRequest, TaskState
        from app.core.tools.builtin import build_default_registry

        set_trace_id(plan_id)
        provider = self._build_provider(DashScopeProvider, MockProvider)

        try:
            planner = LLMPlanner(model_provider=provider, n_samples=1)
        except Exception:
            planner = DefaultPlanner(model_provider=provider)

        tool_registry = build_default_registry()

        # Register advanced tools for competition tasks
        self._register_advanced_tools(tool_registry)

        executor = DefaultExecutor(model_provider=provider, tool_registry=tool_registry)
        router = HeuristicRouter()
        request = AgentRequest(request_id=plan_id, task_description=q.question)
        plan = planner.create_plan(request)
        collector.record_step(
            "V2 Plan 已生成",
            f"objective={plan.objective}\nsteps=" + "\n".join(f"  - {s.step_id}: {s.description}" for s in plan.steps),
            kind="manual",
        )
        state = TaskState(plan_id=plan_id, plan=plan)
        response = run_workflow(request, planner, router, executor, pre_state=state)

        if response.final_answer is None and response.error:
            collector.record_step("V2 workflow 失败", response.error.message, kind="manual")
            return ""
        return str(response.final_answer or "")

    @staticmethod
    def _register_advanced_tools(tool_registry):
        """Register competition-specific advanced tools."""
        try:
            from app.core.tools.advanced_tools import (
                ArXivSearchTool,
                GitHubTool,
                CSVAnalysisTool,
                AdvancedCalculatorTool,
            )

            # Register with the tool registry
            for tool_cls in [ArXivSearchTool, GitHubTool, CSVAnalysisTool, AdvancedCalculatorTool]:
                try:
                    tool_registry.register(tool_cls())
                except Exception:
                    pass  # Some registries use different API
        except ImportError:
            pass  # Advanced tools not available, skip

    # --- helpers --------------------------------------------------------
    @staticmethod
    def _build_provider(real_cls, mock_cls):
        """构造 DashScopeProvider, 配合一次轻量 ping 检测 API key 是否真有效.

        没有可用 key (或 key 是占位 sk-xxxx) 时立刻降级到 MockProvider, 避免
        Workflow 反复 replan 浪费时间.
        """
        from app.core.models.schemas import ModelRequest

        try:
            inst = real_cls()
        except Exception:
            return mock_cls()
        try:
            inst.generate_text(ModelRequest(messages=[{"role": "user", "content": "ping"}], max_tokens=8, temperature=0))
            return inst
        except Exception as exc:
            logger.warning("DashScopeProvider unhealthy (%s), fallback to MockProvider", exc)
            return mock_cls()

    def _workspace_for(self, task_id: str) -> Path:
        root = self.config.workspace_root or Path(os.getcwd()) / "work_space" / "competition"
        wp = root / task_id
        wp.mkdir(parents=True, exist_ok=True)
        return wp


def run_batch(
    *,
    xlsx_path: str | os.PathLike,
    output_path: str | os.PathLike,
    backend: Backend = "mock",
    resume: bool = True,
    max_questions: Optional[int] = None,
    only_task_ids: Optional[Iterable[str]] = None,
    log_dir: Optional[str | os.PathLike] = None,
    workspace_root: Optional[str | os.PathLike] = None,
) -> List[ResultRecord]:
    """模块级便捷入口."""
    cfg = BatchRunConfig(
        xlsx_path=Path(xlsx_path),
        output_path=Path(output_path),
        backend=backend,
        resume=resume,
        max_questions=max_questions,
        only_task_ids=list(only_task_ids) if only_task_ids else None,
        log_dir=Path(log_dir) if log_dir else Path(output_path).parent / "logs",
        workspace_root=Path(workspace_root) if workspace_root else None,
    )
    return BatchRunner(cfg).run()
