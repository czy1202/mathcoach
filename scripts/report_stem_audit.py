"""把 stem_audit.json 转成便于人工复核的 Markdown 报告。"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    source = ROOT / "reports/stem_audit.json"
    data = json.loads(source.read_text(encoding="utf-8"))
    items = sorted(
        (item for item in data.values() if item.get("structural")),
        key=lambda item: item["id"],
    )

    lines = [
        "# 题干结构审计报告",
        "",
        f"- 已审计：{len(data)} 题",
        f"- 结构可疑：{len(items)} 题",
        "",
        "判定依据：\\frac / \\sqrt 数量变化，或新结果缺多位数。",
        "",
    ]
    for item in items:
        lines += [
            f"## {item['id']} · {item['source']}",
            "",
            f"- frac：{item['frac_old']} → {item['frac_new']}",
            f"- sqrt：{item['sqrt_old']} → {item['sqrt_new']}",
            f"- 新结果缺数字：{', '.join(item['numbers_missing_in_new']) or '无'}",
            "",
            "**原始文字**",
            "",
            "```text",
            item["question"],
            "```",
            "",
            "**当前展示**",
            "",
            "```latex",
            item["old"],
            "```",
            "",
            "**严格重建**",
            "",
            "```latex",
            item["new"],
            "```",
            "",
        ]

    out = ROOT / "reports/stem_audit.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"写入 {out}，共 {len(items)} 条")


if __name__ == "__main__":
    main()
