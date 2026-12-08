"""全量检查报告：从 /alphas/{id} 重取每条 alpha 的**完整**检查表。

为什么需要它：
    `simulate_batch` 落盘的 `metrics` 字段取自仿真返回时的 `is` 段，
    那是平台在「模拟完成那一刻」算出的检查子集；之后 /alphas/{id} 会补算
    更多检查项（IS_LADDER_SHARPE / LOW_ROBUST_UNIVERSE_SHARPE / CLUSTER_TEST …）。
    只信 metrics 会漏判，且某些检查项的 value 在 metrics 里为 None 而触发表里的
    实际是有值的。判闸门一律以本脚本为准。

另外两条硬经验已内建进 `verdict()`：
  · LOW_2Y_SHARPE 无法计算时返回 None（不是 FAIL），此时不构成阻塞。
    纯基本面 alpha 常见此情况——这是它们能绕过「近两年 Sharpe」墙的原因。
  · QUICK 模式只跑精简检查表（约 6 项），「QUICK 全绿」不代表 FULL 能过。

用法：
    python check_report.py w12_results.json
    python check_report.py w12_results.json --sort s2y --csv out.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wq_api import BrainSession  # noqa: E402

# 会阻塞提交的检查项（PENDING 不算阻塞，需在提交时才能定论）
BLOCKING = (
    "LOW_SHARPE", "LOW_FITNESS", "LOW_TURNOVER", "HIGH_TURNOVER",
    "CONCENTRATED_WEIGHT", "LOW_SUB_UNIVERSE_SHARPE", "LOW_ROBUST_UNIVERSE_SHARPE",
    "LOW_2Y_SHARPE", "IS_LADDER_SHARPE", "UNITS", "MATCHES_COMPETITION",
    "SELF_CORRELATION", "PROD_CORRELATION",
)


def verdict(st: str) -> str:
    """把检查结果折叠成符号：PASS=+ FAIL=- WARNING=~ PENDING=· 缺失=_"""
    return {"PASS": "+", "FAIL": "-", "WARNING": "~",
            "PENDING": "·", "ERROR": "!"}.get(st or "", "_")


def fetch_one(b, item):
    name, aid = item
    try:
        d = b.request("GET", f"/alphas/{aid}", timeout=40).json()
    except Exception as e:  # noqa: BLE001
        return {"name": name, "aid": aid, "error": str(e)}
    isd = d.get("is") or {}
    checks = {}
    for c in isd.get("checks") or []:
        n = c.get("name")
        # 同名检查可能重复（如 MATCHES_THEMES / UNITS），保留最严的那个
        prev = checks.get(n)
        if prev is None or (prev.get("result") != "FAIL" and c.get("result") == "FAIL"):
            checks[n] = c

    def val(n):
        return (checks.get(n) or {}).get("value")

    def res(n):
        return (checks.get(n) or {}).get("result")

    S = isd.get("sharpe")
    sub = val("LOW_SUB_UNIVERSE_SHARPE")
    s2 = val("LOW_2Y_SHARPE")
    fails = [n for n in BLOCKING if res(n) == "FAIL"]
    pend = [n for n in BLOCKING if res(n) == "PENDING"]
    return {
        "name": name, "aid": aid,
        "settings": d.get("settings") or {},
        "S": S, "F": isd.get("fitness"), "TO": isd.get("turnover"),
        "Ret": isd.get("returns"), "DD": isd.get("drawdown"),
        "margin": isd.get("margin"),
        "sub": sub, "ratio": (sub / S) if (sub and S) else None,
        "s2y": s2, "decay2y": (s2 / S) if (s2 and S) else None,
        "robust": val("LOW_ROBUST_UNIVERSE_SHARPE"),
        "cluster": val("CLUSTER_TEST"),
        "ladder": val("IS_LADDER_SHARPE"),
        "fails": fails, "pending": pend,
        "checks": {n: {"v": val(n), "r": res(n)} for n in checks},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results", help="simulate_batch 的 --out JSON")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--sort", default="S",
                    choices=["S", "F", "ratio", "s2y", "robust", "TO", "margin"])
    ap.add_argument("--csv", default=None)
    ap.add_argument("--min-aid", action="store_true",
                    help="只打印拿到 alpha_id 的（默认行为，兼容旧参数）")
    args = ap.parse_args()

    src = Path(args.results)
    rows = json.loads(src.read_text())
    pairs = [(r.get("name") or "?", r["alpha_id"]) for r in rows if r.get("alpha_id")]
    noid = [r.get("name") for r in rows if not r.get("alpha_id")]

    b = BrainSession()
    b.authenticate()

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        recs = list(ex.map(lambda it: fetch_one(b, it), pairs))

    ok = [r for r in recs if "error" not in r]
    ok.sort(key=lambda r: -(r[args.sort] or -9e9))

    print(f"共 {len(rows)} 条变体，拿到 alpha {len(pairs)} 条，"
          f"无 alpha_id {len(noid)} 条，拉取失败 {len(recs) - len(ok)} 条\n")

    hdr = (f"{'name':26s} {'aid':9s} {'S':>5s} {'S2Y':>5s} {'2Y/S':>5s} "
           f"{'ROB':>5s} {'CLU':>5s} {'sub':>5s} {'ratio':>6s} {'F':>5s} "
           f"{'TO':>6s} {'mgn':>6s}  阻塞项")
    print(hdr)
    print("-" * len(hdr))
    for r in ok:
        s2 = r["s2y"]
        print(f"{r['name'][:26]:26s} {r['aid']:9s} {(r['S'] or 0):5.2f} "
              f"{(s2 if s2 is not None else float('nan')):5.2f} "
              f"{(r['decay2y'] or 0):5.2f} {(r['robust'] if r['robust'] is not None else float('nan')):5.2f} "
              f"{(r['cluster'] if r['cluster'] is not None else float('nan')):5.2f} "
              f"{(r['sub'] or 0):5.2f} {(r['ratio'] or 0):6.3f} {(r['F'] or 0):5.2f} "
              f"{(r['TO'] or 0):6.3f} {(r['margin'] or 0):6.4f}  "
              f"{','.join(f.replace('LOW_', '').replace('_SHARPE', '') for f in r['fails'])[:34]}")

    print("\n门槛参考（D1 顾问级）：S≥1.58  S2Y≥1.58  ROB≥0.70  F≥1.00  "
          "ratio≥0.532  TO∈[0.01,0.70]  margin≥0.0010")

    # 全绿判定
    green = []
    for r in ok:
        if r["fails"]:
            continue
        if (r["S"] or 0) < 1.58 or (r["F"] or 0) < 1.0:
            continue
        if (r["ratio"] or 0) < 0.532:
            continue
        green.append(r)
    print(f"\n===== 无阻塞失败项 + S/F/ratio 三项达标：{len(green)} 条 =====")
    for r in green:
        print(f"  {r['name'][:26]:26s} {r['aid']}  S{r['S']:.2f} F{r['F']:.2f} "
              f"ratio{r['ratio']:.3f}  待定: {','.join(r['pending']) or '无'}")

    out = src.with_suffix(".full.json")
    out.write_text(json.dumps(ok, ensure_ascii=False, indent=1, default=str),
                   encoding="utf-8")
    print(f"\n全量检查已写入 {out}")

    if args.csv:
        cols = ["name", "aid", "S", "s2y", "decay2y", "robust", "cluster", "sub",
                "ratio", "F", "TO", "Ret", "DD", "margin"]
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(ok)
        print(f"CSV → {args.csv}")


if __name__ == "__main__":
    main()
