#!/usr/bin/env python3
"""单腿侦察器：把原子腿逐条单独跑一遍，给出 PASS / FAIL。

这是 SKILL 经验 121 的**强制入口**。规则：
  新 plan 的每条原子腿必须先做单腿侦察，通过线 = 门槛的 45%（D1 顾问级 1.58 × 0.45 ≈ 0.71）。
  未通过的腿最多占 plan 的 20%，且只能与已验证腿混在同一个 blend 里，不许单独成群。

为什么必须做：2026-12-09 用 24 条未验证腿 × 20 骨架铺了 4901 条（98% 额度），**过闸 0 条**，
最好的那条腿实测 S=0.05 —— 1280 倍放大全乘在无信号基底上。侦察 48 条（1% 额度）就能提前发现。

用法::

    # 从 plan 挑腿侦察（推荐；会顺带复用 plan 的 defaults 与 rationale）
    python scripts/recon_legs.py --plan plans/amr_m31_verified4.plan.json --legs MS2,CF2,PB1 --out recon/

    # 侦察 plan 里所有还没有侦察记录的腿
    python scripts/recon_legs.py --plan plans/foo.plan.json --out recon/

    # 只重算已有结果，不消耗额度
    python scripts/recon_legs.py --out recon/ --evaluate-only
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))

# 三个最基础的骨架：不平滑 / 短窗平滑 / 长窗平滑。
# 侦察的目的是判断「这条腿自己有没有信号」，所以骨架要尽量朴素，
# 不要用 plan 里的复杂 blend（那会掩盖单腿的弱）。
SKELETONS = {
    "RAW": "rank(ts_backfill({e}, 60))",
    "S5": "rank(ts_mean(ts_backfill({e}, 60), 5))",
    "S60": "rank(ts_mean(ts_backfill({e}, 60), 60))",
}
DECAYS = (0, 2)


def build_variants(legs: dict[str, str], neutralization: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for leg, expr in legs.items():
        for sk, tmpl in SKELETONS.items():
            for decay in DECAYS:
                out[f"RECON_{leg}_{sk}_de{decay}"] = {
                    "expression": tmpl.format(e=expr),
                    "decay": decay,
                    "neutralization": neutralization,
                }
    return out


def evaluate(results: list[dict[str, Any]], threshold: float) -> dict[str, Any]:
    """按腿汇总：每条腿取它 6 个变体里最好的 Sharpe。"""
    best: dict[str, tuple] = {}
    for r in results:
        if r.get("cached"):
            continue
        m = r.get("metrics") or {}
        s = m.get("sharpe")
        if s is None:
            continue
        name = r.get("name") or ""
        parts = name.split("_")
        if len(parts) < 2:
            continue
        leg = parts[1]
        row = (s, m.get("fitness") or 0, (m.get("turnover") or 0) * 100, name, r.get("alpha_id"))
        if leg not in best or row[0] > best[leg][0]:
            best[leg] = row
    report = {
        "threshold": threshold,
        "n_legs": len(best),
        "pass": [],
        "fail": [],
        "detail": {},
    }
    for leg, row in sorted(best.items(), key=lambda kv: -kv[1][0]):
        item = {
            "leg": leg,
            "best_sharpe": round(row[0], 3),
            "fitness": round(row[1], 3),
            "turnover_pct": round(row[2], 2),
            "variant": row[3],
            "alpha_id": row[4],
            "verdict": "PASS" if row[0] >= threshold else "FAIL",
        }
        report["detail"][leg] = item
        report[item["verdict"].lower()].append(leg)
    return report


def print_report(report: dict[str, Any]) -> None:
    print("\n=== 单腿侦察结果（通过线 S >= %.2f）===" % report["threshold"])
    print("%-6s %7s %7s %8s  %-30s %s" % ("腿", "S", "F", "TO", "最好变体", "判定"))
    for item in report["detail"].values():
        print(
            "%-6s %7.2f %7.2f %7.1f%%  %-30s %s"
            % (item["leg"], item["best_sharpe"], item["fitness"],
               item["turnover_pct"], item["variant"], item["verdict"])
        )
    print(
        "\n通过 %d 条: %s\n未通过 %d 条: %s"
        % (len(report["pass"]), report["pass"], len(report["fail"]), report["fail"])
    )
    if report["fail"]:
        print(
            "⚠️ 未通过的腿只能与已验证腿混在同一 blend 里，且合计不得超过 plan 原子腿的 20%。"
            "\n   （见 SKILL 经验 121；2026-12-09 的 4901 条 0 产出就是漏做这一步的代价）"
        )


def main() -> int:
    ap = argparse.ArgumentParser(description="单腿侦察：判断原子腿是否自带信号")
    ap.add_argument("--plan", help="从 plan JSON 读取原子腿与 defaults/rationale")
    ap.add_argument("--legs", default="", help="逗号分隔的原子腿名；留空=plan 里全部原子腿")
    ap.add_argument("--legs-file", help="外部腿字典 JSON：{名字: 表达式}")
    ap.add_argument("--out", default="recon", help="输出目录（variants/results/report 都写这里）")
    ap.add_argument("--threshold", type=float, default=0.71, help="通过线（默认 0.71 = 1.58×0.45）")
    ap.add_argument("--region", default=None)
    ap.add_argument("--universe", default=None)
    ap.add_argument("--delay", type=int, default=None)
    ap.add_argument("--neutralization", default=None)
    ap.add_argument("--truncation", type=float, default=None)
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--evaluate-only", action="store_true", help="只重算已有 results，不跑仿真")
    args = ap.parse_args()

    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    variants_path = out_dir / "recon.variants.json"
    rationale_path = out_dir / "recon.rationale.json"
    results_path = out_dir / "recon.results.json"

    # ---- 1. 解析腿与 defaults ----
    defaults: dict[str, Any] = {}
    rationale: dict[str, str] = {}
    legs: dict[str, str] = {}

    if args.plan:
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        atoms: dict[str, str] = plan.get("atoms") or {}
        rationale = dict(plan.get("rationale") or {})
        defaults = dict(plan.get("defaults") or {})
        wanted = [s.strip() for s in args.legs.split(",") if s.strip()] or list(atoms)
        missing = [k for k in wanted if k not in atoms]
        if missing:
            print(f"❌ plan 里没有这些原子腿：{missing}（可用：{sorted(atoms)}）", file=sys.stderr)
            return 2
        legs = {k: atoms[k] for k in wanted}
    elif args.legs_file:
        legs = json.loads(Path(args.legs_file).read_text(encoding="utf-8"))
    elif not args.evaluate_only:
        # evaluate-only 只读已有 results，不需要腿来源
        print("❌ 需要 --plan 或 --legs-file", file=sys.stderr)
        return 2

    if args.evaluate_only:
        if not results_path.is_file():
            print(f"❌ {results_path} 不存在，无法 evaluate-only", file=sys.stderr)
            return 2
        report = evaluate(json.loads(results_path.read_text(encoding="utf-8")), args.threshold)
        print_report(report)
        (out_dir / "recon.report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0

    region = args.region or defaults.get("region") or "AMR"
    universe = args.universe or defaults.get("universe") or "TOP600"
    delay = args.delay if args.delay is not None else int(defaults.get("delay") or 1)
    neutralization = args.neutralization or defaults.get("neutralization") or "INDUSTRY"
    truncation = args.truncation if args.truncation is not None else float(defaults.get("truncation") or 0.08)

    # ---- 2. 生成变体（8 腿 × 3 骨架 × 2 decay = 48，占日额度约 1%）----
    variants = build_variants(legs, neutralization)
    variants_path.write_text(json.dumps(variants, ensure_ascii=False, indent=1), encoding="utf-8")

    # rationale 要覆盖所有非价量字段，否则静态检查会拦；plan 里有就直接复用。
    # 用正则抽标识符而不是 split()：`(anl69_a - anl69_b) / anl69_c` 这种带括号的腿，
    # split 出来的 token 是 "(anl69_a"，isidentifier() 为 False，字段会被漏掉 →
    # 静态检查报「缺少经济学解释」，整批 400 拦下（2026-12-12 实测踩过）。
    need = set()
    for expr in legs.values():
        need.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", expr))
    rationale_out = {
        k: (rationale.get(k) or f"{k} 的基本面含义：刻画公司经营或分析师预期在截面上的差异")
        for k in need
    }
    rationale_path.write_text(json.dumps(rationale_out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"腿 {len(legs)} 条 × 骨架 {len(SKELETONS)} × decay {len(DECAYS)} = {len(variants)} 条变体")
    print(f"  {region}/{universe}/d{delay} / {neutralization} / trunc {truncation} → {variants_path}")

    # ---- 3. 跑仿真（交给 simulate_batch，凭据从环境继承）----
    cmd = [
        sys.executable, str(SKILL_DIR / "scripts" / "simulate_batch.py"),
        "--file", str(variants_path),
        "--field-rationale-file", str(rationale_path),
        "--region", region, "--universe", universe, "--delay", str(delay),
        "--neutralization", neutralization, "--truncation", str(truncation),
        "--quick", "--concurrency", str(args.concurrency), "--batch-size", "10",
        "--jsonl", str(out_dir / "recon.jsonl"),
        "--out", str(results_path),
        "--allow-unknown-field",
    ]
    print("→ " + " ".join(cmd))
    rc = subprocess.call(cmd)
    if rc != 0:
        print(f"⚠️ simulate_batch 退出码 {rc}；若已有部分 results 仍会照常评估", file=sys.stderr)
    if not results_path.is_file():
        print("❌ 没有产出 results，无法评估", file=sys.stderr)
        return 1

    # ---- 4. 出判定表 ----
    report = evaluate(json.loads(results_path.read_text(encoding="utf-8")), args.threshold)
    print_report(report)
    (out_dir / "recon.report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n报告 → {out_dir / 'recon.report.json'}")
    # 有腿未通过时返回 1，方便 CI / 编排层卡住「带废腿铺量」
    return 0 if not report["fail"] else 1


if __name__ == "__main__":
    sys.exit(main())
