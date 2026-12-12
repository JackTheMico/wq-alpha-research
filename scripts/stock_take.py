# -*- coding: utf-8 -*-
"""候选盘点：把「跑过多少条」翻译成「现在能交几条」。

为什么需要它
------------
仿真额度是消耗品（每天 5000 条），提交额度是稀缺品（每天 1 条）。一轮铺量之后
账户里会散落几十条「IS 全绿」的落盘记录，**账面条数 ≠ 可交条数**，因为
`SELF_CORRELATION = 0.7` 是**逐条占位**的：交掉一条，与它相关 >0.7 的同族候选
就全部作废。2026-12-12 AMR 实测：35 条零 FAIL → 按 0.7 占位去重后只剩 3 条。

所以盘点的正确口径是三层，缺一层都会高估：

  1. **账面层**（零网络）：合并多个 `*.results.json` → 表达式去重 → 按 Fitness 分桶；
  2. **硬闸层**（`scripts/preflight.py`）：字段年龄 ≥500 天、ladder 数值、主题命中；
  3. **占位层**（本脚本）：候选两两日收益相关矩阵 + 贪心去重，算出**互不撞 SELF 的最大子集**。

平台 SELF ≈ 本地日收益相关 + 0.086（SKILL 原则 46），所以本地等效闸门是 **0.61**
（不是 0.7）—— 按 0.7 选点会在提交时被推高到 0.79 拒掉。

用法
----
    # 1. 只做账面分层（零网络，秒级）
    python scripts/stock_take.py --results-dir .workbuddy/tmp/d1212c

    # 2. 加上占位层：用已有 PnL 缓存算相关矩阵 + 贪心去重
    python scripts/stock_take.py --results-dir .workbuddy/tmp/d1212c \
        --pnl-cache .workbuddy/tmp/d1212c/pnl_cache.json

    # 3. 缓存不全时联网补齐（读接口，不耗仿真额度）
    python scripts/stock_take.py --results-dir .workbuddy/tmp/d1212c \
        --pnl-cache .../pnl_cache.json --pull --json stock.json

输出：账面分层表 + 相关矩阵 + 「最多能交几条」的贪心组合（每条带与已选的最大相关）。
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# 平台 SELF_CORRELATION 判决线
PLATFORM_SELF_CUT = 0.7
# 平台 ≈ 本地日收益相关 + 0.086（SKILL 原则 46，2026-11 EUR/TOPCS1600 标定）
PLATFORM_LOCAL_OFFSET = 0.086
LOCAL_SELF_CUT = PLATFORM_SELF_CUT - PLATFORM_LOCAL_OFFSET  # ≈ 0.614

BUCKETS = [(2.0, "F>=2.0"), (1.8, "1.8<=F<2.0"), (1.5, "1.5<=F<1.8"),
           (1.0, "1.0<=F<1.5"), (0.0, "<1.0")]


def norm_expr(expr) -> str:
    """去空格归一，用于跨文件去重（同一表达式可能被 QUICK/FULL 各跑一遍）。"""
    if isinstance(expr, dict):
        expr = expr.get("code")
    return re.sub(r"\s+", "", expr or "")


def rec_expr(rec: dict) -> str:
    expr = rec.get("expression")
    if not expr:
        expr = (rec.get("payload") or {}).get("regular")
    return norm_expr(expr)


def collect_rows(files: list[str]) -> list[dict]:
    """把若干落盘结果读成扁平记录；同一表达式只留信息最全的一条。"""
    rows: dict[str, dict] = {}
    for fn in files:
        try:
            data = json.loads(Path(fn).read_text(encoding="utf-8"))
        except Exception:
            continue
        for rec in (data if isinstance(data, list) else []):
            m = rec.get("metrics") or {}
            if "sharpe" not in m:
                continue
            key = rec_expr(rec) or (rec.get("alpha_id") or "")
            settings = (rec.get("payload") or {}).get("settings") or {}
            mode = settings.get("simulationMode") or "FULL"
            checks = {c.get("name"): c.get("result") for c in (m.get("checks") or []) if c.get("name")}
            row = {
                "alpha_id": rec.get("alpha_id"),
                "name": rec.get("name"),
                "file": Path(fn).name,
                "mode": mode,
                "S": m.get("sharpe"), "F": m.get("fitness"), "TO": m.get("turnover"),
                "Ret": m.get("returns"), "DD": m.get("drawdown"), "margin": m.get("margin"),
                "fails": sorted(k for k, v in checks.items() if v == "FAIL"),
                "theme": checks.get("MATCHES_PYRAMID") == "PASS",
                "expr": key,
            }
            prev = rows.get(key)
            # 优先保留 FULL 阶段记录（检查表最全、且只有 FULL 能提交），否则保留 F 更高的
            better = (row["mode"] == "FULL", row["file"].endswith("full.results.json"), row["F"] or 0)
            if prev is None or better > (prev["mode"] == "FULL",
                                         prev["file"].endswith("full.results.json"), prev["F"] or 0):
                rows[key] = row
    return list(rows.values())


def bucket_of(row: dict) -> str:
    """分层口径：有 FAIL 一律不可交，不看 F。"""
    if row["fails"]:
        return "FAIL"
    f = row["F"] or 0.0
    for lo, label in BUCKETS:
        if f >= lo:
            return label
    return "<1.0"


def daily_ret(series: dict) -> dict:
    """累计 PnL → 日收益差分。不做差分算出的相关会虚高到 0.9+，是经典误判源。"""
    out, prev = {}, None
    for date in sorted(series):
        val = series[date]
        if prev is not None and val is not None:
            out[date] = val - prev
        prev = val
    return out


def corr(a: dict, b: dict) -> float | None:
    keys = sorted(set(a) & set(b))
    n = len(keys)
    if n < 60:
        return None
    ma = sum(a[k] for k in keys) / n
    mb = sum(b[k] for k in keys) / n
    num = sum((a[k] - ma) * (b[k] - mb) for k in keys)
    da = sum((a[k] - ma) ** 2 for k in keys) ** 0.5
    db = sum((b[k] - mb) ** 2 for k in keys) ** 0.5
    return num / (da * db) if da and db else None


def greedy_pick(cands: list[dict], rets: dict, cut: float,
                allow_quick: bool = False) -> tuple[list[dict], list[dict]]:
    """按 Fitness 降序贪心占位：与已选任一相关 ≥cut 即剔除（SELF 是逐条占位）。

    QUICK 模式 alpha 平台直接 `400 Cannot submit QUICK mode alphas`（SKILL 原则 40），
    所以它们只算「值得 FULL 复跑的候选」，不进可交集合；`allow_quick=True` 仅供复盘。
    """
    selected, rejected = [], []
    for row in sorted(cands, key=lambda r: -(r["F"] or 0)):
        aid = row["alpha_id"]
        if row.get("mode", "FULL") != "FULL" and not allow_quick:
            rejected.append({**row, "why": "QUICK 需 FULL 重跑"})
            continue
        mine = rets.get(aid)
        if mine is None:
            rejected.append({**row, "why": "无 PnL"})
            continue
        clash = None
        for s in selected:
            c = corr(mine, rets.get(s["alpha_id"]) or {})
            if c is not None and c >= cut:
                clash = (s, c)
                break
        if clash:
            rejected.append({**row, "why": f"撞 {clash[0]['alpha_id']} {clash[1]:.3f}"})
        else:
            selected.append(row)
    return selected, rejected


def pull_pnl(ids: list[str], cache: dict) -> None:
    from wq_api import BrainSession

    b = BrainSession()
    b.authenticate()
    for aid in ids:
        if aid in cache:
            continue
        try:
            cache[aid] = {d: v for d, v in b.pnl_series(aid)}
            print(f"  pnl {aid}: {len(cache[aid])} 天", flush=True)
        except Exception as e:  # 限流/未完成都当缺数据，不中断
            print(f"  pnl {aid}: FAIL {repr(e)[:120]}", flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="候选盘点：账面分层 + SELF 占位去重")
    ap.add_argument("--results", nargs="*", default=[], help="结果 JSON 文件")
    ap.add_argument("--results-dir", help="目录，自动收 *.results.json")
    ap.add_argument("--pnl-cache", help="PnL 缓存 {aid: {date: 累计值}}")
    ap.add_argument("--pull", action="store_true", help="缓存缺失时联网补 PnL")
    ap.add_argument("--corr-cut", type=float, default=LOCAL_SELF_CUT,
                    help=f"本地相关闸门（默认 {LOCAL_SELF_CUT:.3f} = 平台 0.7 − 0.086）")
    ap.add_argument("--min-f", type=float, default=1.0, help="参与去重的最低 Fitness")
    ap.add_argument("--max", type=int, default=0, help="参与去重的上限条数（0=不限）")
    ap.add_argument("--allow-quick", action="store_true",
                    help="把 QUICK 模式候选也算作可交（仅复盘；平台会 400 拒交）")
    ap.add_argument("--json", help="把结论落盘")
    args = ap.parse_args(argv)

    files = list(args.results)
    if args.results_dir:
        files += sorted(glob.glob(str(Path(args.results_dir) / "*.results.json")))
    if not files:
        ap.error("给 --results 或 --results-dir")
    rows = collect_rows(files)
    print(f"读取 {len(files)} 个结果文件 → {len(rows)} 条唯一表达式")

    counts: dict[str, int] = {}
    for r in rows:
        counts[bucket_of(r)] = counts.get(bucket_of(r), 0) + 1
    print("\n=== 账面分层 ===")
    for label in ["F>=2.0", "1.8<=F<2.0", "1.5<=F<1.8", "1.0<=F<1.5", "<1.0", "FAIL"]:
        print(f"  {label:<14} {counts.get(label, 0)}")

    clean = [r for r in rows if not r["fails"] and (r["F"] or 0) >= args.min_f]
    clean.sort(key=lambda r: -(r["F"] or 0))
    if args.max:
        clean = clean[:args.max]
    print(f"\n=== 零 FAIL 且 F>={args.min_f} ：{len(clean)} 条 ===")
    quick_n = sum(1 for r in clean if r.get("mode", "FULL") != "FULL")
    if quick_n:
        print(f"  ⚠️ 其中 {quick_n} 条是 QUICK 模式：平台 `400 Cannot submit QUICK mode alphas`，"
              f"必须先 FULL 重跑（原则 40）")
    for r in clean:
        print("  %-10s %-26s S%.2f F%.2f TO%5.1f%% Ret%5.1f%% %s 主题%s" % (
            r["alpha_id"], str(r["name"])[:26], r["S"] or 0, r["F"] or 0,
            (r["TO"] or 0) * 100, (r["Ret"] or 0) * 100,
            r.get("mode", "FULL"), "Y" if r["theme"] else "?"))

    if not args.pnl_cache:
        print("\n（未给 --pnl-cache，跳过占位层。加它才能算出「能交几条」。）")
        return 0

    cache_path = Path(args.pnl_cache)
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    if args.pull:
        pull_pnl([r["alpha_id"] for r in clean], cache)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    rets = {aid: daily_ret(s) for aid, s in cache.items() if s}
    selected, rejected = greedy_pick(clean, rets, args.corr_cut, allow_quick=args.allow_quick)

    ids = [r["alpha_id"] for r in clean if r["alpha_id"] in rets]
    print(f"\n=== 候选间相关矩阵（{len(ids)} 条，日收益差分） ===")
    print("            " + "".join(f"{a[:9]:>10}" for a in ids))
    for a in ids:
        print(f"{a[:11]:<12}" + "".join(
            f"{(corr(rets[a], rets[b]) or 0):>10.3f}" for b in ids))

    print(f"\n=== 贪心占位（本地闸门 {args.corr_cut:.3f} ≈ 平台 0.7）：最多能交 {len(selected)} 条 ===")
    for r in selected:
        print("  ✔ %-10s S%.2f F%.2f TO%5.1f%%" % (
            r["alpha_id"], r["S"] or 0, r["F"] or 0, (r["TO"] or 0) * 100))
    for r in rejected:
        print("  ✘ %-10s S%.2f F%.2f  %s" % (
            r["alpha_id"], r["S"] or 0, r["F"] or 0, r["why"]))

    if args.json:
        Path(args.json).write_text(json.dumps(
            {"counts": counts, "clean": clean, "selected": selected, "rejected": rejected},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n落盘 {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
