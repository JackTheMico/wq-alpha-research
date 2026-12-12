# AMR 主题库存盘点：账面 38 条 → 可交 2 条（2026-12-12）

主题 AMR/TOP600/delay1（×2.0）+ AMR/D1/MODEL Pyramid（×1.6），全部 FULL 或 QUICK 记录来自
`.workbuddy/tmp/d1212c/` 13 个落盘结果文件，共 1521 条仿真记录 / **1104 条唯一表达式**。

## 1. 分层（每一层都会砍掉一大截）

| 层面 | 条数 | 筛掉原因 |
|---|---|---|
| 仿真记录 | 1521 | — |
| 唯一表达式 | 1104 | 同表达式被 QUICK/FULL 各跑一遍 |
| 零 FAIL（IS 全 PASS，F≥1.0） | 38 | 1066 条卡在 IS_LADDER_SHARPE 1001 / LOW_SHARPE 1097 / LOW_FITNESS 701 |
| └ QUICK 模式 | 28 | 平台 `400 Cannot submit QUICK mode alphas` |
| └ **FULL 模式** | **10** | 可直接提交 |
| **占位去重后（本地 0.614）** | **2** | SELF 逐条占位，交一条簇内 >0.7 全废 |

## 2. 可交组合（FULL，均过 preflight）

| aid | 名称 | S | F | TO | Ret | DD | Margin | Neut | 与已选最大相关 |
|---|---|---|---|---|---|---|---|---|---|
| `A1eLN8WE` | F4_Q_p8_SEC | 1.85 | **2.01** | 7.6% | 14.8% | 9.7% | 39.0‱ | SECTOR | — |
| `P0xPg6WE` | F4_Q_PSLQ_PBLY_p8 | 1.82 | 1.85 | 9.2% | 13.0% | 8.5% | 28.3‱ | INDUSTRY | 0.584 |

两条 `preflight` GO：min_age 1686 天（`mdl31_a1_gm_pct_prior_qtr`）、主题 ×2.0 + ×1.6 命中、
与 55 条 ACTIVE 最大日收益相关 0.43–0.49。`A1eLN8WE` 的 IS_LADDER 2.52/2.02。

```
# A1eLN8WE（AMR/TOP600/d1, decay=0, SECTOR, truncation=0.08）
signed_power(rank(rank(rank(ts_backfill(-1*mdl31_a1_pricesales_last_qtr,10))
  + 0.5*rank(ts_backfill(-1*mdl31_a1_pb_prior_y,10))
  + rank(rank(ts_backfill(mdl31_a1_gm_pct_last_qtr - mdl31_a1_gm_pct_prior_qtr,10))
        * rank(ts_backfill(mdl26_mstchg_pct_f12m_rnngs_60,10))))), 8)

# P0xPg6WE（同上设置，INDUSTRY；与 wp3Nb1ml 只差价值腿 → 二者相关 0.921，取一）
signed_power(rank(rank(rank(ts_backfill(-1*mdl31_a1_pricesales_last_qtr,10))
  + 0.5*rank(ts_backfill(-1*mdl31_a1_pb_last_y,10))
  + rank(rank(ts_backfill(mdl31_a1_gm_pct_last_qtr - mdl31_a1_gm_pct_prior_qtr,10))
        * rank(ts_backfill(mdl26_mstchg_pct_f12m_rnngs_60,10))))), 8)
```

## 3. 被淘汰的 8 条 FULL（原因都是「撞同族」，不是指标不够）

| aid | S | F | 淘汰原因 |
|---|---|---|---|
| `VkZMabjJ` | 1.91 | 2.00 | 撞 A1eLN8WE 0.864（p8 + INDUSTRY + W=5） |
| `XgVNbAQ8` | 1.87 | 1.99 | 撞 A1eLN8WE 0.853（p10） |
| `vRZYrXMb` | 1.84 | 1.99 | 撞 A1eLN8WE 0.838（p12） |
| `3q1GXvZZ` | 1.80 | 1.97 | 撞 A1eLN8WE 0.821（p14） |
| `9q8GWKYx` | 1.89 | 1.96 | 撞 A1eLN8WE 0.863（W=22） |
| `wp3Nb1ml` | 1.80 | 1.85 | 撞 P0xPg6WE 0.921（只差价值腿） |
| `N1LKV60w` | 1.82 | 1.91 | 未取 PnL（p6 + SECTOR，预计与 A1eLN8WE 高度相关） |
| `kqv8102k` | 1.83 | 1.74 | 撞 A1eLN8WE 0.861（换骨架 S_INT + p4） |

## 4. 待 FULL 复跑（第 3 条的唯一来源）

`E5NmVp3K`（E_DUAL，PSLQ×FCF 价值腿 + EPS 惊喜腿，p=6，INDUSTRY）QUICK S1.71 / F1.55 / TO7.7%，
与已选两条相关 **0.422 / 0.576**，是唯一与两者都 <0.614 的候选 —— 但它是 QUICK，
**必须先 FULL 重跑（约 1 次仿真额度）才谈得上提交**。年龄闸门 OK（`anl39_rygnhcspe` 1016 天）。
同族 `58rGjKR5`(1.67) / `d5Y9KOe2`(1.63) 与 `zqgAr7wX`(1.75) 也都在这个 QUICK 池里。

## 5. 相关矩阵要点（日收益差分，2560 天）

```
A1eLN8WE ↔ 其余 p 族（p6/p8/p10/p12/p14 × w5/w22）  0.82–0.87
p 族内部                                            0.97–0.999
kqv8102k ↔ p 族                                     0.88–0.96
P0xPg6WE ↔ wp3Nb1ml                                 0.921
zqgAr7wX ↔ 58rGjKR5（E_DEC 结构对）                  0.994
E5NmVp3K ↔ 全部已选                                  0.42–0.58
```

⇒ 只有 `A1eLN8WE`（SECTOR）和 `E5NmVp3K`（换 EPS 惊喜腿 + FCF 腿）突破了 0.7 门槛；
其余全是同一赌注的不同集中度。

## 6. 复现命令

```bash
python scripts/stock_take.py --results-dir .workbuddy/tmp/d1212c \
    --pnl-cache .workbuddy/tmp/d1212c/r4_pnl_cache.json
# 缺 PnL 时加 --pull 用 pnl_series 补齐（读接口，不耗仿真额度）
```
