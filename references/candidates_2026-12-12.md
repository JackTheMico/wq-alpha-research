# AMR 候选存档（2026-12-12 深夜）

四条已过 preflight（`blockers=[]`）、主题 ×3.6、F≥2.0 的候选。全部为
`AMR / TOP600 / delay=1 / neutralization=INDUSTRY / decay=0 / truncation=0.08 / nanHandling=ON`。

| alpha | S | F | TO | Ret | DD | 倍率 | 最大 PnL 相关(vs 55 ACTIVE) |
|---|---|---|---|---|---|---|---|
| `I_5` YP887JMw | 2.12 | 2.04 | 12.4% | 11.6% | 8.1% | 3.6 | +0.551 |
| `F4_b` rK99OQXm | 2.10 | 2.03 | 12.6% | 11.7% | 7.1% | 3.6 | +0.545 |
| `I_ps30` 1YOOwMwJ | 2.13 | 2.02 | 13.2% | 11.9% | 9.0% | 3.6 | +0.522 |
| `F5_a` omRRLQ7n | 2.09 | 2.00 | 12.4% | 11.4% | 7.3% | 3.6 | +0.528 |

## I_5 (YP887JMw)

```text
0.2500*rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10))
+ 0.2000*rank(ts_backfill(mdl26_prsprise_pct_f12m_earnings,10))
+ 0.2500*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10))
+ 0.1500*rank(ts_backfill(-1*mdl26_median_historical_f12m_pe,10))
+ 0.1500*rank(ts_backfill(mdl26_arm_arm_country_rank,10))
```

## F4_b (rK99OQXm)

```text
0.4000*rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10))
+ 0.2000*rank(ts_backfill(mdl26_prsprise_pct_f12m_earnings,10))
+ 0.2500*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10))
+ 0.1500*rank(ts_backfill(mdl26_arm_arm_country_rank,10))
```

## I_ps30 (1YOOwMwJ)

```text
0.3500*rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10))
+ 0.2000*rank(ts_backfill(mdl26_prsprise_pct_f12m_earnings,10))
+ 0.2500*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10))
+ 0.2000*rank(ts_backfill(mdl26_arm_arm_country_rank,10))
```

## F5_a (omRRLQ7n)

```text
0.2800*rank(ts_backfill(-1*mdl26_forward_pe_mean_fy2,10))
+ 0.2000*rank(ts_backfill(mdl26_prsprise_pct_f12m_earnings,10))
+ 0.2700*rank(ts_backfill(mdl26_nnlyst_rvsng_p_fq1_rnngs_30,10))
+ 0.1300*rank(ts_backfill(-1*mdl26_median_historical_f12m_pe,10))
+ 0.1200*rank(ts_backfill(mdl26_arm_arm_country_rank,10))
```

## 字段说明

- `mdl26_forward_pe_mean_fy2` — 基于均值预测的下一财年远期市盈率（取负 = 预期便宜）
- `mdl26_median_historical_f12m_pe` — 过去两年滚动 12 个月市盈率中位数（取负 = 相对自身历史便宜）
- `mdl26_prsprise_pct_f12m_earnings` — 未来 12 个月盈利预测惊喜度百分比
- `mdl26_nnlyst_rvsng_p_fq1_rnngs_30` — 30 日内上调第一财季盈利预测的分析师人数（本族唯一有强度的老腿）
- `mdl26_arm_arm_country_rank` — 国家层面 ARM（分析师修正动量）综合排名

四个字段全部属于 `model26`（Analyst Revisions），年龄 1686–1837 天，拥挤度 ≤134。
