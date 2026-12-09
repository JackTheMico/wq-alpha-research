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
  "axes":            {"W": [3, 5, 10]},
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
* `axes` 是**表达式内**的占位符（可写数字或字符串），会被字面替换；
* `settings_axes` 是**仿真设置**，进 payload 的 `settings`，不参与字符串替换；
* 所有占位符组合做全笛卡尔，再按 `--budget` 等距抽样。

典型用法
--------
    # 1) 生成（默认只保留通过复杂度闸门的）
    python scripts/gen_matrix.py --plan plan.json --budget 800 --out variants.json

    # 2) 直接跑（生成 + 仿真一步到位，并发 4、本轮最多 800 条）
    python scripts/gen_matrix.py --plan plan.json --budget 800 --run \\
        --concurrency 4 --quick

    # 3) 只看能展开多少条，不落盘
    python scripts/gen_matrix.py --plan plan.json --budget 800 --dry-run
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from itertools import product
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage_check import stage_gate  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
DEFAULT_MAX_COMPLEXITY = 8.0
DEFAULT_MAX_SAME_OP = 2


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
    """全笛卡尔展开，返回 [{name, expression, settings}]（未做闸门过滤）。"""
    atoms = build_atoms(plan)
    axes: dict[str, list[Any]] = plan.get("axes") or {}
    settings_axes: dict[str, list[Any]] = plan.get("settings_axes") or {}
    # 占位符 → 允许使用的原子腿子集（未声明则该占位符用全部 atoms）
    slot_pools: dict[str, list[str]] = plan.get("slot_pools") or {}

    setting_keys = list(settings_axes)
    setting_combos: list[dict[str, Any]] = (
        [dict(zip(setting_keys, vals)) for vals in product(*(settings_axes[k] for k in setting_keys))]
        if setting_keys
        else [{}]
    )

    out: list[dict[str, Any]] = []
    for skel_id, template in (plan.get("skeletons") or {}).items():
        slots = sorted(set(PLACEHOLDER.findall(str(template))))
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
            combos = [()]
        else:
            combos = list(product(*domains))
        for combo in combos:
            expr = str(template)
            labels: list[str] = []
            for (label, value), slot in zip(combo, slots):
                expr = expr.replace("{" + slot + "}", str(value))
                labels.append(label)
            base = skel_id + ("__" + "_".join(labels) if labels else "")
            for settings in setting_combos:
                suffix = "_".join(f"{k[:2]}{_slug(v)}" for k, v in settings.items())
                name = f"{base}_{suffix}" if suffix else base
                out.append(
                    {
                        "name": name,
                        "expression": expr,
                        "settings": dict(settings),
                    }
                )
    return out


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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="把原子腿 × 骨架 × 参数轴展开成 simulate_batch 的变体文件"
    )
    ap.add_argument("--plan", required=True, help="plan JSON 路径")
    ap.add_argument("--out", default="variants.json", help="变体文件输出路径")
    ap.add_argument("--rationale-out", default=None,
                    help="field-rationale 输出路径（默认 <out 同名>.rationale.json）")
    ap.add_argument("--budget", type=int, default=0,
                    help="本次最多输出多少条（0 = 全量）。超过时等距抽样，保住各轴覆盖")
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

    chosen = _stride_sample(pool, args.budget) if args.budget else list(pool)

    print("=== 变体矩阵 ===")
    print(f"plan           : {args.plan}")
    print(f"原始组合       : {len(raw)}")
    print(f"  - 复杂度拦截 : {stats['blocked_complexity']}（>{args.max_complexity} 或同算子 >{args.max_same_op} 次）")
    print(f"  - 重复表达式 : {stats['blocked_dup_expr']}")
    print(f"合法可用       : {total}")
    if args.shard:
        print(f"轮转切片       : {args.shard} → 本片 {len(pool)} 条")
    if args.budget and len(pool) > args.budget:
        print(f"按预算抽样     : {args.budget}（等距，保住各轴覆盖）")
    print(f"本次输出       : {len(chosen)}")

    if total == 0:
        print("\n没有合法变体——先放宽 --max-complexity 或简化骨架。")
        return 1

    if args.dry_run:
        print("\n--- 前 5 条示例 ---")
        for v in chosen[:5]:
            print(f"  [{v['name']}] {v['expression']}")
            if v["settings"]:
                print(f"      settings={v['settings']}")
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
            "\n下一步：\n"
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
