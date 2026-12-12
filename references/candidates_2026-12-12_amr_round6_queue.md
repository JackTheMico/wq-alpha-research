# AMR/TOP600/d1 可提交队列（2026-12-12 第六轮，放宽质量线版）

判定口径：**平台线** F≥1.0 / S≥1.58 / TO 1%–70% / 零 FAIL / 字段年龄 ≥500 天 / 命中 AMR 主题。
（技能默认的 F≥2.0 质量线本轮**有意放宽**，用户要求「质量不用太高，关键是要能提交」。）

## 一、结论：真正可交 = 2 条（互不冲突），加上备选共 8 条

组合 `A1eLN8WE` + `akeRm7Qv`：两者本地相关 **0.600**（est 0.686 < 平台实测真门槛 ≈0.735），
其余任意两条之间 0.72–0.99，一旦交了前者，后者当场作废。

| 优先级 | aid | S | F | TO | Ret | 中性化 | vs ACTIVE | vs A1e | 备注 |
|---|---|---|---|---|---|---|---|---|---|
| **①** | `A1eLN8WE` | 1.85 | **2.01** | 7.6% | 14.8% | SECTOR | 0.490 | — | preflight **GO**，p=8 |
| **②** | `akeRm7Qv` | 1.70 | 1.54 | 7.7% | 10.3% | INDUSTRY | 0.600 | **0.600** | 唯一独立的第二赌注 |
| ③ | `MPdgJJmM` | 1.73 | 1.68 | 7.4% | 11.8% | INDUSTRY | 0.371 | 0.732 | 交 ① 后被拒 |
| ④ | `gJXrnnO0` | 1.74 | 1.64 | 6.9% | 11.2% | INDUSTRY | 0.391 | 0.733 | 交 ① 后被拒 |
| ⑤ | `MPdgJJWz` | 1.72 | 1.75 | 6.1% | 13.0% | SECTOR | 0.376 | 0.876 | 与 ⑥ 相关 **0.99**，二选一 |
| ⑥ | `1YOGrr9J` | 1.71 | 1.69 | 5.7% | 12.3% | SECTOR | 0.388 | 0.869 | 同上 |
| ⑦ | `mLdKEEMX` | 1.62 | 1.57 | 9.9% | 11.7% | INDUSTRY | 0.482 | 0.762 | 交 ① 后被拒 |
| ⑧ | `9q8GNN19` | 1.61 | 1.50 | 9.5% | 10.8% | INDUSTRY | 0.595 | 0.771 | 交 ① 后被拒 |

preflight 实测（4 条）：`A1eLN8WE` = **GO**；`akeRm7Qv` / `MPdgJJmM` / `gJXrnnO0` = NO-GO，
**唯一阻断原因是 Fitness < 2.0 质量线**，`IS_LADDER_SHARPE`（2.3/2.02）、主题命中、字段年龄
（最年轻 1016–1686 天）全部 PASS。⇒ 放宽质量后它们都合格。

## 二、为什么只有 2 条：主题天花板

1. 单腿侦察 26 条（两批）→ 只有 `anl10_salfy1_pred_surps_v1_5964` 通过 0.71 线（0.81）。
2. 不含估值比率的纯动能/质量族 160 条 → 最高 **S 1.36**，`LOW_SHARPE` 160/160 FAIL。
3. 含估值比率的任何变体 → 与 `A1eLN8WE` 相关 **0.73–1.00**（p、中性化、decay、注入正交腿都压不下来）。
4. AMR 只有 TOP600 一个 universe，放大截面这条路不存在。

⇒ 「多交几条」的真正约束是 `SELF_CORRELATION`，不是质量。要让条数上去，只能换区域（EUR/USA 等），
在 AMR 内继续铺量只会得到同一个 alpha 的更多写法。

## 三、`akeRm7Qv` 的构造（本主题唯一被验证能保 S 又降相关的结构）

```text
signed_power(rank(
  rank( rank(0.7*rank(ts_backfill(-1*mdl31_a1_pricesales_last_qtr,10))
           + 0.3*rank(ts_backfill(mdl31_a1_fcf_mm_last_qtr / mdl26_market_cap_l,10)))
      + rank( 0.6*rank(ts_backfill(anl39_rygnhcspe,10))
            + 0.4*rank(ts_backfill(mdl26_mstchg_pct_f12m_rnngs_60,10)) ) )
), 6)
```
设置：AMR / TOP600 / delay 1 / **INDUSTRY** / truncation 0.08 / decay 0 / nanHandling OFF。
独立性来源：**FCF 现金收益率与 EPS 动能并列的双子结构**，而不是新数据族。
