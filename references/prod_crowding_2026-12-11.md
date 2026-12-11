# PROD_CORRELATION 的真实驱动：生产池拥挤度（2026-12-11）

## 一句话结论

**PROD_CORRELATION 不是 PnL 形状相关，而是「你的经济赌注在生产池里有多拥挤」。**
本地日收益相关与它几乎无关，也不能用来预测它；能预测它的只有 **字段的 userCount（全站使用人数）**
与**信号的通用程度**。

## 证据链（全部为当日实测）

| 候选 | 本地日收益相关（对 3 条 ACTIVE + 正交集） | PROD_CORRELATION | 结论 |
|---|---|---|---|
| `9q8jMA6r` insider_feats 热门比率（u81/u60/u38） | **0.05 ~ 0.28** | **0.9139** | 本地极低但 PROD 爆表 |
| `gJXbmVjv` USA 供应链族（与 AMR 零字段重叠） | — | 0.8932 | 换数据源 ≠ 降 PROD |
| `gJXbmVjv` 同族冷门长窗（u5/u8） | — | 0.7027 | 冷门字段把 0.91 → 0.70 |
| `KPv77E8x` AMR 价值+ARM+PV（已 ACTIVE） | est 0.370 / 真实 SELF 0.358 | 0.6694 | 多数据集复合 |
| `QPObY3NW` 内部人股数+分析师（已 ACTIVE） | 0.224 / 0.068 | **0.6275** | 跨族复合，历史最低 |
| 纯图表形态族（pattern_scores+continuation_score） | — | **< 0.7（判定书无该项）** | 超额冷门 → PROD 过关 |

## 三条可操作规则

1. **热点字段必拥挤。** `insider_feats` 的 `buy_sell_ratio_all_20d_filled`（u81）、
   `buy_sell_tx_count_ratio_all_60d_filled`（u75）造出的 alpha 无论怎么调结构，PROD 都在 0.91 附近。
   整个数据集是一个拥挤因子：**有信号的字段必然拥挤，冷门的没信号**（冷门长窗造出的 alpha S 只有 1.07）。

2. **通用风险因子腿会直接把 PROD 顶过线。**
   纯形态族 `p2 + vol0.08`：IS 全绿 S1.64/F1.00，但 **PROD 0.8033**；
   `vol0.12` 版本 PROD 0.7968。⇒ 一条量能扩张腿就足以让冷门族变拥挤，**配料必须也是冷门族**。

3. **降 PROD 的唯一有效手段是换经济赌注（跨族复合），不是换数据源、不是换参数。**
   已确认的有效复合：价值+ARM+PV（0.669）、内部人股数+分析师（0.628）。

## 冷门且全覆盖的数据源（可直接用）

按 `meanUserCount` 升序、覆盖率 ≥0.95 筛出（AMR/TOP600/delay1，共 12003 字段）：

| 数据集 | 字段数 | meanU | 覆盖率 | 说明 |
|---|---|---|---|---|
| `pattern_scores` | 504 | 0.6 | **1.00** | 图表形态相似度（V底/杯柄/三角/旗形） |
| `model37` | 26 | 0.3 | 0.63 | 文本挖掘 |
| `continuation_score` | 560 | 1.1 | **1.00** | 形态延续相似度（通道/扇贝/矩形） |
| `model28` | 124 | 0.9 | **1.00** | 信用风险（Star CDS / 违约概率 / 杠杆） |
| `model16` | 4 | 1.5 | **1.00** | 因子导数（分析师修正/现金流效率/盈利确定性） |
| `risk88` / `mfm_model_output` | 27 / 28 | 1.6 / 2.1 | **1.00** | 国家/行业暴露因子 |

覆盖率 1.00 还顺带解决 `CONCENTRATED_WEIGHT`（实测该检查 ≈ 28~33 / 总持仓票数，
需 **≥300 只票**才 PASS；纯内部人 agg 最多 205 只，必然 FAIL）。

## 图表形态族的两个坑

1. **必须按看涨/看跌分类取号。** 看涨形态相似度高 → 未来收益**负**（反转），
   看跌形态相似度高 → 未来收益**正**。正确配方：看涨 `-1*`、看跌 `+1`。
   「全部取负」会让多空互相抵消（实测 S 从 1.58 掉到 **0.04**）。

2. **单用卡在 fitness。** 纯形态 10 腿：S1.58 / **F0.94** / TO26.2% / Ret9.3%；
   `signed_power(...,2)` 提到 F0.97；再加 vol 才到 F1.00（但 PROD 爆）。
   即：形态族的天花板在 **F≈0.97**，瓶颈是 Ret 不足而非 Sharpe。

## 复现用表达式（纯形态基线，PROD 过关）

```
rank(0.1100*rank(-1*ts_backfill(avg_similarity_v_reversal_bottom,10))
   + 0.1100*rank(-1*ts_backfill(cup_handle_similarity_maximum,10))
   + 0.1100*rank(-1*ts_backfill(avg_similarity_bullish_flag,10))
   + 0.1100*rank(-1*ts_backfill(avg_similarity_ascending_channel,10))
   + 0.1100*rank(-1*ts_backfill(max_similarity_upward_symmetrical_triangle_120,10))
   + 0.0900*rank(ts_backfill(min_descending_scallop_similarity,10))
   + 0.0900*rank(ts_backfill(min_descending_channel_similarity,10))
   + 0.0900*rank(ts_backfill(bearish_rectangle_similarity_minimum,10))
   + 0.0900*rank(ts_backfill(desc_triangle_up_mean_simscore_lookback120,10))
   + 0.0900*rank(ts_backfill(breakaway_gap_down_mean_simscore_lookback60,10)))
```

外层套 `signed_power(..., 2)` → S1.61 / F0.97 / TO26.4% / Ret9.6%，PROD <0.7，仅差 fitness 0.03。


## 附：图表形态族的完整扫描结果（12 批，约 60 条 FULL）

基线 `signed_power(pat10, 2)`：S1.61 / F0.97 / TO26.4% / Ret9.6%，判定书**无 PROD 失败项**。

| 改动 | S | F | TO | Ret | 结论 |
|---|---|---|---|---|---|
| bull 权重 .60 | 1.62 | 0.97 | 27.4% | 9.8% | 略升 |
| bull 权重 .65 | **1.64** | **0.98** | 28.0% | 9.9% | 最优 |
| bull 权重 .70 | 1.64 | 0.97 | 28.6% | 10.0% | 持平 |
| bull 权重 .75 | 1.65 | 0.97 | 29.2% | 10.0% | S↑但 TO 也↑ |
| bull .65 + 看跌腿 ts_mean2 | 1.62 | 0.98 | 26.8% | 9.8% | 最均衡 |
| 3 条看涨腿 | 1.54 | 0.94 | 24.7% | 9.2% | 腿少更差 |
| 12 条腿 | 1.54 | 0.93 | 27.0% | 9.9% | 稀释 |
| bf=5 / bf=20 | 1.61 | 0.97 | 26.9% | 9.7% | 无影响 |
| ts_decay_linear 3 | 1.48 | 0.94 | 22.0% | 8.9% | 更差 |
| truncation 0.04 / 0.12 | 1.61 | 0.97 | 26.9% | 9.7% | **读数完全不变** |
| decay 1 | 1.61 | 0.97 | 26.9% | 9.7% | **读数完全不变** |
| neutralization SECTOR/INDUSTRY/STATISTICAL/COUNTRY/NONE | 1.16~1.39 | 0.53~0.84 | — | — | 全部更差 |
| **+ vol 权重 0.08** | 1.64 | **1.00** | 26.5% | 9.8% | IS 全绿，但 **PROD 0.8033** |
| + vol 权重 0.12 | 1.68 | 1.03 | 26.8% | 10.0% | IS 全绿，但 **PROD 0.7968** |

**结论：纯图表形态族的天花板是 S1.65 / F0.98。**
要跨过 F=1.0 必须掺一条通用风险因子腿（量能扩张），而那条腿立刻把 PROD 从 <0.7 顶到 0.80。
⇒ 这是一个**结构性夹逼**：fitness 与 PROD 在冷门族里互相排斥。
除非找到「既提收益又不拥挤」的第四条腿，否则此族拿不到 ACTIVE。
