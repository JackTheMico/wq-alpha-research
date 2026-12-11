# 全新骨架侦察：原子腿 RAW 扫描（2026-12-11）

换整个骨架第一步：7 个未开垦数据集 × 29 代表字段 × 正负向 = 58 条 RAW 单腿。
目的：按经验98/121先筛有信号的原子腿，再组合成新骨架。依赖：S 绝对值>=1.0 视为有信号。

| 原子腿 | 字段 | 方向 | S | F | TO | Ret | 判定 |
|---|---|---|---|---|---|---|---|
| mf_conf60_pos | long_term_60d_quantile5_confidence_score_mfml | pos | +0.87 | +0.36 | 1.568 | +26.6% |  |
| mf_conf60_neg | long_term_60d_quantile5_confidence_score_mfml | neg | -0.87 | -0.36 | 1.568 | -26.6% |  |
| mf_hedge5_60_pos | alt_short_term_hedge_signal_60d_bin5 | pos | +0.53 | +0.24 | 0.325 | +6.6% |  |
| mf_hedge5_60_neg | alt_short_term_hedge_signal_60d_bin5 | neg | -0.53 | -0.24 | 0.325 | -6.6% |  |
| credit_ind_pos | credit_risk_industry_percentile_score_float_5 | pos | +0.46 | +0.10 | 0.527 | +2.4% |  |
| credit_ind_neg | credit_risk_industry_percentile_score_float_5 | neg | -0.46 | -0.10 | 0.527 | -2.4% |  |
| ms_event2_60_pos | event_embedding_quantile2_60d_pred | pos | +0.44 | +0.09 | 0.403 | +1.8% |  |
| ms_event2_60_neg | event_embedding_quantile2_60d_pred | neg | -0.44 | -0.09 | 0.403 | -1.8% |  |
| ins_sell_pos | avg_sell_shares | pos | +0.38 | +0.13 | 0.071 | +1.4% |  |
| ins_sell_neg | avg_sell_shares | neg | -0.38 | -0.13 | 0.071 | -1.4% |  |
| credit_reg_pos | credit_risk_region_percentile_score_float_5 | pos | +0.32 | +0.06 | 0.506 | +1.8% |  |
| credit_reg_neg | credit_risk_region_percentile_score_float_5 | neg | -0.32 | -0.06 | 0.506 | -1.8% |  |
| ms_analyst5_60_pos | analyst_quantile5_60d_pred | pos | +0.31 | +0.05 | 0.403 | +1.1% |  |
| ms_analyst5_60_neg | analyst_quantile5_60d_pred | neg | -0.31 | -0.05 | 0.403 | -1.1% |  |
| ai_revision_pos | analyst_earnings_revision_score | pos | +0.30 | +0.05 | 0.403 | +1.3% |  |
| ai_revision_neg | analyst_earnings_revision_score | neg | -0.30 | -0.05 | 0.403 | -1.3% |  |
| ins_buy_pos | avg_buy_shares | pos | -0.29 | -0.07 | 1.582 | -8.0% |  |
| ins_buy_neg | avg_buy_shares | neg | +0.29 | +0.07 | 1.582 | +8.0% |  |
| mf_long5_60_neg | long_term_60d_quantile5_pred_mfml | neg | +0.27 | +0.05 | 0.443 | +1.2% |  |
| mf_long1_60_pos | long_term_60d_quantile1_pred_mfml | pos | -0.27 | -0.05 | 0.443 | -1.2% |  |
| credit_gl_pos | credit_risk_global_percentile_score_float_5 | pos | -0.25 | -0.09 | 0.042 | -1.5% |  |
| credit_gl_neg | credit_risk_global_percentile_score_float_5 | neg | +0.25 | +0.09 | 0.042 | +1.5% |  |
| ms_analyst1_60_pos | analyst_quantile1_60d_pred | pos | +0.22 | +0.03 | 0.403 | +0.8% |  |
| ms_analyst1_60_neg | analyst_quantile1_60d_pred | neg | -0.22 | -0.03 | 0.403 | -0.8% |  |
| ai_coverage_pos | analyst_coverage_breadth | pos | -0.21 | -0.04 | 1.590 | -4.5% |  |
| ai_coverage_neg | analyst_coverage_breadth | neg | +0.21 | +0.04 | 1.590 | +4.5% |  |
| mf_long1_60_neg | long_term_60d_quantile1_pred_mfml | neg | -0.15 | -0.02 | 0.473 | -0.8% |  |
| mf_long5_120_pos | long_term_predicted_return_quantile5_120d | pos | +0.15 | +0.02 | 0.473 | +0.8% |  |
| credit_news_pos | credit_risk_news_component_score_float_5 | pos | +0.09 | +0.02 | 0.154 | +0.5% |  |
| credit_news_neg | credit_risk_news_component_score_float_5 | neg | -0.09 | -0.02 | 0.154 | -0.5% |  |
| fnd44_mscore_pos | fnd44_mscore | pos | -0.05 | -0.01 | 0.040 | -0.3% |  |
| fnd44_mscore_neg | fnd44_mscore | neg | +0.05 | +0.01 | 0.040 | +0.3% |  |
| fnd44_restate_pos | fnd44_probability_restatement | pos | -0.05 | -0.01 | 0.054 | -0.3% |  |
| fnd44_restate_neg | fnd44_probability_restatement | neg | +0.05 | +0.01 | 0.054 | +0.3% |  |
| ai_surprise_pos | analyst_earnings_surprise_prediction | pos | -0.04 | +0.00 | 1.594 | -0.8% |  |

## 结论

有信号原子腿（|S|>=1.0）见上表。下一步用这些腿组合新骨架。