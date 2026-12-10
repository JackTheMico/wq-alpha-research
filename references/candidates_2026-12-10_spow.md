# signed_power 权重整形候选总表（2026-12-10 深夜，AMR/D1/TOP600）

## 结论

三轮共 **37 条全绿**（外层 p1.5~12 + 内层 p2~8 + 3 个价值腿口径），全部 IS 零 FAIL / DD·Ret<1 / TO≥2%。
signed_power 是降相关的连续杠杆，两条正交路径：
- **外层整形**（`signed_power(rank(inner),p)`）：p 1.5→12，est 0.540→**0.404**，F 峰值 1.85（ET1, p=4）；p≥15 触发 ladder FAIL。
- **内层整形**（每条腿 rank 先 `signed_power` 再合成）：`SPIN8` est **0.389**（全场最低），但 F 降至 1.35，且 p 越大 F 越低（与外层相反）。
- **价值腿**：ET1 配 EY12 是第三可用口径（SP8__EY12 est 0.454）；MSLY 高 p 挂 ladder、低 p 相关 0.667，不可用。
表达式回查三轮均 0 错配（内置校验，经验 153 踩坑#1）。

## 参考集（AMR ACTIVE，8 条）

ZYgEqg11, Wj3V3pwx, QPOE7wqr, j2o1vXZe, 783XjYY8, vRZz35PG, N1L6JKRX, Wj3wX3Zk

## 头部候选（按 est corr 升序，前 18）

| alpha_id | 结构 | S | F | TO | Ret | DD | DD/Ret | est corr |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `LLEG3OZL` | SPIN8__ET1 | 1.84 | 1.35 | 22.1% | 11.97% | 8.58% | 0.72 | 0.389 |
| `blJQA7Rq` | SP12__ET1 | 1.96 | 1.71 | 19.5% | 14.89% | 5.39% | 0.36 | 0.404 |
| `xAVNWg2l` | SP10__ET1 | 2.00 | 1.76 | 18.8% | 14.46% | 5.11% | 0.35 | 0.420 |
| `E5NGLJ8r` | SP8__ET1 | 2.04 | 1.80 | 17.9% | 13.94% | 4.90% | 0.35 | 0.439 |
| `9q8pmaLe` | SP10__GP1 | 1.70 | 1.35 | 19.4% | 12.23% | 7.70% | 0.63 | 0.442 |
| `O0RGVbad` | SP5__ET1_pv22 | 1.91 | 1.42 | 24.0% | 13.19% | 5.32% | 0.40 | 0.452 |
| `N1Lb81Kg` | SP8__EY12 | 2.01 | 1.75 | 17.8% | 13.47% | 4.83% | 0.36 | 0.454 |
| `npmNQZM8` | SP8__GP1 | 1.78 | 1.44 | 18.6% | 12.09% | 6.73% | 0.56 | 0.461 |
| `JjoG1Ko2` | SP6__ET1 | 2.07 | 1.83 | 17.0% | 13.33% | 4.70% | 0.35 | 0.464 |
| `YP8vJ2qW` | SP5__ET1_pv16 | 2.01 | 1.62 | 20.3% | 13.17% | 5.01% | 0.38 | 0.468 |
| `vRZNParA` | SPIN4__ET1 | 1.89 | 1.55 | 16.8% | 11.32% | 8.34% | 0.74 | 0.470 |
| `E5NGLJNr` | SP5__ET1 | 2.08 | 1.84 | 16.6% | 12.99% | 4.76% | 0.37 | 0.479 |
| `xAVNWgGl` | SP6__GP1 | 1.89 | 1.56 | 17.6% | 11.95% | 5.52% | 0.46 | 0.485 |
| `GrXG9Ebo` | SPIN2__ET1 | 1.88 | 1.62 | 15.1% | 11.17% | 6.56% | 0.59 | 0.493 |
| `kqvPG33z` | SP4__ET1 | 2.08 | 1.85 | 16.1% | 12.63% | 4.79% | 0.38 | 0.496 |
| `E5NGx5mL` | SP5__EY12 | 2.04 | 1.79 | 16.4% | 12.56% | 4.69% | 0.37 | 0.497 |
| `kqvPOlGk` | SP5__GP1 | 1.94 | 1.61 | 17.1% | 11.87% | 4.81% | 0.41 | 0.499 |
| `9q8pMwwr` | SP3__ET1 | 2.07 | 1.83 | 15.6% | 12.21% | 4.95% | 0.41 | 0.515 |

## 前 8 条完整表达式

### `LLEG3OZL` — S1.84 / F1.35 / est 0.389

```
rank(0.35*signed_power(rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)),8) + 0.25*signed_power(rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)),8) + 0.3*signed_power(rank(ts_backfill(mdl26_sma_arm_country_rank,10)),8) + 0.1*rank(-1*ts_delta(close,10)/close))
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `blJQA7Rq` — S1.96 / F1.71 / est 0.404

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close)),12)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `xAVNWg2l` — S2.00 / F1.76 / est 0.420

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close)),10)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `E5NGLJ8r` — S2.04 / F1.80 / est 0.439

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close)),8)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `9q8pmaLe` — S1.70 / F1.35 / est 0.442

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_gpsfy1_pred_surps_v0_4963,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close)),10)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `O0RGVbad` — S1.91 / F1.42 / est 0.452

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.22*rank(-1*ts_delta(close,10)/close)),5)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `N1Lb81Kg` — S2.01 / F1.75 / est 0.454

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_12m,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close)),8)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

### `npmNQZM8` — S1.78 / F1.44 / est 0.461

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_gpsfy1_pred_surps_v0_4963,10)) + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.1*rank(-1*ts_delta(close,10)/close)),8)
```

settings: AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL

## 说明

- `est corr` 是本地日收益相关代理（平台≈本地+0.011），非平台 PROD_CORRELATION。
- 全部零 FAIL、`MATCHES_THEMES` 有 PASS 或 WARNING 记录、`UNSUBMITTED`。
- 高 p（≥8）多空比偏斜（如 L123/S367）但 `CONCENTRATED_WEIGHT` 全 PASS。
- 提交队列（优先 est 低且 F 高）：xAVNWg2l(p10,F1.76,0.420) → E5NGLJ8r(p8,F1.80,0.439) → blJQA7Rq(p12,F1.71,0.404) → kqvPG33z(p4,F1.85,0.496)。
- 若 SELF 仍撞：LLEG3OZL(内层p8,0.389) 与 N1Lb81Kg(EY12,p8,0.454) 是结构最岔开的备份。
- 403 被 PROD/SELF 拦不消耗每日额度，命中 ACTIVE 即停。