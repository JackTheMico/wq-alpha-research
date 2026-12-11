# -*- coding: utf-8 -*-
"""库存盘点：账户里有多少「IS 全绿但还没提交」的现成候选（零仿真额度）。

为什么要先跑这个：每次开新一批都要烧仿真额度，但账户里往往已经躺着几十条
过了 S/F/TO + 全部 IS checks 的现成 alpha —— 它们只需要过 `SELF_CORRELATION`
与 `PROD_CORRELATION` 两道提交闸，而这两道闸的检查（列表 GET + `pnl_series`）
**完全不耗仿真额度**。

用法：
    python scripts/inventory.py                    # 概览：分箱过线率 + 算子预算分布
    python scripts/inventory.py --full-green       # 只列 IS 真全绿、未提交的候选
    python scripts/inventory.py --sort sharpe --top 20
    python scripts/inventory.py --json inv.json     # 落盘，供后续 corr 预筛

注意：`GET /alphas` 单次查询硬顶 1000 条（更多会报
`Cannot display more than the first 1,000 alphas`），所以本脚本只覆盖最近 1000 条。
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wq_api import BrainSession  # noqa: E402

IS_SHARPE_MIN = 1.58
IS_FITNESS_MIN = 1.0
TO_BAND = (0.01, 0.70)

# 本地算子数 → 平台 operatorCount 的实测区间（见 SKILL 硬性声明 ⑥）
OP_BANDS = [(0, 8, "≤15"), (9, 13, "16~25"), (14, 18, "27~30"),
            (19, 20, "31~34"), (21, 22, "36~51"), (23, 999, "45+")]


def _f(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def op_band(n: int | None) -> str:
    if not n:
        return "?"
    for lo, hi, label in OP_BANDS:
        if lo <= n <= hi:
            return label
    return "?"


def load(limit: int = 1000) -> list[dict]:
    brain = BrainSession()
    brain.authenticate()
    rows = brain.alphas(page_size=100, max_items=limit)
    out = []
    for r in rows:
        is_ = r.get("is") or {}
        checks = {c.get("name"): (c.get("result") or c.get("value"))
                  for c in (is_.get("checks") or [])}
        fails = sorted(k for k, v in checks.items()
                       if v in ("FAIL", "FAILED", False, "ERROR"))
        st_ = r.get("settings") or {}
        out.append({
            "id": r.get("id"),
            "status": r.get("status"),
            "submitted": bool(r.get("dateSubmitted")),
            "sharpe": _f(is_.get("sharpe")),
            "fitness": _f(is_.get("fitness")),
            "turnover": _f(is_.get("turnover")),
            "returns": _f(is_.get("returns")),
            "drawdown": _f(is_.get("drawdown")),
            "self": _f(is_.get("selfCorrelation")),
            "prod": _f(is_.get("prodCorrelation")),
            "ops": (r.get("regular") or {}).get("operatorCount"),
            "region": st_.get("region"), "universe": st_.get("universe"),
            "delay": st_.get("delay"), "neut": st_.get("neutralization"),
            "decay": st_.get("decay"),
            "created": (r.get("dateCreated") or "")[:10],
            "checks": len(checks), "fails": fails,
            "code": (r.get("regular") or {}).get("code"),
        })
    return out


def passes_sft(r: dict) -> bool:
    return (r["sharpe"] or 0) >= IS_SHARPE_MIN and (r["fitness"] or 0) >= IS_FITNESS_MIN \
        and r["turnover"] is not None and TO_BAND[0] <= r["turnover"] <= TO_BAND[1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="库存盘点（零仿真额度）")
    ap.add_argument("--limit", type=int, default=1000, help="最多拉多少条（平台硬顶 1000）")
    ap.add_argument("--full-green", action="store_true", help="只列 IS 全部 checks 通过且未提交")
    ap.add_argument("--passing", action="store_true", help="只列过 S/F/TO 三关且未提交")
    ap.add_argument("--sort", choices=["sharpe", "fitness", "turnover", "ops"], default="turnover")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--json", help="把结果落盘为 JSON")
    a = ap.parse_args(argv)

    recs = load(a.limit)
    print(f"拉到 {len(recs)} 条 alpha（平台单查询硬顶 1000）", flush=True)

    pool = [r for r in recs if not r["submitted"]]
    passing = [r for r in pool if passes_sft(r)]
    green = [r for r in passing if not r["fails"]]

    print(f"\n未提交 {len(pool)} 条 → 过 S/F/TO 三关 {len(passing)} 条 "
          f"→ 其中 IS checks 无 FAIL（真全绿）{len(green)} 条")
    if passing:
        c = Counter(f for r in passing if r["fails"] for f in r["fails"])
        if c:
            print("  其余卡在:", ", ".join(f"{k}×{v}" for k, v in c.most_common(6)))

    # ---- 算子预算分布（仅统计有读数的）----
    print("\n算子预算分箱（本地/平台口径参照 SKILL 硬性声明 ⑥）")
    print("平台算子数 | 条数 | 过线率 | S中位 | F中位 | TO中位 | Eff中位")
    buckets: dict[str, list[dict]] = defaultdict(list)
    for r in recs:
        if r["ops"] and r["sharpe"] is not None and r["fitness"] is not None:
            for lo, hi in [(0, 15), (16, 20), (21, 25), (26, 30), (31, 40), (41, 999)]:
                if lo <= r["ops"] <= hi:
                    buckets[f"{lo}-{hi}" if hi < 999 else "41+"].append(r)
                    break
    order = ["0-15", "16-20", "21-25", "26-30", "31-40", "41+"]
    for k in order:
        v = buckets.get(k) or []
        if not v:
            continue
        ok = [r for r in v if passes_sft(r)]
        S = [r["sharpe"] for r in v]
        F = [r["fitness"] for r in v]
        T = [r["turnover"] for r in v if r["turnover"] is not None]
        eff = [(r["fitness"] / r["sharpe"]) ** 2 for r in v if r["sharpe"] and r["sharpe"] > 0]
        print("%-8s | %4d | %5.1f%% | %5.2f | %5.2f | %5.1f%% | %.2f" % (
            k, len(v), 100 * len(ok) / len(v),
            st.median(S), st.median(F), 100 * st.median(T), st.median(eff)))

    target = green if a.full_green else (passing if a.passing else green)
    key = {"sharpe": lambda r: -(r["sharpe"] or 0),
           "fitness": lambda r: -(r["fitness"] or 0),
           "turnover": lambda r: r["turnover"] or 9,
           "ops": lambda r: r["ops"] or 9}[a.sort]
    target = sorted(target, key=key)[: a.top]

    print(f"\n=== 候选（{len(target)} 条，按 {a.sort} 排）===")
    for r in target:
        print("%-10s S=%-5s F=%-5s TO=%-6s DD=%-6s ops=%-3s(平台%-6s) %s/%s d%s %s" % (
            r["id"], r["sharpe"], r["fitness"], r["turnover"], r["drawdown"],
            r["ops"] or "?", op_band(r["ops"]), r["region"], r["universe"], r["delay"],
            (r["code"] or "")[:44]))

    if a.json:
        Path(a.json).write_text(json.dumps(
            {"all": recs, "passing": passing, "full_green": green},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n已写入 {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
