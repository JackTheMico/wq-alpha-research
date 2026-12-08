# WQ Alpha 候选台账 — 2026-12-05

设置基线（全部候选共用，与 12-04 的 8 条一致）：

```
region=EUR universe=TOPCS1600 delay=1 neutralization=INDUSTRY decay=0
truncation=0.08 pasteurization=ON unitHandling=VERIFY nanHandling=OFF
startDate=2014-01-01 endDate=2023-12-31 maxTrade=OFF maxPosition=OFF
```

> **⚠️ `nanHandling=OFF` 是硬要求。** 脚本 `wq_api.py` 默认 ON，ON 会系统性吃掉约 0.6 Sharpe
> （同表达式实测：OFF 1.83 / ON 1.19）。所有扫描命令必须显式 `--nan-handling OFF`。

---

## 一、w18 新增候选（其他财务口径估计值，实跑 62 条 → 42 个唯一 alpha）

表达式统一为 `group_rank(ts_zscore(F, 250), industry)`。

| alpha | S | F | TO | DD | margin | 2Y | CLUSTER | 字段 |
|---|---|---|---|---|---|---|---|---|
| **`A1e1037g`** | **1.83** | **1.34** | 4.1% | 6.3% | 0.0033 | WARNING | **PASS** | `anl4_sadaf_netprofit_mean` |
| `MPdP1xQr` | 1.76 | 1.26 | 4.0% | 6.6% | 0.0032 | WARNING | WARNING | `anl4_sadaf_netprofit_median` |
| `1YOYw3YK` | 1.69 | 1.20 | 4.0% | 6.6% | 0.0031 | WARNING | WARNING | `anl4_fs_detail_estimates_advanced_af_nd_ebitda_mean` |
| `kqvqjpEk` | 1.66 | 1.18 | 4.1% | 6.0% | 0.0031 | WARNING | WARNING | `anl4_fs_detail_estimates_advanced_af_nd_epsa_mean` |
| `58r8lxPJ` | 1.64 | 1.15 | 3.9% | 6.5% | 0.0031 | WARNING | WARNING | `anl4_fs_detail_estimates_advanced_af_nd_ebitda_median` |
| `9q8qVRrV` | 1.62 | 1.14 | 4.1% | 5.9% | 0.0030 | WARNING | WARNING | `anl4_sadaf_netprofita_mean` |
| `npmp79LE` | 1.61 | 1.12 | 4.0% | 6.1% | 0.0030 | WARNING | WARNING | `anl4_fs_detail_estimates_advanced_af_nd_epsa_median` |
| `vRZRmvmw` | 1.59 | 1.10 | 4.0% | 6.0% | 0.0030 | WARNING | WARNING | `anl4_sadaf_netprofita_median` |

**`A1e1037g` 是本次最优**：Sharpe 与 12-04 的 `blxwoxMN` 持平（1.83），
但它是**唯一连 CLUSTER_TEST 都 PASS（1.61）**的，且同为 WARNING 级 2Y。
乘数：EUR/D1 TOPCS1600 Theme x2.0 + EUR/D1/ANALYST Pyramid Theme x1.3 = **2.6x**。

**突破意义**：`ebitda` / `epsa` 两族首次打通（此前只有 netprofit/netprofita）。
说明「分析师预期修正」这个引擎可以沿**财务口径**横向铺开，不是单一字段的偶然。

### SubU FAIL 但 Sharpe 更高（换 SUBINDUSTRY 中性化可救）

| alpha | S | F | SubU(比值/门槛) | 字段 |
|---|---|---|---|---|
| `7838jxk2` | **1.81** | 1.33 | 0.95 / 0.93 | `..._advanced_af_nd_epsr_mean` |
| `A1e1lXjl` | 1.75 | 1.28 | 0.86 / 0.93 | `..._basic_af_nd_eps_mean` |
| `omRmqnm2` | 1.72 | 1.22 | 0.82 / 0.93 | `..._advanced_af_nd_epsr_median` |
| `vRZRj25G` | 1.68 | 1.19 | 0.76 / 0.93 | `..._basic_af_nd_eps_median` |
| `XgVg7kgx` | 1.56 | 1.07 | 0.76 / 0.93 | `..._advanced_af_nd_ptp_mean` |
| `d5Y5jJkJ` | 1.55 | 1.12 | 0.69 / 0.93 | `est_12m_eps_median` |
| `rK9K5Wod` | 1.55 | 1.12 | 0.67 / 0.93 | `est_12m_eps_mean` |

`7838jxk2`（epsr_mean，S 1.81）只差 0.02 就能过 SubU，值得优先换中性化重试。

---

## 二、★ 字段别名表（重要：避免重复烧额度）

同一个 alpha_id 会对应两个不同字段名 —— 这些是**平台别名，不是独立信号**。
w18 的 62 条里有 **20 组别名**，实际只有 42 个独立 alpha。

| 长名（`anl4_fs_detail_estimates_advanced_af_nd_*`） | 别名 |
|---|---|
| `..._af_nd_netprofit_mean` | `anl4_sadaf_netprofit_mean` |
| `..._af_nd_netprofit_median` | `anl4_sadaf_netprofit_median` |
| `..._af_nd_netprofita_mean` | `anl4_sadaf_netprofita_mean` |
| `..._af_nd_ebitda_mean` | `anl4_sadaf_ebitda_mean` |
| `..._af_nd_epsa_mean` | `anl4_sadaf_epsa_mean` |
| `..._af_nd_epsr_mean` | `anl4_sadaf_epsr_mean` |
| `..._af_nd_ptp_mean` | `anl4_sadaf_ptp_mean` |
| `..._af_nd_ptpr_mean` | `anl4_sadaf_ptpr_mean` |
| `..._af_nd_cff_mean` | `anl4_sadaf_cff_mean` |
| `..._af_nd_capex_mean` | `anl4_sadaf_capex_mean` |
| `anl4_fs_detail_estimate_advanced_1qf_v4_nd_*` | `anl4_adz_*` |
| `anl4_fs_detail_estimates_basic_af_nd_eps_mean` | `anl4_af_eps_mean` |
| `anl4_fs_detail_estimates_basic_qf_v4_nd_eps_mean` | `anl4_qfv4_eps_mean` |

**⇒ 生成变体前必须按「去掉 `anl4_sadaf_` / `anl4_adz_` 前缀后的尾部」去重**，
否则一半额度是重复劳动。

---

## 三、w17 结论：零字段池的真实天花板（305 条，nanHandling OFF）

| 结论 | 数据 |
|---|---|
| 达标（S≥1.58 & F≥1.0 & SubU PASS）| **仅 1 条** `vRZRmvmw` S 1.59 |
| ON → OFF 增益 | 最高分 0.93 → 1.59（**+0.66**）|
| 第二名 | `anl4_fs_detail_estimates_basic_af_nd_cfps_mean`（每股现金流）S 1.21 |
| 形态相似度族最好 | `flipped_downward_scallop_mid_similarity_2` S 0.88 |
| 零字段池 S≥1.0 字段 | 仅 3 个，全部属 "Analyst Estimate Data for Equity" |

**⇒ 零 alphaCount 这 361 个字段已榨干，放宽到 ≤80 立刻出 8 条候选。**

---

## 四、★★ w20b + w22：双引擎组合——本轮最大突破，全项 PASS

### 4.1 `JjojoqAE` —— 当前最强候选（所有可判定项全绿）

```
0.6 * group_rank(ts_zscore(anl4_sadaf_netprofit_mean, 250), industry)
+ 0.4 * group_rank(buyback_yield_relative_component_rank_d1, industry)
```

| 指标 | 值 | 判定 |
|---|---|---|
| Sharpe | **2.18** | **PASS**（限 1.58）|
| Fitness | **1.78** | **PASS**（限 1.0）|
| Turnover | 4.48% | 正常 |
| Drawdown / Returns | 5.73% / 8.37% | 健康（DD < Ret）|
| margin | 0.00374 | 远超 0.0010 质量线 |
| long / short | 532 / 542 | 完全平衡 |
| CONCENTRATED_WEIGHT | **PASS** | |
| LOW_SUB_UNIVERSE_SHARPE | **PASS 1.28 / 1.16** | |
| **IS_LADDER_SHARPE** | **PASS 2.45 / 2.02** | ← 此前 8 条候选全部卡死在这 |
| **CLUSTER_TEST** | **PASS 1.90 / 1.58** | |
| **LOW_ROBUST_UNIVERSE_SHARPE** | **PASS 1.14 / 0.70** | ← 此前从未通过 |
| MATCHES_THEMES / PYRAMID | PASS | EUR/D1 TOPCS1600 Theme x2.0 + MODEL Pyramid x1.3 |
| SELF / PROD_CORRELATION | PENDING | 只能在提交时得真值 |

**对比单腿**：`A1e1037g`（同为 anl4_netprofit_mean）S 1.83、IS_LADDER 不出现、ROBUST 未通过。
组合后 **S +0.35、IS_LADDER 变为 PASS 2.45、ROBUST 从 FAIL 变 PASS 1.14**。

### 4.2 权重扫描（全部 S ≥ 2.0）

| alpha | 权重 anl4:回购 | S | F | TO | mgn | SubU | IS_LADDER |
|---|---|---|---|---|---|---|---|
| **`JjojoqAE`** | **0.6 : 0.4** | **2.18** | 1.78 | 4.5% | 0.00374 | PASS 1.28 | **PASS 2.45** |
| `qMOMO8aA` | 0.5 : 0.5 | 2.18 | 1.79 | 4.4% | 0.00389 | PASS 1.32 | PASS 2.06（余量仅 0.04）|
| `QPOPOMRg` | 0.7 : 0.3 | 2.12 | 1.70 | 4.4% | 0.00360 | PASS 1.22 | WARNING 1.55 |
| `3q1q1wKO` | 0.4 : 0.6 | 2.11 | 1.69 | 4.0% | 0.00404 | PASS 1.32 | **PASS 2.24** |
| `GrXrXPR3` | 三腿 0.5/0.3/0.2 | 2.05 | 1.72 | 5.8% | 0.00303 | PASS 1.18 | FAIL 1.50 |
| `RR9R9Mxd` | 0.8 : 0.2 | 2.03 | 1.58 | 4.4% | 0.00347 | PASS 1.15 | WARNING 1.26 |

**规律**：回购权重 0.4–0.6 是甜区。加第三腿（机构）反而把 IS_LADDER 打回 FAIL。

### 4.3 回购收益率单腿（`2r9rmKEZ` 及其变体）

| 表达式 | S | TO | 2Y | margin |
|---|---|---|---|---|
| `group_rank(bb, sector)` | **1.27** | 2.1% | **PASS 2.50** | 0.00441 |
| `group_rank(bb_score_main, industry)` | 1.19 | 2.1% | **PASS 2.48** | 0.00412 |
| `group_rank(bb_tm60, industry)` | 1.16 | 1.6% | **PASS 2.52** | **0.00519** |
| `group_rank(bb, subindustry)` | 1.18 | 2.0% | **PASS 2.56** | 0.00375 |
| `group_rank(bb, industry)` | 1.20 | 2.0% | **PASS 2.48** | 0.00429 |
| ❌ `group_rank(ts_zscore(bb,250), industry)` | **−0.09** | 6.6% | FAIL | −0.00007 |

**关键**：回购收益率**不能做 ts_zscore**（S 由 1.20 掉到 −0.09）—— 它本身就是相对排名字段，
纵向标准化会破坏其截面含义。必须用**纯水平 `group_rank`**。

### 4.4 彻底无效（不必再投入）

| 族 | 最好 S | 备注 |
|---|---|---|
| ESG scores（309 字段，含 E/S/G 配对）| **−0.11** | EUR 上无信号 |
| Fundamental Scores（`*_derivative`，cov 1.00）| 0.40 | |
| Merton 违约距离 / 信用风险 | 0.17 | |
| 内部人交易（比率、金额、平滑 20/60/250 天）| 0.80 | 金额差 S 2.81 但 TO 170% + 仅持 6 只，假信号 |
| 机构买卖家数 | 0.91 | 可作组合腿但单独不达标 |

### 4.5 w23 组合深化：`pwxwZjpj` 成为新最优（S 2.21、F 1.86、TO 仅 3.5%）

```
0.6 * group_rank(ts_zscore(anl4_sadaf_netprofit_mean, 500), industry)
+ 0.4 * group_rank(buyback_yield_relative_component_rank_d1, sector)
```

| 指标 | `pwxwZjpj` | 对比 `JjojoqAE` |
|---|---|---|
| Sharpe | **2.21** | 2.18 |
| Fitness | **1.86** | 1.78 |
| **Turnover** | **3.5%** | 4.5% |
| **margin** | **0.00506** | 0.00374 |
| SubU | PASS 1.30 / 1.16 | PASS 1.28 |
| **IS_LADDER** | **PASS 2.51** | PASS 2.45 |

**两处改进**：① 主腿窗口 250 → **500**（换手从 4.5% 降到 3.5%，margin 从 3.77‱ 升到 5.06‱）；
② 回购腿中性化 industry → **sector**（单腿 S 1.20 → 1.27）。

### 4.6 w23 权重 / 副腿 / 主腿全表（S ≥ 2.1）

| alpha | 配置 | S | F | TO | margin | LADDER |
|---|---|---|---|---|---|---|
| `0mxm6oEK` | 回购 sector，权重 0.5 | **2.23** | 1.85 | 4.4% | 0.00392 | PASS 2.02（压线）|
| **`pwxwZjpj`** | **主腿 w500 + 回购 sector，0.6** | **2.21** | 1.86 | **3.5%** | **0.00506** | **PASS 2.51** |
| `xAVAWMxJ` | 回购 sector，权重 0.6 | 2.20 | 1.81 | 4.5% | 0.00377 | PASS 2.44 |
| `O0R0Vex1` | 回购 tm60 平滑，0.6 | 2.20 | 1.81 | 4.3% | 0.00396 | PASS 2.44 |
| `1YOYPwKK` | 回购 tm60 平滑，0.5 | 2.20 | 1.82 | 4.1% | 0.00419 | PASS 2.09 |
| `qMOM3bXA` | 主腿 w250 + 回购 industry，0.55 | 2.19 | 1.80 | 4.4% | 0.00381 | PASS 2.52 |
| — | 主腿 w500 + 回购 industry，0.6 | 2.18 | 1.83 | 3.5% | 0.00502 | PASS 2.51 |
| — | 主腿 = netprofit+ebitda 平均 | 2.15 | 1.81 | 4.8% | 0.00372 | **FAIL 1.16** |
| — | 主腿窗口 120 | 2.04 | 1.57 | 6.6% | 0.00224 | **FAIL 1.48**（SubU 也 FAIL）|

**规律**：
- 主腿窗口 **500 最优**（250 略低，120 直接崩到 FAIL）
- 双字段平均（netprofit+ebitda）**反而让 LADDER FAIL** —— 保持单字段
- 回购权重 0.4–0.6 均在甜区；`0mxm6oEK` 的 S 2.23 最高，但 LADDER 2.02 只压线 0.00，风险高

### 4.7 无效字段名（避免再浪费额度）

- ❌ `ev_ebitda_relative_component_rank_d1` —— **字段不存在**（`Attempted to use unknown variable`）
  该族实际存在的是 `ev_ebitda_relative_score` / `ev_ebitda_relative_score_float` / `ev_ebitda_relative_score_main`

### 4.8 ★ w24：两条并行最优路线（S 2.33 / 质量 5.57‱）

#### 路线 A —— 三腿含技术面：`j2o2JNlj`（Sharpe 最高）

```
0.55 * group_rank(ts_zscore(anl4_sadaf_netprofit_mean, 500), industry)
+ 0.3 * group_rank(buyback_yield_relative_component_rank_d1, sector)
+ 0.15 * rank(ts_zscore(flipped_downward_scallop_mid_similarity_2, 250))
```

| 指标 | 值 |
|---|---|
| Sharpe | **2.33** |
| **Fitness** | **2.02**（首次突破 2.0 质量线）|
| Turnover | 7.9%（偏高）|
| margin | 0.00237（合格但偏低）|
| SubU / LADDER / CLUSTER | PASS 1.37 / PASS 2.57 / PASS 1.94 |

**第三腿是形态相似度（技术面）**——与 anl4 分析师预期、回购收益率在经济学上完全正交。
`flipped_downward_scallop_mid_similarity_2` 单腿仅 S 0.88、TO 12.5%，但作为 0.15 小权重腿
反而提升组合 Sharpe 0.12 并降低相关性。

#### 路线 B —— 双腿纯基本面：`VkZkRQ9Y`（成本覆盖最好）

```
0.5 * group_rank(ts_zscore(anl4_sadaf_netprofit_mean, 500), industry)
+ 0.5 * group_rank(ts_mean(buyback_yield_relative_component_rank_d1, 60), sector)
```

| 指标 | 值 |
|---|---|
| Sharpe | 2.26 |
| Fitness | 1.92 |
| **Turnover** | **3.3%**（全场最低）|
| **margin** | **0.00557**（5.57‱，全场最高）|
| SubU / LADDER / CLUSTER | PASS 1.41 / PASS 2.20 / PASS 1.91 |

#### 如何取舍

| 场景 | 选择 |
|---|---|
| 要最高 Sharpe / 达到 F≥2.0 质量线 | **`j2o2JNlj`**（2.33 / F 2.02）|
| 要实盘成本覆盖 / 低换手 | **`VkZkRQ9Y`**（mgn 5.57‱、TO 3.3%）|

两者 margin 相差 **2.35 倍**。若只能提交一条且重视实盘稳健性，`VkZkRQ9Y` 更优；
若目标是 Value Factor 评分（F ≥ 2.0 有加成），`j2o2JNlj` 更优。

#### w24 复现验证（重要）

`pwxwZjpj`（w23 的 `main_np500_sec|0.6`）在 w24 中作为 `win500|np` 重跑，
结果 **S 2.21 / F 1.86 / TO 3.5% / mgn 0.00506 / LADDER 2.51** —— 与 w23 完全一致。
**⇒ 平台结果是确定性的，可放心复现与比较。**

### 4.9 主腿窗口扫描（决定性的参数）

| 窗口 | S | TO | margin | LADDER |
|---|---|---|---|---|
| 350 | 2.16 | 3.9% | 0.00433 | PASS 2.35 |
| **500** | **2.21** | 3.5% | 0.00506 | PASS 2.51 |
| 750 | 2.09 | 3.2% | 0.00550 | PASS 2.28 |
| 1000 | 2.00 | 2.9% | 0.00569 | WARN 1.52 |
| 1500 | 1.94 | 2.7% | 0.00592 | WARN 1.35 |

**500 是 Sharpe 峰值；窗口越长 margin 越高但 Sharpe 与 LADDER 双降。**
（对照：主腿窗口 120 时 S 2.04 但 SubU 与 LADDER 双 FAIL）

### 4.10 算子复杂度硬约束（新发现的坑）

三腿组合时若副腿含 `ts_mean`，算子复杂度会到 **9.5 > 上限 8.0**：
```
A = group_rank(ts_zscore(F, 500), industry)      # 时序1 + 截面1
B = group_rank(ts_mean(F, 60), sector)           # 时序1 + 截面1
T = rank(ts_zscore(F, 250))                      # 时序1 + 截面1(rank)
→ 复杂度 9.5，超限
```
**对策**：三腿组合时副腿去掉 `ts_mean` 平滑，改用纯水平（`B2`）。
平滑留给双腿组合（`VkZkRQ9Y` 就是双腿 + 平滑，复杂度合规）。

### 4.11 ★★ w26–w27 精调：最终最优候选清单

#### 三条主线的最优解

| alpha | S | F | TO | margin | LADDER | 定位 |
|---|---|---|---|---|---|---|
| `rK9KqWv1` | **2.39** | **2.07** | 8.8% | 0.00214 | PASS 2.30 | Sharpe 最高的平衡型 |
| **`58r8mvoN`** | **2.38** | **2.06** | **6.2%** | **0.00303** | **PASS 2.43** | ★ **最佳推荐** |
| `A1e1p3Ze` | 2.38 | 2.06 | 8.1% | 0.00232 | PASS 2.29 | |
| `58r8m2l6` | 2.37 | 2.05 | 6.2% | 0.00304 | PASS 2.36 | |
| `wp3pdv9x` | 2.36 | **2.01** | **5.8%** | **0.00314** | PASS 2.43 | 成本覆盖最优 |
| `wp3pAvKp` | **2.51** | **2.24** | 10.7% | 0.00187 | PASS 2.28 | Sharpe 绝对最高 |
| `VkZkRQ9Y` | 2.26 | 1.92 | **3.3%** | **0.00557** | PASS 2.20 | 纯双腿、换手最低 |

#### `58r8mvoN`（最佳推荐，S 2.38 / F 2.06）

```
0.42 * group_rank(ts_zscore(anl4_sadaf_netprofit_mean, 500), industry)
+ 0.48 * group_rank(buyback_yield_relative_component_rank_d1, sector)
+ 0.1 * rank(ts_zscore(descending_scallop_similarity_95th_percentile_h40w, 250))
```

- SubU PASS 1.48、LADDER PASS 2.43、CLUSTER PASS 1.9+、ROBUST PASS
- 相比 `wp3pAvKp`（S 2.51）：Sharpe 低 0.13，但 **TO 从 10.7% 降到 6.2%、margin 从 1.87‱ 升到 3.03‱（+62%）**
- 是「S ≥ 2.35 且 margin ≥ 3‱」的**唯一交集区**

### 4.12 ★ 决定性规律：副腿权重要高于主腿

| 权重结构（主:副:技术）| S | TO | margin |
|---|---|---|---|
| 0.50 : 0.40 : 0.10 | 2.34 | 6.1% | 0.00305 |
| **0.42 : 0.48 : 0.10** | **2.38** | 6.2% | 0.00303 |
| 0.45 : 0.45 : 0.10 | 2.37 | 6.2% | 0.00304 |
| 0.48 : 0.42 : 0.10 | 2.36 | 6.1% | 0.00305 |
| 0.52 : 0.38 : 0.10 | 2.32 | 6.0% | 0.00306 |

**回购腿权重 ≥ 主腿时 Sharpe 更高**（0.42:0.48 比 0.5:0.4 高 0.04）。
原因：回购单腿虽然 S 只有 1.27，但换手 2%、2Y 2.48、与 anl4 正交 —— 它的**风险调整质量**更高。
`wp3pdv9x` 更极端（归一化后 A 35.7% / 回购 50% / 技术 14.3%）依然 S 2.36。

### 4.13 技术腿的三个候选（都有效，取舍看换手）

| 技术腿字段 | 组合 S（权重 0.1）| TO | margin |
|---|---|---|---|
| `descending_scallop_similarity_95th_percentile_h40w` | 2.34 | 6.1% | 0.00305 |
| `descending_staircase_similarity_95th_percentile_h60` | 2.34 | **5.0%** | **0.00360** |
| `downward_channel_similarity_average` | 2.31 | 6.6% | 0.00277 |
| `flipped_downward_scallop_mid_similarity_2` | 2.33 | 7.9% | 0.00237 |

**`descending_staircase` 换手最低、margin 最高**；`flipped_downward_scallop` 最差（TO 7.9%）。

### 4.14 独立族尝试：完全不含分析师预期（w26）

| 表达式 | S | F | TO | margin | LADDER |
|---|---|---|---|---|---|
| `0.6·回购(平滑) + 0.4·形态` | 1.75 | 1.08 | 16.0% | 0.00076 | PASS 2.57 |
| `0.5·回购 + 0.3·形态 + 0.2·机构` | 2.12 | 1.45 | 15.8% | 0.00094 | PASS 2.37 |
| `0.7·回购(平滑) + 0.3·形态` | 1.67 | 1.14 | 11.8% | 0.00098 | **PASS 2.69** |
| `0.5·回购 + 0.3·形态 + 0.2·股息` | 1.23 | 0.65 | 15.2% | 0.00056 | FAIL 1.40 |

**结论**：不含分析师预期的组合确实能过 Sharpe / LADDER（`0.7/0.3` 版 LADDER 2.69 最高），
但**换手 12–16%、margin 0.76–0.98‱ 全部低于 1.0‱ 质量线** —— 收益盖不住手续费。
技术面腿的高换手是硬约束，除非能找到低频技术信号，否则这条路暂时走不通。

---

## 六、★ 提交实况（2026-12-05）：PROD_CORRELATION 才是真闸门

### 6.1 第一次提交被拒：`58r8mvoN`

```
POST submit → 403 判定书: PROD_CORRELATION=0.7626 (limit=0.7)
status 仍 UNSUBMITTED，dateSubmitted=None（未消耗当日配额）
```

其余项全绿（CLUSTER 2.04 / LADDER 2.43 / ROBUST 1.31 / SubU 1.48 / TO 6.18% / margin 30.3‱）。
**教训**：前面五节把「S/F/margin/TO」调到极致的候选，全部倒在 prod 上——族本身太拥挤。

### 6.2 ★ `/correlations/prod` 预筛校准（零额度，提交前必做）

`GET /alphas/{id}/correlations/prod` 的顶层 `max` = 提交判定真值，**与 403 判定书完全一致**
（`58r8mvoN` 端点 max=0.7626，判定书 0.7626）。全部候选预筛结果：

| alpha | S | prod max | 结论 |
|---|---|---|---|
| `A1e1037g` | 1.83 | **0.8673** | 单腿分析师，最拥挤 |
| `2r9rmKEZ` | 1.20 | **0.8355** | 单腿回购 |
| `JjojoqAE` | 2.18 | 0.7913 | 双腿 |
| `58r8mvoN` | 2.38 | 0.7626 | 三腿 |
| `pwxwZjpj` | 2.21 | 0.8056 | 三腿（副腿权重高，反而更挤） |

**⇒ 决定性规律：prod 随腿数单调下降。** 单腿 0.84–0.87 → 双腿 0.79 → 三腿 0.76。
每加一条**真正正交的腿**降 0.03–0.07，比调权重/窗口有效得多。

### 6.3 decay 的完整代价（w31，12 条）

| decay | S | F | TO | margin | prod | DD vs Ret |
|---|---|---|---|---|---|---|
| 0 | 2.36 | 2.01 | 5.8% | 31‱ | 0.7512 | DD 5.5% ≪ Ret 9.4% ✅ |
| 100 | 2.13 | 1.73 | 1.7% | 100‱ | ~0.75 | DD ≈ Ret ⚠️ |
| 300 | 2.14 | 1.73 | 1.4% | 117‱ | 0.7187 | DD 8.2% ≈ Ret 8.5% ⚠️ |
| 400 | 2.13 | 1.73 | 1.3% | 130‱ | 0.7176 | **DD 10.2% > Ret 8.6%** ❌ |

**decay 是双向代价旋钮**：降 prod 0.044，但把 DD 抬到 Ret 之上、F 打到 2.0 以下
（TO 掉到 1.2–1.7%，`F = S·√(Ret/0.125)` 分母冻结而 Ret 减少）。**不能单靠 decay 过 prod。**

### 6.4 ★ 突破：极冷门字段当第四腿（w34）

按原则 85「`userCount` 是 prod 的第一先验指标」挑字段：

| 第四腿字段 | EUR users | cov | 效果 |
|---|---|---|---|
| **`anl4_sadaf_capex_mean`** | **1** | 0.887 | 最优，取负 |
| **`anl4_sadaf_cff_mean`** | **2** | 0.814 | 次优，取负 |
| `anl39_xlcxspemtt` | 24 | 0.913 | S 保持最好但 prod 只降 0.03 |

**反直觉**：cff 权重从 0.15 提到 0.22，prod 反而从 0.7005 升到 0.7050
⇒ **起作用的是「字段够不够冷门」，不是权重多大。**

### 6.5 ✅ 已提交：`d5Ykpbdw`（2026-12-05 15:50 CST 转 ACTIVE）

```text
0.5 * group_rank(ts_zscore(anl4_sadaf_netprofit_mean, 500), industry)
+ 0.7 * group_rank(buyback_yield_relative_component_rank_d1, sector)
+ 0.2 * rank(ts_zscore(descending_scallop_similarity_95th_percentile_h40w, 250))
- 0.13 * rank(ts_zscore(anl4_sadaf_capex_mean, 250))
- 0.13 * rank(ts_zscore(anl4_sadaf_cff_mean, 250))
```
`EUR / TOPCS1600 / d1 / decay=0 / INDUSTRY / trunc 0.08 / nanHandling OFF`

| 项 | 值 | 门槛 |
|---|---|---|
| Sharpe | 2.04 | 1.58 ✅ |
| Fitness | 1.73 | 1.0 ✅（<2.0，提交时用 `--no-quality`） |
| Turnover | 8.10% | [1%, 70%] ✅ |
| Returns / DD | 9.04% / 7.43% | **DD < Ret** ✅ |
| Margin | 22.3‱ | ≥10‱ ✅ |
| IS_LADDER_SHARPE | 2.28 | 2.02 ✅ |
| LOW_SUB_UNIVERSE | 1.52 | 1.08 ✅ |
| LOW_ROBUST | 1.26 | 0.7 ✅ |
| CLUSTER_TEST | 1.74 | 1.58 ✅ |
| **PROD_CORRELATION** | **0.6756** | 0.7 ✅ |
| **SELF_CORRELATION** | **0.4239** | 0.7 ✅ |
| 主题倍率 | EUR/D1 TOPCS1600 ×2.0 + PV Pyramid ×1.1 = **3.3x** | — |

`submit_verified` 第 15 次 POST 转 ACTIVE；`dateSubmitted=2026-12-05T02:50:59-05:00`（EST）。

### 6.6 达标但未提交（同族，self 会撞 `d5Ykpbdw`）

| alpha | S | F | TO | prod | DD/Ret | 说明 |
|---|---|---|---|---|---|---|
| `qMO98xnO` | 1.93 | 1.59 | 6.3% | **0.6860** | 6.0%/9% ✅ | st 骨架 + capex&cff 双冷门腿 |
| `YP8L6bNA` | 2.19 | 1.84 | 8.0% | 0.7161 | 6.2%/9% ✅ | 只加 capex 单腿，S 最高但 prod 卡线 |
| `MPdMOak6` / `d5YkpbQw` | 2.09 / 2.11 | 1.81 / 1.84 | 6.0% | 0.7018 / 0.7039 | 7%/9% ✅ | 紧贴 0.70，风险高 |
| `0mxObJdp` / `rK9p1xE1` | 1.92 / 1.91 | 1.60 / 1.59 | 1.5% | **0.6838 / 0.6888** | **DD 10.2% > Ret 8.6%** ❌ | decay 400 版，质量不过关 |

---

## 七、下一步

`d5Ykpbdw` 已在 ACTIVE 池里 ⇒ **后续再交必须拉开 SELF 相关**（原则 83：去掉共享经济维度、
换中性化档位、换 decay 量级）。它已占用「anl4 + 回购 + 形态 + capex/cff」这一族。

- **w21**（47 条，已就绪）：SUBINDUSTRY 救 7 条 SubU 差一口气字段
- **w19**（782 条）：最低优先级
- 流程固化：**每条候选提交前必跑 `probe_prod.py`**，不再靠提交去探测

**辅助脚本**（`.workbuddy/tmp/d1204/`）：`probe_prod.py`（prod 真值预筛）、`probe_self.py`（self 逐条列表）、
`make_decay.py` / `make_w32.py` / `make_w33.py` / `make_w34.py`（变体生成）。

> **旧结论作废**：本节之前的「最终提交建议（当前仍不提交）」已被 6.5 的实际提交取代。
