# 正交提交队列（2026-12-10 深夜，AMR/D1/TOP600，零额度挖掘）

## 结论

对历史全部 **110 条**已验证全绿候选做本地 PnL 相关矩阵（GET pnl_series，**零仿真额度**），
发现候选高度同源：`est<=0.56` 的 41 条安全池里，互相关 <0.60 的**最多只能挑出 4 条正交候选**。
这 4 条就是接下来 4 天（每天 1 条提交）互不撞 `SELF_CORRELATION` 的最优队列。

## 为什么这次是零额度

- 仿真缓存 `simulation_cache.jsonl` 只是 expr→id 映射，无指标；真正的指标散落在 8 个 `full_*.json`。
- 合并 + 去重（按 alpha_id）后得到 110 条全绿；每条拉一次 PnL（GET，不计费）算日收益相关。
- 全程没有 `POST /simulations`，额度未动。

## 参考集（AMR ACTIVE，8 条）

ZYgEqg11, Wj3V3pwx, QPOE7wqr, j2o1vXZe, 783XjYY8, vRZz35PG, N1L6JKRX, Wj3wX3Zk

## 正交提交队列（互相关 < 0.60，按提交优先级）

| # | alpha_id | 结构 | S | F | TO | Ret | DD | DD/Ret | est corr | 最相似 ACTIVE |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | `LLEG3OZL` | SPIN8__ET1（内层 signed_power p8） | 1.84 | 1.35 | 22.1% | 11.97% | 8.58% | 0.72 | **0.389** | vRZz35PG |
| 2 | `9q8pmaLe` | SP10__GP1（外层 p10 + GP1 惊喜腿） | 1.70 | 1.35 | 19.4% | 12.23% | 7.70% | 0.63 | 0.442 | Wj3V3pwx |
| 3 | `LLEGKKe1` | GZ industry ×3腿（行业内正交） | 1.72 | 1.52 | 11.6% | 9.80% | 9.40% | 0.96 | 0.533 | j2o1vXZe |
| 4 | `E5NGzq90` | SP4__MSCU（PB 换 MSCU 价值腿） | 1.82 | 1.52 | 15.1% | 10.52% | 6.33% | 0.60 | 0.542 | Wj3V3pwx |

四条两两最大互相关 0.583~0.587（均 <0.60），给 `SELF_CORRELATION < 0.7` 留了余量。

### 表达式

**1. `LLEG3OZL`** — S1.84 / F1.35 / est 0.389
```
rank(0.35*signed_power(rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)),8)
   + 0.25*signed_power(rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)),8)
   + 0.3*signed_power(rank(ts_backfill(mdl26_sma_arm_country_rank,10)),8)
   + 0.1*rank(-1*ts_delta(close,10)/close))
```

**2. `9q8pmaLe`** — S1.70 / F1.35 / est 0.442
```
signed_power(rank(0.35*rank(ts_backfill(earnings_to_price_yield_smartest_year2,10))
   + 0.25*rank(ts_backfill(anl10_gpsfy1_pred_surps_v0_4963,10))
   + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10))
   + 0.1*rank(-1*ts_delta(close,10)/close)),10)
```

**3. `LLEGKKe1`** — S1.72 / F1.52 / est 0.533
```
rank(0.35*group_zscore(rank(ts_backfill(earnings_to_price_yield_smartest_year2,10)),industry)
   + 0.25*group_zscore(rank(ts_backfill(anl10_ebtfy1_pred_surps_v0_4886,10)),industry)
   + 0.3*group_zscore(rank(ts_backfill(mdl26_sma_arm_country_rank,10)),industry)
   + 0.1*rank(-1*ts_delta(close,10)/close))
```

**4. `E5NGzq90`** — S1.82 / F1.52 / est 0.542
```
signed_power(rank(0.35*rank(ts_backfill(-1*market_to_sales_ratio_current,10))
   + 0.25*rank(ts_backfill(asset_impairment_risk_score_2,10))
   + 0.3*rank(ts_backfill(mdl26_sma_arm_country_rank,10))
   + 0.1*rank(-1*ts_delta(close,10)/close)),4)
```

settings 全部：AMR/TOP600/d1, INDUSTRY, trunc 0.08, decay 0, nanHandling ON, FULL。

## 结构诊断：为什么只有 4 条

对 456 条历史全绿表达式做算子覆盖统计：

- `rank` 456/456、`ts_backfill` 453/456、`ts_delta` 453/456 —— 三算子垄断。
- `signed_power` 43、`group_zscore` 5、`winsorize` 5、`hump` 2、`trade_when` 2。
- **从未出现**：`regression_neut`、`ts_zscore`、`ts_regression`、`ts_skewness`、`ts_kurtosis`、
  `ts_delta(ts_delta())`、`ts_corr`、`ts_argmax` —— 全为 0。

⇒ 过去所有候选是同一方言的参数点（§14.1 的病根）。要拿到第 5 条正交候选，必须换方言，
而不是继续在同一骨架上调权重。

## 说明

- `est corr` 是本地日收益相关代理（平台 ≈ 本地 + 0.011），**不是**平台 `PROD_CORRELATION`。
- 全部 `UNSUBMITTED`，零 FAIL，`MATCHES_THEMES` 有 PASS 记录。
- 提交被 PROD/SELF 403 拦不消耗每日额度，命中 ACTIVE 即停。
- 数据文件：`offline_pool.json`（110 候选全表 + 41 安全池 + 相关矩阵）。
