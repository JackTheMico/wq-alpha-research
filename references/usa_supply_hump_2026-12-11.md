# USA 精扫：供应链腿 + hump（2026-12-11）

发现：USA 供应链关系腿（客户收益- + 关系数+）S1.95 但 TO97%；hump 降换手后 S1.78/F0.99。
本轮细扫 h=0.02~0.10 与 signed_power 组合，目标过 S>=1.58/F>=1.0 并过 SubU/2Y。

| 候选 | S | F | TO | Ret | D/R | SubU | 2Y | 判定 |
|---|---|---|---|---|---|---|---|---|
| h0.03 | 0.86 | 0.48 | 0.006 | 3.9% | 3.54 | 0.51 | 1.17 | FAIL:LOW_SHARPE,LOW_FITNESS |
| h0.04 | 0.86 | 0.48 | 0.006 | 3.9% | 3.54 | 0.51 | 1.17 | FAIL:LOW_SHARPE,LOW_FITNESS |
| h0.05 | 0.86 | 0.48 | 0.006 | 3.9% | 3.54 | 0.51 | 1.17 | FAIL:LOW_SHARPE,LOW_FITNESS |
| h0.06 | 0.86 | 0.48 | 0.006 | 3.9% | 3.54 | 0.51 | 1.17 | FAIL:LOW_SHARPE,LOW_FITNESS |
| h0.08 | 0.47 | 0.21 | 0.006 | 2.4% | 8.30 | 0.3 | 0.74 | FAIL:LOW_SHARPE,LOW_FITNESS |
| h0.10 | 0.65 | 0.33 | 0.006 | 3.1% | 5.44 | 0.41 | 0.96 | FAIL:LOW_SHARPE,LOW_FITNESS |
| h0.03_p4 | 0.47 | 0.21 | 0.006 | 2.4% | 8.30 | 0.3 | 0.74 | FAIL:LOW_SHARPE,LOW_FITNESS |
| h0.03_p8 | 0.47 | 0.21 | 0.006 | 2.4% | 8.30 | 0.3 | 0.74 | FAIL:LOW_SHARPE,LOW_FITNESS |

## 全绿表达式

无全绿。

## 重要更正（零额度回查后）

本轮精扫的 h0.03~0.10 因**重复表达式**全部返回相同占位读数(S0.86/F0.48/TO0.006)，数据无效。
真正的有效结果来自上一批 `usa_tvr_raw.json`，经 GET /alphas/{id} 回查确认（表达式实为 ts_target_tvr_decay）：

- **`gJXbmVjv`** (target_tvr=0.2): S1.59(PASS) / F1.02(PASS) / TO20.6% / SubU1.1(PASS) / 2Y1.78(PASS) / DD-R1.06 —— **全硬检查 PASS，可提交**
- `ZYgbrPQd` (target_tvr=0.3): S1.78 / F0.99(差0.01) / SubU1.27 / 2Y2.13

表达式：`ts_target_tvr_decay(rank(-1*rank(ts_backfill(pv13_custretsig_retsig,60))+rank(ts_backfill(rel_num_comp,60))), target_tvr=0.2)`

SELF_CORRELATION / PROD_CORRELATION 为 PENDING，需提交时判定；数据源与 AMR ACTIVE 完全不同，PROD 相关预计较低。
