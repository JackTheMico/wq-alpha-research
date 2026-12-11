# 内部人 × 分析师新族组合 —— 第二个 ACTIVE（2026-12-11）

## 已提交 ACTIVE：`QPObY3NW`

| 检查 | 值 | 门槛 | 结果 |
|---|---|---|---|
| Sharpe | **1.88** | 1.58 | PASS |
| Fitness | **1.79** | 1.0 | PASS |
| Turnover | 11.1% | 0.01–0.70 | PASS |
| Returns | 13.6% | — | — |
| Drawdown | 5.7%（DD/Ret 0.42） | — | — |
| Sub-Universe Sharpe | 1.44 | 0.95 | PASS |
| IS_LADDER_SHARPE | 1.88 | 1.88 | PASS |
| CONCENTRATED_WEIGHT | — | — | PASS |
| LOW_2Y_SHARPE | — | — | PASS |
| **SELF_CORRELATION** | **0.3558** | 0.7 | PASS |
| **PROD_CORRELATION** | **0.6275** | 0.7 | PASS（历史最低） |

表达式（7 腿，内部人 3 + 分析师 4）：

```
rank(0.28*ts_mean(rank(ts_backfill(avg_buy_shares,250)),5)
   + 0.18*ts_mean(rank(ts_backfill(directional_indicator,250)),5)
   + 0.09*ts_mean(rank(-1*ts_backfill(avg_top_sell_shares,250)),5)
   + 0.18*ts_mean(rank(ts_backfill(analyst_quantile5_60d_pred,250)),5)
   + 0.09*ts_mean(rank(ts_backfill(analyst_coverage_breadth,250)),5)
   + 0.09*ts_mean(rank(ts_backfill(analyst_forecast_accuracy,250)),5)
   + 0.09*ts_mean(rank(ts_backfill(analyst_earnings_revision_score,250)),5))
```

## 本地互相关（日收益，2562 天）

| 对方 | 相关 | 说明 |
|---|---|---|
| `KPv77E8x` | +0.224 | AMR ACTIVE（价值+ARM） |
| `ZYgEqg11` | +0.068 | AMR 前一条 ACTIVE |
| `LLEG3OZL` / `9q8pmaLe` / `LLEGKKe1` / `E5NGzq90` | +0.160 / +0.161 / +0.369 / +0.206 | 正交集四条 |
| `LLEN9AR1` | +0.716 | 同族中间版本（预期高） |

## 演进链（4 批 63 条 FULL）

| 批次 | 条数 | 最好结果 | 卡在哪 |
|---|---|---|---|
| 组合 | 25 | `D_ins_smooth` S1.73/F1.12 | CONCENTRATED_WEIGHT 0.5（限0.1）、2Y 1.31 |
| 精修 | 21 | `X_anq30` S1.58/F1.18/TO13.5%/DD4.4% | IS_LADDER 1.32（限1.58） |
| 攻坚 | 17 | `A_f3` S1.79/F1.62 | ladder 1.58 == limit（边界 FAIL） |
| 定点 | 17 | **`G_p_rev` S1.88/F1.79/TO11.1%** | **无，全绿** |

## 负面结论

- **`hump` 在 AMR 会摧毁信号**：S 1.79 → 0.13，TO 压到 0.9%。与 USA 上 hump 有效完全相反。
- **换中性化更差**：SUBINDUSTRY→INDUSTRY（ladder 0.82、S1.38）、→MARKET（ladder 1.00、S1.19）。
- **truncation 0.05 / 0.12 完全无影响**：读数一模一样（S1.58/ladder1.32）。
- **纯内部人组合过不了集中度闸**：只有 98 只票有数据，权重必然集中。
- **找不到更低 ladder 的捷径**：抬 S 的同时门槛也在抬，只能靠加时间行为不同的腿。
