#!/usr/bin/env python3
"""提交前复核 + 提交 + 轮询确认（不写入任何新仿真，零仿真额度消耗）。

用法：
    python scripts/submit_one.py <alpha_id>                       # 只复核，不提交
    python scripts/submit_one.py <alpha_id> --do-submit           # 复核通过后提交并轮询

每日提交配额（SKILL.md 硬性声明 ③）：
  - **每个 BRAIN 自然日（America/New_York）最多 1 条，无任何自动解锁条件。**
    （旧版「候选池 ≥10 可多交」与硬性声明 ③ 冲突，2026-12-13 删除；
      同日多条必须用户当轮显式要求，走 submit_alpha.py --force-daily-limit）

复核内容包括（质量优先，见硬性声明 ⑦）：
  1. 当日提交配额（按 `dateSubmitted` 的 EST 日期计数，BRAIN 日界 = 北京时间 13:00）
  2. status 必须是 UNSUBMITTED（避免重复提交）
  3. gate_report 全部通过 —— 含**质量闸门**：Fitness ≥ 2.0、Margin ≥ 10‱、
     Drawdown ≤ Returns（平台 Fitness 1.0 只是"允许交"，低质量会拉低 Value Factor）
  4. 打印 SELF/PROD/POWER_POOL 相关性的当前值（提交前通常为 PENDING）

提交前应先跑 `scripts/pick_best.py` 证明「这条是当期 QF 最优」。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wq_api import BrainSession, submit_verified  # noqa: E402

# BRAIN 的日界是 EST（dateSubmitted 带 -05:00）；用本地时区换算会把窗口算错。
ET = ZoneInfo("America/New_York")
DAILY_LIMIT = 1        # 每天最多提交 1 条，无自动例外
SKILL_DIR = Path(__file__).resolve().parent.parent
PROD_CACHE = SKILL_DIR / ".prod_corr_cache.json"
PROD_LIMIT = 0.7


def today_submitted_count(brain: BrainSession) -> int | None:
    """统计今天（ET 日期）已提交的 alpha 条数；端点不可用时返回 None。

    账户 alpha 总数已过千，`/users/self/alphas` 不带 order 会 400
    （Cannot display more than the first 1,000 alphas），因此按 dateSubmitted 倒序取前 50 条。
    """
    today = datetime.now(ET).strftime("%Y-%m-%d")
    try:
        rows = brain.request(
            "GET", "/users/self/alphas", params={"limit": 50, "order": "-dateSubmitted"}
        ).json().get("results", [])
    except Exception as exc:  # 集合端点可能 405/400（SKILL §7.7.2 坑三）
        print(f"!! 无法枚举 alpha（{exc}），无法统计当日配额")
        return None
    n = 0
    for a in rows:
        ds = a.get("dateSubmitted")
        if not ds:
            continue
        if ds[:10] == today:      # 直接比对 EST 日期串，禁止本地时区换算
            n += 1
        elif ds[:10] < today:
            break                 # 已按时间倒序，遇到更早的日期即结束
    return n


def check_daily_quota(brain: BrainSession) -> bool:
    """当日配额校验（ET 日界）。返回 True 表示允许提交。"""
    used = today_submitted_count(brain)
    print(f"quota      : 今日({datetime.now(ET):%Y-%m-%d} ET) 已提交={used} / 上限={DAILY_LIMIT}")
    if used is None:
        print("!! 当日已提交条数无法确认 → 默认拒绝提交（保守中止）")
        return False
    if used < DAILY_LIMIT:
        return True
    print(f"!! 今日已达 {DAILY_LIMIT} 条上限（无「候选池够大」的例外，见硬性声明 ③），拒绝提交")
    return False


def review(brain: BrainSession, alpha_id: str, quality: bool = True) -> tuple[bool, dict]:
    alpha = brain.alpha(alpha_id)
    st = alpha.get("status")
    print(f"alpha      : {alpha_id}")
    print(f"status     : {st}")
    print(f"dateSubm   : {alpha.get('dateSubmitted')}")
    s = alpha.get("settings") or {}
    print(f"settings   : region={s.get('region')} universe={s.get('universe')} "
          f"delay={s.get('delay')} decay={s.get('decay')} "
          f"neutral={s.get('neutralization')} trunc={s.get('truncation')}")
    print(f"expression :")
    for line in (alpha.get("regular") or {}).get("code", "").splitlines():
        print("    " + line)

    is_ = alpha.get("is") or {}
    print(f"metrics    : sharpe={is_.get('sharpe')} fitness={is_.get('fitness')} "
          f"returns={is_.get('returns')} turnover={is_.get('turnover')} "
          f"drawdown={is_.get('drawdown')} margin={is_.get('margin')}")

    ok, msgs = brain.gate_report(alpha, quality=quality)
    print(f"gate       : {'PASS' if ok else 'FAIL'}")
    for m in msgs:
        print(f"    - {m}")

    print("checks     :")
    for name, c in sorted(brain.checks(alpha).items()):
        print(f"    {name:<26} {c.get('result'):<8} value={c.get('value')} limit={c.get('limit')}")

    print(f"corr       : self={brain.self_correlation(alpha)} "
          f"prod={brain.prod_correlation(alpha)} "
          f"powerpool={(is_.get('powerPoolCorrelation'))}")

    if st != "UNSUBMITTED":
        ok = False
        print(f"!! status={st}，不是 UNSUBMITTED，拒绝提交")
    return ok, alpha


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("alpha_id")
    ap.add_argument("--do-submit", action="store_true", help="复核通过后真正提交")
    ap.add_argument("--max-posts", type=int, default=100, help="反复 POST submit 的上限（FAIL 约 1-3 次出判定，PASS 要 40-80 次转 ACTIVE）")
    ap.add_argument("--max-wait", type=float, default=300.0, help="等待判定书的总秒数")
    ap.add_argument("--pool-size", type=int, default=0,
                    help="【已废弃，忽略】旧版「候选池≥10 解锁每日限制」与硬性声明 ③ 冲突，"
                         "同日多条请用 submit_alpha.py --force-daily-limit（需用户当轮授权）")
    ap.add_argument("--no-quality", action="store_true",
                    help="跳过 Fitness≥2.0 质量线（仅限 TO<5%% 的低换手族："
                         "F=S×sqrt(Ret/max(TO,0.125)) 结构性达不到 2.0）；"
                         "使用时须用户当轮显式同意，并在 ledger 记录理由")
    args = ap.parse_args()
    if args.pool_size:
        print("!! --pool-size 已废弃并被忽略：每日 1 条是硬上限（硬性声明 ③）")

    brain = BrainSession(credential_file=str(Path(__file__).resolve().parent.parent / "credential.txt"))
    brain.authenticate()
    print(f"认证成功：consultant={brain.is_consultant}\n", flush=True)
    ok, _ = review(brain, args.alpha_id, quality=not args.no_quality)
    if not ok:
        print("\n>>> 复核未通过，未提交。")
        return 1
    if not args.do_submit:
        print("\n>>> 复核通过。加 --do-submit 才会真正提交。")
        return 0
    if not check_daily_quota(brain):
        print("\n>>> 当日配额不足，未提交（见 SKILL.md「提交需要显式授权，且每天最多 1 条」）。")
        return 2

    print("\n>>> 提交中 ...")
    outcome = submit_verified(
        brain, args.alpha_id, max_posts=args.max_posts, max_wait=args.max_wait, verbose=True
    )
    print(f">>> 结果: {outcome}")

    alpha = brain.alpha(args.alpha_id)
    print("\n--- 提交后状态 ---")
    print(f"status     : {alpha.get('status')}")
    print(f"dateSubm   : {alpha.get('dateSubmitted')}")
    is_ = alpha.get("is") or {}
    print(f"corr       : self={brain.self_correlation(alpha)} prod={brain.prod_correlation(alpha)}")
    prod_value = None
    for name, c in sorted(brain.checks(alpha).items()):
        if c.get("result") in ("FAIL", "ERROR"):
            print(f"    FAIL {name}: value={c.get('value')} limit={c.get('limit')}")
            if name == "PROD_CORRELATION" and isinstance(c.get("value"), (int, float)):
                prod_value = float(c["value"])
    # 被 PROD 拦下的真值必须留档：下次 pick_best 直接判定为不可交，不再浪费一次尝试
    if prod_value is not None:
        try:
            cache = json.loads(PROD_CACHE.read_text(encoding="utf-8")) if PROD_CACHE.exists() else {}
            cache[args.alpha_id] = prod_value
            PROD_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"    （已记入 PROD 缓存: {args.alpha_id} → {prod_value:.4f}）")
        except Exception as exc:
            print(f"    !! PROD 缓存写入失败：{exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
