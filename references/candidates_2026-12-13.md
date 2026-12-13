# AMR 候选存档（2026-12-13 · 定稿）

本轮从"权重微调"转向**聚合结构改造**，最终把 fitness 从 2.04 推到 **2.31**（+13%），
同时把最大回撤从 8.2% 压到 **6.8%**，主题倍率始终 **×3.6**。

全部为 `AMR / TOP600 / delay=1 / neutralization=INDUSTRY / decay=0 / truncation=0.08 /
nanHandling=ON`。字段全属 `model26`，最年轻 1686 天，preflight 全部 `GO`、`blockers=[]`。

| alpha | 压缩结构 | S | F | TO | Ret | DD | margin | 最大 ACTIVE 相关 |
|---|---|---|---|---|---|---|---|---|
| `MPdznql6` | PE2³ + PEH³ + CR^1.5 | 2.30 | **2.31** | 12.5% | 12.7% | 6.8% | 0.2025% | 待测 |
| `O0Rz2zXb` | PE2³ + PEH³ + CR² | 2.29 | **2.30** | 12.6% | 12.7% | 6.6% | 0.2018% | 待测 |
| `3q1P267P` | PE2³ + PEH² + CR² | 2.29 | **2.30** | 12.5% | 12.6% | 6.4% | 0.2022% | +0.535 |
| `O0RzgVrg` | PE2² + PEH² + CR² | 2.27 | **2.26** | 12.3% | 12.4% | 6.2% | 0.2030% | 待测 |
| `GrXzzlrO` | PEH² + CR²（PE2 线性） | 2.21 | **2.18** | 12.3% | 12.1% | 7.4% | 0.1975% | +0.554 |
| `N1LzL0dE` | 全线性六腿 + 营收 0.04（本轮起点） | 2.17 | **2.12** | 12.2% | 12.0% | 8.2% | — | +0.551 |

## 核心结构变化

起点（全线性）→ 终点（三条估值/排名腿做幂压缩）：

### PE2³ + PEH³ + CR^1.5 — `MPdznql6`

```text
0.2600*signed_power(rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10)), 3) + 0.1900*rank(ts_backfill(mdl26_prsprise_pct_f12m_earnings,10)) + 0.0400*rank(ts_backfill(mdl26_prsprise_pct_f12m_revenue,10)) + 0.2300*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10)) + 0.1400*signed_power(rank(ts_backfill(-1*mdl26_median_historical_f12m_pe,10)), 3) + 0.1400*signed_power(rank(ts_backfill(mdl26_arm_arm_country_rank,10)), 1.5)
```

### PE2³ + PEH³ + CR² — `O0Rz2zXb`

```text
0.2600*signed_power(rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10)), 3) + 0.1900*rank(ts_backfill(mdl26_prsprise_pct_f12m_earnings,10)) + 0.0400*rank(ts_backfill(mdl26_prsprise_pct_f12m_revenue,10)) + 0.2300*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10)) + 0.1400*signed_power(rank(ts_backfill(-1*mdl26_median_historical_f12m_pe,10)), 3) + 0.1400*signed_power(rank(ts_backfill(mdl26_arm_arm_country_rank,10)), 2)
```

### PE2³ + PEH² + CR² — `3q1P267P`

```text
0.2600*signed_power(rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10)), 3) + 0.1900*rank(ts_backfill(mdl26_prsprise_pct_f12m_earnings,10)) + 0.0400*rank(ts_backfill(mdl26_prsprise_pct_f12m_revenue,10)) + 0.2300*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10)) + 0.1400*signed_power(rank(ts_backfill(-1*mdl26_median_historical_f12m_pe,10)), 2) + 0.1400*signed_power(rank(ts_backfill(mdl26_arm_arm_country_rank,10)), 2)
```

### PE2² + PEH² + CR² — `O0RzgVrg`

```text
0.2600*signed_power(rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10)), 2) + 0.1900*rank(ts_backfill(mdl26_prsprise_pct_f12m_earnings,10)) + 0.0400*rank(ts_backfill(mdl26_prsprise_pct_f12m_revenue,10)) + 0.2300*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10)) + 0.1400*signed_power(rank(ts_backfill(-1*mdl26_median_historical_f12m_pe,10)), 2) + 0.1400*signed_power(rank(ts_backfill(mdl26_arm_arm_country_rank,10)), 2)
```

### PEH² + CR²（PE2 线性） — `GrXzzlrO`

```text
0.2600*rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10)) + 0.1900*rank(ts_backfill(mdl26_prsprise_pct_f12m_earnings,10)) + 0.0400*rank(ts_backfill(mdl26_prsprise_pct_f12m_revenue,10)) + 0.2300*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10)) + 0.1400*signed_power(rank(ts_backfill(-1*mdl26_median_historical_f12m_pe,10)), 2) + 0.1400*signed_power(rank(ts_backfill(mdl26_arm_arm_country_rank,10)), 2)
```

### 全线性六腿 + 营收 0.04（本轮起点） — `N1LzL0dE`

```text
0.2600*rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10)) + 0.1900*rank(ts_backfill(mdl26_prsprise_pct_f12m_earnings,10)) + 0.0400*rank(ts_backfill(mdl26_prsprise_pct_f12m_revenue,10)) + 0.2300*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10)) + 0.1400*rank(ts_backfill(-1*mdl26_median_historical_f12m_pe,10)) + 0.1400*rank(ts_backfill(mdl26_arm_arm_country_rank,10))
```

## 压缩规律（本轮核心发现，已实测 40 余条）

把单腿包成 `signed_power(rank(ts_backfill(x,10)), p)`，p 的作用**取决于信号类型，不是权重高低**：

| 腿 | 类型 | 线性 | p=2 | p=3 | p=1.5 | 结论 |
|---|---|---|---|---|---|---|
| PE_fy2（权重 0.26） | 估值·连续右偏 | F2.12 | 2.26 | **2.30** | — | 压缩越强越好，p=3 见顶 |
| PE_hist（权重 0.14） | 估值·连续右偏 | F2.12 | 2.18 | **2.30** | — | p=3 优于 p=2 |
| ARM_rank（权重 0.14） | 排名·有界 | F2.12 | **2.18** | 2.16 | 2.20 | p=2 最优，p=1.5 已过 |
| PSPCT（权重 0.19） | 惊喜度·已标准化 | F2.12 | — | — | 2.25 | 中性偏负，别压 |
| UP 人数（权重 0.23） | 离散计数·有界 | F2.12 | **2.05** | — | 2.26 | 平方有害，温和压缩中性 |
| revenue pct（权重 0.04） | 惊喜度·低权重 | F2.12 | 2.26 | — | — | 中性 |

**机理**：`rank` 值域 [0,1]，p>1 把分布压向 0，只保留接近 1 的极端分位。
估值类变量右偏严重、中段多为噪声，极端便宜才是信号 → 压缩纯粹去掉噪声；
计数类变量中间值本身有效（3 个分析师上调 ≠ 噪声）→ 压缩等于丢信息。

**换手约束是上限来源**：PE_fy2 用 p=4 时 TO 从 12.5% 升到 12.7%，越过 `max(TO,0.125)`
地板，F 反而回落到 2.29；p=5 掉到 2.27。**p=3 恰好把 TO 压在 12.5% 地板线上，是结构上限。**

## 提交建议

首选 **`MPdznql6`**（F2.31，全账户最高）；若偏好更低回撤，选 `3q1P267P`（DD6.4%，
且已测得相关 +0.535 为近期最低，SELF_CORRELATION 风险最小）。

注意：这几条彼此结构高度相似，PnL 相关会很高，**不宜在同一天连续提交**，
建议按日分散，并优先与账户已有 ACTIVE 的低相关者搭配。

---

## 提交结果（2026-12-13 12:54）

| alpha | 状态 | PROD | self | 备注 |
|---|---|---|---|---|
| `MPdznql6` | 被拒 | 0.7271 | — | 未耗额度，本族全部撞 PROD |
| **`vRZ6qQ9Q`** | **ACTIVE** | **0.6784** | 0.5349 | 加相对基准反转腿后破局 |

### 已上线：`vRZ6qQ9Q`

```text
0.2340*signed_power(rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10)), 3)
+ 0.1710*rank(ts_backfill(mdl26_prsprise_pct_f12m_earnings,10))
+ 0.0360*rank(ts_backfill(mdl26_prsprise_pct_f12m_revenue,10))
+ 0.2070*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10))
+ 0.1260*signed_power(rank(ts_backfill(-1*mdl26_median_historical_f12m_pe,10)), 3)
+ 0.1260*signed_power(rank(ts_backfill(mdl26_arm_arm_country_rank,10)), 1.5)
+ 0.1000*rank(-1*ts_backfill(mdl26_chng_rltv_t_cntry_bnchmrk_30,10))
```

settings：AMR / TOP600 / delay=1 / decay=0 / INDUSTRY / truncation=0.08
指标：S **2.40** / F **2.23** / Ret 13.80% / TO 15.95% / DD 6.62% / Margin 17.3‱ / ×3.6

### 下一个提交窗口的备选

| alpha | PROD | S | F | TO | DD | 签名 |
|---|---|---|---|---|---|---|
| `wp3Px8Kd` | **0.6591** | 2.18 | 2.12 | 13.5% | 7.2% | 平滑反转腿，低换手 |
| `58rebX9M` | 待测 | 2.24 | 2.06 | 15.7% | 7.3% | 绝对动量反转 |
| `leEG95ol` | 0.7296 | 2.18 | 2.14 | 12.4% | **6.1%** | PROD 超线，不可交 |

> 后续同族版本会同时撞 self 与 prod。提交前**两个端点都要读**。
