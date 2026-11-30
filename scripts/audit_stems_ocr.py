"""用 OCR 答案册的题干做参照，检查展示 LaTeX 是否丢了结构。

不调用模型。输出 reports/stem_ocr_audit.md：
- \\frac 数量不一致
- 数字集合不一致
- 与题库原始文字差异过大
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PILOT = ROOT / "data/private/pilot"

FILES = {
    "1Z": (1, "未分类", ""), "2Z": (2, "未分类", ""),
    "3Z": (3, "未分类", ""), "4Z": (4, "未分类", ""),
    "5Z": (5, "未分类", ""), "6Z": (6, "未分类", ""),
    "7Z": (7, "未分类", ""), "8Z": (8, "未分类", ""),
    "9Z": (9, "未分类", ""), "10Z": (10, "未分类", ""),
    "11Z": (11, "未分类", ""), "12Z": (12, "未分类", ""),
    "13Z": (13, "未分类", ""), "14Z": (14, "未分类", ""),
    "14S1": (14, "未分类", "补赛1"), "14S2": (14, "未分类", "补赛2"),
    "15A": (15, "A", ""), "15B": (15, "B", ""),
    "16A": (16, "A", ""), "16B": (16, "B", ""),
}

STRIP_RE = re.compile(
    r"\$\$|\$|\\\(|\\\)|\\\[|\\\]|\\displaystyle|\\left|\\right|"
    r"\\,|\\;|\\!|\\quad|\\qquad|\\mathrm|\\text|\\operatorname"
)


def norm(text: str) -> str:
    text = STRIP_RE.sub("", text or "")
    return re.sub(r"\s+", "", text)


def numbers(text: str) -> Counter:
    return Counter(re.findall(r"\d+", norm(text)))


def stats(text: str) -> dict:
    clean = norm(text)
    return {
        "frac": clean.count("\\frac"),
        "sqrt": clean.count("\\sqrt"),
        "int": clean.count("\\int"),
        "numbers": numbers(clean),
    }


def load_reference() -> dict:
    ref = {}
    for name, (edition, category, supplement) in FILES.items():
        path = PILOT / f"{name}.json"
        if not path.exists():
            continue
        for record in json.loads(path.read_text(encoding="utf-8")):
            ref[(edition, category, supplement, int(record["number"]))] = record
    return ref


def main() -> None:
    problems = [
        json.loads(line)
        for line in (ROOT / "kb/problems.jsonl").open(encoding="utf-8")
        if line.strip()
    ]
    cache = json.loads(
        (ROOT / "kb/question_latex.json").read_text(encoding="utf-8")
    )
    ref = load_reference()

    flagged = []
    checked = 0
    for problem in problems:
        if problem.get("stage") != "初赛":
            continue
        key = (
            int(problem.get("edition") or 0),
            problem.get("category") or "未分类",
            problem.get("supplement") or "",
            int(problem.get("number") or 0),
        )
        record = ref.get(key)
        if not record:
            continue
        display = (cache.get(problem["id"]) or {}).get("latex", "")
        if not display:
            continue
        checked += 1

        ocr_stem = record.get("question", "")
        ocr_stats = stats(ocr_stem)
        disp_stats = stats(display)
        orig_stats = stats(problem.get("question", ""))

        reasons = []
        if ocr_stats["frac"] != disp_stats["frac"]:
            reasons.append(f"frac {disp_stats['frac']}→OCR {ocr_stats['frac']}")
        if ocr_stats["sqrt"] != disp_stats["sqrt"]:
            reasons.append(f"sqrt {disp_stats['sqrt']}→OCR {ocr_stats['sqrt']}")
        missing = ocr_stats["numbers"] - disp_stats["numbers"]
        # 只报多位数或明显缺失，避免页码、系数等单数字噪声
        significant = {
            num: count for num, count in missing.items()
            if len(num) >= 2
        }
        if significant:
            reasons.append(
                "缺数字 " + ", ".join(sorted(significant))
            )
        if orig_stats["frac"] != disp_stats["frac"]:
            reasons.append(
                f"原文片段 frac {orig_stats['frac']}→展示 {disp_stats['frac']}"
            )

        if reasons:
            flagged.append({
                "id": problem["id"],
                "source": problem.get("source", ""),
                "reasons": reasons,
                "ocr": ocr_stem[:400],
                "display": display[:400],
                "original": problem.get("question", "")[:300],
            })

    report = ROOT / "reports/stem_ocr_audit.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# 题干结构审计（OCR 答案册对照）",
        "",
        f"- 已比对：{checked} 题",
        f"- 可疑：{len(flagged)} 题",
        "",
    ]
    for item in flagged:
        lines += [
            f"## {item['id']} · {item['source']}",
            "",
            "可疑原因：" + "；".join(item["reasons"]),
            "",
            "**OCR 题干**",
            "",
            "```latex",
            item["ocr"],
            "```",
            "",
            "**当前展示**",
            "",
            "```latex",
            item["display"],
            "```",
            "",
            "**题库原始文字**",
            "",
            "```text",
            item["original"],
            "```",
            "",
        ]
    report.write_text("\n".join(lines), encoding="utf-8")
    print(f"已比对 {checked} 题，可疑 {len(flagged)} 题 -> {report}")
    for item in flagged[:40]:
        print(f"- {item['id']}: {'；'.join(item['reasons'])}")


if __name__ == "__main__":
    main()
