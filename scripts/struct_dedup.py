#!/usr/bin/env python3
"""把 plan 展开压成「一个结构一条」的变体文件（供 `sim_drain.py --variants` 吃）。

为什么需要（SKILL 经验 138）
--------------------------
`gen_matrix` 展开出来的条数**不是**独立赌注数。`amr_idioms` 展开 11808 条，
但把表达式里的数字抹成 `#` 之后只剩 **483 个结构** —— 平均每个结构 24.45 条，
那 24 倍全部来自窗口 × 中性化 × decay × 权重组合。

先跑 483 个结构各一条，比把 24 倍 settings 一次摊开划算 24 倍的额度；
等某几族冒头之后再回头扫它们的 settings，才是有信息的顺序。

用法::

    python scripts/struct_dedup.py plans/p.json out.json            # 每结构 1 条
    python scripts/struct_dedup.py plans/p.json out.json --per-struct 3
    python scripts/struct_dedup.py plans/p.json --count-only        # 只看结构数

输出可直接喂：

    python scripts/sim_drain.py --plan plans/p.json --variants out.json ...
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_matrix import expand, filter_and_dedupe, load_plan  # noqa: E402

NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def structural_key(expr: str) -> str:
    """结构指纹的粗版：数字全部抹成 `#`、去空格。

    刻意的"粗"：窗口 10 与 60 在结构上不是两个赌注（经验 132），
    settings（decay / neutralization）根本不出现在表达式里，天然被合并。
    """
    return NUM_RE.sub("#", (expr or "").replace(" ", ""))


def _rank_key(v: dict) -> tuple:
    s = v.get("settings") or {}
    return (
        int(s.get("decay") or 0),
        0 if str(s.get("neutralization") or "").upper() == "INDUSTRY" else 1,
        v["name"],
    )


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="plan 展开 → 结构去重")
    ap.add_argument("plan")
    ap.add_argument("out", nargs="?", help="输出变体文件（--count-only 时可省）")
    ap.add_argument("--per-struct", type=int, default=1,
                    help="每个结构保留几条（默认 1；≥2 时按 decay 小、INDUSTRY 优先挑）")
    ap.add_argument("--max-complexity", type=float, default=14.0)
    ap.add_argument("--max-same-op", type=int, default=4)
    ap.add_argument("--count-only", action="store_true", help="只打印结构统计，不落盘")
    args = ap.parse_args(argv)

    plan = load_plan(Path(args.plan))
    kept, _stats = filter_and_dedupe(
        expand(plan), max_complexity=args.max_complexity, max_same_op=args.max_same_op
    )
    buckets: dict[str, list[dict]] = {}
    for v in kept:
        buckets.setdefault(structural_key(v["expression"]), []).append(v)

    sizes: dict[int, int] = {}
    for g in buckets.values():
        sizes[len(g)] = sizes.get(len(g), 0) + 1
    skeletons = len({v["name"].split("__")[0] for v in kept})
    multiple = len(kept) / max(1, len(buckets))

    print(f"plan          : {Path(args.plan).name}")
    print(f"合法变体      : {len(kept)}（骨架 {skeletons} 个）")
    print(f"结构不同      : {len(buckets)}")
    print(f"每结构平均倍数: {multiple:.2f}")
    print("倍数分布      : " + "  ".join(f"x{k}={v}" for k, v in sorted(sizes.items())[:8]))
    if multiple > 8:
        print("⚠️ 平均倍数 >8：这份 plan 的额度主要花在窗口/decay/权重上，"
              "先用本脚本压到「一结构一条」再铺量（经验 138）。")

    if args.count_only or not args.out:
        return 0

    picked: list[dict] = []
    for group in buckets.values():
        group.sort(key=_rank_key)
        picked.extend(group[: args.per_struct])
    payload = {v["name"]: {"expression": v["expression"], **v["settings"]} for v in picked}
    Path(args.out).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n取 {len(picked)} 条（每结构 {args.per_struct} 条）→ {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
