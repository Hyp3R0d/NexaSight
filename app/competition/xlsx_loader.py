"""读取官方 ``省赛试题.xlsx`` 并产出归一化题目列表."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass(frozen=True)
class CompetitionQuestion:
    """一道赛题."""

    task_id: str
    question: str
    serial: Optional[str] = None  # 例如 "1、"


def _is_question_row(row) -> bool:
    if not row or len(row) < 3:
        return False
    task_id, question = row[2], row[1]
    if not task_id or not question:
        return False
    if not str(task_id).strip().lower().startswith("zte"):
        return False
    return True


def load_competition_xlsx(xlsx_path: str | Path) -> List[CompetitionQuestion]:
    """加载赛题 xlsx.

    官方表格首行是标题（合并单元格），第二行才是表头（``序号 / 题目 / task_id``）。
    末尾还会出现 ``注意：`` 行 —— 这里通过 task_id 是否以 ``ZTE`` 开头作为有效性判据。
    """
    import openpyxl

    wb = openpyxl.load_workbook(str(xlsx_path), read_only=True, data_only=True)
    ws = wb.active

    questions: List[CompetitionQuestion] = []
    for row in ws.iter_rows(values_only=True):
        if not _is_question_row(row):
            continue
        serial = (str(row[0]).strip() if row[0] is not None else None) or None
        questions.append(
            CompetitionQuestion(
                task_id=str(row[2]).strip(),
                question=str(row[1]).strip(),
                serial=serial,
            )
        )
    return questions
