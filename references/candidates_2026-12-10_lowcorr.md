# 低相关 alpha 候选（2026-12-10 晚，AMR/D1/TOP600）

## 结论

新价值腿 + 新引擎交叉 108 条 FULL，**57 条 IS 检查零 FAIL 且 DD/Ret < 1**。
本地日收益相关（vs 8 条 AMR ACTIVE，平台 ≈ 本地 + 0.011）最低 **0.540**，
显著低于此前 PB 模板的 0.72~1.01。全部 `UNSUBMITTED`，未做任何提交。

## 参考集（AMR ACTIVE）

ZYgEqg11, Wj3V3pwx, QPOE7wqr, j2o1vXZe, 783XjYY8, vRZz35PG, N1L6JKRX, Wj3wX3Zk

## 头部候选（按估算相关升序，前 12）

| alpha_id | S | F | TO | Ret | DD | DD/Ret | est corr | 最相似 ACTIVE | 组合 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `A1eGvNNd` | 1.80 | 1.54 | 15.0% | 11.00% | 9.55% | 0.87 | 0.540 | Wj3V3pwx | EY2_ET1_SMAUSA |
| `e7N3Qb9N` | 1.79 | 1.50 | 15.0% | 10.53% | 8.81% | 0.84 | 0.549 | Wj3V3pwx | EY2_ET1_SMAUSA |
| `LLEGZkke` | 1.95 | 1.68 | 15.4% | 11.46% | 7.58% | 0.66 | 0.550 | Wj3V3pwx | EY2_GP1_SMAUSA |
| `pwxN58n3` | 1.93 | 1.63 | 15.4% | 10.92% | 7.60% | 0.70 | 0.558 | Wj3V3pwx | EY2_GP1_SMAUSA |
| `3q1pVzEz` | 1.74 | 1.50 | 14.8% | 11.03% | 10.21% | 0.93 | 0.562 | Wj3V3pwx | EY2_ET1_ARMG |
| `omRNWV3k` | 1.73 | 1.46 | 14.8% | 10.56% | 9.11% | 0.86 | 0.571 | Wj3V3pwx | EY2_ET1_ARMG |
| `kqvPgZ8K` | 1.81 | 1.59 | 13.9% | 10.75% | 7.08% | 0.66 | 0.578 | vRZz35PG | MSCU_AIR2_SMAUSA |
| `A1eGvk3g` | 1.86 | 1.61 | 15.3% | 11.45% | 8.48% | 0.74 | 0.578 | Wj3V3pwx | EY2_GP1_ARMG |
| `O0RG8xRv` | 1.83 | 1.61 | 14.0% | 10.81% | 6.89% | 0.64 | 0.580 | j2o1vXZe | MSCU_AIR2_SMAUSA |
| `XgVoJ11z` | 1.83 | 1.54 | 15.3% | 10.82% | 8.51% | 0.79 | 0.587 | Wj3V3pwx | EY2_GP1_ARMG |
| `E5NGRe81` | 1.74 | 1.52 | 13.7% | 10.49% | 7.03% | 0.67 | 0.604 | Wj3V3pwx | MSCU_AIR2_ARMG |
| `VkZG057A` | 1.72 | 1.52 | 13.4% | 10.55% | 9.32% | 0.88 | 0.608 | j2o1vXZe | PRS12_AIR2_SMAUSA |

## 完整表达式（前 5）

### `A1eGvNNd` — S1.80 / F1.54 / est 0.540

```
rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close))
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `e7N3Qb9N` — S1.79 / F1.50 / est 0.549

```
rank(0.3*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.3*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close))
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `LLEGZkke` — S1.95 / F1.68 / est 0.550

```
rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_gpsfy1_pred_surps_v0_4963,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close))
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `pwxN58n3` — S1.93 / F1.63 / est 0.558

```
rank(0.3*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.3*rank(ts_backfill(anl10_gpsfy1_pred_surps_v0_4963,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close))
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `3q1pVzEz` — S1.74 / F1.50 / est 0.562

```
rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.3*rank(ts_backfill(mdl26_arm_arm_global_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close))
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

## 重要说明

- `est corr` 是本地日收益相关的代理（`+0.011` 校准），**不是平台 PROD_CORRELATION**；
  真正的 prod 值只在提交时由平台判定，403 被拦不消耗每日额度。
- 全部候选 `MATCHES_THEMES` 有 PASS 记录，settings 与 AMR/D1 ×2.0 主题作用域一致。
- 下一批排产：按 `est corr` 升序试提交，命中 ACTIVE 即停；剩余候选与已交条目自相关会升高。
