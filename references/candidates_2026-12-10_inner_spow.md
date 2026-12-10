# 新内层 + signed_power 挖掘（2026-12-10）

策略：5 种新内层结构 × 3 档 signed_power 整形。est corr 为对 8 条已提交 ACTIVE 的 PnL 相关 +0.011 估计。
判据：FULL S>=1.58 / F>=1.0 / DD/Ret<1 / TO>=0.02 / 全 check PASS。est<=0.70 才是潜在可提交。

| aid | 名称 | S | F | TO | DD/Ret | est | 内层 | p |
|---|---|---|---|---|---|---|---|---|
| 9q8X7J71 | V2_argmax60_p12 | 1.92 | 1.84 | 0.152 | 0.39 | 0.384 | V2_argmax60 | 12 |
| j2ojr10o | V2_argmax60_p8 | 1.95 | 1.86 | 0.141 | 0.37 | 0.422 | V2_argmax60 | 8 |
| zqgkRwvo | V2_argmax60_p5 | 1.96 | 1.86 | 0.132 | 0.36 | 0.459 | V2_argmax60 | 5 |

## 表达式

### 9q8X7J71 (V2_argmax60_p12) est 0.384

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60))), 12)
```

### j2ojr10o (V2_argmax60_p8) est 0.422

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60))), 8)
```

### zqgkRwvo (V2_argmax60_p5) est 0.459

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60))), 5)
```
