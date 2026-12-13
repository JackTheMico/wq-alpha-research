#!/usr/bin/env python3
"""候选池质量排序 + 择优 —— SKILL.md「硬性声明 ⑦」与 §8.2 的唯一执行入口。

**提交额度 1 条/天，所以要先回答「池里哪一条最值这一刀」，而不是「这条能不能交」。**

用法：
    python scripts/pick_best.py <alpha_id> [<alpha_id> ...]        # 只排序，不联网读 PROD
    python scripts/pick_best.py --from-json r22.results.json       # 从批次结果里挑出全部 alpha_id
    python scripts/pick_best.py <ids...> --prod --top 5            # 顺带读 PROD 真值，给出最终提交对象
    python scripts/pick_best.py <ids...> --json                    # 机器可读
    python scripts/pick_best.py <ids...> --skip-duration           # 跳过字段年龄核查（省几秒）

排序口径（严格逐级，不得跳级）：
    1) QF = Fitness × Σ主题倍率   降序
    2) Fitness                    降序（同 QF 取裸质量高者：倍率会到期，F 不会）
    3) Margin                     降序
    4) DD / Returns               升序
    5) 算子数                     升序（同读数取短，接硬性声明 ⑥）

入池资格（7.1，任一不满足即出局）：Fitness>=2.0、Margin>=10‱、DD<=Returns、零 FAIL、
最年轻字段>=500 天、主题 PASS。

PROD 是资格不是指标：`--prod` 只按排序顺序去读真值，取「最靠前且 <0.7」的那条，
不会因为某条 PROD 更低就把排序往后挪（那是拿额度换不撞线，不是换质量）。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wq_api import (  # noqa: E402
    MIN_DURATION_DAYS,
    QUALITY_FITNESS_MIN,
    QUALITY_MARGIN_MIN,
    BrainSession,
    theme_entries,
)

SKILL_DIR = Path(__file__).resolve().parent.parent
PYRAMID_MARKERS = ("MODEL", "PV", "INSIDERS")  # 主题金字塔：倍率叠加而非替换（ledger §21）
PROD_LIMIT = 0.7
PROD_POLLS = 8
PROD_SLEEP = 20.0
PROD_CACHE = SKILL_DIR / ".prod_corr_cache.json"


# ---------------------------------------------------------------- PROD 缓存
def load_prod_cache() -> dict[str, float]:
    """**只缓存 FAIL 值**（≥0.7）的实测 PROD。

    为什么不缓存 PASS：PROD 是「与平台生产池的最大相关」，而生产池只会变多
    （每交一条自己的 alpha 也进池），所以该值**单调不降**。缓存一个 0.66 的 PASS，
    几小时后可能已经 0.97（2026-12-13 实测：wp3Px8Kd 0.6591 → 0.9684，同族被自己顶高）。
    ⇒ 只有「≥0.7」这个判决是安全可复用的，PASS 一律重测。
    """
    try:
        data = json.loads(PROD_CACHE.read_text(encoding="utf-8"))
        return {k: float(v) for k, v in data.items()
                if isinstance(v, (int, float)) and float(v) >= PROD_LIMIT}
    except Exception:
        return {}


def save_prod_cache(cache: dict[str, float]) -> None:
    try:
        PROD_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        print(f"!! PROD 缓存写入失败：{exc}")


# ---------------------------------------------------------------- 主题倍率
def theme_total(checks: list) -> dict:
    """Σ倍率 = 主主题 multiplier + Σ(PASS 金字塔 multiplier − 1)。仅统计 PASS。"""
    entries = [t for t in theme_entries(checks or []) if t.get("result") == "PASS"]
    main, pyramids = [], []
    for t in entries:
        (pyramids if any(m in (t.get("name") or "").upper() for m in PYRAMID_MARKERS) else main).append(t)

    def mult(t):
        m = t.get("multiplier")
        return float(m) if isinstance(m, (int, float)) else 1.0

    base = max((mult(t) for t in main), default=1.0)
    total = base + sum(mult(t) - 1.0 for t in pyramids)
    return {
        "total": round(total, 3),
        "main": [(t.get("name"), mult(t)) for t in main],
        "pyramids": [(t.get("name"), mult(t)) for t in pyramids],
        "passed": bool(entries),
    }


# ---------------------------------------------------------------- 资格评估
def evaluate(brain: BrainSession, alpha_id: str, *, check_duration: bool = True,
             prod_cache: dict[str, float] | None = None) -> dict:
    """取一条 alpha 的指标 → 入池资格 + QF + 排序键。"""
    alpha = brain.alpha(alpha_id)
    is_ = alpha.get("is") or {}
    checks = is_.get("checks") or []
    settings = alpha.get("settings") or {}
    regular = alpha.get("regular") or {}

    sharpe = is_.get("sharpe")
    fitness = is_.get("fitness")
    turnover = is_.get("turnover")
    returns = is_.get("returns")
    drawdown = is_.get("drawdown")
    margin = is_.get("margin")

    th = theme_total(checks)
    qf = round((fitness or 0.0) * th["total"], 3)

    fails = [c.get("name") for c in checks if c.get("result") == "FAIL"]
    blockers: list[str] = []
    status = alpha.get("status")
    if status != "UNSUBMITTED":
        blockers.append(f"status={status}，不可再提交")
    if fitness is None or fitness < QUALITY_FITNESS_MIN:
        blockers.append(f"Fitness {fitness if fitness is not None else '—'} < 质量线 {QUALITY_FITNESS_MIN:.1f}")
    if margin is None or margin < QUALITY_MARGIN_MIN:
        blockers.append(f"Margin {margin if margin is not None else '—'} < 10‱")
    if returns is not None and drawdown is not None and drawdown > returns:
        blockers.append(f"DD {drawdown:.2%} > Ret {returns:.2%}（形态为负贡献）")
    if fails:
        blockers.append("IS FAIL: " + ", ".join(fails))
    if not th["passed"]:
        blockers.append("主题未 PASS（拿不到 multiplier）")

    crowd, age_days = None, None
    if check_duration:
        try:
            from preflight import collect_crowding  # 复用年龄/拥挤度实现，避免两套口径

            crowd = collect_crowding(brain, alpha)
            if crowd:
                age_days = crowd.get("min_age_days")
        except Exception as exc:  # 联网失败不该让排序崩掉
            crowd = {"level": "unknown", "detail": f"取不到（{exc}）"}
    if age_days is not None and age_days < MIN_DURATION_DAYS:
        blockers.append(f"最年轻字段 {age_days:.0f} 天 < {MIN_DURATION_DAYS} 天（提交必 LOW_DURATION）")

    known_prod = (prod_cache or {}).get(alpha_id)
    if known_prod is not None and known_prod >= PROD_LIMIT:
        blockers.append(f"PROD {known_prod:.4f} ≥ {PROD_LIMIT}（历史实测，已确认会被拦）")

    return {
        "alpha_id": alpha_id,
        "name": alpha.get("name"),
        "status": alpha.get("status"),
        "region": settings.get("region"),
        "universe": settings.get("universe"),
        "delay": settings.get("delay"),
        "sharpe": sharpe,
        "fitness": fitness,
        "turnover": turnover,
        "returns": returns,
        "drawdown": drawdown,
        "margin": margin,
        "multiplier": th["total"],
        "themes": th,
        "operator_count": regular.get("operatorCount"),
        "qf": qf,
        "min_age_days": age_days,
        "crowding": (crowd or {}).get("level"),
        "blockers": blockers,
        "eligible": not blockers,
        "expression": regular.get("code"),
    }


def sort_key(row: dict) -> tuple:
    """排序键，逐级比较；缺失值一律排到最后。"""
    def neg(v, default=-9e9):
        return -v if isinstance(v, (int, float)) else default

    dd_ret = (
        row["drawdown"] / row["returns"]
        if isinstance(row.get("drawdown"), (int, float)) and isinstance(row.get("returns"), (int, float))
        and row["returns"]
        else 9e9
    )
    ops = row.get("operator_count")
    return (
        neg(row.get("qf")),
        neg(row.get("fitness")),
        neg(row.get("margin")),
        dd_ret,
        ops if isinstance(ops, (int, float)) else 9e9,
    )


# ---------------------------------------------------------------- PROD 真值
def _parse_prod(body) -> tuple[list, float] | None:
    if not isinstance(body, dict) or not body.get("records"):
        return None
    props = [p.get("name") for p in (body.get("schema") or {}).get("properties") or []]
    rows = []
    for rec in body["records"]:
        if isinstance(rec, dict):
            rows.append((rec.get("correlation") or 0, rec.get("id")))
        elif isinstance(rec, (list, tuple)):
            d = dict(zip(props, rec))
            rows.append((d.get("correlation") or 0, d.get("id")))
    rows.sort(reverse=True)
    mx = body.get("max")
    return rows[:3], float(mx) if mx is not None else float(rows[0][0])


def read_prod(brain: BrainSession, alpha_id: str, *, polls: int = PROD_POLLS,
              sleep: float = PROD_SLEEP) -> float | None:
    """读 PROD_CORRELATION 真值（直方图端点，需轮询 60–90 秒）。"""
    for _ in range(polls):
        try:
            r = brain.request("GET", f"/alphas/{alpha_id}/correlations/prod", timeout=90)
            parsed = _parse_prod(r.json())
        except Exception:
            parsed = None
        if parsed:
            return round(parsed[1], 4)
        time.sleep(sleep)
    return None


# ---------------------------------------------------------------- 渲染
def _pct(x, digits=2):
    return f"{x * 100:.{digits}f}%" if isinstance(x, (int, float)) else "—"


def _bps(x):
    return f"{x * 10000:.1f}‱" if isinstance(x, (int, float)) else "—"


def render(rows: list[dict], *, prod: dict[str, float], picks: list[dict]) -> str:
    lines = [
        "=" * 96,
        "候选池质量排序（硬性声明 ⑦ / §8.2）  QF = Fitness × Σ倍率",
        "=" * 96,
        f"{'#':>2} {'alpha':<10} {'QF':>6} {'F':>5} {'S':>5} {'TO':>7} {'Ret':>7} {'DD':>7} "
        f"{'Margin':>8} {'倍率':>5} {'op':>4} 入池",
    ]
    for i, r in enumerate(rows, 1):
        flag = "✅" if r["eligible"] else "❌"
        lines.append(
            f"{i:>2} {r['alpha_id']:<10} {r['qf']:>6.2f} "
            f"{(r['fitness'] or 0):>5.2f} {(r['sharpe'] or 0):>5.2f} {_pct(r['turnover']):>7} "
            f"{_pct(r['returns']):>7} {_pct(r['drawdown']):>7} {_bps(r['margin']):>8} "
            f"x{r['multiplier']:>4.1f} {(r['operator_count'] or 0):>4} {flag}"
        )
    bad = [r for r in rows if not r["eligible"]]
    if bad:
        lines.append("-" * 96)
        for r in bad:
            lines.append(f"❌ {r['alpha_id']}: " + "; ".join(r["blockers"]))
    if prod:
        lines.append("-" * 96)
        for aid, v in prod.items():
            if v is None:
                lines.append(f"PROD {aid}: 回算未就绪（先重跑，不要拿提交去试）")
            else:
                mark = "PASS" if v < PROD_LIMIT else "FAIL"
                lines.append(f"PROD {aid}: {v:.4f} / {PROD_LIMIT}  {mark}")
    if picks:
        win = picks[0]
        lines.append("=" * 96)
        lines.append(
            f">>> 推荐提交: {win['alpha_id']}   QF {win['qf']:.2f} / F {win['fitness']:.2f} / "
            f"x{win['multiplier']:.1f} / DD {_pct(win['drawdown'])} / Margin {_bps(win['margin'])}"
        )
        if len(picks) > 1:
            rest = " → ".join(p["alpha_id"] for p in picks[1:])
            lines.append(f"    若第一条 PROD 不过，按序顺延: {rest}")
        lines.append(f"    下一步: python scripts/submit_one.py {win['alpha_id']} --do-submit")
    elif rows:
        lines.append("=" * 96)
        lines.append(">>> 池内没有任何一条通过入池资格（7.1）⇒ 当天不提交，继续挖（7.4）")
    return "\n".join(lines)


# ---------------------------------------------------------------- 输入
def ids_from_json(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("results") or data.get("records") or []
    out: list[str] = []
    for rec in data:
        if not isinstance(rec, dict):
            continue
        aid = rec.get("alpha_id") or rec.get("id")
        if not aid:
            continue
        m = rec.get("metrics") or rec.get("is") or {}
        # 只要 FULL 且过了最低线的，避免把上千条历史结果全拉出来
        if (m.get("fitness") or 0) < QUALITY_FITNESS_MIN:
            continue
        out.append(aid)
    return list(dict.fromkeys(out))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("alpha_ids", nargs="*")
    ap.add_argument("--from-json", type=Path, help="批次结果文件（自动只取 F≥2.0 的条目）")
    ap.add_argument("--top", type=int, default=5, help="PROD 预筛条数（默认 5）")
    ap.add_argument("--prod", action="store_true", help="按排序读 PROD 真值并给出最终提交对象")
    ap.add_argument("--skip-duration", action="store_true", help="跳过字段年龄核查")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    ids = list(dict.fromkeys(args.alpha_ids))
    if args.from_json:
        ids += ids_from_json(args.from_json)
        ids = list(dict.fromkeys(ids))
    if not ids:
        print("!! 没有候选。传 alpha_id 或 --from-json <批次结果>")
        return 2

    brain = BrainSession(credential_file=str(SKILL_DIR / "credential.txt"))
    brain.authenticate()

    cache = load_prod_cache()
    rows: list[dict] = []
    for aid in ids:
        try:
            rows.append(evaluate(brain, aid, check_duration=not args.skip_duration, prod_cache=cache))
        except Exception as exc:
            rows.append({"alpha_id": aid, "eligible": False, "qf": 0, "multiplier": 1.0,
                         "blockers": [f"读取失败：{exc}"], "fitness": None, "sharpe": None,
                         "turnover": None, "returns": None, "drawdown": None, "margin": None,
                         "operator_count": None, "min_age_days": None, "crowding": None,
                         "name": None, "status": None, "region": None, "universe": None,
                         "delay": None, "themes": {}, "expression": None})

    rows.sort(key=sort_key)
    eligible = [r for r in rows if r["eligible"]]

    prod: dict[str, float | None] = {a: v for a, v in cache.items() if a in set(ids)}
    picks = eligible
    if args.prod:
        probe = eligible[: max(1, args.top)]
        for r in probe:
            cached = cache.get(r["alpha_id"])
            v = cached if cached is not None else read_prod(brain, r["alpha_id"])
            prod[r["alpha_id"]] = v
            # 只落盘 FAIL（PASS 会随时间失效，见 load_prod_cache 注释）
            if v is not None and cached is None and v >= PROD_LIMIT:
                cache[r["alpha_id"]] = v
                save_prod_cache(cache)
            if v is not None and v < PROD_LIMIT:
                break
        passable = [r for r in eligible
                    if prod.get(r["alpha_id"]) is not None and prod[r["alpha_id"]] < PROD_LIMIT]
        picks = passable

    if args.json:
        print(json.dumps({
            "ranking": rows,
            "recommended": picks[0]["alpha_id"] if picks else None,
            "order": [p["alpha_id"] for p in picks],
            "prod": prod,
            "eligible_count": len(eligible),
        }, ensure_ascii=False, indent=2))
    else:
        print(render(rows, prod=prod, picks=picks))

    return 0 if picks else 1


if __name__ == "__main__":
    raise SystemExit(main())
