"""命令行入口: ``python -m app.competition --help``."""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from .batch_runner import BatchRunConfig, BatchRunner


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="nexasight-competition",
        description="NexaSight 赛题批量答题工具 — 输入 xlsx, 输出 result.jsonl",
    )
    p.add_argument(
        "--xlsx",
        required=True,
        help="官方赛题 xlsx 路径 (e.g. 中兴捧月星匠师巧匠精英挑战赛-超级智能体开发-省赛试题.xlsx)",
    )
    p.add_argument(
        "--output",
        default="result.jsonl",
        help="输出 result.jsonl 路径, 默认当前目录下 result.jsonl",
    )
    p.add_argument(
        "--backend",
        choices=("cosight_v1", "nexasight_v2", "mock"),
        default="mock",
        help="后端引擎: cosight_v1 / nexasight_v2 / mock (默认 mock, 仅校验流水线)",
    )
    p.add_argument("--no-resume", action="store_true", help="禁用断点续跑, 全量重跑")
    p.add_argument("--max", type=int, default=None, dest="max_questions", help="最多答多少道")
    p.add_argument("--only", nargs="*", default=None, help="仅运行指定 task_id 列表")
    p.add_argument("--log-dir", default=None, help="日志目录 (默认 ./logs/competition/<时间戳>)")
    p.add_argument("--workspace-root", default=None, help="单题工作目录的根, 默认 ./work_space/competition")
    p.add_argument("--verbose", "-v", action="count", default=0, help="-v 输出 INFO, -vv 输出 DEBUG")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    level = logging.WARNING - 10 * min(args.verbose, 2)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    log_dir = (
        Path(args.log_dir)
        if args.log_dir
        else Path("logs") / "competition" / datetime.now().strftime("%Y%m%d_%H%M%S")
    )

    cfg = BatchRunConfig(
        xlsx_path=Path(args.xlsx),
        output_path=Path(args.output),
        log_dir=log_dir,
        backend=args.backend,
        resume=not args.no_resume,
        max_questions=args.max_questions,
        only_task_ids=args.only,
        workspace_root=Path(args.workspace_root) if args.workspace_root else None,
    )

    results = BatchRunner(cfg).run()
    answered = sum(1 for r in results if r.status == "success")
    failed = sum(1 for r in results if r.status == "error")
    no_answer = sum(1 for r in results if r.status == "no_answer")
    print(f"完成 {len(results)} 题: 成功 {answered}, 无答案 {no_answer}, 错误 {failed}")
    print(f"结果: {cfg.output_path.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
