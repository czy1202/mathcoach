"""把整页试卷文本切成多道题。

只做启发式切分，不判断题目难度，也不改题干内容。目标是让“一次粘贴
一整张卷子”变成可以逐题查看的多个结果；单题文本必须原样通过。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# 1. / 1、 / 1） 这类行首题号；不匹配小数、公式里的 1.
_ARABIC_MARKER = re.compile(
    r"(?m)^[ \t]*(?:第\s*)?(\d{1,2})\s*[.、．)）]\s*"
)
# 一、 / 二、 这类中文大题号
_CHINESE_MARKER = re.compile(
    r"(?m)^[ \t]*([一二三四五六七八九十]{1,3})\s*[、.．]\s*"
)
# 只是“一、填空题”这种栏目名，不是一道题
_SECTION_TITLE = re.compile(r"^(填空题|选择题|解答题|计算题|证明题|应用题)\b")
_CHINESE_DIGITS = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}


@dataclass(frozen=True)
class QuestionSlice:
    number: int
    question: str


@dataclass(frozen=True)
class _Marker:
    start: int
    end: int
    number: int | None
    chinese: bool
    title: str


def _chinese_number(text: str) -> int | None:
    text = text.strip()
    if not text:
        return None
    if text in _CHINESE_DIGITS:
        return _CHINESE_DIGITS[text]
    if text.startswith("十"):
        rest = text[1:]
        return 10 + (_CHINESE_DIGITS.get(rest, 0) if rest else 0)
    if "十" in text:
        left, _, right = text.partition("十")
        tens = _CHINESE_DIGITS.get(left, 0) if left else 1
        ones = _CHINESE_DIGITS.get(right, 0) if right else 0
        return tens * 10 + ones
    return None


def _collect_markers(text: str) -> list[_Marker]:
    markers: list[_Marker] = []
    for match in _ARABIC_MARKER.finditer(text):
        markers.append(
            _Marker(
                start=match.start(),
                end=match.end(),
                number=int(match.group(1)),
                chinese=False,
                title="",
            )
        )
    for match in _CHINESE_MARKER.finditer(text):
        line_end = text.find("\n", match.end())
        if line_end < 0:
            line_end = len(text)
        after = text[match.end():line_end].strip()
        # “一、填空题”是栏目名，不是题目；空标题也跳过。
        if not after or _SECTION_TITLE.match(after):
            continue
        markers.append(
            _Marker(
                start=match.start(),
                end=match.end(),
                number=_chinese_number(match.group(1)),
                chinese=True,
                title=after,
            )
        )
    markers.sort(key=lambda item: item.start)
    # 同一位置只保留一个，优先阿拉伯题号
    deduped: list[_Marker] = []
    for marker in markers:
        if deduped and marker.start < deduped[-1].end:
            continue
        deduped.append(marker)
    return deduped


def _looks_like_question_number(markers: list[_Marker]) -> bool:
    if len(markers) < 2:
        return False
    arabic = [m.number for m in markers if not m.chinese and m.number is not None]
    # 至少有两个阿拉伯题号，且大致从 1 开始、递增；避免把正文里的
    # “2024.” 或页码当成题号。
    if len(arabic) >= 2:
        return arabic[0] == 1 and all(
            later > earlier for earlier, later in zip(arabic, arabic[1:])
        )
    # 没有阿拉伯题号时，至少两个中文题号才认为是大题。
    chinese = [m.number for m in markers if m.chinese and m.number is not None]
    return len(chinese) >= 2 and chinese[0] == 1


def split_questions(text: str) -> list[QuestionSlice]:
    """返回 2 道及以上题目；单题或无题号文本返回空列表。"""
    if not text or not text.strip():
        return []
    markers = _collect_markers(text)
    if not _looks_like_question_number(markers):
        return []

    slices: list[QuestionSlice] = []
    next_number = 1
    for index, marker in enumerate(markers):
        end = markers[index + 1].start if index + 1 < len(markers) else len(text)
        body = text[marker.end:end].strip()
        if not body:
            continue
        number = marker.number
        if number is None or number < next_number:
            number = next_number
        next_number = max(next_number, number + 1)
        # 去掉题干末尾的分页页码/页眉残留
        body = re.sub(r"\n[ \t]*第\s*\d+\s*页（共\s*\d+\s*页）[ \t]*$", "", body).strip()
        if len(body) < 4:
            continue
        slices.append(QuestionSlice(number=number, question=body))

    return slices if len(slices) >= 2 else []
