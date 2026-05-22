"""集成测试: 把 mock 后端跑一遍, 验证 result.jsonl 字段、断点续跑、答案抽取."""
from __future__ import annotations

import json
from pathlib import Path

import openpyxl
import pytest

from app.competition import (
    BatchRunConfig,
    BatchRunner,
    ResultJSONLWriter,
    ResultRecord,
    load_competition_xlsx,
)
from app.competition.answer_extractor import extract_model_answer


# --- fixtures --------------------------------------------------------------
@pytest.fixture()
def mock_xlsx(tmp_path: Path) -> Path:
    """生成与官方 xlsx 同构的小型测试集 (标题行 + 表头 + 数据 + 注意行)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["伪赛题表", None, None])  # 标题行
    ws.append(["序号", "题目", "task_id"])  # 表头
    ws.append(["1、", "Capital of France?", "ZTE Test_task_id_A"])  # 题目1
    ws.append(["2、", "1 + 1 = ?", "ZTE Test_task_id_B"])  # 题目2
    ws.append(["注意：", "请勿提交此行", None])  # 注意
    path = tmp_path / "mock.xlsx"
    wb.save(path)
    return path


# --- xlsx_loader -----------------------------------------------------------
def test_xlsx_loader_picks_only_zte_rows(mock_xlsx: Path) -> None:
    qs = load_competition_xlsx(mock_xlsx)
    assert [q.task_id for q in qs] == ["ZTE Test_task_id_A", "ZTE Test_task_id_B"]
    assert qs[0].serial == "1、"


# --- answer_extractor ------------------------------------------------------
@pytest.mark.parametrize(
    "raw, expected",
    [
        ("FINAL ANSWER: 42", "42"),
        ("...\nAnswer: egalitarian.", "egalitarian"),
        (r"thought: ...\n\boxed{Paris}", "Paris"),
        ("<answer>92</answer>", "92"),
        ("#### Answer: lorem ipsum", "lorem ipsum"),
        ("just\n some chatter\n the answer is yes", "yes"),
        ("最终答案：水稻", "水稻"),
        ("", ""),
    ],
)
def test_extract_model_answer(raw: str, expected: str) -> None:
    assert extract_model_answer(raw) == expected


# --- result_writer ---------------------------------------------------------
def test_result_writer_append_and_load(tmp_path: Path) -> None:
    out = tmp_path / "result.jsonl"
    w = ResultJSONLWriter(out)
    w.append(ResultRecord(task_id="t1", model_answer="A", Question="Q1", reasoning_trace="1. ..."))
    w.append(ResultRecord(task_id="t2", model_answer="B", Question="Q2"))
    loaded = w.load_existing()
    assert set(loaded.keys()) == {"t1", "t2"}
    assert loaded["t1"].reasoning_trace == "1. ..."

    # upsert 覆盖
    w.upsert(ResultRecord(task_id="t1", model_answer="A2", Question="Q1"))
    reloaded = w.load_existing()
    assert reloaded["t1"].model_answer == "A2"


# --- batch_runner end-to-end ----------------------------------------------
def test_batch_runner_mock_writes_two_records(mock_xlsx: Path, tmp_path: Path) -> None:
    out = tmp_path / "result.jsonl"
    cfg = BatchRunConfig(
        xlsx_path=mock_xlsx,
        output_path=out,
        log_dir=tmp_path / "logs",
        backend="mock",
        resume=False,
    )
    records = BatchRunner(cfg).run()
    assert len(records) == 2
    assert all(r.status == "success" for r in records)

    # 校验 JSONL 实际写盘内容
    lines = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 2
    obj0 = lines[0]
    # 赛事必填字段
    assert "task_id" in obj0 and "model_answer" in obj0
    # 建议字段
    assert "Question" in obj0 and "reasoning_trace" in obj0
    # mock 答案应携带 [MOCK] 前缀
    assert obj0["model_answer"].startswith("[MOCK]")


def test_batch_runner_resume_skips_existing(mock_xlsx: Path, tmp_path: Path) -> None:
    out = tmp_path / "result.jsonl"
    # 预先写入一条
    ResultJSONLWriter(out).append(
        ResultRecord(task_id="ZTE Test_task_id_A", model_answer="PREEXISTING")
    )
    cfg = BatchRunConfig(
        xlsx_path=mock_xlsx,
        output_path=out,
        log_dir=tmp_path / "logs",
        backend="mock",
        resume=True,
    )
    records = BatchRunner(cfg).run()
    # A 题保留旧答案, B 题正常跑
    by_id = {r.task_id: r for r in records}
    assert by_id["ZTE Test_task_id_A"].model_answer == "PREEXISTING"
    assert by_id["ZTE Test_task_id_B"].model_answer.startswith("[MOCK]")


def test_batch_runner_only_filter(mock_xlsx: Path, tmp_path: Path) -> None:
    cfg = BatchRunConfig(
        xlsx_path=mock_xlsx,
        output_path=tmp_path / "result.jsonl",
        log_dir=tmp_path / "logs",
        backend="mock",
        resume=False,
        only_task_ids=["ZTE Test_task_id_B"],
    )
    records = BatchRunner(cfg).run()
    assert [r.task_id for r in records] == ["ZTE Test_task_id_B"]
