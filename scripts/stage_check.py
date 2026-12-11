#!/usr/bin/env python3
"""阶数检查器：判一二三阶、拦跨阶污染、控算子复杂度。

为什么需要它（three 个真实坑，都能在烧额度前拦掉）：

1. **跨阶污染**：三阶结果被二阶 factory 重套一层 group，或二阶结果被再次 ts，
   表达式越滚越长，指标却不变——纯浪费额度。
2. **复杂度失控**：一阶堆 5–6 个算子，robust / prod corr 都难看。
   （论坛实测：把条件挪到三阶、平滑挪到二阶后指标才回来）
3. **层次放错**：条件逻辑写进一阶、平滑写进三阶，导致失败原因无法归因。

分阶口径（社区共识，见 SKILL.md §13）：

    零阶  预处理   ts_backfill / winsorize / vec_* / 基础代数
    一阶  时序     ts_rank / ts_delta / ts_mean / ts_zscore / ...
    二阶  截面     group_rank / group_neutralize / group_zscore / group_scale
    三阶  门控     trade_when
    四阶  组合     hump / vector_neut / regression_neut / ts_target_tvr ...

用法（CLI）：
    python stage_check.py "<expr>"
    python stage_check.py "<expr>" --json
    python stage_check.py --file variants.json          # 逐条检查
    python stage_check.py "<expr>" --quiet              # 只输出结论行

也可当库用：from stage_check import analyze, find_pollution
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from static_check import _find_matching_paren, _split_args  # noqa: E402

# ---------------------------------------------------------------------------
# 算子分阶表
# ---------------------------------------------------------------------------

# 零阶：预处理与基础变换。重复出现不视为"层叠"
STAGE0_PREP = {
    "ts_backfill", "group_backfill", "winsorize", "pasteurize", "densify",
    "vec_avg", "vec_sum", "vec_min", "vec_max", "vec_count", "vec_stddev",
    "vec_range",
}
STAGE0_BASIC = {
    "log", "sqrt", "abs", "sign", "inverse", "reverse", "s_log_1p", "log_diff",
    "fraction", "normalize", "scale", "scale_down", "add", "subtract",
    "multiply", "divide", "max", "min", "power", "if_else",
    # 截面代数（全市场，不带分组）：同一阶的归一化，与 group_* 分属不同层
    "rank", "zscore", "quantile", "signed_power",
}
STAGE0 = STAGE0_PREP | STAGE0_BASIC

# 一阶：时序变换
STAGE1 = {
    "ts_rank", "ts_delta", "ts_mean", "ts_zscore", "ts_sum", "ts_product",
    "ts_std_dev", "ts_ir", "ts_arg_min", "ts_arg_max", "ts_min_diff",
    "ts_max_diff", "ts_returns", "ts_scale", "ts_skewness", "ts_kurtosis",
    "ts_quantile", "ts_corr", "ts_covariance", "ts_decay_linear",
    "ts_decay_exp_window", "ts_min", "ts_max", "ts_median", "ts_count_nans",
    "ts_delay", "ts_step", "ts_av_diff", "ts_regression", "ts_moment",
    "ts_entropy", "ts_percentage", "ts_min_max_cps", "ts_min_max_diff",
    "ts_theilsen", "ts_triple_corr", "ts_weighted_delay", "days_from_last_change",
    "last_diff_value",
}

# 二阶：截面分组
STAGE2 = {
    "group_rank", "group_neutralize", "group_zscore", "group_scale",
    "group_normalize", "group_mean", "group_median", "group_sum",
    "group_max", "group_min", "group_std_dev", "group_count",
    # bucket 是**截面离散化**（常作 group_* 的分组标签），不是组合算子。
    # 放在四阶会误报「层次倒置」，因为它几乎总是出现在 group_neutralize 的第二个参数里。
    "bucket",
}

# 三阶：条件交易（门控）
STAGE3 = {"trade_when"}

# 四阶：组合 / 风险调整
STAGE4 = {
    "hump", "hump_decay", "vector_neut", "vector_proj", "regression_neut",
    "ts_target_tvr", "ts_target_tvr_decay", "ts_target_tvr_hump",
    "clamp", "keep", "filter",
}

STAGE_NAMES = {0: "零阶/预处理", 1: "一阶/时序", 2: "二阶/截面", 3: "三阶/门控", 4: "四阶/组合"}

# 复杂度权重（借鉴论坛做法：按算子族给权重，总和超阈值即判过拟合风险）
COMPLEXITY_WEIGHT = {
    0: 1.0,   # 预处理/代数：便宜
    1: 1.5,   # 时序：需历史窗口
    2: 1.5,   # 分组：需截面
    3: 2.0,   # 门控：改变交易时点，影响最大
    4: 2.0,   # 组合/风险调整
}
# ts_rank / ts_zscore / ts_ir 等"带估计"的时序算子再加 0.5
EXPENSIVE_TS = {"ts_rank", "ts_zscore", "ts_ir", "ts_regression", "ts_theilsen",
                "ts_entropy", "ts_kurtosis", "ts_skewness", "ts_std_dev"}

DEFAULT_MAX_COMPLEXITY = 8.0
DEFAULT_MAX_SAME_OP = 2

# 算子预算（2026-12-11 定案，见 SKILL 硬性声明 ⑥）：
# 分箱实测（账户前 1000 条）：过 IS 门槛率在平台 operatorCount 31–40 最高（69%），
# 41+ 崩到 6%（TO 中位 12.6% → 26.7%），≤15 只有 6~9%（装不下结构）。
# 本地算子数（只数阶内算子）与平台数的实测对应：
#   本地 13 → 平台 24 ｜ 本地 19 → 31.5 ｜ 本地 20 → 32 ｜ 本地 21–22 → 45~46（含 36 的好例子）
# ⇒ 目标区间本地 16–20；硬顶 22；超过 19 先做「删算子不掉分」测试。
DEFAULT_MAX_OPS = 22
DEFAULT_OP_SOFT = 19

# 分组字段白名单（不计入算子复杂度，也不当作信号层）
GROUP_KEYS = {
    "market", "sector", "industry", "subindustry", "country", "currency",
    "exchange", "split", "adjfactor", "cap", "custom_group",
}

# VECTOR 类字段前缀（需要先 vec_* 聚合）
# 注意：anl* 不能整前缀一刀切。EUR 快照实测 anl* 中 MATRIX 3685 / VECTOR 1023，
# 且 VECTOR 几乎全是 *_past_det_* 明细字段（analyst ID / 时间戳 / 标志位）。
# analyst10/15 的修正类信号字段（pred_surps / innovation_score / revise_*）全是 MATRIX，
# 用 ts_mean / ts_delta 直接包裹完全合法（2026-11-23 三批 20 条仿真已验证）。
VECTOR_PREFIXES = ("nws", "oth", "rsk", "brk", "anl", "mdl", "scl", "soc", "sen")

# 这些前缀里，只有带明细标记的子串才是 VECTOR；其余当作 MATRIX
MIXED_TYPE_PREFIXES = ("anl", "mdl")
VECTOR_DETAIL_MARKERS = ("_past_det_", "_det_", "_attendance", "_count_event")

FUNC_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")


def stage_of(op: str) -> int | None:
    """返回算子所属阶数；未知算子返回 None。"""
    if op in STAGE3:
        return 3
    if op in STAGE2:
        return 2
    if op in STAGE1:
        return 1
    if op in STAGE4:
        return 4
    if op in STAGE0:
        return 0
    return None


def iter_calls(expr: str):
    """遍历表达式中的所有函数调用，产出 (op, args)。"""
    for m in FUNC_RE.finditer(expr or ""):
        op = m.group(1)
        open_idx = m.end() - 1
        close_idx = _find_matching_paren(expr, open_idx)
        if close_idx < 0:
            continue
        yield op, _split_args(expr[open_idx + 1:close_idx])


def collect_ops(expr: str) -> list[tuple[int, str]]:
    """按出现次数收集所有算子（含重复），返回 [(阶数, 算子名)]。"""
    out: list[tuple[int, str]] = []
    for op, _ in iter_calls(expr):
        s = stage_of(op)
        if s is not None:
            out.append((s, op))
    return out


# 本地算子数 → 平台 operatorCount 的实测对应区间（不是精确公式，结构不同会浮动）
_PLATFORM_BANDS = [
    (0, 8, "≤15", "太瘦"),
    (9, 13, "16~25", "可用"),
    (14, 18, "27~30", "可用"),
    (19, 20, "31~34", "黄金区间"),
    (21, 22, "36~51", "顶格（仅已验证族）"),
    (23, 999, "45+", "禁"),
]


def platform_ops_band(n_local: int) -> str:
    """本地算子数 → 平台 `operatorCount` 的实测区间描述（不是精确公式）。"""
    for lo, hi, label, _ in _PLATFORM_BANDS:
        if lo <= n_local <= hi:
            return label
    return "?"


def platform_ops(n_local: int) -> float:
    """粗略点估计（仅为排序方便）：实测中位比值约 ×1.9。"""
    return 1.9 * n_local


def analyze(expr: str, *, max_complexity: float = DEFAULT_MAX_COMPLEXITY,
            max_same_op: int = DEFAULT_MAX_SAME_OP,
            max_ops: int = DEFAULT_MAX_OPS,
            op_soft: int = DEFAULT_OP_SOFT) -> dict[str, Any]:
    """分析一条表达式的阶结构，返回诊断结果。

    返回字段：
        stage        : 最高阶数（0–4）。0 表示只有预处理/代数，即"裸字段"
        layers       : 各阶出现的算子清单
        complexity   : 算子复杂度总分
        n_ops        : 算子总数（本地口径，只数阶内算子）
        platform_ops : 按实测拟合换算的平台 `operatorCount` 估计
        errors       : 硬错误（污染、复杂度超限、算子超预算）
        warnings     : 软提示（层次缺失、向量未聚合、算子偏多）
        verdict      : "OK" / "WARN" / "FAIL"
    """
    expr = (expr or "").strip()
    ops = collect_ops(expr)
    n_ops = len(ops)

    layers: dict[int, list[str]] = {}
    counts: dict[str, int] = {}
    complexity = 0.0
    for stage, op in ops:
        layers.setdefault(stage, []).append(op)
        counts[op] = counts.get(op, 0) + 1
        w = COMPLEXITY_WEIGHT[stage]
        if op in EXPENSIVE_TS:
            w += 0.5
        complexity += w

    errors: list[str] = []
    warnings: list[str] = []

    # ---- 1. 跨阶污染 ----
    errors.extend(find_pollution(expr, layers))

    # ---- 2. 复杂度预算 ----
    if complexity > max_complexity:
        errors.append(
            f"算子复杂度 {complexity:.1f} 超过上限 {max_complexity:.1f}（过拟合风险）。"
            f"按阶拆解：{_fmt_layers(layers)}。请删掉不带来增量的层。"
        )

    # ---- 2b. 算子总量预算（硬性声明 ⑥）----
    band = platform_ops_band(n_ops)
    if n_ops > max_ops:
        errors.append(
            f"算子数 {n_ops} 超过预算 {max_ops}（本地 {n_ops} ⇒ 平台约 {band} 个；"
            f"平台超过 40 后过线率从 69% 崩到 6%，且 TO 会翻倍）。"
            f"先删再跑：见 SKILL 硬性声明 ⑥ 减法清单。"
        )
    elif n_ops > op_soft:
        warnings.append(
            f"算子数 {n_ops}（平台约 {band}）已到顶格区，目标区间是本地 16–20。"
            f"加腿前先做「删算子不掉分」测试。"
        )

    # ---- 3. 同算子重复 ----
    for op, n in sorted(counts.items()):
        if n > max_same_op:
            errors.append(
                f"算子 {op} 出现 {n} 次（上限 {max_same_op}），疑似无意义嵌套（如 zscore(zscore(x))）。"
            )

    # ---- 4. 层次分工提示 ----
    stage_max = max(layers) if layers else 0
    if stage_max == 0 and expr:
        warnings.append("裸字段/仅预处理（零阶）。建议先看它有没有 PnL 形状，再决定是否进一阶。")
    if 3 in layers and 2 not in layers:
        warnings.append("有三阶门控但缺二阶截面层。门控前通常应先做截面分组，否则暴露未清理。")
    if 2 in layers and 1 not in layers and 0 not in layers:
        warnings.append("只有二阶分组、没有一阶时序。确认这是有意的（forum 案例：跳过一阶直接二阶是可行的，但要有理由）。")
    if 4 in layers and 3 not in layers:
        warnings.append("有四阶组合/风险调整但无三阶门控。四阶建议只用于顶级候选。")

    # ---- 5. VECTOR 字段是否已聚合 ----
    warnings.extend(check_vector_aggregation(expr))

    verdict = "FAIL" if errors else ("WARN" if warnings else "OK")
    return {
        "expr": expr,
        "stage": stage_max,
        "stage_name": STAGE_NAMES.get(stage_max, "未知"),
        "layers": {STAGE_NAMES[k]: v for k, v in sorted(layers.items())},
        "complexity": round(complexity, 1),
        "n_ops": n_ops,
        "platform_ops": platform_ops_band(n_ops),
        "op_counts": counts,
        "errors": errors,
        "warnings": warnings,
        "verdict": verdict,
    }


def find_pollution(expr: str, layers: dict[int, list[str]] | None = None) -> list[str]:
    """检测跨阶污染：后一阶的产出被前一阶的算子再次包裹。

    两类典型污染：
      1. trade_when 出现在 ts_* / group_* 的参数里 → 三阶结果被二阶/一阶重套
      2. 表达式末尾已有 trade_when，但外层还在套 ts_/group_ → 同上
    """
    layers = layers if layers is not None else {}
    errs: list[str] = []
    if not expr:
        return errs

    for op, args in iter_calls(expr):
        s = stage_of(op)
        if s is None:
            continue
        for arg in args:
            inner = [stage_of(f) for f, _ in iter_calls(arg)]
            inner = [i for i in inner if i is not None]
            if not inner:
                continue
            # 一阶/二阶算子包裹三阶门控 = 污染
            if s in (1, 2) and 3 in inner:
                errs.append(
                    f"跨阶污染：{op}（{STAGE_NAMES[s]}）包裹了 trade_when（三阶）。"
                    f"三阶应是最后一步——先去掉外层 {op}，否则只是在给门控结果加噪声。"
                )
            # 二阶算子包裹四阶组合 = 顺序可疑
            if s == 2 and 4 in inner:
                errs.append(
                    f"层次倒置：{op}（二阶截面）包裹了四阶组合算子。"
                    f"组合/风险调整应在截面之后，检查是否套反了。"
                )
    # 去重（同一污染可能被多层检出）
    seen, uniq = set(), []
    for e in errs:
        if e not in seen:
            seen.add(e)
            uniq.append(e)
    return uniq


def check_vector_aggregation(expr: str) -> list[str]:
    """检测 VECTOR 类字段是否未经 vec_* 聚合就直接进入 ts_* 算子。"""
    warns: list[str] = []
    vec_ok: set[str] = set()
    for op, args in iter_calls(expr):
        if op.startswith("vec_") and args:
            vec_ok.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", " ".join(args)))

    for op, args in iter_calls(expr):
        if stage_of(op) != 1:
            continue
        for arg in args:
            for name in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", arg):
                low = name.lower()
                if name in vec_ok or name in GROUP_KEYS:
                    continue
                hits_prefix = any(low.startswith(p) and "_" in low for p in VECTOR_PREFIXES)
                if hits_prefix and any(low.startswith(p) for p in MIXED_TYPE_PREFIXES):
                    # anl* / mdl* 混合类型：仅明细字段（VECTOR）才报警，信号字段放行
                    hits_prefix = any(m in low for m in VECTOR_DETAIL_MARKERS)
                if hits_prefix:
                    msg = (
                        f"字段 {name} 疑似 VECTOR 类，被 {op} 直接包裹而未先 vec_* 聚合。"
                        f"VECTOR 字段须先聚合为标量，否则报 'does not support event inputs'。"
                    )
                    if msg not in warns:
                        warns.append(msg)
    return warns


def _fmt_layers(layers: dict[int, list[str]]) -> str:
    if not layers:
        return "无"
    return " | ".join(f"{STAGE_NAMES[k]}:{len(v)}个" for k, v in sorted(layers.items()))


# 供其他模块导入的别名（语义更明确的入口名）
analyze_stage = analyze
render_stage = None  # 在 render 定义后赋值，见文件末尾


def stage_gate(expr: str, *, max_complexity: float = DEFAULT_MAX_COMPLEXITY,
               max_same_op: int = DEFAULT_MAX_SAME_OP,
               max_ops: int = DEFAULT_MAX_OPS) -> tuple[bool, list[str]]:
    """仿真前置闸门：返回 (是否放行, 错误列表)。

    只把 errors 当阻断项；warnings 交给调用方决定是否打印。
    与 static_check.run_static_check 同签名风格，便于串接。
    """
    r = analyze(expr, max_complexity=max_complexity, max_same_op=max_same_op,
                max_ops=max_ops)
    return (r["verdict"] != "FAIL"), list(r["errors"])


def render(result: dict[str, Any]) -> str:
    icon = {"OK": "✅", "WARN": "⚠️", "FAIL": "❌"}[result["verdict"]]
    lines = [
        f"{icon} 阶数={result['stage']}（{result['stage_name']}）  "
        f"复杂度={result['complexity']}  "
        f"算子={result.get('n_ops', '?')}（≈平台 {result.get('platform_ops', '?')}）  "
        f"{result['verdict']}",
    ]
    if result["layers"]:
        for name, ops in result["layers"].items():
            uniq = sorted(set(ops))
            lines.append(f"   {name}: {' '.join(uniq)}")
    for e in result["errors"]:
        lines.append(f"   ❌ {e}")
    for w in result["warnings"]:
        lines.append(f"   ⚠️ {w}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="一二三阶结构检查（仿真前跑，零额度）")
    ap.add_argument("expr", nargs="?", help="待检查的表达式")
    ap.add_argument("--file", help="variants.json，逐条检查")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--quiet", action="store_true", help="只输出结论行")
    ap.add_argument("--max-complexity", type=float, default=DEFAULT_MAX_COMPLEXITY)
    ap.add_argument("--max-same-op", type=int, default=DEFAULT_MAX_SAME_OP)
    ap.add_argument("--max-ops", type=int, default=DEFAULT_MAX_OPS,
                    help="算子总数硬顶（本地口径，默认 22 ≈ 平台 42）")
    ap.add_argument("--op-soft", type=int, default=DEFAULT_OP_SOFT,
                    help="算子总数软提示线（默认 18）")
    a = ap.parse_args(argv)

    exprs: list[str] = []
    if a.file:
        raw = json.loads(Path(a.file).read_text(encoding="utf-8"))
        for item in raw if isinstance(raw, list) else raw.get("variants", []):
            if isinstance(item, str):
                exprs.append(item)
            elif isinstance(item, dict):
                exprs.append(item.get("regular") or item.get("expr") or "")
    elif a.expr:
        exprs = [a.expr]
    else:
        ap.error("需要 expr 或 --file")

    results = [
        analyze(e, max_complexity=a.max_complexity, max_same_op=a.max_same_op,
                max_ops=a.max_ops, op_soft=a.op_soft)
        for e in exprs
    ]

    if a.json:
        print(json.dumps(results if len(results) > 1 else results[0],
                         ensure_ascii=False, indent=2))
    elif a.quiet:
        for r in results:
            print(f"{r['verdict']}\t阶{r['stage']}\t复杂度{r['complexity']}\t"
                  f"算子{r['n_ops']}(≈平台{r['platform_ops']})\t{r['expr'][:70]}")
    else:
        for r in results:
            print(render(r))
            print()

    return 0 if all(r["verdict"] != "FAIL" for r in results) else 1


# 供其他模块导入的别名（render 定义之后赋值，避免 NameError）
render_stage = render


if __name__ == "__main__":
    sys.exit(main())
