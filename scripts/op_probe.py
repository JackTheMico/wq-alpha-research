#!/usr/bin/env python3
"""算子可用性探针：在**当前 region/universe** 上逐个试算子，把结果缓存下来。

为什么不能信文档 / 不能信旧结论
-------------------------------
`references/empirical-log.md` 记着 2026-08-13 的一次逐条探针：USA TOP3000 上
`regression_neut`、`group_normalize`、`ts_ir`、`ts_percentage`、`ts_entropy`、
`vec_count`、`inverse`、`group_median` 等一大批算子报 `unknown operator`。
可是同一份仓库里 `ts_ir` / `group_median` 在别的日期又被成功用过。

⇒ 可用性**不是算子本身的属性**，它取决于 region / universe / 账号等级 / 平台版本。
所以规矩只能是：**某个 (region, universe) 第一次用某个方言前，先探一次。**

成本：每个算子 1 次仿真 = 日额度的 0.02%。探 30 个 = 0.6% 额度，
比"写了一整份 plan 结果整批 unknown operator"便宜三个数量级。

用法
----
    # 探全部方言（约 30 条）
    python scripts/op_probe.py --region AMR --universe TOP600

    # 只探高价值方言 E/J/K（原创度最高、最不确定）
    python scripts/op_probe.py --region AMR --universe TOP600 --idioms E,J,K

    # 只探指定算子
    python scripts/op_probe.py --region AMR --universe TOP600 \
        --only ts_regression,trade_when,days_from_last_change

    # 看已缓存结果，不烧额度
    python scripts/op_probe.py --region AMR --universe TOP600 --show

缓存：`references/op_availability.json`，键为 `REGION|UNIVERSE|op`。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

# wq_api 依赖 requests；--show 只看缓存，不该为了看缓存去装依赖，所以延迟导入。
BrainError = RateLimitReached = BrainSession = build_payload = None  # type: ignore


def _ensure_api() -> None:
    global BrainError, RateLimitReached, BrainSession, build_payload
    if BrainSession is not None:
        return
    try:
        from wq_api import (  # noqa: PLC0415
            BrainError as _BE,
            BrainSession as _BS,
            RateLimitReached as _RL,
            build_payload as _bp,
        )
    except ModuleNotFoundError as exc:
        raise SystemExit(
            f"缺少依赖 {exc.name}。用 uv 跑：\n"
            "  TMPDIR=$PWD/.workbuddy/tmp uv run --with requests --with numpy \\\n"
            "      python scripts/op_probe.py --region AMR --universe TOP600"
        ) from exc
    BrainError, RateLimitReached, BrainSession, build_payload = _BE, _RL, _BS, _bp

SKILL_DIR = Path(__file__).resolve().parent.parent
CACHE_PATH = SKILL_DIR / "references" / "op_availability.json"

# 方言 → [(算子, 最小合法探针表达式)]
# 探针只用 close / volume / returns / cap / industry 这些必然存在的字段，
# 这样失败原因只可能是"算子不可用"，不会是"字段不可用"。
PROBES: dict[str, list[tuple[str, str]]] = {
    "A": [  # 残差正交化
        ("regression_neut", "regression_neut(rank(close), group_zscore(cap, industry))"),
        ("vector_neut", "vector_neut(rank(close), rank(cap))"),
        ("vector_proj", "vector_proj(rank(close), rank(cap))"),
        ("group_normalize", "group_normalize(close, industry)"),
    ],
    "B": [  # 时序自残差
        ("ts_regression", "ts_regression(close, ts_mean(close, 20), 20)"),
        ("ts_zscore", "ts_zscore(close, 20)"),
        ("ts_av_diff", "ts_av_diff(close, 20)"),
    ],
    "C": [  # 条件门控
        ("trade_when", "trade_when(ts_delta(volume, 5) > 0, rank(close), -1)"),
        ("if_else", "if_else(rank(volume) > 0.5, rank(close), 0)"),
    ],
    "D": [  # 比值/价差（纯算术，一般不可用风险低，探的是 NaN 行为）
        ("ratio", "rank(close) - rank(ts_mean(close, 20))"),
    ],
    "E": [  # 时序形状
        ("ts_arg_max", "ts_arg_max(close, 20)"),
        ("ts_arg_min", "ts_arg_min(close, 20)"),
        ("ts_skewness", "ts_skewness(returns, 20)"),
        ("ts_kurtosis", "ts_kurtosis(returns, 20)"),
        ("days_from_last_change", "days_from_last_change(close)"),
        ("last_diff_value", "last_diff_value(close, 20)"),
        ("ts_std_dev", "-1 * ts_std_dev(close, 20)"),
        ("ts_entropy", "ts_entropy(volume, 20)"),
    ],
    "F": [  # 换分组维度
        ("bucket", 'bucket(rank(cap), range="0.1,1,0.1")'),
        ("group_median", "group_median(close, industry)"),
        ("group_std_dev", "group_std_dev(close, industry)"),
        ("group_sum", "group_sum(close, industry)"),
        ("group_max", "group_max(close, industry)"),
        ("group_min", "group_min(close, industry)"),
        ("group_count", "group_count(close, industry)"),
    ],
    "G": [  # 二阶差分
        ("ts_delta2", "ts_delta(ts_delta(close, 20), 20)"),
        ("ts_mean_diff", "ts_mean(close, 5) - ts_mean(close, 60)"),
        ("ts_moment", "ts_moment(close, 20, 2)"),
        ("ts_min_max_diff", "ts_min_max_diff(close, 20)"),
        ("ts_co_skewness", "ts_co_skewness(close, volume, 20)"),
    ],
    "H": [  # 条件交互
        ("interaction", "rank(ts_std_dev(returns, 20)) * rank(close)"),
    ],
    "I": [  # 尾部整形
        ("signed_power", "signed_power(rank(close), 0.5)"),
        ("winsorize", "winsorize(rank(close), std=4)"),
        ("pasteurize", "pasteurize(rank(close))"),
        ("hump", "hump(rank(close), 0.01)"),
        ("jump_decay", "jump_decay(rank(close), 0.1)"),
        ("clamp", "clamp(rank(close), lower=0.1, upper=0.9)"),
    ],
    "J": [  # 事件计数
        ("ts_percentage", "ts_percentage(close, 20, percentage=0.1)"),
        ("ts_count_nans", "ts_count_nans(close, 20)"),
        ("ts_quantile", "ts_quantile(close, 20)"),
        ("ts_decay_exp_window", "ts_decay_exp_window(close, 20, factor=0.5)"),
        ("kth_element", "kth_element(rank(close), 0.5)"),
    ],
    "K": [  # 信号-收益耦合
        ("ts_corr", "ts_corr(rank(close), returns, 60)"),
        ("ts_covariance", "ts_covariance(rank(close), returns, 60)"),
        ("ts_theilsen", "ts_theilsen(rank(close), returns, 60)"),
        ("ts_triple_corr", "ts_triple_corr(volume, close, returns, 60)"),
    ],
    "L": [  # 安全阀（已经是历史验证过的，探一遍确认语法）
        ("mix", "rank(0.7 * rank(ts_backfill(close, 10)) + 0.3 * rank(-1 * ts_delta(close, 10) / close))"),
    ],
    "M": [  # 换手控制（压 TO 抬 F 的杠杆，见经验 141）
        # 注意：hump / ts_target_tvr_* 的第 2 个参数是**关键字属性**，
        # 写成位置参数会报 "Invalid number of inputs : 2, should be exactly 1 input(s)"
        ("hump", "hump(rank(close), hump=0.01)"),
        ("hump_decay", "hump_decay(rank(close), 0.1)"),
        ("ts_target_tvr", "ts_target_tvr(rank(close), target_tvr=0.1)"),
        ("ts_target_tvr_hump", "ts_target_tvr_hump(rank(close), target_tvr=0.1)"),
        ("ts_target_tvr_decay", "ts_target_tvr_decay(rank(close), target_tvr=0.1)"),
        ("ts_decay_linear", "ts_decay_linear(rank(close), 5)"),
        ("ts_decay_exp_window", "ts_decay_exp_window(rank(close), 5, factor=0.5)"),
        ("jump_decay", "jump_decay(rank(close), 0.1)"),
    ],
}

ALL_IDIOMS = sorted(PROBES)


def load_cache() -> dict[str, Any]:
    if CACHE_PATH.is_file():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def save_cache(data: dict[str, Any]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True),
                          encoding="utf-8")


def classify(row: dict[str, Any]) -> str:
    """把一次探针结果归成可用 / 不可用 / 语法错 / 数据不支持。"""
    if row.get("alpha_id"):
        return "OK"
    msg = (row.get("message") or "") + " " + (row.get("status") or "")
    low = msg.lower()
    if "unknown operator" in low or "unknown function" in low:
        return "NO_OPERATOR"
    if "unknown field" in low or "unknown variable" in low:
        return "NO_FIELD"
    if "does not support" in low or "not support" in low or "invalid type" in low:
        return "UNSUPPORTED_INPUT"
    if "syntax" in low or "parse" in low or "unexpected" in low or "expected" in low:
        return "SYNTAX"
    if "missing" in low and ("argument" in low or "parameter" in low):
        return "SYNTAX"
    return "ERROR"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="在当前 region/universe 上探测算子可用性")
    ap.add_argument("--region", default="AMR")
    ap.add_argument("--universe", default="TOP600")
    ap.add_argument("--delay", type=int, default=1)
    ap.add_argument("--neutralization", default="INDUSTRY")
    ap.add_argument("--idioms", default=None,
                    help=f"只探这些方言，逗号分隔（可选 {','.join(ALL_IDIOMS)}）")
    ap.add_argument("--only", default=None, help="只探这些算子名，逗号分隔")
    ap.add_argument("--show", action="store_true", help="只打印缓存，不烧额度")
    ap.add_argument("--force", action="store_true", help="忽略缓存重探")
    ap.add_argument("--limit", type=int, default=0, help="本次最多探多少个（0 = 全部）")
    args = ap.parse_args(argv)

    cache = load_cache()
    prefix = f"{args.region.upper()}|{args.universe.upper()}|"

    if args.show:
        rows = {k: v for k, v in cache.items() if k.startswith(prefix)}
        if not rows:
            print(f"{prefix} 下还没有缓存。跑一次不带 --show 的探针。")
            return 0
        print(f"=== {args.region}/{args.universe} 算子可用性（{len(rows)} 条缓存）===")
        for k in sorted(rows):
            v = rows[k]
            mark = {"OK": "✅", "NO_OPERATOR": "❌", "SYNTAX": "⚠️",
                    "UNSUPPORTED_INPUT": "⚠️", "NO_FIELD": "⚠️"}.get(v["status"], "❓")
            print(f"{mark} {k.split('|')[-1]:26s} {v['status']:18s} {v.get('message','')[:70]}")
        return 0

    if args.idioms:
        idioms = [x.strip().upper() for x in args.idioms.split(",") if x.strip()]
        bad = [x for x in idioms if x not in PROBES]
        if bad:
            raise SystemExit(f"未知方言 {bad}；可选 {ALL_IDIOMS}")
    else:
        idioms = ALL_IDIOMS

    probes: list[tuple[str, str, str]] = []  # (idiom, op, expr)
    only = {x.strip() for x in args.only.split(",")} if args.only else None
    for idiom in idioms:
        for op, expr in PROBES[idiom]:
            if only and op not in only:
                continue
            key = f"{prefix}{op}"
            if not args.force and key in cache and cache[key].get("status") == "OK":
                continue
            probes.append((idiom, op, expr))
    if args.limit:
        probes = probes[: args.limit]

    if not probes:
        print("没有需要探的算子（缓存里都是 OK，或 --only/--idioms 过滤后为空）。")
        print("要看缓存用 --show；强制重探加 --force。")
        return 0

    print(f"=== 算子探针 {args.region}/{args.universe}（{len(probes)} 个，约 {len(probes)} 次额度）===")
    _ensure_api()
    brain = BrainSession(sim_concurrency=1)
    base = {
        "region": args.region.upper(),
        "universe": args.universe.upper(),
        "delay": args.delay,
        "neutralization": args.neutralization,
        "truncation": 0.08,
        "nanHandling": "OFF",
    }
    ok_n = 0
    try:
        for i, (idiom, op, expr) in enumerate(probes, 1):
            payload = build_payload(expr, settings=base)
            try:
                res = brain.run(payload)
            except RateLimitReached:
                print("撞上额度/速率闸门，先停下，已探的结果已缓存。")
                break
            except BrainError as exc:
                print(f"[{i}/{len(probes)}] {op}: 请求失败 {exc}")
                continue
            row = {"alpha_id": res.alpha_id, "status": res.status, "message": res.message}
            verdict = classify(row)
            if verdict == "OK":
                ok_n += 1
            cache[f"{prefix}{op}"] = {
                "status": verdict,
                "idiom": idiom,
                "expression": expr,
                "region": args.region.upper(),
                "universe": args.universe.upper(),
                "message": (res.message or "")[:400],
                "alpha_id": res.alpha_id,
                "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            save_cache(cache)
            mark = "✅" if verdict == "OK" else "❌"
            print(f"[{i}/{len(probes)}] {mark} {idiom} {op:24s} {verdict}"
                  f"{'' if verdict == 'OK' else '  ' + (res.message or '')[:110]}")
    finally:
        save_cache(cache)

    print(f"\n可用 {ok_n}/{len(probes)}，缓存 → {CACHE_PATH}")
    print("不可用的算子别写进 plan；可用的算子组合成方言见 references/idioms.md。")
    print("\n--- 可用算子一览（本 region）---")
    for k in sorted(k for k in cache if k.startswith(prefix)):
        if cache[k]["status"] == "OK":
            print(f"  {k.split('|')[-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
