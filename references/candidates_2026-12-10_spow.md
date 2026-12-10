# signed_power 外层权重整形候选（2026-12-10 深夜，AMR/D1/TOP600）

## 结论

signed_power 精扫 20 条 **20/20 全绿**（IS 零 FAIL、DD/Ret<1、TO≥2%）。
指数 2→4 单调降低本地相关：est 从 0.534 降到 **0.496**（首次跌破 0.5），
同时 F 从 1.76 升到 1.85 —— 双重增益。表达式回查 0 条错配（内置校验，经验 153 踩坑#1）。

## 参考集（AMR ACTIVE，8 条）

ZYgEqg11, Wj3V3pwx, QPOE7wqr, j2o1vXZe, 783XjYY8, vRZz35PG, N1L6JKRX, Wj3wX3Zk

## 头部候选（按 est corr 升序）

| alpha_id | 结构 | S | F | TO | Ret | DD | DD/Ret | est corr |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `kqvPG33z` | SP4__ET1 | 2.08 | 1.85 | 16.1% | 12.63% | 4.79% | 0.38 | 0.496 |
| `9q8pMwwr` | SP3__ET1 | 2.07 | 1.83 | 15.6% | 12.21% | 4.95% | 0.41 | 0.515 |
| `zqgNG55E` | SP4__GP1 | 2.00 | 1.69 | 16.6% | 11.80% | 4.91% | 0.42 | 0.515 |
| `88VpJnml` | SP2__GP1_pv20 | 2.03 | 1.55 | 21.1% | 12.38% | 6.05% | 0.49 | 0.522 |
| `pwxNG67x` | SP2.5__ET1 | 2.04 | 1.80 | 15.3% | 11.97% | 5.66% | 0.47 | 0.525 |
| `kqvPGnng` | SP3__GP1 | 2.05 | 1.75 | 16.1% | 11.72% | 5.13% | 0.44 | 0.533 |
| `783zYYn5` | SP2__ET1 | 2.00 | 1.76 | 15.1% | 11.70% | 6.58% | 0.56 | 0.534 |
| `O0RGznoY` | SP1.5__ET1 | 1.93 | 1.68 | 15.0% | 11.38% | 7.82% | 0.69 | 0.540 |
| `58rp5LLM` | SP2.5__GP1 | 2.07 | 1.78 | 15.8% | 11.68% | 5.31% | 0.45 | 0.541 |
| `blJQzvYl` | SP2__GP1_pv14 | 2.07 | 1.70 | 17.8% | 11.97% | 5.81% | 0.49 | 0.541 |
| `E5NGzq90` | SP4__MSCU | 1.82 | 1.52 | 15.1% | 10.55% | 6.26% | 0.59 | 0.542 |
| `VkZGzX7V` | WINSP__GP1 | 2.07 | 1.79 | 15.6% | 11.62% | 5.58% | 0.48 | 0.548 |

## 前 5 条完整表达式

### `kqvPG33z` — S2.08 / F1.85 / est 0.496

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close)),4)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `9q8pMwwr` — S2.07 / F1.83 / est 0.515

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close)),3)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `zqgNG55E` — S2.00 / F1.69 / est 0.515

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_gpsfy1_pred_surps_v0_4963,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close)),4)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `88VpJnml` — S2.03 / F1.55 / est 0.522

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_gpsfy1_pred_surps_v0_4963,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.2*rank(-1*ts_delta(close,10)/close)),2)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `pwxNG67x` — S2.04 / F1.80 / est 0.525

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close)),2.5)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

## 说明

- `est corr` 是本地日收益相关代理（平台≈本地+0.011），非平台 PROD_CORRELATION。
- 全部零 FAIL、`MATCHES_THEMES` 有 PASS 记录、`UNSUBMITTED`。
- 提交顺序：按 est 升序，`kqvPG33z → 9q8pMwwr → zqgNG55E → pwxNG67x → kqvPGnng`。
- 403 被 PROD/SELF 拦不消耗每日额度，命中 ACTIVE 即停。