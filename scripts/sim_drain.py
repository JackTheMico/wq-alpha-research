#!/usr/bin/env python3
"""额度排空器：一次会话把当天 5000 次仿真额度跑到地板，而不是跑几十条就收工。

为什么需要它
------------
SKILL §8.6 早就写了「每天 5000 条必须跑满」，但落地方式一直没变：
人工写一份 plan → 跑一轮 300–600 条 → 收工。一天累计几百到一千条，利用率 5%–20%。
缺的不是额度、也不是 plan，而是**一个会自动接着跑的循环**：
一轮结束立刻读真实 remaining，接着铺下一批**没跑过**的变体，
直到 remaining 落到 --floor 以下。手工做这件事要人守着，所以永远做不到。

它做什么
--------
1. 吃一份或多份 plan.json（`gen_matrix` 格式），展开成变体池（展开结果带缓存，第二轮起秒开）；
2. 用**去重缓存 + 本会话已发集合**剔除跑过的 payload，绝不把额度重复烧在同一条上；
3. 每轮只取 `--round-cap` 条写成小变体文件 —— 小文件才能让「一条坏变体」不至于毁掉整轮；
4. 子进程调 `simulate_batch.py`，复用它全部闸门（阶数检查 / 静态检查 / 并发 / jsonl 落盘）；
5. 读回 `--quota-out` 的真实 `remaining`，决定继续还是收工；
6. 每轮追加一行账本（`--ledger`），`--status` 汇总当天利用率。

**它绝不提交。** 没有 `--submit`，也不解析提交结果。提交是另一件事，受
「每天 1 条」的硬闸门管（`scripts/submit_alpha.py`）。

典型用法
--------
    # 打满今天：remaining 掉到 100 以下才停，最多跑 6 小时
    python scripts/sim_drain.py --plan amr_m31.plan.json --floor 100 \\
        --concurrency 8 --round-cap 700 --max-hours 6 --quick

    # 两个会话并行排空：各拿一半互不重叠的变体（轮转切片，不会撞车）
    python scripts/sim_drain.py --plan p.json --shard 1/2
    python scripts/sim_drain.py --plan p.json --shard 2/2

    # 只看今天跑了多少（不发任何仿真）
    python scripts/sim_drain.py --status
"""
from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import time
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_matrix import expand, filter_and_dedupe, interleave_by_bucket, load_plan  # noqa: E402
from simulate_batch import build_payloads  # noqa: E402
from wq_api import CONSULTANT_THRESHOLDS, SimulationCache  # noqa: E402

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
EST = timezone(timedelta(hours=-5))  # BRAIN 日界按 EST（北京 13:00 重置）
DAILY_LIMIT = 5000


# --------------------------------------------------------------- 时间 / 账本
def est_now() -> datetime:
    return datetime.now(timezone.utc).astimezone(EST)


def est_date() -> str:
    return est_now().strftime("%Y-%m-%d")


def append_ledger(path: Path, rec: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")


def read_ledger(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def print_status(ledger_path: Path, days: int = 3) -> int:
    rows = read_ledger(ledger_path)
    if not rows:
        print(f"账本为空（{ledger_path}）——今天还没跑过仿真。")
        return 1
    by_day: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_day.setdefault(r.get("est_date", "?"), []).append(r)
    print(f"=== 每日仿真利用率（额度上限 {DAILY_LIMIT}/天，EST 日界 = 北京 13:00）===")
    print(f"{'EST 日':<12}{'轮次':>5}{'发出':>7}{'剩余':>7}{'利用率':>9}{'最好S':>8}{'过闸':>6}  备注")
    for day in sorted(by_day)[-days:]:
        rs = [r for r in by_day[day] if r.get("kind") != "summary"]
        launched = sum(int(r.get("launched") or 0) for r in rs)
        rem_values = [r.get("remaining_after") for r in rs if r.get("remaining_after") is not None]
        rem = rem_values[-1] if rem_values else None
        best_s = max((r.get("best_sharpe") or 0) for r in rs) if rs else 0
        gate = sum(int(r.get("gate_pass") or 0) for r in rs)
        # 利用率必须用「平台 remaining」算，不能用「发出条数」：
        # 2026-12-09 实测发出 5301 条、平台只扣 1415 → 按条数算会得出 106% 这种荒谬值。
        # 条数是吞吐指标，remaining 才是额度指标，两者不是 1:1。
        if rem is not None:
            util = f"{(DAILY_LIMIT - int(rem)) / DAILY_LIMIT:.0%}"
        else:
            util = f"~{launched / DAILY_LIMIT:.0%}"
        note = rs[-1].get("stop_reason") or "" if rs else ""
        print(
            f"{day:<12}{len(rs):>5}{launched:>7}"
            f"{(rem if rem is not None else '-'):>7}{util:>9}{best_s:>8.2f}{gate:>6}  {note}"
        )
    today_rows = [r for r in by_day.get(est_date(), []) if r.get("kind") != "summary"]
    today_launched = sum(int(r.get("launched") or 0) for r in today_rows)
    rem_values = [r.get("remaining_after") for r in today_rows if r.get("remaining_after") is not None]
    rem = rem_values[-1] if rem_values else None
    if rem is not None:
        used = DAILY_LIMIT - int(rem)
        print(
            f"\n今天（{est_date()}）平台剩余 {rem} 条 → 已消耗 {used}，利用率 {used / DAILY_LIMIT:.0%}"
            f"（本日共发出 {today_launched} 条，条数≠额度，见经验 122）"
        )
        left = int(rem)
    else:
        print(f"\n今天（{est_date()}）已发 {today_launched} 条，利用率 ~{today_launched / DAILY_LIMIT:.0%}"
              "（无平台 remaining，仅按条数估算）")
        left = DAILY_LIMIT - today_launched
    if left > DAILY_LIMIT * 0.1:
        print(f"⚠️ 未达标：平台还剩 {left} 条可用（>10%）。"
              "继续跑（额度不累积，留着就是纯损失）。")
    return 0


# --------------------------------------------------------------- 展开 / 缓存
def overrides_from(defaults: dict[str, Any], quick: bool) -> dict[str, Any]:
    ov: dict[str, Any] = {}
    for key in ("region", "universe", "delay", "neutralization", "truncation", "nanHandling"):
        if defaults.get(key) is not None:
            ov[key] = defaults[key]
    if quick:
        ov["simulationMode"] = "QUICK"
    return ov


def expand_cached(
    plan_path: Path,
    *,
    shard: str | None,
    overrides: dict[str, Any],
    cache_dir: Path,
    max_complexity: float,
    max_same_op: int,
) -> list[dict[str, Any]]:
    """展开 plan 并给每条算出 payload hash（用于跳过跑过的），结果按签名落盘复用。

    没有这层缓存的话，每轮都要重跑一遍 stage_check —— 几千条 plan 每轮多花几分钟。
    """
    sig = json.dumps(
        {
            "plan": str(plan_path),
            "mtime": plan_path.stat().st_mtime,
            "shard": shard,
            "overrides": overrides,
            "max_complexity": max_complexity,
            "max_same_op": max_same_op,
            "v": 2,  # v2：缓存里多了 _skel/_wrap（按方言交错排序用），旧缓存作废
        },
        sort_keys=True,
    )
    digest = f"{zlib.crc32(sig.encode()):08x}"
    cache_path = cache_dir / f"expand_{plan_path.stem}_{digest}.json"
    if cache_path.is_file():
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))["variants"]
        except (json.JSONDecodeError, KeyError):
            pass

    plan = load_plan(plan_path)
    raw = expand(plan)
    kept, _stats = filter_and_dedupe(
        raw, max_complexity=max_complexity, max_same_op=max_same_op
    )
    pool = list(kept)
    if shard:
        try:
            idx_s, n_s = str(shard).split("/")
            idx, n = int(idx_s), int(n_s)
        except ValueError:
            raise SystemExit("--shard 格式应为 i/n（如 1/2）")
        if n < 1 or not (1 <= idx <= n):
            raise SystemExit("--shard 参数越界：需 1 ≤ i ≤ n")
        pool = pool[idx - 1 :: n]

    # 先在桶内打乱（同一个骨架/方言组里换顺序），再按 (骨架, wrapper) 轮转交错。
    # 交错的目的是让**每一轮的切片**都覆盖全部方言——随机洗牌下，700 条的小轮
    # 很可能整轮落在同一个骨架上，那 700 条其实是 1 个 alpha 的 700 个参数点。
    rnd = random.Random(zlib.crc32(f"{plan_path}|{shard}".encode()))
    rnd.shuffle(pool)
    pool = interleave_by_bucket(pool, skel_order=list((plan.get("skeletons") or {}).keys()))

    items = [(v["name"], {"expression": v["expression"], **v["settings"]}) for v in pool]
    built = build_payloads(items, overrides)
    variants = [
        {
            "name": v["name"],
            "expression": v["expression"],
            "settings": v["settings"],
            "hash": SimulationCache.hash_payload(p),
            "_skel": v.get("_skel", ""),
            "_wrap": v.get("_wrap", "-"),
        }
        for v, (_, p) in zip(pool, built)
    ]
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps({"variants": variants, "pool": len(pool)}, ensure_ascii=False),
        encoding="utf-8",
    )
    return variants


def expand_variants_files(
    vfiles: list[Path],
    *,
    overrides: dict[str, Any],
    shard: str | None = None,
) -> list[dict[str, Any]]:
    """从**已经过滤好的变体文件**（`novelty_audit.py --write-filtered` 的产物）建池。

    为什么需要这条通道：§14 的原创性闸门会砍掉换皮组（同一表达式只改权重/窗口），
    如果排空器只能吃 plan，就只能眼睁睁地把 27% 的额度烧在重复结构上。
    `--variants` 让「审计 → 过滤 → 排空」串成一条线，中间不需要手工搬运。

    变体文件本身不带 `defaults`（region/universe/neutralization），所以必须与 `--plan`
    搭配使用：plan 只负责 defaults / rationale / 门槛，变体池以文件为准。
    """
    items: list[tuple[str, dict[str, Any]]] = []
    for vf in vfiles:
        data = json.loads(vf.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise SystemExit(f"--variants 文件应为 {{name: spec}} 对象：{vf}")
        for name, spec in data.items():
            items.append((name, dict(spec)))
    if not items:
        raise SystemExit("--variants 文件里没有变体")
    built = build_payloads(items, overrides)
    pool: list[dict[str, Any]] = []
    for (name, spec), (_, payload) in zip(items, built):
        settings = {k: v for k, v in spec.items() if k != "expression"}
        pool.append(
            {
                "name": name,
                "expression": spec["expression"],
                "settings": settings,
                "hash": SimulationCache.hash_payload(payload),
                # 名字里的骨架前缀（`骨架__瓦片_参数`）用来做族轮转，没有也能跑
                "_skel": name.split("__")[0],
                "_wrap": name.split("__")[1].split("_")[0] if "__" in name else "-",
            }
        )
    if shard:
        try:
            idx_s, n_s = str(shard).split("/")
            idx, n = int(idx_s), int(n_s)
        except ValueError:
            raise SystemExit("--shard 格式应为 i/n（如 1/2）")
        if n < 1 or not (1 <= idx <= n):
            raise SystemExit("--shard 参数越界：需 1 ≤ i ≤ n")
        pool = pool[idx - 1 :: n]
    pool.sort(key=lambda v: v["name"])
    return interleave_by_bucket(pool, skel_order=None)


def load_cache_hashes(path: Path) -> set[str]:
    """直接读缓存文件取 hash 集合：比逐条 cache.get(payload) 快得多。"""
    if not path.is_file():
        return set()
    hashes: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            hashes.add(json.loads(line)["alpha_hashed"])
        except (json.JSONDecodeError, KeyError):
            continue
    return hashes


# --------------------------------------------------------------- 分诊
def triage(results_path: Path, thresholds: dict[str, Any], top_n: int = 10) -> dict[str, Any]:
    """按 SKILL §8.6.5 口径只看三道：过闸门 / Fitness / 换手。"""
    try:
        rows = json.loads(results_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"n": 0, "scored": 0, "gate_pass": 0, "best_sharpe": 0.0,
                "best_fitness": 0.0, "top": [], "gate_rows": []}
    fresh = [r for r in rows if not r.get("cached")]
    scored: list[dict[str, Any]] = []
    for r in fresh:
        m = r.get("metrics") or {}
        s, f = m.get("sharpe"), m.get("fitness")
        to = m.get("turnover")
        if s is None:
            continue
        # 闸门拆两级，否则「质量线 Fitness≥2.0」会把整族的产出抹成 0：
        # 2026-12-09 实测 rK9W8mm1 平台 7 项检查全 PASS（S1.74/F1.50），却因 F<2.0 被记为"未过闸"，
        # 于是 1280 条排空看起来毫无产出。质量线是"值不值得交"的自我加码，不能拿来当"能不能交"。
        msgs = r.get("gate_msgs") or []
        hard_fail = [x for x in msgs if _is_hard_fail(x)]
        # 再加一层平台 checks 兜底：gate_msgs 可能只截取前几条，checks 才是全量判据
        checks = m.get("checks") or []
        checks_fail = [c for c in checks if str(c.get("result")) in ("FAIL", "ERROR")]
        scored.append(
            {
                "name": r.get("name"),
                "alpha_id": r.get("alpha_id"),
                "sharpe": s,
                "fitness": f,
                "turnover": to,
                "submit_ok": (not hard_fail) and (not checks_fail),
                "quality_ok": bool(r.get("gate_ok")),
                "expression": r.get("expression"),
            }
        )
    scored.sort(key=lambda x: (x["fitness"] or 0, x["sharpe"] or 0), reverse=True)
    submit_pass = [x for x in scored if x["submit_ok"]]
    quality_pass = [x for x in scored if x["quality_ok"]]
    return {
        "n": len(fresh),
        "scored": len(scored),
        "gate_pass": len(submit_pass),      # 兼容旧字段：现在指「平台可提交」
        "quality_pass": len(quality_pass),
        "best_sharpe": max((x["sharpe"] or 0) for x in scored) if scored else 0.0,
        "best_fitness": max((x["fitness"] or 0) for x in scored) if scored else 0.0,
        "top": scored[:top_n],
        "gate_rows": submit_pass[:top_n],
    }


def _is_hard_fail(msg: str) -> bool:
    """gate_msgs 里哪些是「平台线没过」（不能提交），哪些只是「质量线没过」（能交但不优）。

    simulate_batch 的消息口径：
      * 硬失败：`Sharpe 0.14 < 门槛 1.58（D1 顾问级）` / `LOW_SHARPE = FAIL (...)`
                / `Drawdown 17.04% > Returns 1.08%，PnL 形态不可接受`
      * 质量线：`Fitness 1.50 < 质量线 2.0（...）` / `Margin ... < 质量线 0.0010（10‱）`
      * 正面：  `Margin 0.00432 ≥ 30‱，成本覆盖充裕`
    """
    return ("门槛" in msg) or ("= FAIL" in msg) or ("不可接受" in msg)


def print_triage(label: str, t: dict[str, Any], thresholds: dict[str, Any]) -> None:
    print(f"\n--- 分诊 [{label}] ---")
    print(
        f"本轮 {t['n']} 条 / 有指标 {t.get('scored', 0)} 条 / "
        f"平台可提交 {t['gate_pass']} 条（另 {t.get('quality_pass', 0)} 条达本地质量线）/ "
        f"最高 S={t['best_sharpe']:.2f} F={t['best_fitness']:.2f}"
        f"（平台线 S≥{thresholds['sharpe']} F≥{thresholds['fitness']}）"
    )
    show = t["gate_rows"] or t["top"][:5]
    if not show:
        print("  （本批无有效指标）")
        return
    print(f"  {'名称':<34}{'alpha':<10}{'S':>6}{'F':>6}{'TO':>7}  可交 优质")
    for row in show:
        to = row.get("turnover")
        print(
            f"  {str(row['name'])[:33]:<34}{str(row['alpha_id'] or '-'):<10}"
            f"{row['sharpe']:>6.2f}{(row['fitness'] or 0):>6.2f}"
            f"{(to if to is not None else 0):>7.1%}"
            f"  {'✅' if row.get('submit_ok') else '  '}"
            f"  {'★' if row.get('quality_ok') else ' '}"
        )


# --------------------------------------------------------------- 主循环
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="把当天仿真额度跑到地板（自动多轮续跑，绝不提交）")
    ap.add_argument("--plan", action="append", default=None,
                    help="plan JSON（可重复；按顺序消耗，前面的池子空了自动切下一个）")
    ap.add_argument("--plan-dir", default=None, help="目录下所有 *.plan.json 按名字顺序使用")
    ap.add_argument("--variants", action="append", default=None,
                    help="已过滤的变体文件（novelty_audit --write-filtered 的产物）。给它就"
                         "不再从 plan 展开，plan 只提供 defaults / rationale / 门槛")
    ap.add_argument("--workdir", default=".", help="变体 / 结果 / 状态文件落地目录")
    ap.add_argument("--ledger", default=None, help="每日额度账本（默认 <workdir>/sim_ledger.jsonl）")
    ap.add_argument("--cache", default=str(SKILL_DIR / "simulation_cache.jsonl"),
                    help="去重缓存路径（默认用 skill 目录里的全局缓存）")
    ap.add_argument("--jsonl", default=None, help="simulate_batch 的增量落盘（默认 <workdir>/drain.jsonl）")
    ap.add_argument("--floor", type=int, default=100,
                    help="剩余额度低于该值即认为当天跑完（默认 100）")
    ap.add_argument("--round-cap", type=int, default=700,
                    help="每轮最多花多少条（默认 700；小轮次才好断点续跑）")
    ap.add_argument("--max-rounds", type=int, default=20, help="最多跑几轮（默认 20）")
    ap.add_argument("--max-hours", type=float, default=0, help="最多跑多少小时（0 = 不限）")
    ap.add_argument("--concurrency", type=int, default=8,
                    help="并发批次数（默认 8 = 在飞 80 条；撞 30 次/分钟请求闸门就降到 4）")
    ap.add_argument("--batch-size", type=int, default=10)
    ap.add_argument("--quick", action="store_true", help="QUICK 模式（挖掘阶段必用：快 3–5 倍）")
    ap.add_argument("--shard", default=None, help="轮转切片 i/n，多会话并行排空时各拿一片")
    ap.add_argument("--sample-seed", type=int, default=None,
                    help="覆盖默认的「固定打乱种子」，让今天先跑的变体与昨天不同")
    ap.add_argument("--allow-crowded", action="store_true", help="透传 simulate_batch 的拥挤度豁免")
    ap.add_argument("--allow-unknown-field", action="store_true")
    ap.add_argument("--skip-static-check", action="store_true",
                    help="透传 simulate_batch：跳过静态检查（ACTIVE 字段池冲突等）。"
                         "只用于「只仿真不提交」的探索轮，产出必须重新验证")
    ap.add_argument("--max-complexity", type=float, default=8.0)
    ap.add_argument("--max-same-op", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true", help="只展开+选批，不发仿真")
    ap.add_argument("--status", action="store_true", help="只汇总今日账本，不发仿真")
    args = ap.parse_args(argv)

    workdir = Path(args.workdir).expanduser().resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    ledger_path = Path(args.ledger).expanduser().resolve() if args.ledger else workdir / "sim_ledger.jsonl"

    if args.status:
        return print_status(ledger_path)

    plan_paths: list[Path] = [Path(p).expanduser().resolve() for p in (args.plan or [])]
    if args.plan_dir:
        plan_paths += sorted(Path(args.plan_dir).expanduser().resolve().glob("*.plan.json"))
    vfiles: list[Path] | None = (
        [Path(p).expanduser().resolve() for p in args.variants] if args.variants else None
    )
    if vfiles is not None:
        missing_v = [str(p) for p in vfiles if not p.is_file()]
        if missing_v:
            ap.error(f"变体文件不存在：{missing_v}")
        if not plan_paths:
            ap.error("--variants 需要同时给 --plan：变体文件不带 defaults/rationale，得从 plan 里取")
    if not plan_paths:
        ap.error("需要 --plan 或 --plan-dir（否则没有变体可铺）")
    missing = [str(p) for p in plan_paths if not p.is_file()]
    if missing:
        ap.error(f"plan 不存在：{missing}")

    print(f"=== 排空开始 {est_now():%Y-%m-%d %H:%M} EST（{est_date()}）===")
    print(f"plan: {', '.join(p.name for p in plan_paths)}")
    print(f"目标: 剩余额度 ≤ {args.floor} 才收工；每轮 ≤ {args.round_cap} 条；"
          f"并发 {args.concurrency} 批 × {args.batch_size} = {args.concurrency * args.batch_size} 条在飞")

    # 门槛按 delay 选（BRAIN 的 D0/D1 门槛差一档）；本账号是顾问级
    delay_for_th = int((load_plan(plan_paths[0]).get("defaults") or {}).get("delay", 1))
    thresholds = CONSULTANT_THRESHOLDS[1 if delay_for_th == 1 else 0]

    cache_path = Path(args.cache).expanduser().resolve()
    jsonl_path = Path(args.jsonl).expanduser().resolve() if args.jsonl else workdir / "drain.jsonl"
    drain_state_path = workdir / "drain_state.json"
    state = json.loads(drain_state_path.read_text(encoding="utf-8")) if drain_state_path.is_file() else {}
    # 本会话（其实是当天）已发过的 hash：即使全局缓存文件写入滞后，也不会重复烧额度
    launched_hashes: set[str] = set(state.get("launched_hashes") or [])

    t_start = time.time()
    remaining: int | None = None
    prev_header_remaining: int | None = None
    total_launched = 0
    stop_reason = ""
    round_no = 0
    plan_i = 0

    while round_no < args.max_rounds:
        if args.max_hours and (time.time() - t_start) / 3600 >= args.max_hours:
            stop_reason = f"到时间上限 {args.max_hours}h"
            break
        if remaining is not None and remaining <= args.floor:
            stop_reason = f"额度已排空（剩 {remaining} ≤ floor {args.floor}）"
            break

        # ---- 选下一个还有新变体的 plan ----
        picked = None
        while plan_i < len(plan_paths):
            plan_path = plan_paths[plan_i]
            plan = load_plan(plan_path)
            ov = overrides_from(plan.get("defaults") or {}, args.quick)
            if vfiles is not None and plan_i == 0:
                # 已过滤的变体文件（原创性审计产物）：不再展开 plan，直接吃这份池子
                variants = expand_variants_files(vfiles, overrides=ov, shard=args.shard)
            else:
                variants = expand_cached(
                    plan_path,
                    shard=args.shard,
                    overrides=ov,
                    cache_dir=workdir / ".expand_cache",
                    max_complexity=args.max_complexity,
                    max_same_op=args.max_same_op,
                )
            done = load_cache_hashes(cache_path) | launched_hashes
            fresh = [v for v in variants if v["hash"] not in done]
            if fresh:
                if args.sample_seed is not None:
                    random.Random(args.sample_seed + round_no).shuffle(fresh)
                else:
                    # 换一个轮转起点，让第 N 轮不再总是从同一个族开头（否则前几轮
                    # 永远是那两三个骨架，后面的族要等额度快耗尽才轮到）
                    fresh = interleave_by_bucket(
                        fresh,
                        skel_order=list((plan.get("skeletons") or {}).keys()),
                        rotate=round_no,
                    )
                picked = (plan_path, plan, ov, fresh)
                break
            print(f"[plan {plan_path.name}] 池子已空（{len(variants)} 条全部跑过），切下一个")
            plan_i += 1
        if picked is None:
            stop_reason = "所有 plan 的变体池都已跑空 —— 需要写新 plan（换字段/换骨架/换轴）"
            break

        plan_path, plan, ov, fresh = picked
        budget = args.round_cap
        if remaining is not None:
            budget = min(budget, max(0, remaining - args.floor))
        if budget <= 0:
            stop_reason = "本轮预算已耗尽"
            break
        batch_variants = fresh[:budget]
        round_no += 1

        vfile = workdir / f"round_{round_no:02d}.variants.json"
        vfile.write_text(
            json.dumps(
                {
                    v["name"]: {"expression": v["expression"], **v["settings"]}
                    for v in batch_variants
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        rationale = dict(plan.get("rationale") or {})
        rfile = workdir / "drain.rationale.json"
        if rationale:
            merged = {}
            if rfile.is_file():
                try:
                    merged = json.loads(rfile.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    merged = {}
            merged.update(rationale)
            rfile.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")

        print(
            f"\n===== 第 {round_no} 轮 | plan={plan_path.name} | "
            f"可选 {len(fresh)} / 本池 {budget} 条 ====="
        )
        if args.dry_run:
            print(f"[dry-run] 已写 {vfile}，不调仿真")
            continue

        results_path = workdir / f"round_{round_no:02d}.results.json"
        quota_path = workdir / f"round_{round_no:02d}.quota.json"
        cmd = [
            sys.executable,
            str(SCRIPT_DIR / "simulate_batch.py"),
            "--file", str(vfile),
            "--batch-size", str(args.batch_size),
            "--concurrency", str(args.concurrency),
            "--target", str(len(batch_variants)),
            "--cache", str(cache_path),
            "--jsonl", str(jsonl_path),
            "--out", str(results_path),
            "--quota-out", str(quota_path),
            "--max-complexity", str(args.max_complexity),
            "--max-same-op", str(args.max_same_op),
        ]
        if rfile.is_file():
            cmd += ["--field-rationale-file", str(rfile)]
        if args.quick:
            cmd.append("--quick")
        if ov.get("region"):
            cmd += ["--region", str(ov["region"])]
        if ov.get("universe"):
            cmd += ["--universe", str(ov["universe"])]
        if ov.get("delay") is not None:
            cmd += ["--delay", str(ov["delay"])]
        if ov.get("neutralization"):
            cmd += ["--neutralization", str(ov["neutralization"])]
        if ov.get("truncation") is not None:
            cmd += ["--truncation", str(ov["truncation"])]
        if ov.get("nanHandling"):
            # plan defaults 里的 nanHandling 过去被静默丢掉，一律走脚本默认的 ON
            cmd += ["--nan-handling", str(ov["nanHandling"])]
        if args.allow_crowded:
            cmd.append("--allow-crowded")
        if args.allow_unknown_field:
            cmd.append("--allow-unknown-field")
        if args.skip_static_check:
            cmd.append("--skip-static-check")

        rc = subprocess.call(cmd)
        prev_remaining = remaining
        q: dict[str, Any] = {}
        if quota_path.is_file():
            try:
                q = json.loads(quota_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                q = {}
        header_remaining = q.get("remaining")
        limit = int(q["limit"]) if q.get("limit") else DAILY_LIMIT
        launched_now = int(q.get("launched") or 0)

        # 平台响应头的 remaining 是**唯一权威**的额度口径。
        # 2026-12-09 实测：本地账本按「发出条数」累加，但平台计费与条数不成正比
        # （发出 5301 条，平台只扣 1415）→ 用本地账本算 remaining 会在还剩 3585 条时误判「已排空」。
        # 所以：平台值优先；只有它能被证明「滞后」（连续两轮完全相同且本轮有发出）时才按发出量扣减；
        #       平台值缺失时才退回本地账本。
        used_today = sum(
            int(r.get("launched") or 0)
            for r in read_ledger(ledger_path)
            if r.get("est_date") == est_date() and r.get("kind") != "summary"
        )
        local_remaining = max(0, limit - used_today - launched_now)
        if header_remaining is None:
            remaining = local_remaining
            print(f"⚠️ 平台未回 remaining，按本地账本估算：{local_remaining}（已发 {used_today}/{limit}）")
        else:
            h = int(header_remaining)
            if prev_header_remaining is not None and h == prev_header_remaining and launched_now > 0:
                # 响应头一动不动 = 滞后；本轮的消耗只能靠发出量自己扣
                remaining = max(0, h - launched_now)
                print(
                    f"ℹ️ 平台 remaining 两轮均为 {h} 且本轮发出 {launched_now} 条 → 判为滞后，"
                    f"按发出量扣减为 {remaining}"
                )
            else:
                remaining = h
                if h > local_remaining + 50:
                    print(
                        f"ℹ️ 平台剩余 {h} 明显高于本地账本估的 {local_remaining}"
                        f"（今日已发 {used_today} 条，但条数≠额度）→ 采信平台值继续跑"
                    )
        prev_header_remaining = header_remaining

        t = triage(results_path, thresholds)
        print_triage(f"第 {round_no} 轮", t, thresholds)

        launched_this_round = launched_now
        total_launched += launched_this_round
        # 没拿到额度回写的（子进程异常退出）用变体条数兜底记，避免账本低估
        if not launched_this_round and rc == 0:
            launched_this_round = len(batch_variants)
        if rc == 0 and q.get("launched"):
            for v in batch_variants:
                launched_hashes.add(v["hash"])

        append_ledger(
            ledger_path,
            {
                "ts": est_now().isoformat(timespec="seconds"),
                "est_date": est_date(),
                "round": round_no,
                "plan": plan_path.name,
                "launched": launched_this_round,
                "failed": q.get("failed"),
                "remaining_after": remaining,
                "limit": q.get("limit"),
                "elapsed_min": round((q.get("elapsed_sec") or 0) / 60, 1),
                "rate_per_min": q.get("rate_per_min"),
                "n_new": t["n"],
                "gate_pass": t["gate_pass"],
                "best_sharpe": round(t["best_sharpe"], 3),
                "best_fitness": round(t["best_fitness"], 3),
                "rc": rc,
            },
        )
        state["launched_hashes"] = sorted(launched_hashes)[-200000:]
        drain_state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")

        if rc != 0:
            stop_reason = (
                f"第 {round_no} 轮 simulate_batch 退出码 {rc}"
                "（静态检查/阶数检查未过，或 plan 的 rationale 不全）—— 见上方报错"
            )
            break
        if launched_this_round == 0 and prev_remaining == remaining:
            stop_reason = "本轮一条也没发出去且额度没动（缓存全命中或全部失败），停下来检查"
            break

    # ---- 收尾 ----
    used_min = (time.time() - t_start) / 60
    print(f"\n===== 排空结束 =====")
    print(f"原因      : {stop_reason or '达到轮次上限'}")
    print(f"轮次      : {round_no}")
    print(f"本会话发出: {total_launched} 条，用时 {used_min:.0f} 分钟"
          f"（{total_launched / max(used_min, 0.1):.1f} 条/分钟）")
    print(f"当前剩余  : {remaining if remaining is not None else '未知（首轮未取得响应头）'}")
    append_ledger(
        ledger_path,
        {
            "ts": est_now().isoformat(timespec="seconds"),
            "est_date": est_date(),
            "round": round_no,
            "kind": "summary",
            "launched": 0,
            "remaining_after": remaining,
            "stop_reason": stop_reason,
        },
    )
    print_status(ledger_path, days=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
