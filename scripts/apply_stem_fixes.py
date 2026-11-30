"""按 OCR 答案册修正已确认的题干结构错误。"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "kb/question_latex.json"

FIXES = {
    "cmc-02-prelim-x-07": [
        (r"\frac{3}{4}(1 + t)", r"\frac{3}{4(1+t)}"),
    ],
    "cmc-07-prelim-x-01": [
        (r"\frac{\sin\frac{\pi}{n}}{n^2+n}", r"\frac{\sin\pi}{n^2+n}"),
    ],
    "cmc-08-prelim-x-02": [
        (
            r"\frac{f(\sin^2 x + \cos x)}{\tan 3x \, (e^{x^2} - 1) \sin x}",
            r"\frac{f(\sin^2 x + \cos x)\tan 3x}{(e^{x^2} - 1)\sin x}",
        ),
    ],
    "cmc-10-prelim-x-06": [
        (
            r"\frac{\int_0^1 f(x)\,dx}{\int_0^1 \frac{1}{f(x)}\,dx}",
            r"\int_0^1 f(x)\,dx \int_0^1 \frac{1}{f(x)}\,dx",
        ),
    ],
    "cmc-10-prelim-x-10": [
        (
            r"\frac{k\sqrt[k]{\frac{a_1a_2\cdots a_k}{b_1b_2\cdots b_k}}}{b_{k+1}-b_k}",
            r"\frac{k\sqrt[k]{(a_1a_2\cdots a_k)(b_1b_2\cdots b_k)}}{b_{k+1}b_k}",
        ),
    ],
    "cmc-12-prelim-x-03": [
        (r"\arctan xy=", r"\arctan\frac{x}{y}="),
        (
            r"\ln\sqrt{x^2+y^2-1}-2\ln2",
            r"\ln\sqrt{x^2+y^2}-\frac{1}{2}\ln2",
        ),
    ],
    "cmc-13-prelim-x-03": [
        (r"x\int_0^x f(x-t)\,dt", r"x\int_0^x f(t)\,dt"),
    ],
    "cmc-14-prelim-s1-x-07": [
        (r"3\sqrt{2}xy", r"\frac{3}{2}xy"),
    ],
    "cmc-14-prelim-s1-x-10": [
        (r"\cot\frac{\sqrt{r_n}}{\lambda}", r"\left(\cot\sqrt{r_n}\right)^{\lambda}"),
    ],
    "cmc-14-prelim-s2-x-08": [
        (
            r"\frac{f'(\xi_1)f'(\xi_2)}{\sqrt{1-\xi_3}} \ge 2",
            r"f'(\xi_1)f'(\xi_2)\sqrt{1-\xi_3} \ge 2",
        ),
    ],
    "cmc-14-prelim-s2-x-09": [
        (
            r"\frac{x^2+y^2}{2}\sqrt{1-x^2}\,dx",
            r"\frac{x^2+y^2}{2\sqrt{1-x^2}}\,dx",
        ),
    ],
    "cmc-15-prelim-a-06": [
        (r"2x(2y-x^2y)", r"2x(2y-\frac{x^2}{y})"),
    ],
    "cmc-16-prelim-a-04": [
        (
            r"\frac{x-1}{1} = \frac{x-1}{1} = \frac{y}{1} = \frac{z-1}{-1}",
            r"\frac{x-1}{1} = \frac{y}{1} = \frac{z-1}{-1}",
        ),
    ],
}


def main() -> None:
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    log = []
    for case_id, rules in FIXES.items():
        item = cache.get(case_id)
        if item is None:
            raise SystemExit(f"缺少 {case_id}")
        before = item["latex"]
        after = before
        for old, new in rules:
            if after.count(old) != 1:
                raise SystemExit(
                    f"{case_id} 替换片段出现 {after.count(old)} 次：{old}"
                )
            after = after.replace(old, new)
        item["latex"] = after
        log.append((case_id, before, after))

    CACHE.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"已修正 {len(log)} 条")
    for case_id, before, after in log:
        print(f"- {case_id}")
        print(f"  旧: {before}")
        print(f"  新: {after}")


if __name__ == "__main__":
    main()
