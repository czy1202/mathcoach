"""题干版式审计：用严格规则重建展示 LaTeX，并与现有缓存比对。

用途：
    抽查 kb/question_latex.json 里是否存在“分母被写成乘法”这类结构错误。
    结果写入 reports/stem_audit.json / stem_audit.md，不直接改线上数据。

用法：
    python scripts/audit_stems.py --limit 20
    python scripts/audit_stems.py --workers 4
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from llm import OpenAIClient  # noqa: E402

PROMPT = r"""把下面这道数学题的原始文字和版式信息重建为 Markdown + LaTeX。

硬性规则：
1. 版式里出现上下两层结构（分子/分母、上下标、积分上下限）时，必须用
   \frac、^{}、_{}、\int_{}^{} 表示，禁止把分母改写成乘法。
2. 但不要凭空制造分数：如果只是普通的上标或括号，保持原样；版式末尾
   单独出现的小号数字通常是页码，忽略它，不要并进公式。
3. 不允许增删任何数字、函数名、运算符。
4. 只输出题干本身，不要解答，不要代码块，不要额外解释。

原始文字：
__QUESTION__

版式信息（方括号里是字号，数字越小说明是上下标或分母等小号字）：
__LAYOUT__
"""

NUMBER_RE = re.compile(r"\d+")
FUNC_WORDS = (
    "ln", "log", "sin", "cos", "tan", "cot", "sec", "csc",
    "arcsin", "arccos", "arctan", "lim", "max", "min",
    "sqrt", "exp", "det", "rank", "tr",
)


def _layout_for(problem: dict) -> str:
    layout = str(problem.get("question_layout") or "")
    return layout[:1800]


def _ask(client: OpenAIClient, problem: dict) -> str:
    prompt = (
        PROMPT.replace("__QUESTION__", problem.get("question", ""))
        .replace("__LAYOUT__", _layout_for(problem))
    )
    last = None
    for attempt in range(1, 5):
        try:
            response = client.chat([
                {"role": "user", "content": prompt},
            ])
            return _strip_fence(response.content)
        except Exception as exc:  # 网络抖动时重试
            last = exc
            time.sleep(3 * attempt)
    raise RuntimeError(f"{problem['id']} 调用失败：{last}")


def _strip_fence(text: str) -> str:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:markdown|latex|tex)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _load_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.open(encoding="utf-8")
        if line.strip()
    ]


NORMALIZE_RE = re.compile(
    r"\\\(|\\\)|\\\[|\\\]|\\displaystyle|\\left|\\right|"
    r"\\,|\\;|\\!|\\quad|\\qquad"
)


def _normalize(text: str) -> str:
    text = NORMALIZE_RE.sub("", text or "")
    return re.sub(r"\s+", "", text)


def _tokens(text: str) -> dict:
    """抽取数字、函数名、\\frac 数量，用于结构比对。"""
    clean = _normalize(text)
    numbers = sorted(NUMBER_RE.findall(clean))
    funcs = sorted({word for word in FUNC_WORDS if word in clean})
    return {
        "numbers": numbers,
        "funcs": funcs,
        "frac_count": clean.count("\\frac"),
        "sqrt_count": clean.count("\\sqrt"),
    }


def _compare(case: dict, old: str, new: str) -> dict:
    old_tok = _tokens(old)
    new_tok = _tokens(new)
    source = case.get("question", "")

    source_numbers = set(_tokens(source)["numbers"])
    missing_numbers = [
        n for n in source_numbers
        if n not in set(new_tok["numbers"]) and len(n) >= 2
    ]
    structural = (
        old_tok["frac_count"] != new_tok["frac_count"]
        or old_tok["sqrt_count"] != new_tok["sqrt_count"]
        or bool(missing_numbers)
    )
    return {
        "frac_old": old_tok["frac_count"],
        "frac_new": new_tok["frac_count"],
        "sqrt_old": old_tok["sqrt_count"],
        "sqrt_new": new_tok["sqrt_count"],
        "numbers_missing_in_new": missing_numbers,
        "structural": structural,
        "changed": _normalize(old) != _normalize(new),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="题干版式审计")
    parser.add_argument("--limit", type=int, default=0, help="只跑前 N 题")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--only", default="", help="只跑指定 id，逗号分隔")
    parser.add_argument(
        "--out", type=Path, default=ROOT / "reports/stem_audit.json"
    )
    args = parser.parse_args()

    problems = _load_jsonl(ROOT / "kb/problems.jsonl")
    cache = json.loads(
        (ROOT / "kb/question_latex.json").read_text(encoding="utf-8")
    )
    if args.only:
        wanted = {item.strip() for item in args.only.split(",") if item.strip()}
        problems = [p for p in problems if p["id"] in wanted]
    if args.limit:
        problems = problems[: args.limit]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    results: dict[str, dict] = {}
    if args.out.exists():
        try:
            results = json.loads(args.out.read_text(encoding="utf-8"))
        except Exception:
            results = {}

    todo = [
        p for p in problems
        if p["id"] in cache and p["id"] not in results
    ]
    print(f"待审计 {len(todo)} / {len(problems)} 题")

    client = OpenAIClient()
    lock = threading.Lock()
    done = 0

    def work(problem: dict) -> tuple[str, dict]:
        new_latex = _ask(client, problem)
        old_latex = (cache.get(problem["id"]) or {}).get("latex", "")
        report = _compare(problem, old_latex, new_latex)
        report.update({
            "id": problem["id"],
            "source": problem.get("source", ""),
            "question": problem.get("question", ""),
            "old": old_latex,
            "new": new_latex,
        })
        return problem["id"], report

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(work, problem) for problem in todo]
        for future in as_completed(futures):
            try:
                case_id, report = future.result()
            except Exception as exc:
                print(f"失败：{exc}")
                continue
            with lock:
                results[case_id] = report
                done += 1
                if done % 10 == 0:
                    print(f"  已完成 {done}/{len(todo)}")
                    args.out.write_text(
                        json.dumps(results, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )

    args.out.write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    changed = [r for r in results.values() if r["changed"]]
    fraction = [r for r in results.values() if r["structural"]]
    missing = [
        r for r in results.values()
        if r["numbers_missing_in_new"]
    ]
    print(f"完成 {len(results)} 题")
    print(f"  与旧缓存不同：{len(changed)}")
    print(f"  结构可能变化：{len(fraction)}")
    print(f"  新结果缺数字：{len(missing)}")
    for item in fraction[:40]:
        print(
            f"  - {item['id']} frac {item['frac_old']}→{item['frac_new']} "
            f"sqrt {item['sqrt_old']}→{item['sqrt_new']} "
            f"| {item['source']}"
        )
        print(f"    旧: {item['old'][:120]}")
        print(f"    新: {item['new'][:120]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
