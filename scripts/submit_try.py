#!/usr/bin/env python3
"""依次试提交一串 alpha，拿到判定即停（供探测 `PROD_CORRELATION` 用）。

为什么需要它：`PROD_CORRELATION` 只能由平台的 403 判定书返回，本地无法预估
（见 SKILL.md 经验 129）。被 403 拦下**不消耗每日 1 条额度**（alpha 仍是
`UNSUBMITTED`），因此「造 5–10 条结构不同的候选、逐条试提交、读到 PROD 值就换下一条」
是合法且低成本的做法。命中 `ACTIVE` 立即停止，避免当天超额提交。

用法：
    python scripts/submit_try.py <alpha_id> [<alpha_id> ...]
    python scripts/submit_try.py --from-json results.json --min-sharpe 1.58

输出：每条一行 `id  S=.. F=.. -> ACTIVE | submit_blocked(PROD_CORRELATION=..)`，
      汇总写到 `--out`（默认 <cwd>/submit_try.json）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wq_api import BrainSession, submit_verified  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent


def ids_from_results(path: Path, min_sharpe: float, require_no_fail: bool) -> list[str]:
    """从 simulate_batch 的结果 JSON 里挑出「平台线可能通过」的候选 id。"""
    rows = json.loads(path.read_text(encoding="utf-8"))
    out: list[str] = []
    for r in rows:
        aid = r.get("alpha_id")
        if not aid:
            continue
        m = r.get("metrics") or {}
        if (m.get("sharpe") or 0) < min_sharpe:
            continue
        if require_no_fail:
            checks = m.get("checks") or []
            if any(c.get("result") in ("FAIL", "ERROR") for c in checks):
                continue
        out.append(aid)
    # 按 Sharpe 降序试，命中概率更高的先走
    out.sort(key=lambda a: -next((r["metrics"]["sharpe"] for r in rows
                                  if r.get("alpha_id") == a and r.get("metrics")), 0))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="依次试提交，命中 ACTIVE 即停")
    ap.add_argument("alpha_ids", nargs="*")
    ap.add_argument("--from-json", help="simulate_batch 结果 JSON（自动挑候选）")
    ap.add_argument("--min-sharpe", type=float, default=1.58)
    ap.add_argument("--allow-fail-checks", action="store_true",
                    help="不排除 checks 有 FAIL 的候选（默认排除，省 POST）")
    ap.add_argument("--max-posts", type=int, default=90)
    ap.add_argument("--max-wait", type=float, default=180.0)
    ap.add_argument("--out", default="submit_try.json")
    args = ap.parse_args()

    ids = list(args.alpha_ids)
    if args.from_json:
        ids += ids_from_results(Path(args.from_json), args.min_sharpe,
                               require_no_fail=not args.allow_fail_checks)
    if not ids:
        ap.error("需要 alpha_id 或 --from-json")

    brain = BrainSession(credential_file=str(SKILL_DIR / "credential.txt"))
    brain.authenticate()
    print(f"consultant={brain.is_consultant} 待试 {len(ids)} 条", flush=True)

    results: dict[str, str] = {}
    for aid in ids:
        a = brain.alpha(aid)
        if a.get("status") != "UNSUBMITTED":
            print(f"{aid}: status={a.get('status')}，跳过", flush=True)
            results[aid] = str(a.get("status"))
            continue
        is_ = a.get("is") or {}
        print(f"\n=== {aid}  S={is_.get('sharpe')} F={is_.get('fitness')} "
              f"TO={is_.get('turnover')} ===", flush=True)
        out = submit_verified(brain, aid, max_posts=args.max_posts,
                              max_wait=args.max_wait, verbose=False)
        print(f"  -> {out}", flush=True)
        results[aid] = out
        if out == "ACTIVE":
            print(">>> 提交成功，停止（每日提交额度已用掉 1 条）。")
            break

    print("\n汇总:", json.dumps(results, ensure_ascii=False, indent=1))
    Path(args.out).write_text(json.dumps(results, ensure_ascii=False, indent=1),
                             encoding="utf-8")
    return 0 if "ACTIVE" in results.values() else 1


if __name__ == "__main__":
    raise SystemExit(main())
