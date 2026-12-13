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


---

## 上线记录（2026-12-13 傍晚，§29）

**已提交并 ACTIVE：`P0xKQGwL`** —— `dateSubmitted=2026-12-13T04:42:13-05:00`（北京 17:42）

```
0.2600*signed_power(rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10)), 3)
+ 0.1800*rank(ts_backfill(mdl26_prsprise_f12m_earnings,10))
+ 0.1800*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10))
+ 0.1400*rank(ts_backfill(mdl26_arm_arm_country_rank,10))
+ 0.1200*rank(ts_backfill(star_arm_score,10))
+ 0.1200*rank(ts_backfill(star_arm_rec_nup_30,10))
```

AMR / TOP600 / d1 / SUBINDUSTRY / trunc 0.08 / decay 0

| 指标 | 值 |
|---|---|
| Sharpe | 2.17 |
| Fitness | **1.81**（低于自设 2.0 线，见下方说明） |
| Turnover | 15.20% |
| Returns | 10.59% |
| Drawdown | 7.03% |
| Margin | 13.9‱ |
| Σ倍率 | ×3.6（AMR/D1 ×3.0 + MODEL Pyramid ×1.6，按当期口径） |
| 本地 max 相关 | 0.695（vRZ6qQ9Q） |
| **PROD 真值** | **0.6645 PASS** |
| self / prod（上线后） | 0.6645 / 0.6645 |
| FAIL | 无 |

**为什么交 F1.81 而不是 F≥2.0**：今天所有 `F≥2.0` 的条目，要么 PROD 0.89–0.97（同族自占位），
要么依赖 2025-11 新字段（407 天 < 500 天）。`F≥2.0` 与 `PROD<0.7` 在 AMR 当前没有交集，
用户当轮显式要求当天必须交一条 ⇒ 按 SKILL 7.5 第 3 级降级提交。**这是折中，不是新标准。**

### 已作废：r26 那三条（等 2027-03 复活）

`rK981bxJ`（F2.04 / QF5.30 / PROD **0.6706 PASS**）、`leE1LAo2`（F2.02）、`2r9e1vYY`（F2.01）
全部死于「最年轻字段 407 天 < 500 天」。它们混的
`market_to_sales_ratio_last_quarter`、`global_percentile_rank_score` 等属于 2025-11-01 那批，
**2027-03 满 500 天后直接复测即可**（PROD 端点会随时间变化，需重读）。

### 今天否证的方向（不要重烧）

| 方向 | 结果 |
|---|---|
| r23 跨语义族（6 个语义，零/单估值腿） | F 全线 ≤1.63，且相关仍 0.72+（估值腿才是相关载体） |
| `Wj3V3pwx` 族改压缩（PS p=2/3、加权、加应计腿） | F 到 2.04，但与基座相关 0.965–1.000，必拦 |
| `KPv77E8x` 族外层压缩回撤（p14→3/2/线性） | F 1.82 封顶，相关 0.83，必拦 |
| r27 `star_arm` 各分项单独加权（营收/盈利/评级/7日/次要） | F 1.36–1.70，不如 `star_arm_score` + `rec_nup_30` 组合（1.81） |

## 下一窗口（ET 2026-12-14，北京 12-14 13:00 重置）—— 唯一一条合规候选

今天 21:40 把候选池按族重新扫了一遍（`scan_all.py`：本目录 + `d1212c` 共 80 条 F≥2.0 零 FAIL），
结论是 **AMR 的 PROD 分族而不是分结构**。mdl26 分析师修正族 66 条已被自身 12 条 ACTIVE 顶到
0.93–0.98；mdl31_a1 基本面估值族只有 0.57–0.70。详账本 §30。

### ① 明日首选 `e7NNnk96`（QF 5.38，全池最高）

```
signed_power(rank(rank(ts_backfill(-1*mdl31_a1_pricesales_last_qtr,10))
  + 0.5*rank(ts_backfill(-1*mdl31_a1_pb_prior_y,10))
  + rank(ts_backfill(mdl31_a1_gm_pct_last_qtr - mdl31_a1_gm_pct_prior_qtr,10))
        * rank(ts_backfill(mdl26_mstchg_pct_f12m_rnngs_60,10))), 8)
```
设置：AMR / TOP600 / d1 / **SECTOR** / trunc 0.08 / decay 0 / nanHandling OFF

| 指标 | 值 |
|---|---|
| Sharpe | 1.88 |
| Fitness | **2.07** |
| Turnover | 7.39% |
| Returns | 15.16% |
| Drawdown | 10.79% |
| Margin | 41.0‱ |
| Σ倍率 | ×2.6（AMR/D1 ×2.0 + MODEL Pyramid ×1.6，当期口径） |
| FAIL | 无 |
| **PROD 真值（21:48 测）** | **0.6941 PASS，余量仅 0.0059** |

### ② 顺延 `A1eLN8WE`（QF 5.23 / F 2.01 / PROD 0.6978，余量 0.0022）

与 ① 本地相关 **0.9793** ⇒ 同一注。仅当 ① 提交前 PROD 已 ≥0.7 时顶上。

### ③ 再顺延 `P0xPg6WE`（QF 4.81 / F 1.85 / PROD 0.5677，余量 0.132）

与 ① 相关 ≈0.84，交 ① 后大概率翻过 0.7。F 1.85 低于质量线，动它必须走 7.5 第 3 级降级并记录。

### 不要动的

- 66 条 mdl26 同族（`MPdznql6` 0.9390 / `58rebX9M` 0.9759 / `9q8m1zZ1` 0.9838）——已死。
- `P0x772KJ`（F 2.01，与 `A1eLN8WE` 本地相关仅 **0.225**）PROD **0.9637** —— 反证「本地低相关
  ≠ PROD 低」，PROD 对照的是平台全库。
- r26/r27 那 5 条新字段候选（408 天）——2027-03 解锁。
