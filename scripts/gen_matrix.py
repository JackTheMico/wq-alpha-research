#!/usr/bin/env python3
"""变体矩阵生成器：把「原子腿 × 骨架 × 参数轴」展开成可直接喂给 simulate_batch 的变体文件。

为什么需要它
------------
2026-12 之前每轮挖掘都是 AI 手写 20–40 条表达式，一天累计几百条，
而账号每天有 **5000 次**仿真额度，实际利用率不到 10%。手写变体是唯一瓶颈。

本脚本把"设计"和"铺量"拆开：人/AI 只需要在 plan 里写清
**几条原子腿 + 几个骨架 + 几个参数轴**，脚本负责穷举、去重、按复杂度闸门预筛、
再按额度预算等距抽样，一次输出上千条合法变体。

plan 文件格式（JSON）
-------------------
```json
{
  "defaults": {"region": "EUR", "universe": "TOPCS1600", "delay": 1,
                "neutralization": "SUBINDUSTRY", "truncation": 0.08},
  "atoms": {
    "CLV":  "(close - low) / (high - low + close * 0.0001)",
    "ATAN": "fnd17_atanbvps",
    "BANK": "bank_borrowings_total"
  },
  "blends": [
    {"name": "CLV_ATAN", "a": "CLV", "b": "ATAN",
     "wa": [0.55, 0.65], "wb": [0.45, 0.35]}
  ],
  "skeletons": {
    "N0": "{CLV}",
    "N1": "group_neutralize(rank(group_mean({CLV}, 1, industry) - {CLV}), country)",
    "N2": "group_neutralize(rank(ts_mean({CLV}, {W}) - {CLV}), country)"
  },
  "wrappers": {
    "W0": "{OUT}",
    "W1": "ts_zscore({OUT}, {W2})",
    "W2": "signed_power({OUT}, 0.5)",
    "W3": "trade_when(ts_delta(volume, {W2}) > 0, {OUT}, -1)"
  },
  "families": {"trend": ["N0", "N2"], "neutral": ["N1"]},
  "axes":            {"W": [3, 5, 10], "W2": [10, 20]},
  "settings_axes":   {"decay": [0, 5, 10], "neutralization": ["SUBINDUSTRY", "INDUSTRY"]},
  "rationale":       {"fnd17_atanbvps": "每股有形账面价值，衡量净资产低估程度"}
}
```

* `atoms` 里每个键就是一个可被 `{键名}` 引用的表达式片段；
* `slot_pools` **限定某个占位符只能用哪些原子腿**。没有它时，骨架里每个原子占位符都会
  遍历**全部** atoms —— 一旦原子腿分成「价量腿 / 基本面腿」两类，就会生成大量
  「基本面 × 基本面」的无效交叉。典型写法：
  `"slot_pools": {"P": ["CLV", "OPN"], "F": ["ROA", "BVM"]}`
* `blends` 生成 `"{wa} * {a} + {wb} * {b}"` 的混合腿，自动并入 `atoms`；
* **`wrappers` 是后置变换层**（2026-12-10 新增，原创性的主要来源之一）：骨架算出的
  表达式代入 `{OUT}` 再被外层算子重写一次。`{OUT}` 是保留字，不会与原子腿/轴冲突；
  wrapper 里其余 `{}` 必须来自 `axes`。它把「同一骨架」变成 `ts_zscore(...)` /
  `signed_power(...)` / `trade_when(...)` 等**结构上不同方言**的多个 alpha，
  比换权重有效得多（换权重不改变结构指纹，换 wrapper 会改变）。
* `families` 只影响**抽样配额与报告**：族内骨架会均匀轮转，避免整轮被一个骨架刷屏。
  不写就按「一个骨架 = 一个族」处理。
* `axes` 是**表达式内**的占位符（可写数字或字符串），会被字面替换；
* `settings_axes` 是**仿真设置**，进 payload 的 `settings`，不参与字符串替换；
* 所有占位符组合做全笛卡尔，再按 `--budget` 抽样（默认 `--select diverse`，见下）。

典型用法
--------
    # 1) 生成（默认只保留通过复杂度闸门的）
    python scripts/gen_matrix.py --plan plan.json --budget 800 --out variants.json

    # 2) 直接跑（生成 + 仿真一步到位，并发 4、本轮最多 800 条）
    python scripts/gen_matrix.py --plan plan.json --budget 800 --run \\
        --concurrency 4 --quick

    # 3) 只看能展开多少条，不落盘
    python scripts/gen_matrix.py --plan plan.json --budget 800 --dry-run

    # 4) 只看结构多样性（不落盘）：族占比 / 方言熵 / 两两相似度
    python scripts/gen_matrix.py --plan plan.json --budget 800 --diversity-report
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from itertools import product
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from expr_structure import Fingerprint, SymbolIndex, bit_similarity, shannon_entropy  # noqa: E402
from stage_check import stage_gate  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
DEFAULT_MAX_COMPLEXITY = 8.0
DEFAULT_MAX_SAME_OP = 2

# 后置变换层的保留占位符：骨架算出的表达式代入这里
OUT_SLOT = "OUT"
IDENTITY_WRAP = "W0"


def _slug(value: Any) -> str:
    """把轴取值变成名字里能用的短标签。"""
    if isinstance(value, bool):
        return "T" if value else "F"
    if isinstance(value, float):
        text = f"{value:g}"
    else:
        text = str(value)
    text = re.sub(r"[^A-Za-z0-9_.]+", "", text)
    return text.replace(".", "p") or "v"


def _stride_sample(items: list[Any], k: int) -> list[Any]:
    """等距抽样：保留全轴覆盖，而不是砍掉尾部（砍尾部会系统性偏向首组参数）。"""
    if k >= len(items):
        return items
    if k <= 0:
        return []
    step = len(items) / float(k)
    return [items[min(int(i * step), len(items) - 1)] for i in range(k)]


def load_plan(path: Path) -> dict:
    try:
        plan = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"plan 不是合法 JSON：{exc}")
    if not isinstance(plan, dict):
        raise SystemExit("plan 顶层必须是对象")
    if not plan.get("skeletons"):
        raise SystemExit("plan 缺少 skeletons")
    return plan


def build_atoms(plan: dict) -> dict[str, str]:
    """原子腿 + blends 展开后的全部可用表达式片段。"""
    atoms: dict[str, str] = dict(plan.get("atoms") or {})
    for blend in plan.get("blends") or []:
        a, b = blend.get("a"), blend.get("b")
        if a not in atoms or b not in atoms:
            raise SystemExit(f"blend {blend.get('name')} 引用了不存在的原子腿：a={a} b={b}")
        wa_list = blend.get("wa") or [0.5]
        wb_list = blend.get("wb")
        if wb_list is None:
            wb_list = [round(1 - float(w), 4) for w in wa_list]
        if len(wa_list) != len(wb_list):
            raise SystemExit(f"blend {blend.get('name')} 的 wa/wb 长度不一致")
        for wa, wb in zip(wa_list, wb_list):
            label = f"{blend.get('name') or (a + '_' + b)}_w{_slug(wa)}"
            atoms[label] = f"{wa} * ({atoms[a]}) + {wb} * ({atoms[b]})"
    return atoms


def expand(plan: dict) -> list[dict[str, Any]]:
    """全笛卡尔展开，返回 [{name, expression, settings, _skel, _wrap}]（未做闸门过滤）。

    `_skel` / `_wrap` 是给抽样器用的结构标签，不会进 payload，也不会进变体文件。
    """
    atoms = build_atoms(plan)
    axes: dict[str, list[Any]] = plan.get("axes") or {}
    settings_axes: dict[str, list[Any]] = plan.get("settings_axes") or {}
    # 占位符 → 允许使用的原子腿子集（未声明则该占位符用全部 atoms）
    slot_pools: dict[str, list[str]] = plan.get("slot_pools") or {}
    wrappers: dict[str, str] = plan.get("wrappers") or {IDENTITY_WRAP: "{OUT}"}

    # 校验 wrapper：只允许 {OUT} 与 axes 里的占位符
    for wid, tpl in wrappers.items():
        if not isinstance(tpl, str) or not tpl.strip():
            raise SystemExit(f"wrappers[{wid}] 必须是非空字符串")
        if "{OUT}" not in tpl and tpl.strip() != "{OUT}":
            raise SystemExit(
                f"wrappers[{wid}] 必须包含 {{OUT}}（骨架输出代入点），当前：{tpl!r}"
            )

    setting_keys = list(settings_axes)
    setting_combos: list[dict[str, Any]] = (
        [dict(zip(setting_keys, vals)) for vals in product(*(settings_axes[k] for k in setting_keys))]
        if setting_keys
        else [{}]
    )

    out: list[dict[str, Any]] = []
    for skel_id, template in (plan.get("skeletons") or {}).items():
        slots = sorted(set(PLACEHOLDER.findall(str(template))) - {OUT_SLOT})
        domains: list[list[tuple[str, Any]]] = []
        for slot in slots:
            if slot in slot_pools:
                names = list(slot_pools[slot])
                missing = [n for n in names if n not in atoms]
                if missing:
                    raise SystemExit(
                        f"骨架 {skel_id} 的 slot_pools[{slot}] 引用了不存在的原子腿：{missing}"
                    )
                domains.append([(name, atoms[name]) for name in names])
            elif slot in atoms:
                domains.append([(name, expr) for name, expr in atoms.items()])
            elif slot in axes:
                domains.append([(_slug(v), v) for v in axes[slot]])
            else:
                raise SystemExit(
                    f"骨架 {skel_id} 里的占位符 {{{slot}}} 在 atoms / axes 中都不存在"
                )
        if not domains:
            combos: list[tuple] = [()]
        else:
            combos = list(product(*domains))
        for combo in combos:
            expr = str(template)
            labels: list[str] = []
            for (label, value), slot in zip(combo, slots):
                expr = expr.replace("{" + slot + "}", str(value))
                labels.append(label)
            base = skel_id + ("__" + "_".join(labels) if labels else "")
            # ---- 后置变换层：同一骨架 × 不同方言 ----
            for wrap_id, wrap_tpl in wrappers.items():
                wrap_slots = [s for s in PLACEHOLDER.findall(wrap_tpl) if s != OUT_SLOT]
                unknown = [s for s in wrap_slots if s not in axes]
                if unknown:
                    raise SystemExit(
                        f"wrappers[{wrap_id}] 的占位符 {unknown} 不在 axes 里"
                    )
                wrap_domains = [[(_slug(v), v) for v in axes[s]] for s in wrap_slots]
                wrap_combos = list(product(*wrap_domains)) if wrap_domains else [()]
                for wcombo in wrap_combos:
                    w_expr = wrap_tpl.replace("{" + OUT_SLOT + "}", expr)
                    w_labels: list[str] = []
                    for (label, value), slot in zip(wcombo, wrap_slots):
                        w_expr = w_expr.replace("{" + slot + "}", str(value))
                        w_labels.append(label)
                    is_identity = w_expr == expr
                    name = base
                    if not is_identity:
                        name = base + "__" + wrap_id
                        if w_labels:
                            name += "_" + "_".join(w_labels)
                    for settings in setting_combos:
                        suffix = "_".join(
                            f"{k[:2]}{_slug(v)}" for k, v in settings.items()
                        )
                        out.append(
                            {
                                "name": f"{name}_{suffix}" if suffix else name,
                                "expression": w_expr,
                                "settings": dict(settings),
                                "_skel": skel_id,
                                "_wrap": "-" if is_identity else wrap_id,
                            }
                        )
    return out


# ---------------------------------------------------------------------------
# 抽样：多样性优先（2026-12-10 新增）
# ---------------------------------------------------------------------------

def _skel_order(plan: dict) -> list[str]:
    return list((plan.get("skeletons") or {}).keys())


def family_map(plan: dict) -> dict[str, str]:
    """骨架 → 族。plan 没写 `families` 时，一个骨架就是一个族。"""
    skels = _skel_order(plan)
    fam_of = {s: s for s in skels}
    for fam, members in (plan.get("families") or {}).items():
        for s in members:
            if s not in fam_of:
                raise SystemExit(f"families[{fam}] 引用了不存在的骨架：{s}")
            fam_of[s] = fam
    return fam_of


def _bucket_key(v: dict[str, Any]) -> tuple[str, str]:
    """方言桶 = (骨架, 后置变换)。这两者决定结构，权重/窗口/decay 不算。"""
    return (str(v.get("_skel", "")), str(v.get("_wrap", "-")))


def _rr_groups(
    items: list[dict[str, Any]],
    keyfn,
    order: list[Any] | None = None,
) -> list[dict[str, Any]]:
    """把 items 按 keyfn 分桶后轮转交错（桶内保持原顺序）。"""
    groups: dict[Any, list[dict[str, Any]]] = {}
    for v in items:
        groups.setdefault(keyfn(v), []).append(v)
    keys = list(groups)
    if order:
        rank = {k: i for i, k in enumerate(order)}
        keys.sort(key=lambda k: (rank.get(k, 10**6), str(k)))
    else:
        keys.sort(key=str)
    cursors = {k: 0 for k in keys}
    out: list[dict[str, Any]] = []
    remaining = sum(len(v) for v in groups.values())
    while remaining:
        progressed = False
        for k in keys:
            i = cursors[k]
            if i < len(groups[k]):
                out.append(groups[k][i])
                cursors[k] = i + 1
                remaining -= 1
                progressed = True
        if not progressed:
            break
    return out


def interleave_by_bucket(
    pool: list[dict[str, Any]],
    *,
    skel_order: list[str] | None = None,
    rotate: int = 0,
) -> list[dict[str, Any]]:
    """两级轮转：先骨架之间轮转，再在同一骨架内对后置变换轮转。

    为什么不是 shuffle，也不是单层轮转：随机洗牌下，一个 700 条的小轮很可能
    全落在同一个骨架上，于是「今天的 700 条」实际上是同一个方言换参数——
    这正是过去两周 SELF/PROD 相关性都压不下去的根因。
    而按 (骨架, wrapper) 平铺轮转，40 条的小轮只够走完前 8 个骨架的 5 个 wrapper，
    族反而覆盖不全。**两级轮转保证任意长度的前缀切片都先覆盖全部骨架。**
    """
    wraps = sorted({str(v.get("_wrap", "-")) for v in pool})
    # 第一级：每个骨架内部，对 wrapper 轮转
    by_skel: dict[str, list[dict[str, Any]]] = {}
    for v in pool:
        by_skel.setdefault(str(v.get("_skel", "")), []).append(v)
    inner: list[dict[str, Any]] = []
    for skel in sorted(by_skel):
        inner.extend(_rr_groups(by_skel[skel], lambda x: str(x.get("_wrap", "-")), wraps))
    # 第二级：骨架之间轮转（每个骨架现在被拆成"按 wrapper 交错的序列"，
    # 但内部已交错过，外部再轮转就会把骨架切碎 —— 所以按骨架整块轮转）
    if rotate and skel_order:
        rot = [s for s in skel_order if s in by_skel]
        r = rotate % max(1, len(rot))
        skel_order = rot[r:] + rot[:r]
    return _rr_groups(inner, lambda x: str(x.get("_skel", "")), skel_order)


def _equitable_presample(
    pool: list[dict[str, Any]], cap: int, *, skel_order: list[str] | None = None
) -> list[dict[str, Any]]:
    """每个桶最多贡献 cap/桶数 条（桶内等距抽样），保住覆盖再做贪心。"""
    buckets: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for v in pool:
        buckets.setdefault(_bucket_key(v), []).append(v)
    if not buckets:
        return []
    per_bucket = max(1, cap // len(buckets))
    sampled: list[dict[str, Any]] = []
    for k in sorted(buckets):
        sampled.extend(_stride_sample(buckets[k], per_bucket))
    return interleave_by_bucket(sampled, skel_order=skel_order)


def select_diverse(
    pool: list[dict[str, Any]],
    budget: int,
    *,
    skel_order: list[str] | None = None,
    presample_factor: int = 4,
) -> list[dict[str, Any]]:
    """最远点贪心：每次挑「与已选集合结构最不相似」的那条。

    目标函数是 max-min 结构距离，不是「最好看的那条」。理由：
    铺量的产出要喂给同一批提交闸门，彼此相似的候选会成批撞 SELF_CORRELATION；
    结构上分散的候选哪怕单条弱一点，也更有机会留下一条能提交的。
    """
    if budget <= 0 or budget >= len(pool):
        return list(pool)
    cap = max(budget * presample_factor, min(len(pool), 600))
    cap = min(cap, 2500)  # 贪心是 O(budget × cap)，上限防止几万条 plan 卡住
    cand = _equitable_presample(pool, cap, skel_order=skel_order)
    if len(cand) <= budget:
        return cand

    idx = SymbolIndex()
    bits = [idx.encode(Fingerprint.of(v["expression"])) for v in cand]
    chosen = [0]
    picked = {0}
    best = [1.0] * len(cand)  # best[j] = 与已选集合的最小距离
    for _ in range(budget - 1):
        last = bits[chosen[-1]]
        for j in range(len(cand)):
            if j in picked:
                continue
            d = 1.0 - bit_similarity(last, bits[j])
            if d < best[j]:
                best[j] = d
        pick = max(
            (j for j in range(len(cand)) if j not in picked),
            key=lambda j: best[j],
            default=None,
        )
        if pick is None:
            break
        chosen.append(pick)
        picked.add(pick)
    out = [cand[i] for i in chosen]
    return interleave_by_bucket(out, skel_order=skel_order)



def filter_and_dedupe(
    variants: list[dict[str, Any]], *, max_complexity: float, max_same_op: int
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """复杂度闸门 + 表达式去重（同一表达式不同设置算不同变体，但表达式绝不能重复到爆额度）。"""
    seen: set[str] = set()
    kept: list[dict[str, Any]] = []
    stats = {"blocked_complexity": 0, "blocked_dup_expr": 0}
    for v in variants:
        expr = v["expression"]
        ok, _errors = stage_gate(
            expr, max_complexity=max_complexity, max_same_op=max_same_op
        )
        if not ok:
            stats["blocked_complexity"] += 1
            continue
        key = json.dumps([expr, v["settings"]], sort_keys=True)
        if key in seen:
            stats["blocked_dup_expr"] += 1
            continue
        seen.add(key)
        kept.append(v)
    return kept, stats


def to_variant_file(variants: list[dict[str, Any]]) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for v in variants:
        spec: dict[str, Any] = {"expression": v["expression"]}
        if v["settings"]:
            spec.update(v["settings"])
        payload[v["name"]] = spec
    return payload


def diversity_report(
    variants: list[dict[str, Any]],
    *,
    plan: dict | None = None,
    sample_pairs: int = 400,
) -> dict[str, Any]:
    """算这批候选的「结构多样性」并打印。

    三个数决定这批候选值不值得烧额度：
      * 方言熵（bit）      —— <2.0 说明整批是同一个方言换参数
      * 平均两两相似度      —— >0.75 说明它们会互相撞 SELF_CORRELATION
      * 最大族占比          —— >60% 说明抽样又滑回单一骨架了
    """
    if not variants:
        return {}
    fam_of = family_map(plan) if plan else {}
    per_fam: dict[str, int] = {}
    per_skel: dict[str, int] = {}
    per_wrap: dict[str, int] = {}
    labels: list[str] = []
    fps: list[Fingerprint] = []
    for v in variants:
        skel = str(v.get("_skel", "?"))
        wrap = str(v.get("_wrap", "-"))
        fam = fam_of.get(skel, skel)
        per_fam[fam] = per_fam.get(fam, 0) + 1
        per_skel[skel] = per_skel.get(skel, 0) + 1
        per_wrap[wrap] = per_wrap.get(wrap, 0) + 1
        fp = Fingerprint.of(v["expression"])
        fps.append(fp)
        labels.append(fp.label())

    n = len(fps)
    ent = shannon_entropy(labels)
    # 按确定步长取对，避免 O(n^2)
    step = max(1, n // max(1, int(math.sqrt(sample_pairs))))
    idx = SymbolIndex()
    bits = [idx.encode(fp) for fp in fps]
    sims: list[float] = []
    for i in range(0, n, step):
        for j in range(i + step, n, step):
            sims.append(bit_similarity(bits[i], bits[j]))
            if len(sims) >= sample_pairs:
                break
        if len(sims) >= sample_pairs:
            break
    sims.sort()
    mean_sim = sum(sims) / len(sims) if sims else 0.0
    p90 = sims[int(0.9 * (len(sims) - 1))] if sims else 0.0
    max_fam_share = max(per_fam.values()) / n if per_fam else 0.0

    print("\n=== 结构多样性报告 ===")
    print(f"条数            : {n}")
    print(f"方言熵          : {ent:.2f} bit   （<2.0 = 整批同一个方言换参数）")
    print(f"平均两两相似度  : {mean_sim:.2f}     （>0.75 = 会互相撞 SELF_CORRELATION）")
    print(f"P90 相似度      : {p90:.2f}")
    print(f"最大族占比      : {max_fam_share:.0%}  （>60% = 抽样滑回单一骨架）")
    print("\n按族:" + "  ".join(f"{k}={v}" for k, v in sorted(per_fam.items(), key=lambda x: -x[1])))
    print("按后置变换:" + "  ".join(f"{k}={v}" for k, v in sorted(per_wrap.items(), key=lambda x: -x[1])))
    top_skel = sorted(per_skel.items(), key=lambda x: -x[1])[:6]
    print("按骨架(top6):" + "  ".join(f"{k}={v}" for k, v in top_skel))
    rare = sorted(set(labels), key=labels.count)[:5]
    print("最稀缺的结构标签:" + ", ".join(rare))

    verdict = []
    if ent < 2.0:
        verdict.append("方言熵偏低 → 加 wrappers/换骨架，别再调权重")
    if mean_sim > 0.75:
        verdict.append("两两相似度过高 → 这批跑出来会成批撞 SELF_CORRELATION")
    if max_fam_share > 0.6:
        verdict.append("单一族占比过高 → 检查 families / 骨架数量")
    print("\n结论：" + ("；".join(verdict) if verdict else "结构多样性合格，可以铺量。"))
    return {
        "n": n,
        "entropy": round(ent, 3),
        "mean_pairwise_similarity": round(mean_sim, 3),
        "p90_similarity": round(p90, 3),
        "max_family_share": round(max_fam_share, 3),
        "families": per_fam,
        "wrappers": per_wrap,
        "skeletons": per_skel,
        "ok": not verdict,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="把原子腿 × 骨架 × 参数轴展开成 simulate_batch 的变体文件"
    )
    ap.add_argument("--plan", required=True, help="plan JSON 路径")
    ap.add_argument("--out", default="variants.json", help="变体文件输出路径")
    ap.add_argument("--rationale-out", default=None,
                    help="field-rationale 输出路径（默认 <out 同名>.rationale.json）")
    ap.add_argument("--budget", type=int, default=0,
                    help="本次最多输出多少条（0 = 全量）。超过时按 --select 抽样")
    ap.add_argument("--select", choices=["diverse", "balanced", "stride"], default="diverse",
                    help="预算内怎么挑（默认 diverse）：\n"
                         "  diverse  = 族轮转预采样 + 最远点贪心，结构最分散（推荐）\n"
                         "  balanced = 仅族/骨架/wrapper 轮转，覆盖均匀但不做结构距离优化\n"
                         "  stride   = 旧行为，等距抽样（会系统性偏向靠前的骨架）")
    ap.add_argument("--diversity-report", action="store_true",
                    help="打印结构多样性报告（方言熵 / 两两相似度 / 族占比）")
    ap.add_argument("--diversity-json", default=None,
                    help="把多样性报告写到该路径（便于跨会话比对）")
    ap.add_argument("--shard", default=None,
                    help="轮转切片 i/n（1 基）：只取第 i 片。多会话并行排空额度时用它切成"
                         "互不重叠的子集，避免两边跑到同样的变体、把额度重复烧在缓存命中上")
    ap.add_argument("--sample-seed", type=int, default=None,
                    help="按该种子打乱后再抽样（默认不打乱）。想让「今天先跑哪几条」"
                         "与昨天不同时用")
    ap.add_argument("--max-complexity", type=float, default=DEFAULT_MAX_COMPLEXITY)
    ap.add_argument("--max-same-op", type=int, default=DEFAULT_MAX_SAME_OP)
    ap.add_argument("--dry-run", action="store_true", help="只打印统计，不落盘")
    # 生成后直接开跑
    ap.add_argument("--run", action="store_true", help="生成后立刻交给 simulate_batch 跑")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--batch-size", type=int, default=10)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--target", type=int, default=None,
                    help="传给 simulate_batch 的本轮额度预算（默认跟 --budget 一致）")
    ap.add_argument("--jsonl", default=None, help="simulate_batch 的增量落盘路径")
    ap.add_argument("--extra-args", default=None,
                    help="透传给 simulate_batch 的额外参数（原样字符串，如 '--min-quota 100'）")
    args = ap.parse_args(argv)

    plan = load_plan(Path(args.plan))
    raw = expand(plan)
    kept, stats = filter_and_dedupe(
        raw, max_complexity=args.max_complexity, max_same_op=args.max_same_op
    )

    total = len(kept)
    skel_order = _skel_order(plan)
    pool = kept
    if args.sample_seed is not None:
        import random

        pool = list(pool)
        random.Random(args.sample_seed).shuffle(pool)
    if args.shard:
        try:
            idx_s, n_s = str(args.shard).split("/")
            idx, n = int(idx_s), int(n_s)
        except ValueError:
            raise SystemExit("--shard 格式应为 i/n（如 1/2），且 n ≥ 1、1 ≤ i ≤ n")
        if n < 1 or not (1 <= idx <= n):
            raise SystemExit("--shard 参数越界：需 1 ≤ i ≤ n")
        # 轮转切片而不是连续切：每一片都能覆盖到全部骨架与轴取值，
        # 否则第 1 片会全是首个骨架、把多样性压掉。
        pool = pool[idx - 1 :: n]

    if args.budget:
        if args.select == "stride":
            chosen = _stride_sample(pool, args.budget)
        elif args.select == "balanced":
            chosen = interleave_by_bucket(pool, skel_order=skel_order)[: args.budget]
        else:
            chosen = select_diverse(pool, args.budget, skel_order=skel_order)
    else:
        chosen = list(pool)

    print("=== 变体矩阵 ===")
    print(f"plan           : {args.plan}")
    print(f"原始组合       : {len(raw)}")
    print(f"  - 复杂度拦截 : {stats['blocked_complexity']}（>{args.max_complexity} 或同算子 >{args.max_same_op} 次）")
    print(f"  - 重复表达式 : {stats['blocked_dup_expr']}")
    print(f"合法可用       : {total}")
    if args.shard:
        print(f"轮转切片       : {args.shard} → 本片 {len(pool)} 条")
    if args.budget and len(pool) > args.budget:
        how = {"diverse": "多样性贪心（结构最分散）",
               "balanced": "族/骨架轮转",
               "stride": "等距"}[args.select]
        print(f"按预算抽样     : {args.budget}（{how}）")
    print(f"本次输出       : {len(chosen)}")

    if total == 0:
        print("\n没有合法变体——先放宽 --max-complexity 或简化骨架。")
        return 1

    report = None
    if args.diversity_report or args.diversity_json:
        report = diversity_report(chosen, plan=plan)
        if args.diversity_json:
            Path(args.diversity_json).write_text(
                json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
            )

    if args.dry_run:
        print("\n--- 前 5 条示例 ---")
        for v in chosen[:5]:
            print(f"  [{v['name']}] {v['expression']}")
            if v["settings"]:
                print(f"      settings={v['settings']}")
        if report is not None and not report.get("ok", True):
            return 2
        return 0

    out_path = Path(args.out) if Path(args.out).is_absolute() else (Path.cwd() / args.out)
    out_path.write_text(
        json.dumps(to_variant_file(chosen), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\n变体文件 → {out_path}")

    rationale = plan.get("rationale") or {}
    rat_path = Path(args.rationale_out) if args.rationale_out else out_path.with_suffix(".rationale.json")
    rat_path.write_text(json.dumps(rationale, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"字段解释 → {rat_path}（{len(rationale)} 个字段）")
    if not rationale:
        print("  ⚠️ plan 里没有 rationale，静态检查会拦下所有含非价量字段的变体。")

    if not args.run:
        print(
            "\n下一步（先审计原创性，再烧额度）：\n"
            f"  python scripts/novelty_audit.py --variants {out_path.name} --db alpha_db.json \\\n"
            f"      --min-novelty 0.35 --write-filtered {out_path.stem}.novel.json\n"
            f"  python scripts/simulate_batch.py --file {out_path.name} \\\n"
            f"      --field-rationale-file {rat_path.name} --quick \\\n"
            f"      --concurrency {args.concurrency} --batch-size {args.batch_size} \\\n"
            f"      --target {args.target or len(chosen)} --jsonl run.jsonl"
        )
        return 0

    # ---- 生成即跑：直接串联 simulate_batch，省掉一次人工搬运 ----
    import shlex
    import subprocess

    defaults = plan.get("defaults") or {}
    cmd = [
        sys.executable,
        str(SKILL_DIR / "scripts" / "simulate_batch.py"),
        "--file",
        str(out_path),
        "--field-rationale-file",
        str(rat_path),
        "--batch-size",
        str(args.batch_size),
        "--concurrency",
        str(args.concurrency),
        "--target",
        str(args.target if args.target is not None else len(chosen)),
        "--out",
        str(out_path.with_suffix(".results.json")),
    ]
    if args.quick:
        cmd.append("--quick")
    if args.jsonl:
        cmd += ["--jsonl", args.jsonl]
    for key in ("region", "universe", "delay", "neutralization", "truncation"):
        if key in defaults and defaults[key] is not None:
            cmd += [f"--{key.replace('_', '-')}", str(defaults[key])]
    if args.extra_args:
        cmd += shlex.split(args.extra_args)

    print("\n$ " + " ".join(shlex.quote(c) for c in cmd))
    return subprocess.call(cmd)


if __name__ == "__main__":
    sys.exit(main())
