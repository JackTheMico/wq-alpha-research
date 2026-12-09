"""批量回测 / 提交工具（多仿真 + 并发 + hash 去重 + 顾问级门槛）。

替代此前每个 `wq_*_opt*.py` 中各自复制一份的 simulate() 样板代码。

用法
----
    # 1) 快速验证单个表达式
    python scripts/simulate_batch.py --expr "group_rank(ts_rank(operating_income/equity,126),subindustry)"

    # 2) 跑一个变体文件（JSON：{"名称": "表达式"} 或 {"名称": {"expression":..., "decay":...}}）
    python scripts/simulate_batch.py --file variants.json

    # 3) 高吞吐跑满额度：并发 4 批 × 10 条 = 40 条在飞，本轮最多消耗 800 条
    python scripts/simulate_batch.py --file variants.json --concurrency 4 --target 800 --jsonl run.jsonl

    # 4) 只模拟不提交（默认）；加 --submit 把通过门槛且相关性安全的 alpha 提交
    python scripts/simulate_batch.py --file variants.json --submit

    # 5) 只看默认设置、不真正跑
    python scripts/simulate_batch.py --file variants.json --dry-run

设计要点（对齐 2026-09 / 2026-12 文档）
------------------------------------
* 多仿真一批 2..10 个，同批 `type/region/delay/language/instrumentType` 必须一致；
* **并发批次**：平台允许同时跑 8 个多仿真，默认 4 批（40 条在飞）。
  旧的纯串行实现（在飞恒为 10）一天连 5000 额度的零头都用不掉；
* `--target` / `--min-quota` 做额度预算，避免超支或半路断供；
* `--jsonl` 增量落盘，中断后重跑同一变体文件会命中 `--cache` 而**不重复烧额度**；
* 指标并发拉取（旧实现 5000 条要串行 GET 半小时）；
* 提交前先用本地门槛（顾问级 Sharpe>1.58 / Fitness>1.0 / TO 1%–70%）筛一遍；
* 提交后必须二次确认 `status == ACTIVE`（201 不等于上线）。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wq_api import (  # noqa: E402
    BrainSession,
    DEFAULT_CONCURRENCY,
    DEFAULT_SETTINGS,
    MAX_BATCH_SIZE,
    MAX_CONCURRENT_MULTI_SIM,
    SimulationCache,
    build_payload,
    submit_verified,
)
from static_check import run_static_check  # noqa: E402
from stage_check import analyze_stage, render_stage  # noqa: E402
from field_snapshot import load_snapshot, snapshot_exists  # noqa: E402

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
ACTIVE_CACHE_PATH = SKILL_DIR / ".active_fields_cache.json"
ACTIVE_CACHE_TTL = 3600  # 1 小时


def load_variants(path: Path) -> list[tuple[str, dict]]:
    """读取变体文件，返回 [(名称, payload_kwargs)]。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    items: list[tuple[str, dict]] = []
    if isinstance(data, list):
        for i, item in enumerate(data):
            if isinstance(item, str):
                items.append((f"v{i + 1}", {"expression": item}))
            else:
                name = item.get("name") or f"v{i + 1}"
                items.append((name, item))
    elif isinstance(data, dict):
        for name, spec in data.items():
            items.append((name, {"expression": spec} if isinstance(spec, str) else dict(spec)))
    else:
        raise SystemExit("变体文件格式错误：需为对象或数组")
    return items


def fmt_metrics(alpha: dict) -> str:
    is_ = alpha.get("is") or {}
    vals = [
        ("Sh", is_.get("sharpe")),
        ("Fit", is_.get("fitness")),
        ("TO", is_.get("turnover")),
        ("Ret", is_.get("returns")),
        ("DD", is_.get("drawdown")),
    ]
    parts = []
    for label, v in vals:
        if v is None:
            parts.append(f"{label}=n/a")
        elif label == "TO":
            parts.append(f"{label}={v:.1%}")
        else:
            parts.append(f"{label}={v:.2f}")
    return " ".join(parts)


def build_payloads(
    items: list[tuple[str, dict]], overrides: dict[str, Any] | None = None
) -> list[tuple[str, dict]]:
    """把变体 (名称, spec) 组装成 (名称, payload)。

    sim_drain.py 需要**在不发请求的前提下**算出去重缓存是否命中，
    所以这段组装逻辑必须是模块级函数，不能再埋在 main() 里。
    """
    overrides = dict(overrides or {})
    payloads: list[tuple[str, dict]] = []
    for name, spec in items:
        spec = dict(spec)
        expr = spec.pop("expression")
        settings = dict(DEFAULT_SETTINGS)
        settings.update(overrides)
        per_variant: dict[str, Any] = {}
        # 支持 {"expression":..., "settings": {"decay": 5, ...}} 的嵌套写法
        nested = spec.pop("settings", None)
        if isinstance(nested, dict):
            per_variant.update({k: v for k, v in nested.items() if v is not None})
        per_variant.update(
            {
                k: spec.pop(k)
                for k in list(spec)
                if k in DEFAULT_SETTINGS
                or k in ("simulationMode", "testPeriod", "maxTrade", "maxPosition", "lookback")
            }
        )
        settings.update(per_variant)
        payloads.append((name, build_payload(expr, settings=settings)))
    return payloads


def load_active_fields(brain: BrainSession, region: str) -> set[str]:
    """加载当前区域 ACTIVE 池已用字段（带 1 小时本地缓存）。"""
    import time as _time
    if ACTIVE_CACHE_PATH.exists():
        cache = json.loads(ACTIVE_CACHE_PATH.read_text(encoding="utf-8"))
        if cache.get("region") == region and (_time.time() - cache.get("ts", 0)) < ACTIVE_CACHE_TTL:
            return set(cache.get("fields", []))
    actives = brain.alphas(status="ACTIVE", page_size=100)
    valid_ids: set[str] = set()
    for a in actives:
        code = (a.get("regular") or {}).get("code") or ""
        valid_ids.update(__import__("re").findall(r"[A-Za-z_][A-Za-z0-9_]*", code))
    ACTIVE_CACHE_PATH.write_text(
        json.dumps({"region": region, "ts": _time.time(), "fields": sorted(valid_ids)}),
        encoding="utf-8",
    )
    return valid_ids


def print_table(rows: list[dict[str, Any]]) -> None:
    if not rows:
        print("（无结果）")
        return
    w = max(len(str(r.get("name", "?"))) for r in rows)
    for r in rows:
        alpha = r.get("alpha") or {}
        flag = "✅" if r.get("gate_ok") else "❌"
        # alpha_id 可能为 None（仿真 ERROR/未完成），不能直接用于格式化，
        # 否则 TypeError 会让整个批次的结果在落盘前丢失。
        aid = str(r.get("alpha_id") or "-")
        print(f"{flag} {str(r.get('name', '?')):<{w}} {aid:<10} {fmt_metrics(alpha)}")
        if r.get("message"):
            print(f"     ! {str(r['message'])[:200]}")
        for msg in r.get("gate_msgs", []):
            print(f"     · {msg}")


def main() -> int:
    ap = argparse.ArgumentParser(description="BRAIN 批量回测 / 提交")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--expr", help="单个表达式")
    src.add_argument("--file", help="变体 JSON 文件")
    ap.add_argument("--name", default="adhoc", help="--expr 时的名称")
    ap.add_argument("--batch-size", type=int, default=MAX_BATCH_SIZE,
                    help=f"多仿真每批数量（2..{MAX_BATCH_SIZE}，默认 {MAX_BATCH_SIZE}）")
    ap.add_argument("--concurrency", type=int, default=DEFAULT_CONCURRENCY,
                    help=f"同时进行的多仿真批次数（1..{MAX_CONCURRENT_MULTI_SIM}，默认 {DEFAULT_CONCURRENCY}"
                         f" → 在飞 {DEFAULT_CONCURRENCY * MAX_BATCH_SIZE} 条）")
    ap.add_argument("--target", type=int, default=None,
                    help="本轮最多消耗多少条新仿真（按额度预算截断变体列表；命中缓存的不算）")
    ap.add_argument("--min-quota", type=int, default=0,
                    help="剩余额度低于该值时直接停止，不再发新批")
    ap.add_argument("--decay", type=int, default=None)
    ap.add_argument("--neutralization", default=None)
    ap.add_argument("--region", default=None)
    ap.add_argument("--universe", default=None)
    ap.add_argument("--delay", type=int, default=None)
    ap.add_argument("--truncation", type=float, default=None)
    ap.add_argument("--nan-handling", default=None, choices=["ON", "OFF"])
    ap.add_argument("--quick", action="store_true", help="QUICK 模式（需 QUICK_MODE 权限，快但精度低）")
    ap.add_argument("--cache", default="simulation_cache.jsonl", help="去重缓存路径；传空串关闭")
    ap.add_argument("--submit", action="store_true", help="把通过本地门槛的 alpha 提交")
    ap.add_argument("--dry-run", action="store_true", help="只打印将要提交的 payload")
    ap.add_argument("--out", default="batch_results.json", help="结果落盘路径")
    ap.add_argument("--jsonl", default=None,
                    help="增量落盘（JSONL）：每批完成即写一行，中断不丢结果")
    ap.add_argument("--metric-concurrency", type=int, default=8,
                    help="并发拉取 alpha 指标的网络并发数（默认 8）")
    ap.add_argument("--quota-out", default=None,
                    help="把本轮额度对账（remaining/limit/launched/elapsed）写成 JSON，"
                         "供 sim_drain.py 判断是否已把当天额度跑完")
    # 静态检查参数
    ap.add_argument("--field-rationale", default=None,
                    help='信号字段经济学解释，JSON 格式：{"字段名": "解释"}')
    ap.add_argument("--field-rationale-file", default=None,
                    help="从文件读取 field-rationale JSON（变体多时比内联更省事）")
    ap.add_argument("--allow-crowded", action="store_true",
                    help="豁免字段拥挤度检查（alphaCount > 500 的信号字段）")
    ap.add_argument("--allow-unknown-field", action="store_true",
                    help="豁免快照外字段检查")
    ap.add_argument("--skip-static-check", action="store_true",
                    help="跳过静态检查（不推荐）")
    ap.add_argument("--skip-stage-check", action="store_true",
                    help="跳过一二三阶结构检查（跨阶污染/复杂度预算）")
    ap.add_argument("--max-complexity", type=float, default=8.0,
                    help="算子复杂度上限（超过判过拟合风险，默认 8.0）")
    ap.add_argument("--max-same-op", type=int, default=2,
                    help="同一算子最大重复次数（默认 2）")
    args = ap.parse_args()

    if args.file:
        items = load_variants(Path(args.file))
    elif args.expr:
        items = [(args.name, {"expression": args.expr})]
    else:
        ap.error("需要 --expr 或 --file")

    # 全局覆盖
    overrides: dict[str, Any] = {}
    for key, val in (
        ("decay", args.decay),
        ("neutralization", args.neutralization),
        ("region", args.region),
        ("universe", args.universe),
        ("delay", args.delay),
        ("truncation", args.truncation),
        ("nanHandling", args.nan_handling),
    ):
        if val is not None:
            overrides[key] = val
    if args.quick:
        overrides["simulationMode"] = "QUICK"

    payloads: list[tuple[str, dict]] = build_payloads(items, overrides)

    # 确定区域/宇宙/延迟（用于静态检查）
    region = overrides.get("region", DEFAULT_SETTINGS["region"])
    universe = overrides.get("universe", DEFAULT_SETTINGS["universe"])
    delay = overrides.get("delay", DEFAULT_SETTINGS["delay"])

    # ---- 阶数结构检查（纯本地，先跑：不联网、不耗额度，能在登录前拦掉结构错误）----
    if not args.skip_stage_check:
        stage_errors = []
        stage_warns = []
        for name, payload in payloads:
            expr = payload.get("regular", "")
            r = analyze_stage(expr, max_complexity=args.max_complexity,
                              max_same_op=args.max_same_op)
            if r["errors"]:
                stage_errors.append((name, r["errors"]))
            if r["warnings"]:
                stage_warns.append((name, r["warnings"], r["stage"]))

        if stage_errors:
            print("\n❌ 阶数结构检查未通过（跨阶污染 / 复杂度超限 / 算子重复）：")
            for name, errs in stage_errors:
                print(f"\n  [{name}]")
                for e in errs:
                    print(f"    · {e}")
            print("\n请修复后重试，或加 --skip-stage-check 跳过（不推荐）。")
            return 1

        for name, warns, stage in stage_warns:
            print(f"⚠️  [{name}] 阶数={stage}")
            for w in warns:
                print(f"    · {w}")
        print("✅ 阶数结构检查通过")

    if not args.skip_static_check:
        brain = BrainSession(credential_file=str(SKILL_DIR / "credential.txt"))
        brain.authenticate()
        print(
            f"user={brain.user_id} consultant={brain.is_consultant} "
            f"剩余额度={brain.remaining_simulations}"
        )

        # 加载字段快照（本地没有就自动从 /data-fields 拉一次：拥挤度检查必须靠它，
        # 否则新区域会整批被判「字段不在快照中」，白跑一轮）
        try:
            fields = load_snapshot(region, universe, delay, brain=brain)
        except Exception as exc:  # noqa: BLE001 - 拉取失败不该阻断仿真
            print(f"⚠️ 字段快照不可用（{exc}），跳过拥挤度校验")
            fields = []
        field_lookup = {f["id"]: f for f in fields}

        # 加载 ACTIVE 池
        active_fields = load_active_fields(brain, region)
        print(f"ACTIVE 池已用字段: {len(active_fields)} 个")

        # 解析 field-rationale（内联 JSON 优先，其次读文件）
        field_rationale = {}
        rationale_src = args.field_rationale
        if not rationale_src and args.field_rationale_file:
            try:
                rationale_src = Path(args.field_rationale_file).read_text(encoding="utf-8")
            except OSError as exc:
                ap.error(f"读不到 --field-rationale-file：{exc}")
        if rationale_src:
            try:
                field_rationale = json.loads(rationale_src)
            except json.JSONDecodeError:
                ap.error("--field-rationale 必须是合法 JSON")

        # 对每个表达式做静态检查
        all_errors = []
        for name, payload in payloads:
            expr = payload.get("regular", "")
            errors = run_static_check(
                expr, field_lookup, active_fields,
                field_rationale=field_rationale if field_rationale else None,
                allow_crowded=args.allow_crowded,
                allow_unknown=args.allow_unknown_field or not field_lookup,
            )
            if errors:
                all_errors.append((name, errors))

        if all_errors:
            print("\n❌ 静态检查未通过：")
            for name, errors in all_errors:
                print(f"\n  [{name}]")
                for e in errors:
                    print(f"    · {e}")
            print("\n请修复后重试，或加 --skip-static-check 跳过（不推荐）。")
            return 1
        print("✅ 静态检查通过")

    if args.dry_run:
        print(json.dumps([{"name": n, "payload": p} for n, p in payloads], indent=2, ensure_ascii=False))
        return 0

    if args.skip_static_check:
        brain = BrainSession(credential_file=str(SKILL_DIR / "credential.txt"))
        brain.authenticate()
        print(
            f"user={brain.user_id} consultant={brain.is_consultant} "
            f"剩余额度={brain.remaining_simulations}"
        )
    th = brain.thresholds(int(overrides.get("delay", DEFAULT_SETTINGS["delay"])))
    print(f"门槛（D{overrides.get('delay', DEFAULT_SETTINGS['delay'])}）: {th}")

    cache = SimulationCache(args.cache) if args.cache else None
    if cache and len(cache):
        print(f"去重缓存: {len(cache)} 条记录（{args.cache}）")

    # ---- 额度前置守卫：先算清楚这批要花多少、还剩多少 ----
    quota_before = brain.remaining_simulations
    if args.min_quota and quota_before is not None and quota_before < args.min_quota:
        print(f"\n⛔ 剩余额度 {quota_before} < --min-quota {args.min_quota}，本轮不发仿真。")
        return 2

    if cache:
        fresh = [(n, p) for n, p in payloads if not cache.get(p)]
        cached = [(n, p) for n, p in payloads if cache.get(p)]
    else:
        fresh, cached = list(payloads), []

    skipped_by_target = 0
    if args.target is not None and len(fresh) > args.target:
        skipped_by_target = len(fresh) - args.target
        print(
            f"额度预算：变体 {len(fresh)} 条 > --target {args.target}，"
            f"本轮只跑前 {args.target} 条（剩 {skipped_by_target} 条下次跑，缓存会接着续）"
        )
        fresh = fresh[: args.target]

    concurrency = max(1, min(args.concurrency, MAX_CONCURRENT_MULTI_SIM))
    batch_size = max(2, min(args.batch_size, MAX_BATCH_SIZE))
    waves = max(1, -(-len(fresh) // max(1, concurrency * batch_size)))  # ceil
    in_flight = min(concurrency, max(1, -(-len(fresh) // batch_size))) * batch_size
    print(
        f"吞吐配置：{len(fresh)} 条待跑，每批 {batch_size}，并发 {concurrency} 批 "
        f"≈ {in_flight} 条在飞，预计 {waves} 波"
    )

    results: list[dict] = []
    for name, p in cached:
        aid = cache.get(p) if cache else None
        print(f"命中缓存 {name} -> {aid}")
        results.append({"name": name, "payload": p, "alpha_id": aid, "cached": True})

    jsonl_fh = None
    jsonl_path = None
    if args.jsonl:
        # 相对路径按**当前工作目录**解析（此前按 skill 目录解析，会把结果写进 skill 仓库里）
        jsonl_path = Path(args.jsonl).expanduser().resolve()
        jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        jsonl_fh = jsonl_path.open("a", encoding="utf-8")

    def write_jsonl(rows: list[dict]) -> None:
        if not jsonl_fh:
            return
        for r in rows:
            jsonl_fh.write(
                json.dumps(
                    {
                        "name": r.get("name"),
                        "alpha_id": r.get("alpha_id"),
                        "status": r.get("status"),
                        "message": r.get("message"),
                        "expression": (r.get("payload") or {}).get("regular"),
                        "settings": (r.get("payload") or {}).get("settings"),
                    },
                    ensure_ascii=False,
                    default=str,
                )
                + "\n"
            )
        jsonl_fh.flush()

    t0 = time.time()
    sim_results = brain.run_many(
        [p for _, p in fresh],
        batch_size=batch_size,
        concurrency=concurrency,
        verbose=True,
    )
    fresh_rows: list[dict] = []
    for (name, p), res in zip(fresh, sim_results):
        if res.alpha_id and cache:
            cache.add(p, res.alpha_id)
        fresh_rows.append(
            {
                "name": name,
                "payload": p,
                "alpha_id": res.alpha_id,
                "status": res.status,
                "message": res.message,
                "location": res.location,
            }
        )
    results.extend(fresh_rows)
    write_jsonl(fresh_rows)
    elapsed = time.time() - t0
    failed = sum(1 for r in fresh_rows if not r.get("alpha_id"))

    # 拉指标 + 门槛判定（并发 GET；旧实现串行，5000 条要半小时）
    need = [r["alpha_id"] for r in results if r.get("alpha_id") and not r.get("alpha")]
    if need:
        print(f"拉取 {len(need)} 条指标（并发 {args.metric_concurrency}）…")
        fetched = brain.fetch_alphas(need, concurrency=args.metric_concurrency)
        for row in results:
            aid = row.get("alpha_id")
            if not aid or row.get("alpha"):
                continue
            alpha = fetched.get(str(aid)) or {}
            if alpha.get("_error"):
                row["message"] = (row.get("message") or "") + f" 指标拉取失败：{alpha['_error']}"
                continue
            ok, msgs = brain.gate_report(alpha)
            row.update({"alpha": alpha, "gate_ok": ok, "gate_msgs": msgs})

    # 先落盘再打印：打印环节若抛异常，成果不至于丢失。
    out_path = Path(args.out).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(
            [
                {k: v for k, v in r.items() if k != "alpha"}
                | {"metrics": (r.get("alpha") or {}).get("is", {}), "expression": (r["payload"] or {}).get("regular")}
                for r in results
            ],
            indent=2,
            ensure_ascii=False,
            default=str,
        ),
        encoding="utf-8",
    )
    print(f"结果已写入 {out_path}")
    if jsonl_path:
        print(f"增量记录已追加 {jsonl_path}（重跑同一变体文件会命中缓存，不重复烧额度）")

    print("\n=== 结果 ===")
    print_table(results)

    # ---- 额度对账：一天 5000 条，必须清楚这一轮花了多少、还剩多少、多久能跑完 ----
    launched = int(getattr(brain, "sims_launched", 0)) or max(0, len(fresh))
    rate = (launched / elapsed * 60) if elapsed > 0 else 0.0
    print(
        f"\n本轮提交 {launched} 条仿真（失败 {failed} 条；命中缓存 {len(cached)} 条，"
        f"预算截断 {skipped_by_target} 条），用时 {elapsed / 60:.1f} 分钟，"
        f"观测吞吐 {rate:.1f} 条/分钟"
    )
    remaining = brain.remaining_simulations
    print(f"剩余额度: {remaining}（reset in {brain.rate_limit.get('reset')}s）")
    if args.quota_out:
        # 平台只在**仿真请求的响应头**里回 `X-Ratelimit-Remaining`（GET 只给分钟级闸门），
        # 所以额度只能靠跑完一批后回写；sim_drain.py 用这份 JSON 决定要不要继续烧。
        Path(args.quota_out).expanduser().resolve().write_text(
            json.dumps(
                {
                    "ts": time.time(),
                    "remaining": remaining,
                    "limit": brain.rate_limit.get("limit"),
                    "reset": brain.rate_limit.get("reset"),
                    "launched": launched,
                    "failed": failed,
                    "cached": len(cached),
                    "skipped_by_target": skipped_by_target,
                    "elapsed_sec": round(elapsed, 1),
                    "rate_per_min": round(rate, 2),
                    "results": str(out_path),
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    reqs = int(getattr(brain, "requests_made", 0))
    if elapsed > 0 and reqs:
        rpm = reqs / elapsed * 60
        flag = "⚠️ 已超 30/分钟（平台请求闸门），调低 --concurrency 或调大轮询间隔" if rpm > 30 else "✅ 在 30/分钟以内"
        print(f"HTTP 请求 {reqs} 次（{rpm:.0f} 次/分钟）{flag}")
    if remaining:
        # 单波批次的总耗时 ≈ 一整批跑完的时间；用它推算**稳态**吞吐（并发打满时）
        wave_time = elapsed / waves if elapsed > 0 else 0.0
        steady = (concurrency * batch_size / wave_time * 60) if wave_time > 0 else rate
        print(
            f"稳态吞吐估算：每批约 {wave_time / 60:.1f} 分钟 → 并发 {concurrency} 时 "
            f"≈ {steady:.0f} 条/分钟；跑完剩余 {remaining} 条约需 {remaining / max(steady, 0.01):.0f} 分钟"
        )
        if steady * 60 * 8 < remaining:
            print(
                "  ⚠️ 按当前并发 8 小时内跑不完剩余额度 —— 把 --concurrency 提到 8，"
                "或按 SKILL.md §8.6 拆成多轮并行会话。"
            )

    if args.submit:
        winners = [r for r in results if r.get("gate_ok") and r.get("alpha_id")]
        if not winners:
            print("\n没有通过门槛的候选，未提交。")
            return 0
        print(f"\n准备提交 {len(winners)} 个候选：")
        for r in winners:
            print(f"  {r['name']} -> {r['alpha_id']}")
        for r in winners:
            outcome = submit_verified(brain, r["alpha_id"])
            r["submit_result"] = outcome
            print(f"  {r['alpha_id']}: {outcome}")
            time.sleep(3)

    if jsonl_fh:
        jsonl_fh.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
