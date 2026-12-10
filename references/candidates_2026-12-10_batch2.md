# 批量2：高质量模板 × 档位扫描（2026-12-10）

围绕成功模式（PV 腿换 60d 高点位置 + signed_power）横向扩展 15 种内层模板 × 4 档 p(8/10/12/14)。
est corr = 对 8 条已提交 ACTIVE 的 PnL 相关 +0.011。全绿判据：S>=1.58/F>=1.0/DD-Ret<1/TO>=0.02/全 PASS。
est<=0.70 潜在可提交。

| aid | 模板 | p | S | F | TO | DD/Ret | est |
|---|---|---|---|---|---|---|---|
| KPv77E8x | P13_smooth | 14 | 1.93 | 1.92 | 0.148 | 0.43 | 0.370 |
| QPO7GQbr | P03_am90 | 14 | 1.95 | 1.90 | 0.153 | 0.43 | 0.370 |
| N1L77a2p | P14_span | 14 | 1.96 | 1.94 | 0.153 | 0.42 | 0.378 |
| KPv7G9bE | P01_am40 | 12 | 1.89 | 1.77 | 0.159 | 0.38 | 0.378 |
| 9q8X7J71 | P02_am60 | 12 | 1.92 | 1.84 | 0.152 | 0.39 | 0.384 |
| 3q1llvnZ | P15_multiscale | 12 | 1.92 | 1.83 | 0.155 | 0.41 | 0.385 |
| d5YjjRmJ | P13_smooth | 12 | 1.96 | 1.95 | 0.143 | 0.38 | 0.386 |
| wp3jaeY2 | P03_am90 | 12 | 1.97 | 1.92 | 0.148 | 0.39 | 0.386 |
| 9q8XXj2q | P14_span | 12 | 1.99 | 1.97 | 0.148 | 0.36 | 0.393 |
| 9q8XXZMe | P09_dual60 | 12 | 1.97 | 1.93 | 0.147 | 0.39 | 0.394 |
| QPO7GVaM | P01_am40 | 10 | 1.92 | 1.80 | 0.153 | 0.37 | 0.396 |
| 0mxwpgdk | P06_amlo60 | 10 | 1.93 | 1.85 | 0.146 | 0.37 | 0.399 |
| YP87vMmv | P02_am60 | 10 | 1.94 | 1.86 | 0.147 | 0.38 | 0.401 |
| d5Yjjr7K | P15_multiscale | 10 | 1.95 | 1.86 | 0.149 | 0.37 | 0.403 |
| kqvjjZXP | P13_smooth | 10 | 1.98 | 1.97 | 0.138 | 0.37 | 0.403 |
| LLE7GR9a | P03_am90 | 10 | 1.98 | 1.93 | 0.143 | 0.36 | 0.405 |
| kqvjj5Mg | P10_am60pv | 10 | 1.88 | 1.59 | 0.194 | 0.40 | 0.405 |
| omRqqLZ6 | P14_span | 10 | 2.01 | 2.00 | 0.143 | 0.35 | 0.411 |
| MPd77Mz8 | P09_dual60 | 10 | 1.99 | 1.94 | 0.142 | 0.39 | 0.411 |
| blJjQq96 | P01_am40 | 8 | 1.93 | 1.80 | 0.147 | 0.36 | 0.416 |
| omRqNGAJ | P06_amlo60 | 8 | 1.95 | 1.87 | 0.141 | 0.36 | 0.420 |
| j2ojr10o | P02_am60 | 8 | 1.95 | 1.86 | 0.141 | 0.37 | 0.422 |
| pwxjjezo | P15_multiscale | 8 | 1.96 | 1.87 | 0.143 | 0.36 | 0.424 |
| vRZjjVoQ | P10_am60pv | 8 | 1.90 | 1.61 | 0.186 | 0.40 | 0.424 |
| O0R77xk1 | P13_smooth | 8 | 2.00 | 1.99 | 0.133 | 0.36 | 0.424 |
| N1L7bO7e | P03_am90 | 8 | 1.99 | 1.93 | 0.137 | 0.34 | 0.426 |
| P0x772KJ | P14_span | 8 | 2.03 | 2.01 | 0.138 | 0.33 | 0.431 |
| mLdjjw0X | P09_dual60 | 8 | 2.01 | 1.96 | 0.136 | 0.38 | 0.431 |

## 表达式

### KPv77E8x (P13_smooth p14) est 0.370

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_mean(ts_arg_max(close,60),5))), 14)
```

### QPO7GQbr (P03_am90 p14) est 0.370

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,90))), 14)
```

### N1L77a2p (P14_span p14) est 0.378

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60)-ts_arg_min(close,60))), 14)
```

### KPv7G9bE (P01_am40 p12) est 0.378

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,40))), 12)
```

### 9q8X7J71 (P02_am60 p12) est 0.384

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60))), 12)
```

### 3q1llvnZ (P15_multiscale p12) est 0.385

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60)+ts_arg_max(close,20))), 12)
```

### d5YjjRmJ (P13_smooth p12) est 0.386

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_mean(ts_arg_max(close,60),5))), 12)
```

### wp3jaeY2 (P03_am90 p12) est 0.386

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,90))), 12)
```

### 9q8XXj2q (P14_span p12) est 0.393

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60)-ts_arg_min(close,60))), 12)
```

### 9q8XXZMe (P09_dual60 p12) est 0.394

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.05*rank(ts_arg_max(close,60)) + 0.05*rank(ts_arg_min(close,60))), 12)
```

### QPO7GVaM (P01_am40 p10) est 0.396

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,40))), 10)
```

### 0mxwpgdk (P06_amlo60 p10) est 0.399

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(low,60))), 10)
```

### YP87vMmv (P02_am60 p10) est 0.401

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60))), 10)
```

### d5Yjjr7K (P15_multiscale p10) est 0.403

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60)+ts_arg_max(close,20))), 10)
```

### kqvjjZXP (P13_smooth p10) est 0.403

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_mean(ts_arg_max(close,60),5))), 10)
```

### LLE7GR9a (P03_am90 p10) est 0.405

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,90))), 10)
```

### kqvjj5Mg (P10_am60pv p10) est 0.405

```
signed_power(rank(0.32*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.22*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.28*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60)) + 0.08*rank(-1*ts_delta(close,10)/close)), 10)
```

### omRqqLZ6 (P14_span p10) est 0.411

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60)-ts_arg_min(close,60))), 10)
```

### MPd77Mz8 (P09_dual60 p10) est 0.411

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.05*rank(ts_arg_max(close,60)) + 0.05*rank(ts_arg_min(close,60))), 10)
```

### blJjQq96 (P01_am40 p8) est 0.416

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,40))), 8)
```

### omRqNGAJ (P06_amlo60 p8) est 0.420

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(low,60))), 8)
```

### j2ojr10o (P02_am60 p8) est 0.422

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60))), 8)
```

### pwxjjezo (P15_multiscale p8) est 0.424

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60)+ts_arg_max(close,20))), 8)
```

### vRZjjVoQ (P10_am60pv p8) est 0.424

```
signed_power(rank(0.32*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.22*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.28*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60)) + 0.08*rank(-1*ts_delta(close,10)/close)), 8)
```

### O0R77xk1 (P13_smooth p8) est 0.424

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_mean(ts_arg_max(close,60),5))), 8)
```

### N1L7bO7e (P03_am90 p8) est 0.426

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,90))), 8)
```

### P0x772KJ (P14_span p8) est 0.431

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.10*rank(ts_arg_max(close,60)-ts_arg_min(close,60))), 8)
```

### mLdjjw0X (P09_dual60 p8) est 0.431

```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)) + 0.25*rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)) + 0.30*rank(ts_backfill(mdl26_sma_arm_country_rank,10)) + 0.05*rank(ts_arg_max(close,60)) + 0.05*rank(ts_arg_min(close,60))), 8)
```
