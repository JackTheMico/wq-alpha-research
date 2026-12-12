"""Tests for stock_take.py 盘点口径（账面分层 + SELF 占位去重）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

from stock_take import (  # noqa: E402
    bucket_of,
    collect_rows,
    corr,
    daily_ret,
    greedy_pick,
    norm_expr,
    rec_expr,
)


def _row(aid, F, fails=(), S=1.8, mode="FULL"):
    return {"alpha_id": aid, "name": aid, "F": F, "S": S, "fails": list(fails),
            "expr": aid, "mode": mode}


def _rec(aid, F, expr, fails=()):
    checks = [{"name": f, "result": "FAIL"} for f in fails] + [{"name": "LOW_SHARPE", "result": "PASS"}]
    return {
        "alpha_id": aid, "name": aid,
        "metrics": {"sharpe": 1.8, "fitness": F, "turnover": 0.08,
                    "returns": 0.12, "drawdown": 0.09, "checks": checks},
        "expression": expr,
    }


# ---------- 表达式归一 / 去重 ----------

def test_norm_expr_strips_whitespace_and_dict():
    assert norm_expr(" rank( a ) + b ") == "rank(a)+b"
    assert norm_expr({"code": "rank( x )"}) == "rank(x)"
    assert norm_expr(None) == ""


def test_rec_expr_falls_back_to_payload_regular():
    rec = {"payload": {"regular": "signed_power(rank(a),8)"}}
    assert rec_expr(rec) == "signed_power(rank(a),8)"


def test_collect_rows_dedupes_same_expression(tmp_path):
    """同一表达式被 QUICK/FULL 各跑一遍，只留一条（FULL 优先）。"""
    quick = tmp_path / "a.results.json"
    full = tmp_path / "r4_full.results.json"
    quick.write_text(__import__("json").dumps([_rec("Q1", 1.90, "rank( x )")]), encoding="utf-8")
    full.write_text(__import__("json").dumps([_rec("F1", 2.01, "rank(x)")]), encoding="utf-8")
    rows = collect_rows([str(quick), str(full)])
    assert len(rows) == 1
    assert rows[0]["alpha_id"] == "F1"


def test_collect_rows_keeps_distinct_expressions(tmp_path):
    p = tmp_path / "x.results.json"
    p.write_text(__import__("json").dumps([_rec("A", 2.0, "rank(a)"), _rec("B", 1.9, "rank(b)")]),
                 encoding="utf-8")
    assert len(collect_rows([str(p)])) == 2


# ---------- 分层口径 ----------

@pytest.mark.parametrize("F,expected", [
    (2.01, "F>=2.0"), (2.0, "F>=2.0"), (1.99, "1.8<=F<2.0"),
    (1.8, "1.8<=F<2.0"), (1.7, "1.5<=F<1.8"), (1.0, "1.0<=F<1.5"), (0.9, "<1.0"),
])
def test_bucket_of(F, expected):
    assert bucket_of(_row("x", F)) == expected


def test_bucket_of_fail_overrides_high_fitness():
    """有 FAIL 就是不可交，F 再高也不进任何合格桶。"""
    assert bucket_of(_row("x", 2.5, fails=["IS_LADDER_SHARPE"])) == "FAIL"


# ---------- PnL 差分 ----------

def test_daily_ret_differences_cumulative_pnl():
    """累计 PnL 必须差分；直接用累计值算相关会虚高到 0.9+。"""
    series = {"d1": 100.0, "d2": 130.0, "d3": 120.0}
    assert daily_ret(series) == {"d2": 30.0, "d3": -10.0}


def test_daily_ret_skips_missing_previous():
    assert daily_ret({"d1": None, "d2": 5.0, "d3": 7.0}) == {"d3": 2.0}


# ---------- 相关 / 贪心占位 ----------

def _rets(vals):
    return {f"d{i}": v for i, v in enumerate(vals)}


def test_corr_identity_and_negative():
    x = _rets([1, 2, 3, 4, 5] * 20)
    y = _rets([-1, -2, -3, -4, -5] * 20)
    assert corr(x, x) == pytest.approx(1.0)
    assert corr(x, y) == pytest.approx(-1.0)


def test_corr_needs_min_samples():
    assert corr(_rets([1, 2, 3]), _rets([1, 2, 3])) is None


def test_greedy_pick_keeps_only_one_of_highly_correlated():
    """两条 0.99 相关的候选 = 同一赌注，只能留 F 高的那条。"""
    rets = {"hi": _rets([1, 2, 3, 4, 5] * 20), "lo": _rets([1, 2, 3, 4, 5] * 20)}
    sel, rej = greedy_pick([_row("lo", 1.6), _row("hi", 2.0)], rets, cut=0.614)
    assert [r["alpha_id"] for r in sel] == ["hi"]
    assert rej[0]["alpha_id"] == "lo" and "撞 hi" in rej[0]["why"]


def test_greedy_pick_keeps_independent_pair():
    """负相关/弱相关的两条都要留下。"""
    rets = {"a": _rets([1, 2, 3, 4, 5] * 20), "b": _rets([-1, 2, -3, 4, -5] * 20)}
    sel, _ = greedy_pick([_row("a", 2.0), _row("b", 1.9)], rets, cut=0.614)
    assert sorted(r["alpha_id"] for r in sel) == ["a", "b"]


def test_greedy_pick_marks_missing_pnl_instead_of_dropping_silently():
    sel, rej = greedy_pick([_row("a", 2.0), _row("nopnl", 1.9)], {"a": _rets([1, 2] * 40)}, cut=0.614)
    assert [r["alpha_id"] for r in sel] == ["a"]
    assert rej[0]["why"] == "无 PnL"


def test_greedy_pick_rejects_quick_mode_by_default():
    """QUICK alpha 平台直接 400 拒交（原则 40），不能进可交集合。"""
    rets = {"q": _rets([1, 2, 3, 4, 5] * 20)}
    sel, rej = greedy_pick([_row("q", 2.2, mode="QUICK")], rets, cut=0.614)
    assert sel == []
    assert rej[0]["why"] == "QUICK 需 FULL 重跑"


def test_greedy_pick_allow_quick_for_retro():
    rets = {"q": _rets([1, 2, 3, 4, 5] * 20)}
    sel, _ = greedy_pick([_row("q", 2.2, mode="QUICK")], rets, cut=0.614, allow_quick=True)
    assert [r["alpha_id"] for r in sel] == ["q"]


def test_collect_rows_prefers_full_over_quick_same_expression(tmp_path):
    """同一表达式 QUICK 先跑、FULL 后跑：必须留 FULL —— 否则会被误判不可交。"""
    import json as _json
    q = tmp_path / "a.results.json"
    f = tmp_path / "b.results.json"
    q.write_text(_json.dumps([_rec("Q", 1.55, "rank(x)")]), encoding="utf-8")
    f.write_text(_json.dumps([_rec("F", 1.60, "rank(x)")]), encoding="utf-8")
    # 给 QUICK 记录打上 simulationMode
    rec = _rec("Q", 1.55, "rank(x)")
    rec["payload"] = {"settings": {"simulationMode": "QUICK"}}
    q.write_text(_json.dumps([rec]), encoding="utf-8")
    rows = collect_rows([str(q), str(f)])
    assert len(rows) == 1
    assert rows[0]["alpha_id"] == "F" and rows[0]["mode"] == "FULL"
