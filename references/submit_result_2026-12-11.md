# 提交结果（2026-12-11）

## 命中 ACTIVE：`KPv77E8x`

| 项 | 值 |
|---|---|
| 状态 | **ACTIVE**（dateSubmitted 2026-12-11T00:52:52-05:00） |
| Sharpe | 1.93（限 1.58，PASS） |
| Fitness | 1.92（限 1.0，PASS） |
| Turnover | 14.79% |
| Returns | 14.60% |
| Drawdown | 6.25%（DD/Ret 0.43） |
| SELF_CORRELATION | **0.358**（限 0.7，PASS） |
| PROD_CORRELATION | **0.6694**（限 0.7，PASS，余量仅 0.03） |
| IS_LADDER_SHARPE | 1.87（限 1.61，PASS） |
| MATCHES_THEMES | PASS |

表达式（`regular.code` 回查）：

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10))
  + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10))
  + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10))
  + 0.10*rank(ts_mean(ts_arg_max(close,60),5))), 14)
```

## 被拦一条（有价值的负样本）：`gJXbmVjv`

USA 供应链族，IS 全硬检查 PASS（S1.59/F1.02/SubU1.10/2Y1.78），但提交判定：

- `SELF_CORRELATION = 0.7438`（限 0.7）FAIL
- `PROD_CORRELATION = 0.8932`（限 0.7）FAIL

与 AMR 价值族**零字段重叠**，PROD 却比 AMR 那条高 0.22 —— 说明「换数据源」不能降 PROD，
冷门数据集往往是同一个经济赌注的另一条实现路径。该 alpha 仍为 UNSUBMITTED，未占提交额度。

## 两条可复用结论

1. 本地 pnl 互相关 ≈ SELF 的可靠代理（0.370 vs 0.358），但对 PROD **系统性低估 0.30**
   （0.370 → 0.6694）。AMR 骨架的 PROD 地板约 0.65–0.67。
2. 判定书要 57 次 POST；PASS 路径 8 次内就落 `dateSubmitted`。
