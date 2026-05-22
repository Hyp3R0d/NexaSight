"""从 Agent 最终输出中抽取 ``model_answer`` 字段.

赛题示例 (GAIA 风格) 答案多为短语 / 单词 / 数字, 例如:
    - "egalitarian"
    - "92"
    - "SONG NAME, ARTIST NAME"

Agent 的最终输出通常是富文本 (含 "Plan Status / Summary" 段), 直接送评审会过长且
难以与 ground truth 严格匹配. 这里抽取的几条优先级:

1. 显式 ``FINAL ANSWER:``, ``Answer:``, ``Final:``, ``最终答案：`` 等前缀 (大小写不敏感).
2. 围绕 ``####`` / ``**Answer**`` / ``<answer>`` / ``\\boxed{...}`` 等结构化标记.
3. 段尾最后一段非空行 (兜底).

抽取出的字符串会做轻量清洗 (去外层标点 / 多余空白).
"""
from __future__ import annotations

import re
from typing import Optional

_ANSWER_PREFIXES = [
    r"final\s*answer\s*[:：]",
    r"answer\s*[:：]",
    r"the\s*answer\s*is\s*[:：]?",
    r"so\s*the\s*answer\s*is\s*[:：]?",
    r"最终答案\s*[:：]",
    r"答案\s*[:：]",
]

_BOXED_RE = re.compile(r"\\boxed\{([^{}]+)\}")
_XML_ANSWER_RE = re.compile(r"<answer>([\s\S]+?)</answer>", re.IGNORECASE)
_MD_HEADING_ANSWER_RE = re.compile(
    r"(?:^|\n)\s*(?:####\s*answer|##\s*final\s*answer|\*\*answer\*\*)\s*[:：\-]?\s*([^\n]+)",
    re.IGNORECASE,
)


def _strip_outer(text: str) -> str:
    text = text.strip()
    # 去掉一对外层引号
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'“”‘’":
        text = text[1:-1].strip()
    # 去掉行尾标点
    text = text.rstrip(".。;；,，:：!！?？ ").strip()
    return text


def extract_model_answer(raw_output: str, *, max_length: int = 500) -> str:
    """从原始 Agent 输出中抽取最终答案字符串.

    Args:
        raw_output: Agent 完整输出文本.
        max_length: 抽取后长度上限 (赛题答案多为短语, 防止意外塞整段进 model_answer).

    Returns:
        抽取并清洗后的答案字符串. 当原始为空时返回空串.
    """
    if not raw_output:
        return ""
    text = str(raw_output).strip()

    # 1. structured tags
    m = _XML_ANSWER_RE.search(text)
    if m:
        return _truncate(_strip_outer(m.group(1)), max_length)
    m = _BOXED_RE.search(text)
    if m:
        return _truncate(_strip_outer(m.group(1)), max_length)
    m = _MD_HEADING_ANSWER_RE.search(text)
    if m:
        return _truncate(_strip_outer(m.group(1)), max_length)

    # 2. prefix matches —— 取最后一次出现 (最终回答多在末尾)
    last_hit: Optional[str] = None
    for prefix in _ANSWER_PREFIXES:
        for m in re.finditer(prefix + r"\s*([^\n]+)", text, flags=re.IGNORECASE):
            last_hit = m.group(1)
    if last_hit:
        return _truncate(_strip_outer(last_hit), max_length)

    # 3. 兜底: 最后一段非空行
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line:
            return _truncate(_strip_outer(line), max_length)
    return ""


def _truncate(value: str, max_length: int) -> str:
    if len(value) <= max_length:
        return value
    return value[: max_length - 3] + "..."
