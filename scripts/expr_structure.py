#!/usr/bin/env python3
"""表达式结构指纹：把一条 alpha 表达式压成可比较的「结构向量」。

为什么需要它（这是本 skill 唯一缺的一块度量）
--------------------------------------------
2026-12-10 之前的铺量方式是「原子腿 × 骨架 × 参数轴」。它能造出几千条表达式，
但这些表达式**在结构上是同一个东西**：`rank(w1*rank(A) + w2*rank(B) + ...)`。
结果就是同时撞两道墙：

* `PROD_CORRELATION` —— 因为它们与市面上所有 rank-blend 价值 alpha 同源；
* `SELF_CORRELATION` —— 因为它们彼此之间相关系数 0.9+。

「原创性」在工程上必须先可测量，才可能被优化。本模块给出三个量：

  ops      算子集合（`ts_regression` vs `rank` 是完全不同的方言）
  fields   字段集合（决定经济逻辑来源）
  shape    形状（嵌套深度 / 算子个数 / 是否带条件分支）

两张指纹的相似度 = 0.45·Jaccard(ops) + 0.45·Jaccard(fields) + 0.10·shape。

用法
----
    from expr_structure import Fingerprint, similarity, symbol_index

    a = Fingerprint.of("rank(ts_mean(fnd6_roe,20))")
    b = Fingerprint.of("ts_regression(fnd6_roe, cap, 60)")
    similarity(a, b)          # 0.0 ~ 1.0

    idx = SymbolIndex()
    bits_a, bits_b = idx.encode(a), idx.encode(b)
    bit_similarity(bits_a, bits_b, idx)   # 逐位算，比 set 快 20×，适合几万条语料
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:  # stage_check 里有最权威的算子分阶表，直接复用，避免两处维护
    from stage_check import GROUP_KEYS, STAGE0, STAGE1, STAGE2, STAGE3, STAGE4
except Exception:  # pragma: no cover - 单独拷走本文件时也能跑
    GROUP_KEYS = {"market", "sector", "industry", "subindustry", "country",
                  "currency", "exchange", "split", "adjfactor", "cap"}
    STAGE0 = STAGE1 = STAGE2 = STAGE3 = STAGE4 = set()

# 所有被当作"算子"看待的名字（出现在 `name(` 位置即算子）
OPERATORS: set[str] = set(STAGE0) | set(STAGE1) | set(STAGE2) | set(STAGE3) | set(STAGE4)
OPERATORS |= {
    # 分阶表偶尔漏掉、但在表达式里确实当算子用的
    "rank", "group_rank", "group_neutralize", "group_zscore", "group_scale",
    "group_mean", "group_max", "group_min", "group_sum", "group_std_dev",
    "group_median", "group_count", "bucket", "if_else", "trade_when",
    "ts_backfill", "ts_decay_linear", "ts_mean", "ts_delta", "ts_rank",
    "ts_std_dev", "ts_zscore", "ts_sum", "ts_min", "ts_max", "ts_arg_min",
    "ts_arg_max", "ts_median", "ts_delay", "ts_corr", "ts_covariance",
    "ts_regression", "ts_quantile", "ts_av_diff", "ts_scale", "ts_ir",
    "ts_percentage", "ts_entropy", "ts_skewness", "ts_kurtosis", "ts_product",
    "ts_step", "ts_copula", "ts_co_skewness", "ts_co_kurtosis",
    "ts_decay_exp_window", "ts_min_max_cps", "ts_min_max_diff",
    "ts_min_diff", "ts_max_diff", "ts_returns", "ts_moment",
    "ts_theilsen", "ts_triple_corr", "ts_weighted_delay", "ts_count_nans",
    "days_from_last_change", "last_diff_value",
    "vec_avg", "vec_sum", "vec_min", "vec_max", "vec_count", "vec_stddev",
    "vec_range", "vec_norm", "vec_ir", "vec_skewness", "vec_kurtosis",
    "winsorize", "normalize", "zscore", "scale", "scale_down", "quantile",
    "signed_power", "pasteurize", "purify", "densify", "nan_mask",
    "hump", "hump_decay", "jump_decay", "kth_element", "clamp", "keep",
    "filter", "vector_neut", "vector_proj", "regression_neut",
    "ts_target_tvr", "ts_target_tvr_decay", "ts_target_tvr_hump",
    "log", "log_diff", "sqrt", "abs", "sign", "inverse", "reverse",
    "s_log_1p", "fraction", "add", "subtract", "multiply", "divide",
    "max", "min", "power", "arc_tan", "arc_sin", "arc_cos", "tanh",
    "group_backfill", "group_normalize", "group_vector_neut", "bucket_rank",
}

# 出现在算子里但不是字段的"元标识符"
NON_FIELD = GROUP_KEYS | {
    "true", "false", "null", "nan", "inf", "range", "percentage", "factor",
    "std", "rettype", "lag", "constant", "dense", "on", "off", "auto",
    "e", "pi", "infinity", "nearest", "linear", "exp",
}

TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
CALL_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
NUM_RE = re.compile(r"\d+\.\d+|\d+")


def extract_ops(expr: str) -> tuple[str, ...]:
    """按出现顺序返回算子序列（含重复，便于统计"同一算子堆了几层"）。"""
    return tuple(m.group(1) for m in CALL_RE.finditer(expr or "") if m.group(1) in OPERATORS)


def extract_fields(expr: str) -> frozenset[str]:
    """返回信号字段集合：排除算子名、分组键、元标识符与数字。"""
    if not expr:
        return frozenset()
    ops_pos = {m.start() for m in CALL_RE.finditer(expr) if m.group(1) in OPERATORS}
    fields: set[str] = set()
    for m in TOKEN_RE.finditer(expr):
        name = m.group(0)
        if name in OPERATORS or name in NON_FIELD:
            continue
        if m.start() in ops_pos:
            continue
        fields.add(name)
    return frozenset(fields)


def depth_of(expr: str) -> int:
    """括号最大嵌套深度，粗略代表「层数」。"""
    best = 0
    cur = 0
    for ch in expr or "":
        if ch == "(":
            cur += 1
            best = max(best, cur)
        elif ch == ")":
            cur = max(0, cur - 1)
    return best


@dataclass(frozen=True)
class Fingerprint:
    """一条表达式的结构指纹。"""

    ops: frozenset[str]
    fields: frozenset[str]
    depth: int
    n_ops: int
    has_conditional: bool

    @classmethod
    def of(cls, expr: str) -> "Fingerprint":
        seq = extract_ops(expr)
        expr_l = (expr or "").lower()
        return cls(
            ops=frozenset(seq),
            fields=extract_fields(expr),
            depth=depth_of(expr),
            n_ops=len(seq),
            has_conditional=("trade_when(" in expr_l or "if_else(" in expr_l),
        )

    @property
    def size(self) -> int:
        return len(self.ops) + len(self.fields) + 2

    def label(self) -> str:
        """给人类看的短标签，例如 `rank+ts_mean+ts_rank/d3`。"""
        core = "+".join(sorted(self.ops)[:4]) or "atom"
        return f"{core}/d{self.depth}"


def _jaccard(a: frozenset, b: frozenset) -> float:
    if not a and not b:
        return 1.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / float(len(a) + len(b) - inter)


def similarity(fa: Fingerprint, fb: Fingerprint, *, w_ops: float = 0.45,
               w_fields: float = 0.45, w_shape: float = 0.10) -> float:
    """0 = 完全不同的方言，1 = 换个数字的同一件东西。"""
    s_ops = _jaccard(fa.ops, fb.ops)
    s_fields = _jaccard(fa.fields, fb.fields)
    hi = max(fa.depth, fb.depth) or 1
    lo = min(fa.depth, fb.depth)
    n_hi = max(fa.n_ops, fb.n_ops) or 1
    n_lo = min(fa.n_ops, fb.n_ops)
    s_shape = 0.5 * (lo / hi) + 0.5 * (n_lo / n_hi)
    if fa.has_conditional != fb.has_conditional:
        s_shape *= 0.85
    return w_ops * s_ops + w_fields * s_fields + w_shape * s_shape


def distance(fa: Fingerprint, fb: Fingerprint) -> float:
    return 1.0 - similarity(fa, fb)


# ---------------------------------------------------------------------------
# 位图加速：几万条语料 × 几千条候选时，set 版 Jaccard 太慢
# ---------------------------------------------------------------------------

class SymbolIndex:
    """把一个符号（算子名/字段名）映射到一个 bit，用整数位图算 Jaccard。"""

    def __init__(self) -> None:
        self._bit: dict[str, int] = {}

    def _b(self, sym: str) -> int:
        b = self._bit.get(sym)
        if b is None:
            b = 1 << len(self._bit)
            self._bit[sym] = b
        return b

    def encode(self, fp: Fingerprint) -> tuple[int, int, tuple[int, int]]:
        """返回 (算子位图, 字段位图, (depth, n_ops))。"""
        ob = 0
        for s in fp.ops:
            ob |= self._b("o:" + s)
        fb = 0
        for s in fp.fields:
            fb |= self._b("f:" + s)
        return ob, fb, (fp.depth, fp.n_ops)


def _jacc(a: int, b: int) -> float:
    if not a and not b:
        return 1.0
    inter = (a & b).bit_count()
    if not inter:
        return 0.0
    return inter / float((a | b).bit_count())


def bit_similarity(a: tuple[int, int, tuple[int, int]],
                   b: tuple[int, int, tuple[int, int]], *, shape_weight: float = 0.10) -> float:
    s_ops = _jacc(a[0], b[0])
    s_fields = _jacc(a[1], b[1])
    hi = max(a[2][0], b[2][0]) or 1
    lo = min(a[2][0], b[2][0])
    n_hi = max(a[2][1], b[2][1]) or 1
    n_lo = min(a[2][1], b[2][1])
    s_shape = 0.5 * (lo / hi) + 0.5 * (n_lo / n_hi)
    return (1.0 - shape_weight) * 0.5 * (s_ops + s_fields) + shape_weight * s_shape


def shannon_entropy(labels: Sequence[str]) -> float:
    """结构标签的香农熵（bit）。熵低 = 整个池子是同一个方言换皮。"""
    if not labels:
        return 0.0
    counts: dict[str, int] = {}
    for l in labels:
        counts[l] = counts.get(l, 0) + 1
    total = float(len(labels))
    ent = 0.0
    for c in counts.values():
        p = c / total
        ent -= p * (p and __import__("math").log2(p))
    return ent


def _cli() -> int:  # pragma: no cover - 便利入口
    import argparse
    import json

    ap = argparse.ArgumentParser(description="看几条表达式的结构指纹与两两相似度")
    ap.add_argument("exprs", nargs="*", help="表达式（或 --file 变体文件）")
    ap.add_argument("--file", default=None, help="变体 json（{name: {expression}}）")
    args = ap.parse_args()

    items: list[tuple[str, str]] = []
    if args.file:
        data = json.loads(Path(args.file).read_text(encoding="utf-8"))
        for name, spec in data.items():
            items.append((name, spec.get("expression") if isinstance(spec, dict) else str(spec)))
    for i, e in enumerate(args.exprs):
        items.append((f"arg{i}", e))
    if not items:
        print("给几条表达式或 --file")
        return 1

    fps = [(n, e, Fingerprint.of(e)) for n, e in items]
    for n, e, fp in fps:
        print(f"\n[{n}] depth={fp.depth} ops={sorted(fp.ops)}")
        print(f"   fields({len(fp.fields)})={sorted(fp.fields)[:8]}")
    print("\n两两相似度矩阵：")
    for i, (n, _, a) in enumerate(fps):
        row = " ".join(f"{similarity(a, b):.2f}" for _, _, b in fps[i:])
        print(f"  {n:24s} {row}")
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
