"""NexaSight 赛题批量答题模块.

将官方 xlsx 题集 → 调度 Agent → 产出符合赛事规范的 result.jsonl
（task_id / Question / model_answer / reasoning_trace 四字段）。
"""
from .xlsx_loader import CompetitionQuestion, load_competition_xlsx
from .result_writer import ResultJSONLWriter, ResultRecord
from .reasoning_collector import ReasoningCollector
from .batch_runner import BatchRunner, BatchRunConfig

__all__ = [
    "CompetitionQuestion",
    "load_competition_xlsx",
    "ResultJSONLWriter",
    "ResultRecord",
    "ReasoningCollector",
    "BatchRunner",
    "BatchRunConfig",
]
