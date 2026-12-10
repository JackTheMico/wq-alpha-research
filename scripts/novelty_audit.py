#!/usr/bin/env python3
"""原创性审计：这批候选里有多少只是「历史 alpha 的换皮」？——零额度，仿真前跑。

为什么必须有这一步
------------------
2026-12 的教训是：`PROD_CORRELATION` 不是运气问题，是**结构性同源**问题。
一个 plan 展开 9000 条，如果骨架全是 `rank(w1*rank(A)+w2*rank(B)+...)`，
那 9000 条本质上是同一个 alpha 的 9000 个参数点——它们彼此 SELF 相关 0.9+，
与市面上的价值 alpha PROD 相关 0.75+，跑完一条都交不上去。

「原创性」只有在仿真前被量化，才可能被优化。本脚本给三个量：

    novelty       = 1 − max(与历史语料的结构相似度)   ← 整体有多新
    new_ops       = 这批用到的、历史里没出现过的算子   ← 是不是新方言
    new_fields    = 这批用到的、历史里没出现过的字段   ← 是不是新数据

经验阈值（来自已提交 30+ 条 alpha 的复盘口径）：

    novelty ≥ 0.50  很好，基本是没试过的结构
    novelty ≥ 0.35  可以跑，值得占用额度
    novelty <  0.20  换皮，别浪费额度

用法
----
    # 审计一个变体文件（默认拿 alpha_db.json 当历史）
    python scripts/novelty_audit.py --variants v.json

    # 同时把历史扩到近期所有批次结果
    python scripts/novelty_audit.py --variants v.json --history 'runs/*.json'

    # 过滤出够新的，直接喂给 simulate_batch
    python scripts/novelty_audit.py --variants v.json --min-novelty 0.35 \
        --write-filtered v.novel.json

    # 只想知道「这批里最像旧东西的 10 条」
    python scripts/novelty_audit.py --variants v.json --top 10
"""
from __future__ import annotations

import argparse
import glob
import json
import statistics
import sys
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from expr_structure import Fingerprint, SymbolIndex, bit_similarity  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
MAX_HISTORY = 20000

# 除了 alpha_db.json，这些地方也散落着"跑过的表达式"，默认一起当历史语料。
# 少了它们，novelty 会虚高（只看已提交的 99 条，等于假装昨天没跑过）。
AUTO_HISTORY_GLOBS = [
    "simulation_cache*.jsonl",
    "scripts/simulation_cache*.jsonl",
    "*.results.json",
    "batch_results.json",
    ".workbuddy/tmp/**/*.full.json",
]


# ---------------------------------------------------------------------------
# 语料收集
# ---------------------------------------------------------------------------

def harvest(obj: Any, out: list[str]) -> None:
    """递归捞表达式：认 `expression` / `regular` 两个键（覆盖变体文件与仿真结果）。"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("expression", "regular") and isinstance(v, str) and "(" in v:
                out.append(v)
            else:
                harvest(v, out)
    elif isinstance(obj, list):
        for v in obj:
            harvest(v, out)


def load_history(db: str | None, patterns: Iterable[str]) -> list[str]:
    exprs: list[str] = []
    if db:
        p = Path(db)
        if not p.is_absolute():
            p = SKILL_DIR / db
        if p.is_file():
            harvest(json.loads(p.read_text(encoding="utf-8")), exprs)
        else:
            print(f"⚠️ 历史库 {p} 不存在，跳过")
    for pat in patterns:
        for fp in sorted(glob.glob(pat)):
            path = Path(fp)
            try:
                if path.suffix == ".jsonl":
                    for line in path.read_text(encoding="utf-8").splitlines():
                        if line.strip():
                            harvest(json.loads(line), exprs)
                else:
                    harvest(json.loads(path.read_text(encoding="utf-8")), exprs)
            except (json.JSONDecodeError, OSError) as exc:
                print(f"⚠️ 读不了 {path}：{exc}")
    # 去重保序
    seen: set[str] = set()
    uniq: list[str] = []
    for e in exprs:
        if e not in seen:
            seen.add(e)
            uniq.append(e)
    return uniq


def load_variants(path: Path) -> list[tuple[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    items: list[tuple[str, str]] = []
    if isinstance(data, dict):
        for name, spec in data.items():
            expr = spec.get("expression") if isinstance(spec, dict) else spec
            if isinstance(expr, str):
                items.append((name, expr))
    elif isinstance(data, list):
        for i, spec in enumerate(data):
            expr = spec.get("expression") if isinstance(spec, dict) else spec
            if isinstance(expr, str):
                items.append((f"#{i}", expr))
    return items


# ---------------------------------------------------------------------------
# 审计
# ---------------------------------------------------------------------------

def audit(cands: list[tuple[str, str]], history: list[str], *, cap_history: int = MAX_HISTORY) -> dict:
    if len(history) > cap_history:
        print(f"⚠️ 历史语料 {len(history)} 条，超过上限 {cap_history}，按等距抽样裁剪")
        step = len(history) / cap_history
        history = [history[min(int(i * step), len(history) - 1)] for i in range(cap_history)]

    idx = SymbolIndex()
    hist_bits = [idx.encode(Fingerprint.of(e)) for e in history]
    hist_ops: set[str] = set()
    hist_fields: set[str] = set()
    for e in history:
        fp = Fingerprint.of(e)
        hist_ops |= fp.ops
        hist_fields |= fp.fields

    rows: list[dict[str, Any]] = []
    for name, expr in cands:
        fp = Fingerprint.of(expr)
        b = idx.encode(fp)
        best = -1.0
        best_expr = ""
        for hb, he in zip(hist_bits, history):
            s = bit_similarity(b, hb)
            if s > best:
                best, best_expr = s, he
        new_ops = sorted(fp.ops - hist_ops)
        new_fields = sorted(fp.fields - hist_fields)
        rows.append({
            "name": name,
            "expression": expr,
            "novelty": round(1.0 - max(best, 0.0), 3),
            "max_similarity": round(best, 3),
            "nearest": best_expr,
            "new_ops": new_ops,
            "new_fields": new_fields,
            "label": fp.label(),
        })
    return {"rows": rows, "history_size": len(history),
            "history_ops": sorted(hist_ops), "history_fields": len(hist_fields)}


def intra_dupes(rows: list[dict[str, Any]], *, threshold: float = 0.95) -> list[list[str]]:
    """同方言簇：结构指纹相似度 ≥ threshold 的分组。

    ⚠️ 这**不是**「重复」。指纹是方言级的（算子集合 + 字段集合 + 形状），
    看不到代数差异，所以 `rank(a-b)` 与 `rank(b-a)` 会落进同一簇——
    那是同一种方言的两个不同赌注，值得各跑一条。
    它只用来看「这批是不是全押在一个方言上」。
    """
    idx = SymbolIndex()
    bits = [idx.encode(Fingerprint.of(r["expression"])) for r in rows]
    n = len(rows)
    if n > 1500:  # O(n²)，大池子只抽样看趋势
        step = n // 1200
        rows = rows[::step]
        bits = bits[::step]
        n = len(rows)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i in range(n):
        for j in range(i + 1, n):
            if bit_similarity(bits[i], bits[j]) >= threshold:
                parent[find(i)] = find(j)
    groups: dict[int, list[str]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(rows[i]["name"])
    return [g for g in groups.values() if len(g) > 1]


_NUM_RE = __import__("re").compile(r"\d+(?:\.\d+)?")


def normalized_expr(expr: str) -> str:
    """把数字全部抹成 #：`rank(0.4*rank(a)+0.6*rank(b))` → `rank(#*rank(a)+#*rank(b))`。

    两条表达式**归一化后相同但原文不同** = 纯换权重换皮，正是
    `amr_m31_retboost` 那 2772 条的病根。这是本脚本最该报的一个数。
    """
    return _NUM_RE.sub("#", (expr or "").replace(" ", ""))


def reskin_groups(rows: list[dict[str, Any]]) -> list[list[str]]:
    """换皮组：同一归一化表达式下的多条候选。"""
    groups: dict[str, list[str]] = {}
    raw: dict[str, list[str]] = {}
    for r in rows:
        k = normalized_expr(r["expression"])
        groups.setdefault(k, []).append(r["name"])
        raw.setdefault(k, []).append(r["expression"])
    out: list[list[str]] = []
    for k, names in groups.items():
        if len(names) > 1 and len(set(raw[k])) > 1:  # 原文不同才算换皮
            out.append(names)
    return out


def print_report(res: dict, *, min_novelty: float, top: int,
                 clusters: list[list[str]], reskins: list[list[str]]) -> None:
    rows = res["rows"]
    novs = sorted(r["novelty"] for r in rows)
    n = len(rows)
    if not n:
        print("没有候选。")
        return
    pass_n = sum(1 for r in rows if r["novelty"] >= min_novelty)
    n_reskin = sum(len(g) for g in reskins)
    print("=== 原创性审计 ===")
    print(f"历史语料      : {res['history_size']} 条（{len(res['history_ops'])} 种算子 / {res['history_fields']} 个字段）")
    print(f"候选          : {n} 条")
    print(f"novelty 均值  : {statistics.fmean(novs):.2f}   中位 {statistics.median(novs):.2f}   "
          f"最低 {novs[0]:.2f}   最高 {novs[-1]:.2f}")
    print(f"过线（≥{min_novelty}）: {pass_n} 条（{pass_n / n:.0%}）")
    print(f"换皮组        : {len(reskins)} 组 / {n_reskin} 条"
          f"（归一化后同一条，只是权重/窗口不同）")

    new_ops = sorted({o for r in rows for o in r["new_ops"]})
    new_fields = sorted({f for r in rows for f in r["new_fields"]})
    print(f"本批新算子    : {len(new_ops)} 种 {new_ops[:10] if new_ops else '（全是历史里用过的）'}")
    print(f"本批新字段    : {len(new_fields)} 个 {new_fields[:8] if new_fields else '（全是历史里用过的）'}")

    labels: dict[str, int] = {}
    for r in rows:
        labels[r["label"]] = labels.get(r["label"], 0) + 1
    print("结构标签 top5 : " + "  ".join(f"{k}={v}" for k, v in sorted(labels.items(), key=lambda x: -x[1])[:5]))

    print(f"\n--- 最像历史旧东西的 {top} 条（优先砍掉）---")
    for r in sorted(rows, key=lambda x: x["novelty"])[:top]:
        print(f"  novelty={r['novelty']:.2f} sim={r['max_similarity']:.2f}  [{r['name']}]")
        print(f"      候选: {r['expression'][:110]}")
        print(f"      最近: {r['nearest'][:110]}")

    if reskins:
        worst = sorted(reskins, key=len, reverse=True)[:3]
        print(f"\n⚠️ 换皮组：{len(reskins)} 组 / {n_reskin} 条 —— 这就是"
              f"「14 个骨架 = 1 个 alpha」的形态，建议每组只留 1 条")
        for g in worst:
            print(f"   {len(g)} 条: {', '.join(g[:4])}{' ...' if len(g) > 4 else ''}")
    else:
        print("\n换皮组：无（每条都在结构/代数上有真实差异）")

    if clusters:
        big = sum(len(g) for g in clusters)
        print(f"\n同方言簇：{len(clusters)} 组 / {big} 条（相似度 ≥0.95，只是提示不是重复）")
        for g in sorted(clusters, key=len, reverse=True)[:3]:
            print(f"   {len(g)} 条: {', '.join(g[:3])}{' ...' if len(g) > 3 else ''}")
        print("   → 同方言的不同赌注可以各跑一条；但如果整批只有 1–2 个簇，"
              "说明 plan 缺方言（见 references/idioms.md §4）")
    else:
        print("\n同方言簇：无（结构分散度合格）")

    verdict = []
    if statistics.fmean(novs) < 0.2:
        verdict.append("novelty 均值 <0.2 → 这批是换皮，别烧额度")
    if len(reskins) and n_reskin / n > 0.3:
        verdict.append(f"换皮占比 {n_reskin / n:.0%} >30% → 先把权重轴砍掉，换方言")
    if len(labels) < 4:
        verdict.append(f"结构标签只有 {len(labels)} 种 → plan 的骨架太单一")
    print("\n结论：" + ("；".join(verdict) if verdict else "原创性合格，可以铺量。"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="仿真前原创性审计：候选 vs 历史语料的结构相似度")
    ap.add_argument("--variants", required=True, help="变体文件（{name: {expression}}）")
    ap.add_argument("--db", default="alpha_db.json", help="历史 alpha 库（默认 alpha_db.json）")
    ap.add_argument("--history", action="append", default=[],
                    help="额外历史 glob（可多次给），如 'runs/*.json'")
    ap.add_argument("--min-novelty", type=float, default=0.35,
                    help="过线阈值（默认 0.35；<0.2 = 换皮，别烧额度）")
    ap.add_argument("--dedupe-sim", type=float, default=0.95,
                    help="同方言簇的相似度阈值（默认 0.95，仅用于提示）")
    ap.add_argument("--top", type=int, default=5, help="列出最不新的前 N 条")
    ap.add_argument("--write-filtered", default=None,
                    help="把过线的候选写到这个路径（可直接喂 simulate_batch）")
    ap.add_argument("--drop-reskin", action="store_true",
                    help="写过滤结果时，换皮组只保留第一条（推荐：一组换权重只留一个代表）")
    ap.add_argument("--no-auto-history", action="store_true",
                    help="不自动扫描 simulation_cache / *.results.json 当历史")
    ap.add_argument("--report-json", default=None, help="完整报告落盘路径")
    ap.add_argument("--max-history", type=int, default=MAX_HISTORY)
    args = ap.parse_args(argv)

    cands = load_variants(Path(args.variants))
    if not cands:
        print("变体文件里没有表达式。")
        return 1
    patterns = list(args.history)
    if not args.no_auto_history:
        patterns += [str(SKILL_DIR / g) for g in AUTO_HISTORY_GLOBS]
    history = load_history(args.db, patterns)
    if len(history) < 5:
        print("⚠️ 历史语料太少（<5 条），novelty 会虚高，结论不可信。")

    res = audit(cands, history, cap_history=args.max_history)
    rows = res["rows"]
    clusters = intra_dupes(rows, threshold=args.dedupe_sim)
    reskins = reskin_groups(rows)
    print_report(res, min_novelty=args.min_novelty, top=args.top,
                 clusters=clusters, reskins=reskins)

    if args.report_json:
        Path(args.report_json).write_text(
            json.dumps({**res, "clusters": clusters, "reskins": reskins},
                       indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"\n报告 → {args.report_json}")

    if args.write_filtered:
        drop: set[str] = set()
        if args.drop_reskin:
            for g in reskins:
                drop |= set(g[1:])  # 每组只留第一条
        keep = [r for r in rows if r["novelty"] >= args.min_novelty and r["name"] not in drop]
        src = json.loads(Path(args.variants).read_text(encoding="utf-8"))
        payload: dict[str, Any] = {}
        kept_names = {r["name"] for r in keep}
        if isinstance(src, dict):
            for name, spec in src.items():
                if name in kept_names:
                    payload[name] = spec
        Path(args.write_filtered).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"过滤后 {len(payload)} 条 → {args.write_filtered}")
        if not payload:
            print("⚠️ 一条都没过线：这份 plan 在结构上没有新东西，回去改 wrappers / 换方言（§14）。")
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
