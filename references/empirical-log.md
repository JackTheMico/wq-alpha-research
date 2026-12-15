# WQ Alpha 实证记录（按时间倒序无关，按日期正序）

> 由 `SKILL.md` §12 迁出，保持原文不动。**结论性规则已上提到 SKILL.md**，
> 这里保留完整的实验背景、原始指标与推理过程，供追溯与复用。
> 每条的结构统一为：背景 → 做法 → 结果表 → 结论。
>
> 🔎 **要查「这个族试过没」，不要读本文件，直接跑 `python scripts/redflag.py <关键词>`** ——
> 机器可查的一行一结论在 `references/ledger.md`。本文件只负责叙述与证据。

---

## 12. 实证记录（自动更新）

> 本节仅保留机制说明。真实运行生成的 alpha ID、表达式、PnL、提交状态和相关性记录可能关联个人账号与研究资产，默认写入本地 `alpha_db.json`，不随仓库发布。
> 若需要沉淀通用经验，请人工汇总成脱敏规则后再写回第 4、5、6、8、10 节。

### 2026-08-13 — cap 回归中性化模板挖掘（YPvlEl0l 提交 ACTIVE）

用户模板（Pasted text #5，含 `regression_neut`/`vec_avg({data})`/`group_normalize`/`vec_count`/`rsk82_*` 等）：
```
regression_neut(regression_neut(group_neutralize(group_zscore(vec_avg({data}),sector),bucket(rank(cap),range="0.1,1,0.1")),group_neutralize(group_zscore(cap,sector),bucket(...))),ts_ir(returns-group_median(returns,sector),126))
fear = ts_mean(abs(returns-group_mean(returns,1,market))/(abs(returns)+abs(group_mean(returns,1,market))+0.1),20);-group_neutralize(fear*group_normalize(ts_decay_exp_window(ts_percentage(vec_count(rsk82_...),60,percentage=0.9)-ts_percentage(vec_count({data}),60,percentage=0.1),20,factor=0.8),market)*inverse(abs(ts_entropy(volume,20))),bucket(rank(cap),range="0.1,1,0.1"))
```
USA TOP3000 delay=1 实证结论（`{data}` 占位符，用户建议试 ROE/现金流字段）：
1. **模板算子大面积不可用**（逐个探针验证）：`regression_neut`、`group_normalize`、`vec_count`、`vec_avg`(标量)、`ts_ir`、`ts_percentage`、`ts_decay_exp_window`、`ts_entropy`、`inverse`、`group_median`、`sector` 字段均报 unknown operator/field。可用算子仅 rank/group_rank/ts_rank/ts_mean/group_zscore/group_neutralize/bucket/group_mean。
2. **落地模板核心语义**：Part1 的「data 相对 cap 回归中性」用 `sig = group_zscore({data},subindustry) - group_zscore(cap,subindustry)`（cap zscore 相减近似回归中性）；`sector`→`subindustry`。Part2 的 fear 项依赖算子全不可用，放弃（且 Part1 相对收益分量 `ts_rank(returns-group_mean(returns,1,subindustry),126)` 实测负贡献，Sharpe 1.49→0.94）。
3. **现金流字段最优**：`cashflow_op/equity`（经营现金流/equity）Sharpe 1.63/Fit 1.11/TO 7.6% 过线；`free_cash_flow_reported_value/equity` Fit 0.98 接近；ROE 类（`operating_income/equity`、`return_equity/close`）Fit 仅 0.86-0.88（Returns 4.4% 太低）。**现金流 > ROE**。
4. **group_mean 需 3 参数**：`group_mean(x,1,group)`，写 `group_mean(returns,subindustry)` 会报 "Invalid number of inputs : 2, should be exactly 3"。
5. 复杂多层 group 嵌套表达式模拟极慢（超 8 分钟超时），需精简到与上轮 GrGmXvwx 相当的结构复杂度（约 2 分钟跑完）。
6. 最终提交（**YPvlEl0l ACTIVE**，Sharpe=1.63, Fit=1.11, Returns=5.8%, TO=7.6%, DD=3.0%，全部 IS check PASS，与 19 个 ACTIVE 最高日收益相关 +0.558 vs GrGmXvwx，唯一 ≥0.5 且 <0.7 可提交）：
`group = bucket(rank(cap),range="0.1,1,0.1"); sig = group_zscore(cashflow_op/equity,subindustry) - group_zscore(cap,subindustry); group_neutralize(ts_mean(group_rank(ts_rank(sig,126),subindustry),2),group)`，Decay=10, Neutralize=INDUSTRY。
7. SELF_CORRELATION 提交前显示 PENDING，提交后 status 立即 ACTIVE（提交即触发重新评估并 PASS）——不必等 PENDING 转 PASS 再提交。

---

### 2026-08-13 — bucket(cap) × 期权 breakeven × OI 模板挖掘（GrGmXvwx 提交 ACTIVE）

用户模板（含 `vec_min({Analyst Std})`/`vec_max({OptionHighPrice})` 占位符）：
```
group = bucket(rank(cap),range='0.1,1,0.1');
risk = rank(-ts_av_diff(vec_min({Analyst Std}),360));
alpha = rank((1-risk)*group_rank(ts_scale(vec_max({OptionHighPrice})/close,120),industry));
group_neutralize(ts_mean(alpha,2),group)
Decay=10, Neutralize=industry
```
USA TOP3000 delay=1 实证结论：
1. **`vec_min`/`vec_max` 算子在本 universe 不可用**（"unknown operator"），`vec_avg` 仅接受事件输入——三者均需去除，直接用单字段。
2. `{Analyst Std}` 用 analyst4 预期 std（如 `anl4_fs_detail_estimates_advanced_af_nd_epsr_std`、`..._basic_qf_v4_nd_eps_std`）；`{OptionHighPrice}` 用 Options Analytics 的 `call_breakeven_360/180/1080`（看涨盈亏平衡价/close，贴合"期权隐含高价"语义）效果最好，`forward_price_*` 极弱（Sharpe 0.03）。
3. **risk 项（分析师分歧 ts_av_diff）在本模板是负贡献**：去掉 risk 项后 Sharpe 0.8→1.42；调低 risk 权重（0.3）反而更差。`bucket(rank(cap),range='0.1,1,0.1')` 市值分桶（剔除最小 10% 市值）+ `group_neutralize(ts_mean(alpha,2),group)` 结构保留有效。
4. **关键提升是混合基本面**：`+ 0.5~0.7*group_rank(ts_rank(operating_income/equity,126),subindustry)`，权重 0.6 最优。
5. 最终提交（**GrGmXvwx ACTIVE**，Sharpe=1.50, Fit=1.28, Returns=9.1%, TO=9.2%, DD=4.6%，全部 IS check PASS，与 18 个 ACTIVE 最高日收益相关 0.501）：
`group = bucket(rank(cap),range='0.1,1,0.1'); sig = group_rank(ts_rank(call_breakeven_360/close,120),industry); alpha = rank(sig) + 0.6*group_rank(ts_rank(operating_income/equity,126),subindustry); group_neutralize(ts_mean(alpha,2),group)`，Decay=10, Neutralize=INDUSTRY。
6. 纯期权 breakeven 信号本身只有 0.9 左右 Sharpe，不混合基本面无法过线——再次印证「期权/技术信号必须混合基本面」的经验。

---

### 2026-08-16 — mdl77_2gdna_actrtn12m × ROE × 资产负债率（VkGQxanA / QPGRvdV5 提交 ACTIVE）

用户指定字段 `mdl77_2gdna_actrtn12m`（想表达「低估+好盈利→做多」）。USA TOP3000 delay=1 实证结论：

1. **新模型字段以 API 精确查询为准**：`GET /data-fields/{id}` 命中（Analysts' Factor Model, MATRIX, 12-Month Active Return with 1-Month Lag = t-13→t-1 价格变化）；本地字段快照（4367 个）不含 mdl77 系列与 `total_liabilities`/`total_assets`。search 端点对短词返回 400 "Invalid query"，精确查询更可靠。
2. **MATRIX 字段可直接 rank/group_rank**：`mdl77_2gdna_actrtn12m`、`assets`、`liabilities` 均无需 vec_avg/ts_backfill 即可用于截面算子。
3. **`trade_when(x, matrix_field<0, 1)` 会零交易**（longCount=0、TO=0）：MATRIX 与标量比较恒 False；条件需先转换，如 `rank(matrix_field)<0.5`。
4. **12 个月滞后收益是动量不是低估**：正方向 `group_rank(mdl77_2gdna_actrtn12m,subindustry)` Sharpe 1.07；反转方向（做多跌得多的）无效（-0.22 到 0.47）——「做多被低估股」的直觉在 USA TOP3000 不成立。
5. **低负债率单独是负 alpha（-0.72）**：高杠杆有正风险溢价；「低负债=稳健」只能作 ≤0.2 小权重质量过滤，不能当主信号。
6. **ROE 分量已过载 + est_eps 是相关性炸弹**：ACTIVE 池至少 4 个 alpha 含 ROE（wpEr87Ax/MPGx5EZk/KPGLLpPE/pwN5e7KX），新 alpha ROE 权重 >0.3 必撞相关线（0.799）；`est_eps/close` 撞分析师簇（与 9q7nYrZe/blQ8Q7kN/MPGx5EZk 相关 0.69-0.74）。
7. **降相关配方 = 独特信号高权重 + 过载信号低权重**：mdl77 动量与现有池不同源，权重 0.5-0.7；ROE 压到 0.3——相关从 0.799 降到 0.68。
8. **提交判据**：模拟 8 checks 全 PASS + 日收益相关 <0.7 → 提交后 SELF_CORRELATION 基本一次过、90s 内 ACTIVE（两次提交 VkGQxanA、QPGRvdV5 均验证）。
9. 提交 F（**VkGQxanA ACTIVE**，Sharpe=1.41, Fit=1.03, TO=6.3%, DD=6.4%，最高相关 0.678）：
`0.3*group_rank(ts_rank(operating_income/equity,126),subindustry)+0.5*group_rank(mdl77_2gdna_actrtn12m,subindustry)+0.2*group_rank(-liabilities/assets,subindustry)`（decay=0, SUBINDUSTRY）
10. 备选 E（**QPGRvdV5 提交**，Sharpe=1.44, Fit=1.17, TO=5.7%，最高相关 0.692）：`0.3*ROE+0.7*动量`（无负债率分量）。强指标版（0.6ROE+0.4动量 Sharpe 2.05、加 est_eps 后 2.58）均因相关 ≥0.74 被否。
11. **SELF_CORRELATION 血泪教训（E 被拒 0.9622）**：E 与刚 ACTIVE 的 F（VkGQxanA）同簇（共享 0.3ROE + mdl77 主信号），F 先上线后 E 提交必撞 0.96。**对照池包含提交时刻所有 ACTIVE，刚提交的 alpha 立即成为冲突源**；多候选时先提交最优，其余同簇候选直接放弃，不要逐个试。提交豁免：新 Sharpe ≥ 冲突 alpha × 1.1 可过。
12. **与已上线同簇 alpha 降相关的有效杠杆 = 换信号主导权**：mdl77 权重 0.7→0.2 + 反转（`rank(-(close-open)/open)`）权重 0.5，相关 0.962→<0.5；decay 反而让组合贴近旧 alpha 的慢信号形状（0.757→0.918）；换中性化/换 ROA 无效（0.933）。
13. **反转分量 + decay=5 是 TO/Fitness 甜点**：`0.3*ROE+0.2*mdl77动量+0.5*反转` decay=5 → Sharpe 3.15/Fit 2.19/TO 34.3%（decay=0 时 TO 56%、Fitness 1.23）。反转主导组合（超跌+高ROE+弱趋势确认）本身就是「错杀好公司」的低相关实现。
14. **SELF_CORRELATION 检查代码**：必须按**日期交集**对齐算日收益相关（位置对齐会低估相关）；PnL recordset 空结果重试 ≥3 次；高相关时打印冲突源表达式。

### 2026-10-29 — 按最新官方文档对齐 API 层（顾问权限）

依据：`GET /tutorial-pages/brain-api`（lastModified **2026-09-21**）、`consultant-submission-tests` / `understanding-simulation-limits` / `multi-alpha-simulation` / `consultant-features`（均 2026-09-18），并用顾问账号在真实 API 上逐项验证。

**验证到的事实（改动旧认知的部分）**

1. **顾问阈值远高于旧文档**：真实 check 的 `limit` 为 `LOW_SHARPE=1.58`、`LOW_FITNESS=1.0`、`HIGH_TURNOVER=0.7`、`LOW_SUB_UNIVERSE_SHARPE=1.05`（USA TOP3000 D1）。旧 SKILL 里写的 1.25 / 1.1 是普通账号标准。
2. **新增两类 check**：`IS_LADDER_SHARPE`（带 `year`/`startDate`/`endDate`）与 `LOW_2Y_SHARPE`（近 2 年 Sharpe，limit 同为 1.58）；弱信号会直接卡在 `LOW_2Y_SHARPE`。另有 `OLD_SIMULATION`（FAIL 表示需重模拟）、`DATA_DIVERSITY`、`PROD_CORRELATION`、`REGULAR_SUBMISSION`、`CLUSTER_TEST`（`ERROR` 也不阻断）。
3. **仿真进行中的 GET 不返回 `status`**：只有 `progress`。把"无 status"当异常会误判超时；正确做法是以 `Retry-After` 是否归零判断终态。
4. **多仿真确实可用**：`POST /simulations` 传 2 元素数组 → 父 sim 返回 `children` → 子 sim 各自带 `alpha`。实测 2 路 QUICK 模式约 95 秒完成。额度**按子仿真逐个计数**（4998→4994），多仿真只省时间不省额度。
5. **额度响应头**：`X-Ratelimit-Limit=5000` / `Remaining` / `Reset`（顾问账号实测）。
6. **列表可服务端过滤**：`GET /users/self/alphas?status=ACTIVE` 直接返回 22 条，不必拉全量 564 条再本地筛。
7. `OPTIONS /simulations` 的 settings 比正文文档多出 `maxTrade` / `maxPosition` / `testPeriod` / `lookback` / `simulationMode` / `selectionHandling` / `selectionLimit`；`type` 实为 `REGULAR` / `REGION_AGNOSTIC`（不是文档写的 `SUPER`）。

**代码改动**

- 新增 `scripts/wq_api.py`：统一认证/权限、`Retry-After` 轮询、终态机、多仿真、额度跟踪、`status=` 过滤、记录集解析、日期对齐相关、`SimulationCache` 去重、顾问阈值 `gate_report`、`submit_verified`。
- 新增 `scripts/simulate_batch.py`：批量回测 + 去重 + 可选提交（替代各 `wq_*_opt*.py` 里复制的样板）。
- 重写 `evolve_skill.py` / `wq_bulltrap_{opt,opt2,opt3,submit,record}.py` / `wq_fcf_{opt,corr,submit}.py` / `wq_ltinv_opt.py`，删掉各自的 `simulate()` 与固定 `sleep(8)`。

**仍有风险**

- `CLUSTER_TEST` 目前返回 `ERROR`（平台侧无数据），不影响提交但也不提供信息。
- 日收益相关仍是 proxy；`SELF_CORRELATION` 用信号级相关，护栏 2（信号成分重叠）不可省。

### 2026-10-29 — 内置模板 A–F 首次全量实测（顾问账号 USA TOP3000 D1）

依据：用 `scripts/wq_api.py` 对 §4.1.2 的六个内置模板各跑 1 次真实仿真，共消耗日额度 6 次（5000 的 0.12%）。完整数据见 §4.1.2 下的「实测基线」表。

1. **「通过率最高」是失真表述，已修正**：模板 A 实测 Sharpe 1.23 / Fitness 0.58，离顾问门槛 1.58 / 1.0 很远。该注脚的真实含义是「最不容易报错、最容易跑出结果」，与「能过门槛」是两个口径。凡把模板 A 当作高质量样本复用的场合（如 few-shot 示例、默认起点），都会把生成质量锚定在 1.2 量级。
2. **单腿全灭、双腿全过**：A/B/C/F（单信号）4 条全部未过；D/E（两条正交腿相加）2 条全过且分数最高（1.64 / 1.81）。样本仅 6 条不足以称规律，但机制成立——正交腿相加降波动、抬信息比。**在顾问门槛下，双腿混合应作为默认姿势。**
3. **B 差 0.01**（1.57 vs 1.58，Fitness 1.10 已过线），且 TO 11.2% 距上限 70% 有大量余量。这类「贴线」实例的正确处置是**参数邻域搜索**（decay / neutralization / window / truncation），不是换结构。新造模板首跑达标率实测 2/6，邻域搜索的先验成功率显著更高，成本还更低。
4. **未提交 alpha 上 `SELF_CORRELATION` 恒为 `PENDING`**，平台不计算。因此「模板是否值得进 few-shot」在物理上不可能依赖相关性——相关性只在提交动作后才被评估，且它是 **alpha 级**属性而非**模板级**（同一骨架换字段即可绕过）。判定「模板质量」时应显式排除 `SELF_CORRELATION` / `PROD_CORRELATION`。
5. **IS checks 的实际返回集合比 `BLOCKING_CHECKS` 白名单更大**：实测出现 `CLUSTER_TEST`、`OSMOSIS_ALLOCATION`、`MATCHES_THEMES`、`MATCHES_PYRAMID`，均不在旧白名单内。用白名单做「是否达标」判定的实现会静默放行这些项的 FAIL。**正确做法：除相关性两项外，任何 `FAIL`/`ERROR` 都阻断；`WARNING` 不阻断但必须记录**（A 的 `CLUSTER_TEST` 实测为 WARNING，value 1.45 / limit 1.58）。
6. **`CLUSTER_TEST` 在未提交 alpha 上也会给出数值**（本次 A 为 1.45，limit 1.58）。它是「与同簇 alpha 的相似度」的早期信号，可作为提交前低相关的辅助判据，但目前未纳入任何门禁。

### 2026-10-30 — 历史库反查：哪个模板最容易产出可提交 alpha（127 条样本统计，零仿真消耗）

依据：直接对本地 `alpha_db.json`（127 条：14 ACTIVE / 112 UNSUBMITTED / 1 REJECTED）按「顾问 D1 门槛（Sharpe ≥1.58、Fitness ≥1.0、1%≤TO≤70%）」重算，不动用任何仿真额度。完整表格见 §4.1.3。

1. **命中率最高的簇是期权 IV，不是基本面**：期权 IV（skew / pcr_oi）16 次尝试 10 次过线（62.5%）；OI 质量 19 次 8 次（42.1%）；现金流/EV 15 次 4 次（26.7%）；一次性探索的其他 81 次仅 2 次（2.5%）。SKILL 此前把「基本面最稳」当第一起点，是**单腿口径下的结论**，在双腿口径下不成立。
2. **腿数是比数据类型更强的分层变量**：双腿 24 次 / 8 ACTIVE（33.3%），单腿 103 次 / 6 ACTIVE（5.8%），相差 5.7 倍。A–F 首跑「双腿全过、单腿全灭」与历史库独立印证同一机制。
3. **据此新增模板 G（期权 IV skew × 基本面质量）**，写入 §4.1.2。它是库内唯一「多个 50/50 变体全部过线」的骨架：+OI/equity → 2.37/1.89/7.7%（ACTIVE）；+FCF/equity → 2.01/1.57/9.4%（ACTIVE）；+OI/equity 换 decay → 2.37/1.88/9.3%（未提交）。
4. **发现重复仿真**：`2rpzeGab` 与 `ZYE31mzx` 表达式完全相同（仅 decay 10 vs 15），属纯额度浪费——`SimulationCache` 的 hash 去重应在所有批量脚本里强制启用。
5. **9 条「已过线但未提交」存货**（QPGkoVeX 2.16/1.77、pwNrKp3j 2.28/1.62、2rpzeGab 2.37/1.88、1YzMkAdM 1.96/1.37、O0GPG0RR 1.81/1.10、78zb2WGx 1.74/1.32、WjV5Mn5N 1.79/1.45、v27aYRz 1.72/1.04、d5ZVZg5w 1.61/1.19）。**产新 alpha 之前应先把这批提交掉**，零仿真成本；提交前跑 §7.2 护栏 2（信号成分重叠），其中多条共享同一 IV 腿，大概率互撞，按 Sharpe 从高到低只提交首个、同簇其余放弃。
6. **口径提醒**：本节「过门槛」不含 `SELF_CORRELATION` / `PROD_CORRELATION`——这两项只在提交动作后才被平台计算，未提交 alpha 恒为 `PENDING`，因此历史库统计无法预知，只能靠护栏 2 提前拦。

### 2026-10-30 — 存货重跑反证：9 条已过线存货全部掉线（消耗 9 次仿真）

紧接上一条统计，把筛出的 9 条「已过顾问门槛但仍 UNSUBMITTED」的存货按原表达式、原 settings 全部重跑（单批多仿真 9 个，耗时 1m41s，额度 4991→4982）。

| 原 id | 新 id | 旧 S / F | 新 S / F | ΔSharpe | 结论 |
|---|---|---:|---:|---:|---|
| 2rpzeGab | E560aaxm | 2.37 / 1.88 | 1.63 / 1.00 | −0.74 | 唯一指标过线，卡 `LOW_SUB_UNIVERSE_SHARPE` 0.70 vs 0.71 |
| pwNrKp3j | gJeqPP0J | 2.28 / 1.62 | 2.01 / 1.22 | −0.27 | `CONCENTRATED_WEIGHT` 0.154>0.1 + Sub-Universe FAIL |
| QPGkoVeX | MPYl8829 | 2.16 / 1.77 | 1.55 / 1.02 | −0.61 | `LOW_SHARPE` + Sub-Universe FAIL |
| 1YzMkAdM | npvkzzX3 | 1.96 / 1.37 | 1.59 / 0.90 | −0.37 | `LOW_FITNESS`（WARNING 级）0.90 < 1.0 |
| O0GPG0RR | RREZaavz | 1.81 / 1.10 | 1.56 / 0.82 | −0.25 | Sharpe/Fitness/集中度/Sub-Universe 全 FAIL |
| WjV5Mn5N | KPJY88pl | 1.79 / 1.45 | 1.36 / 0.85 | −0.43 | 双指标 FAIL |
| 78zb2WGx | leA6zzY2 | 1.74 / 1.32 | 1.26 / 0.76 | −0.48 | 双指标 + Sub-Universe FAIL |
| v27aYRz | bl62PPgq | 1.72 / 1.04 | 1.44 / 0.74 | −0.28 | 双指标 FAIL |
| d5ZVZg5w | E560aaMm | 1.61 / 1.19 | 1.26 / 0.79 | −0.35 | 双指标 + `LOW_2Y_SHARPE` 1.57 vs 1.58 |

1. **「存货」是伪资产**：历史库里 Sharpe/Fitness 只在**仿真当时**成立。9 条重跑平均 −0.42 Sharpe、无一存活，说明平台在这 3 个月里延长了 IS 窗口 / 加入了新数据，而这些都是 2026-08 前的旧信号。
2. **`OLD_SIMULATION` 是掉线预警而非手续问题**：它不只是「需要重跑一下」，而是强预测「重跑就掉」。现在把它写进 §5.2。
3. **相关性豁免测算全部不成立**：即便把指标修好，9 条的最强冲突 ACTIVE 分别为 Gre2WN65（2.75）、ZYE31mzx（2.37）、9q7nYrZe（2.02）、gJ8kN8kl（1.68），豁免要求新 Sharpe ≥ 冲突 × 1.1，最高的 E560aaxm（1.63）需 ≥ 3.03，全部不可能满足。
4. **ROE 腿是池内最脏的组件**：护栏 2 对 `group_rank(ts_rank(operating_income/equity,126),subindustry)` 命中 12 个 ACTIVE，最强者 Sharpe 2.75。含这条腿的新 alpha 除非自身 Sharpe 能到 3.0+，否则一律别提交。
5. **`IS_LADDER_SHARPE` 的 PASS 阈值确认会打折**：E560aaxm TO=9.1% < 30%，其 limit 实测 2.02 而非 2.22（≈2.38×0.85），与 §5.2.1 一致；`CLUSTER_TEST` 在其上给出 0.63（WARNING），可作为同簇相似度的早期读数。
6. **结论修正**：不要再把「历史过线存货」当作低成本提交来源。真正低成本的路径是——用命中率最高的**骨架**（仍是双腿混合，模板 G 的结构）**换新腿/新字段重新构造**，而不是复用旧表达式。

### 2026-10-30 — 门槛核对：数值未提高，但发现 Power Pool 低门槛通道

用户提出「已是正式顾问，门槛可能被提高」，用实时数据核了一遍。**结论：常规门槛一个数字都没变，真正的新东西是 Power Pool。**

**验证方法**：`GET /alphas/{id}` 的 `is.checks[].limit` 是权威值（不是文档、不是 SKILL 记忆）。取自当天重跑的三个 USA TOP3000 D1 alpha：

| 检查项 | 实测 limit | SKILL 旧值 | 是否变化 |
|---|---:|---:|:---:|
| LOW_SHARPE | 1.58 | 1.58 | 未变 |
| LOW_FITNESS | 1.0 | 1.0 | 未变 |
| LOW_TURNOVER / HIGH_TURNOVER | 0.01 / 0.70 | 同 | 未变 |
| CONCENTRATED_WEIGHT | 0.1 | 0.1 | 未变 |
| CLUSTER_TEST | 1.58 | 1.58 | 未变 |
| LOW_2Y_SHARPE | 1.58 | 1.58 | 未变 |
| IS_LADDER_SHARPE | 2.02（TO 9.1% → 2.38×0.85）/ 1.58 | 与 §5.2.1 一致 | 未变 |

附带确认：`LOW_SUB_UNIVERSE_SHARPE` 的 limit 确实是 `0.75·√(1000/3000)·Sharpe = 0.433·Sharpe`（E560aaxm：0.433×1.63=0.71，实测 limit 0.71 ✓），即**抬高 Sharpe 会同步抬高它的门槛**，不能靠提 Sharpe 硬冲。

**新增（文档来源 `alpha-submission`，2026-09-18）**：Power Pool Alphas 通道，Sharpe 只要 **≥ 1.0**，代价是 ≤8 算子、≤3 唯一字段、Power Pool Correlation < 0.5。已写入 §5.1.2 与 §5.2。

**实测行为**：`POWER_POOL_CORRELATION` 在 22 个 ACTIVE 中的 9 个上出现，但**全部 `PENDING`**，`is.powerPoolCorrelation` 为 `None`。所以它现在不能当判据，只能按 4 条硬约束自己预筛。

**对「门槛提高」这个问题的直接回答**：数值没提高，但**有效门槛确实在上升**，机制是两个——① 信号随时间衰减（9 条存货平均 −0.42 Sharpe）；② 自己的 ACTIVE 池越厚，SELF_CORRELATION 越难过（豁免要求新 Sharpe ≥ 冲突 × 1.1，池里最强已到 2.75，等于要求新 alpha 做到 3.03）。**这是"池子变挤"，不是"分数线变高"。**


### 2026-10-30 — IV skew × ROE（模板 G）优化：Fitness 解法与「换字段」的边界

用户给 `0.5*rank(ts_mean((iv_call_180-iv_put_180)/iv_mean_180,5)) + 0.5*group_rank(ts_rank(operating_income/equity,126),subindustry)`，反馈 Fitness 略低（实测 `LLMbXVjn` S=1.59 / F=0.95 / TO=8.0%，`LOW_FITNESS` FAIL；`E560aaxm` S=1.63 / F=1.00 卡 `LOW_SUB_UNIVERSE_SHARPE` 0.70 vs 0.71）。两轮共 20 次仿真（额度 5000→4971）。

**结论一：Fitness 的解药是 INDUSTRY 中性化，不是 decay。** 同一表达式 SUBINDUSTRY(d15) → INDUSTRY(d15)：`F 0.95→1.08`、`Returns 4.47%→5.32%`、TO 几乎不动（8.0%→7.4%），`mLo2xNm9` 全部 IS check PASS。反向验证：decay 15→0 把 TO 抬到 19.7%、Sharpe 抬到 1.77，Fitness 反而掉到 0.89——因为分母从地板 0.125 变成真实 TO 0.197（+58%）而 Returns 只涨 12%。

**结论二：这条表达式无论如何都提交不了。** 护栏 1 显示 `mLo2xNm9` 与已 ACTIVE 的 `ZYE31mzx`（同一表达式）日收益相关 **0.975**，豁免需 Sharpe ≥ 2.37×1.1 = 2.61，实测 1.66 → 必 FAIL。

**结论三：在 IV 簇内换字段是无效工作量。** 20 次仿真里把 IV 腿换成 90/120/270 天 skew、`implied_volatility_mean_skew_270/360`、`pcr_oi_270`，质量腿换成 `cashflow_op/equity`、`operating_income/assets`、`free_cash_flow_reported_value/assets`、`ebitda/enterprise_value`，与池内 IV 类 ACTIVE（`58p0232N`/`ZYE31mzx`/`XgoQMAq1`）的日收益相关全部落在 **0.55–0.94**，无一低于 0.5。附带发现：IV × 现金流质量腿的组合几乎必然触发 `LOW_SUB_UNIVERSE_SHARPE`（0.29–0.51 vs limit 0.73–0.81），换期限 / 换中性化 / 降 truncation 都救不回来。

**结论四：脱簇后的可行解。** 把第二腿换到池内无人使用的 pv1 反转腿：

```fastexpr
0.4 * rank(-(close / open - 1))
+ 0.6 * group_rank(ts_rank(cashflow_op / equity, 126), subindustry)
-- decay=10, neutralization=INDUSTRY, truncation=0.08, nanHandling=ON
```

`E560gqE1` → **Sharpe 2.10 / Fitness 1.43 / TO 11.7% / Returns 5.81% / DD 2.7%**，全部 IS check PASS；护栏 2 无信号成分重叠；护栏 1 最大相关 **0.509**（vs `YPvlEl0l` S=1.63，豁免门槛 1.79，2.10 已满足），其余 0.401 / 0.373。次优 `bl62oNLK`（0.4×IV120 + 0.6×反转，S=1.71 / F=1.15 / TO 23.6%）与 `58p0232N` 相关 0.684，豁免门槛恰好 1.71——贴线，不建议。

**方法论沉淀**：本轮把「优化」拆成两个独立问题分别验证——① 指标能不能过（参数邻域搜索，3 次仿真定位 INDUSTRY）；② 相关能不能过（护栏 1+2，7 次仿真证明 IV 簇已饱和）。**先用少量仿真确认「指标解」存在，再用护栏判断这个骨架值不值得继续投入，比直接扑在字段排列组合上省得多。**

### 2026-10-30 — 提交 E560gqE1 失败：PROD_CORRELATION 0.8045 硬否决，以及「403 响应体才是判定书」

按上一轮结论提交 `E560gqE1`（0.4×pv1 反转 + 0.6×cashflow_op/equity，S=2.10 / F=1.43 / TO 11.7%）。**结果：未提交成功，被 `PROD_CORRELATION` 一票否决。**

**过程**：复核全绿（本地 gate PASS，13 项 IS check 全 PASS，`CLUSTER_TEST` 仅 WARNING），`POST /submit` 返回 **201**，但轮询 2 分钟 `dateSubmitted` 始终 `None`、status 卡 `UNSUBMITTED` —— 典型的「201 吞提交」。**再 POST 一次拿到 403，响应体给出了真实判定**：

```
PROD_CORRELATION  FAIL    value=0.8045 limit=0.7
SELF_CORRELATION  PASS    value=0.6226 limit=0.7
REGULAR_SUBMISSION PASS   value=0      limit=4      ← 配额根本没用完
```

**三条结论**

1. **指标全 PASS 与「能提交」是两件事。** `E560gqE1` 的每一项本地与平台 IS 指标都过线，`CLUSTER_TEST` 只是 WARNING，照样被生产池相关一票否决。此后评估候选的口径必须改成「指标 + 相关性」双轨，且相关性以提交时的 403 body 为准。

2. **本地护栏只能排除、不能放行。** 护栏用自己的 ACTIVE 池算日收益相关，近似 `SELF_CORRELATION`；它给出 0.509，实际 0.6226（低估 0.11），而真正致命的 `PROD_CORRELATION` 护栏**完全覆盖不到**。护栏 ≥ 0.45 就应按高危处理。

3. **`is.prodCorrelation` 是僵尸字段。** 22 条 ACTIVE 上全部为 `0.0`，平台不回算（`POWER_POOL_CORRELATION` 同样恒 `PENDING`）。因此「按信号族统计生产池拥挤度、挑不拥挤的族去造」这条路**做不出来**，已放弃并删除了相应脚本，不要再试。

**对 `E560gqE1` 的判读**：0.4×反转 + 0.6×现金流质量 这个组合与生产池相关 0.80，说明两条腿各自都是极其拥挤的常见信号，`SELF_CORRELATION` 0.62 也印证了这一点。靠调权重/decay/中性化降不到 0.7 以下——这与 IV 簇那 7 次仿真的结论一致：**同一信号族内换参数/换期限不改变相关性量级**。要过，只能换数据源（ Analyst / Sentiment / 供应链 / 另类数据这类池内无人使用的）。

**代码改动**：`wq_api.submit_verified` 在判定为「201 吞提交」后会自动再 POST 一次，并用新增的 `submit_verdict(resp)` 解析 403 body → 返回 `submit_blocked(PROD_CORRELATION=0.8045(limit=0.7))`；仅当 body 里没有任何 FAIL 项时才报 `submit_403_quota_exhausted`。新增 `scripts/submit_one.py`：先复核（status / gate / 全量 checks / 相关性）再决定是否提交，`--do-submit` 才真正动手，避免误提交与重复提交。

### 2026-10-30 — 换数据源两轮 20 次仿真：0/20，以及「冷门字段」假说的破产

`E560gqE1` 被 `PROD_CORRELATION 0.8045` 否决后的应对是「换数据源」。两轮各 10 次仿真（额度 4961→4941），**全部失败，最高 Sharpe 1.16**。

**第三轮（只按「我方零使用」选源）** — 选出 model51（系统性风险）、pv13（竞品/供应链关系）、news18（Ravenpack）、socialmedia8。结果：Sharpe **0.10–0.52**，含 model51 腿的普遍带 **46%–64% 回撤**并 `CONCENTRATED_WEIGHT FAIL`。

**第四轮（修正为「全局热门 ∩ 我方零使用」）** — 选出 `anl4_dts_rspe`（分析师分歧）、`anl4_netprofit_number`（覆盖度）、`capex/sales`、`adv20`、`sharesout`、`(high-low)/close`。结果：Sharpe **−0.33–1.16**，最好的是 `R4-3 0.5disp+0.5capex`（S=1.16 / F=0.62 / TO=4.9% / DD=3.9%）。

**三条结论**

1. **冷门是有原因的。** 只按「我方零使用」选，会选中全局也冷门的字段（model51 最高 userCount 4140、pv13 2818、socialmedia8 2783、news18 1238），它们本来就弱。改成「全局 userCount≥1500 ∩ 我方零使用」后，最好成绩从 0.52 提升到 1.16——方向对了，但**仍差 0.42 才够 1.58**，而参数邻域搜索历史上只能带来 ~0.07–0.10 的 Sharpe 提升。

2. **pv1 微观结构腿在这批里全灭。** `rank(-adv20)`、`rank(-ts_delta(sharesout,250))`、`rank(-ts_mean((high-low)/close,20))` 单独配对的 Sharpe 是 0.11 / 0.80 / 0.11，回撤最高 81%。真正撑住的是**两条慢速基本面/分析师腿**的组合（disp + capex，DD 3.9%）。

3. **`anl4_*_flag` / `anl4_*_ft` 是分类标记，不是数值预测值**（description 为 "forecast type (revision/new/...)"），不能做 `ts_rank`。同族只有 `*_number`（覆盖数量）、`anl4_dts_rspe`（估计标准差）、`anl4_ebit_value`（公告实际值）是数值字段——选字段前必须读 description，否则白烧仿真。

**由此产生的策略修正（重要）**：既然 `PROD_CORRELATION` 既不可预测也难以靠换源规避，另一条路是**走豁免**——相关性 ≥0.7 时，若新 alpha 的 Sharpe ≥ 冲突 alpha × 1.1 仍可过。我方池内最强 ACTIVE 已达 2.75，说明高 Sharpe 的拥挤信号确实能过关。`E560gqE1` 是败在「Sharpe 2.10 不够高」而不是「信号太像」。下一步应回到**能出高 Sharpe 的成熟信号族**（pv1 / fundamental6 / analyst4 / option8），把目标定在 2.5+ 去撞豁免线，而不是继续在低 Sharpe 的空白区里找。

**工具**：`scripts/datasource_scan.py`（零仿真成本）新增「甜点区」=`userCount≥1500 ∩ 我方零使用`；`--min-cov` 控覆盖度、`--min-user` 控热度、`--show <kw>` 按 dataset 关键字查字段并打印 description。

### 2026-10-31 — 豁免路径实跑：本账户已饱和，IS 与相关性互斥

用户要求「按豁免路径起一轮」：克隆 proven 高 Sharpe 结构（Gre2WN65 估值+质量 S=2.75、bldLbe6R 4 腿 S=2.22），换掉饱和腿 + 扫 neut/decay，目标撞 1.1× 豁免线。新增 `scripts/opt_exempt.py`（10 候选，batch_size=1 防连坐），跑两轮共 ~10 次有效仿真。

**结果（IS 检查 + 日收益 proxy 相关）：**

| 候选 | S | F | TO | IS | 最大 proxy 相关 | 结论 |
|---|---:|---:|---:|:--:|---|---|
| A1 EV/cf+FCF/eq IND d0 | 1.47 | 0.79 | 15.0% | ✗ | 0.651 (Gre2WN65 2.75) | 换腿掉线 |
| A2 EV/cf+FCF/eq SEC d4 | 1.06 | 0.59 | 7.6% | ✗ | — | 换腿掉线 |
| A3 EV/cf+FCF/liab IND d0 | 1.40 | 0.75 | 14.8% | ✗ | 0.635 | 换腿掉线 |
| **B1 4leg IND d0** | **2.12** | 1.29 | 26.6% | ✅ | **0.973** (bldLbe6R 2.22) | 需≥2.44 |
| B2 4leg EV/cf SEC d4 | 1.55 | 1.17 | 13.7% | ✗ | 0.919 | 掉线+相关 |
| B3 3leg SEC d4 | 1.24 | 0.85 | 9.2% | ✗ | 0.732 | 掉线+相关 |
| **C1 eps/close+FCF/liab IND d0** | **2.01** | 1.32 | 17.7% | ✅ | **0.810/0.798/0.750** | 需≥2.44/2.22/2.48 |
| C2 ROE/close+analyst SEC d4 | 0.90 | 0.54 | 5.8% | ✗ | 0.837 | 掉线+相关 |
| C3 (cf-capex)/close+FCF/eq SUBIND | 1.48 | 0.83 | 15.8% | ✗ | 0.807 | 掉线+相关 |
| C4 4leg fresh SEC d4 | 1.56 | 1.16 | 14.6% | ✗ | 0.848 | 掉线+相关 |

**三条铁律：**

1. **OI/equity 腿不可替换**。A 组把质量腿换成 FCF/equity / FCF/liab，Sharpe 直接塌到 1.06–1.47——`operating_income/equity` 才是 Sharpe 引擎，不是可替换组件。
2. **est_eps/close 家族能出清洁 IS passer（B1=2.12 / C1=2.01 全过），但它是 bldLbe6R 的克隆**——B1 与 bldLbe6R 日收益相关 **0.973**（仅 decay 0 vs 4）、C1 与三个 est_eps/close 家族 alpha 相关 0.75–0.81。豁免需 Sharpe ≥ 冲突 × 1.1 = 2.22×1.1 = **2.44**，两条都差 0.3+。
3. **IS 过线与相关性过线在本账户互斥**。达到 S≥1.58 的两条（B1/C1）必然 ≥0.7 相关；相关性 <0.7 的（A1/A3，proxy 0.63–0.65）必然 S<1.58。中间没有「既过 IS 又 <0.7」的甜点区。叠加 proxy 低估 selfCorrelation ~0.11（E560gqE1 实证：proxy 0.509 vs 实测 SELF 0.623）真实相关更高，甜点区更窄。

**根因**：本账户 22 条 ACTIVE 已覆盖两大引擎（OI/equity 9 条、est_eps/close 4 条）及其卫星腿（FCF/liab、ROE/close、动量、-liab/assets、IV skew）。任何基于这些引擎的新 alpha 都 ≥0.7 相关，且无法超越被克隆的冠军（2.22–2.75）的 1.1 倍。换空白数据源（第 3/4 轮）最高只到 1.16，连 IS 都过不了。**结论：本账户在已知家族内已饱和，增量提交期望收益≈0。**

**可行出路（未验证，留给下一轮）：**
- 唯一的数学可能是在 OI/equity/est_eps/close 之外找到**第三个高 Sharpe 引擎**且该引擎在本池无人使用——第 3/4 轮未找到（最高 1.16），需要更系统的因子挖掘而非字段排列。
- 或接受饱和现实，停止在本账户增量提交，转去**挖掘全新数据源的慢信号**（analyst 全文、供应链、另类数据），这类在第 4 轮甜点区里 `anl4_*` 数值字段（分歧/覆盖度）相关最低（0.5 档），是相对不拥挤的方向，但需要更长回看窗口和更精细的构造。

**工具更新**：`scripts/guard_new.py` 增加 `--glob`（默认 `opt_exempt_results.json`）与 `--only` 过滤，可对任意一轮候选跑双层护栏；`scripts/opt_exempt.py` 在 `run_many` 后加了空 alpha_id 重试兜底（偶发 API 返回空 id）。`scripts/exempt_scan.py` 把 22 条 ACTIVE 按 Sharpe 排序、输出结构特征到 `.workbuddy/active_structures.json`，是豁免路径的零成本起点。

### 2026-10-31 — Power Pool 形状的结构性洞察：(A−B)/mean(A,B) 是 ≤3 字段下的唯一高 Sharpe 结构

用户候选 `rank(ts_decay_linear((implied_volatility_call_180 - implied_volatility_put_180) / implied_volatility_mean_180, 5))`，问能否做成 PP alpha。**零仿真消耗判定，结论：形状够格、内容已死。**

**四道 PP 闸门的实际读数**：

| 闸门 | 阈值 | 候选实测 | 判定 |
|---|---|---|:--:|
| 算子数 | ≤ 8 | 4 | ✓ |
| 唯一字段 | ≤ 3 | 3 | ✓ |
| Sharpe | ≥ 1.0 | 同族 1.55（`58p0232N`） | ✓ |
| PP 相关 | < 0.5 | 撞 `58p0232N`，信号级相关 ≈1.0 | ✗ |

**致命点**：池内已有 ACTIVE `58p0232N` = `rank(ts_mean(同一 IV skew, 5))`（S=1.55 / F=1.18 / TO=11.5% / INDUSTRY / decay 10）。候选与它**同字段、同窗口、同 rank 外壳，只差 `ts_mean`→`ts_decay_linear`**。PP 相关门槛 0.5 比 SELF 的 0.7 更严，同一信号换平滑算子必挂。历史佐证：`JjGEGvJA` 即 `rank(ts_decay_linear(skew, 10))`（S=1.56 / F=1.00 / TO=16.1%），早已跑过、从未提交成功。

**核心洞察（可复用）**：IV skew 单腿就能到 Sharpe 1.55，**不是因为 IV 字段，而是因为 `(A − B) / mean(A,B)` 这个「两个同源反向分子 + 一个同源分母」的 3 字段形状**。分母取两分子均值使该指标天然有界，带来低换手、低回撤和稳定排序——这是在 ≤3 字段约束下唯一能同时满足「Sharpe ≥1.0」和「形状合规」的结构。推论：

- **优化 PP 候选应保留这个差分形状、换数据族**，而不是换期限/换窗口（后者已被 §12 的 7 次仿真证伪：同族换期限相关仍在 0.70–0.94）。
- 判定一个 PP 候选有没有希望，先问「它的 3 个字段是否构成一个正向分量对 + 一个归一化分母」；若是单比率（`a/b`）或单字段 rank，Sharpe 几乎必然落在 0.6–0.9（§5.1.2 首批实测 9 条非 model51 候选 0.09–0.92）。

**同构替代候选（零成本从本地字段快照挖出，未仿真）**：

| 族 | 正向分量对 | 覆盖度 | 我方使用 | 备注 |
|---|---|---|---|---|
| news12 | `news_high_exc_stddev` / `news_low_exc_stddev` | 0.965 / 0.971 | 零 | 新闻窗口内「高点→最新价」「最新价→低点」标准化变动；本质是价格量，需警惕与 pv1 振幅/反转隐藏相关 |
| analyst4 | `highest_sales_estimate` / `lowest_sales_estimate` | 1.0 / 1.0 | 零 | 语义是预测区间宽度（分歧），不是方向，需重新设计符号 |
| analyst4 | `anl4_buy` / `anl4_hold` | 0.624 | 零 | 均为 VECTOR，需 `vec_avg`，按旧经验不可直接进标量算子 |

**字段语义陷阱补充**：`implied_volatility_mean_180` 的 description 明确是 "The average of IvCall180 and IvPut180"——分母与分子同源，这正是该指标能稳定的原因。构造同构指标时应显式复刻这一点（用 `(A+B)/2` 作分母），不要换成 `close` / `cap` 之类异源分母。

---

### 2026-11-03 — 社区 ARC/GLB 模板复现：GLB 结构性不可达，EUR 打通后被 PROD_CORRELATION 否决

**背景**：按顾问论坛文章《10 个超级高效好用的 ARC/GLB 模板》复现，目标是从 ARC/GLB 两区挑"冷门但有信号"的字段套模板挖 alpha。
7 批共 47 次 FULL 仿真 + 1 次提交。

**一、文章前提与平台现实冲突（全部 API 实测）**

| 文章声称 | 实测 |
|---|---|
| §03 若干"2026-03 零用户抢跑数据集" | 在 GLB 列表端点**全部 EMPTY**（区域未铺开） |
| 模板 F2 用 `oth176_*`、F5 用 `star_rev_surprise`(model33) | 两个数据集**不在 GLB** |
| 模板依赖 `ts_decay_exp_window` / `group_median` | **GLB 不可用**（unknown/inaccessible operator） |
| 区域写作 "ARC/GLB" | 合法 region 代码里**没有 ARC**（最接近 AMR） |

GLB 实际可用且成熟的数据集：`model26`(388)、`model38`(200)、`model77`(20)、`model110`(8)、`fundamental17`(895)、`fundamental23`(1748)、`insider_agg_matrix`(17)。

**二、GLB 首批 8 候选：EMEA 是结构性短板**

| 候选 | 表达式骨架 | S | F | TO | AMER | APAC | EMEA |
|---|---|---|---|---|---|---|---|
| C7 STAR 估值 | `group_neut(vector_neut(rank(ts_arg_min(ts_backfill(star_val_sector_rank,60),120)), rank(ts_delta(cap,1))), subindustry)` | 1.85 | 0.99 | 26% | 0.95 | 1.75 | **0.61** |
| C5 EBITDA/EV | `group_neut(group_rank(ts_rank(fnd17_ebitda2ev,126),subindustry), industry)` | 1.76 | — | 66% | — | — | <0.6 |
| C4/C8 ROE/ROA | 同 C7 形态换 fnd23_roe | 1.38/1.37 | — | 69% | — | — | <0.6 |
| C2/C6 model77 情绪、insider | — | 0.15/0.10 | — | — | — | — | 死 |

第二批 5 个 EMEA 定向优化（降 decay / 去市值 delta 腿 / 双腿混合 / INDUSTRY 中性化）后，
13 次 GLB 仿真的 EMEA 分布 **−0.31 ~ 0.77，无一达 1.0**；降 decay 到 0 虽把 EMEA 抬到 0.77，
代价是 TO 冲到 79.1%（越 70% 上限）、F 崩到 0.58。**结论：市场结构问题，不是参数问题**，
除非引入 EMEA 专属数据源，否则不再投 GLB 预算。

**三、EUR 打通（单区域没有三子区门槛）**

迁移同信号到 EUR/TOP2500，经两刀优化后 4 个候选全检查通过：

| 改动 | S | F | TO | 说明 |
|---|---|---|---|---|
| 基线（argmin=120，无平滑） | 1.64 | 0.78 | 26.25% | F 差 0.22 |
| 市值腿加 `ts_mean(...,10)` | 1.51 | 0.98 | 15.70% | 只钝化对冲腿，不动主信号 |
| 再收窄 `ts_arg_min` 120→60 | **1.85** | **1.27** | 17.27% | 决定性一刀 |

四个通过者横跨 sm8/10、decay 4/5/6，指标稳定在 S 1.80–1.90 / F 1.26–1.27；
相邻的 a45、a75 则子宇宙检查失败（0.91/0.95、0.85/0.86）⇒ **a60 是真最优点**。

**四、失败的三个方向（都值得记）**

| 尝试 | 结果 | 原因 |
|---|---|---|
| `hump(alpha, 0.01)` 压换手 | S 1.64→**0.08**，TO→0.77% | rank 后数值量级太小，阈值吞掉几乎全部调仓 |
| 提高 decay 5→10 降换手 | TO 26.3%→15.2%，但 S 1.64→1.31，F 0.78→0.73 | 信号衰减快，平滑信号本身就伤 Sharpe |
| 缩宇宙 TOP2500→1200/800 | S 0.59~0.66 | 该信号需要大宇宙才活 |

**五、提交被拒：两项 FAIL，一可见一不可见**

提交 `JjeGme5m`（S 1.80 / F 1.26 / TO 16.02%）→ 403 判定书：

| 检查项 | 仿真后 | 提交判定 |
|---|---|---|
| `IS_LADDER_SHARPE` | WARNING 0.88/1.58 | **FAIL 0.88/1.58**（同一数值，两种裁定） |
| `PROD_CORRELATION` | PENDING | **FAIL 0.8314/0.7** |
| `SELF_CORRELATION` | PENDING | PASS（无值） |
| `REGULAR_SUBMISSION` | PENDING | PASS 0/4（配额未消耗） |

**三条结论**

1. **`gate_report` 通过只是必要条件。** ladder 类检查的 WARNING 不可采信，必须按 value<limit 判 FAIL
   → 已改为 `gate_report(strict=True)` 默认口径，并新增 `scripts/preflight.py`。
2. **`PROD_CORRELATION` 无法本地预测，只能用拥挤度先验分级。** EUR/TOP2500 的 `star_val_sector_rank`
   已有 19,800 个 alpha → 实测 0.8314；同族参考值：EBITDA/EV 0.7785、短周期反转 0.9673。
3. **四个同源候选不必逐个提交。** 只差平滑窗与 decay，prod corr 与 ladder 必然同量级，
   继续提交只是消耗额度，不改变结论（剩余配额保留）。


## 2026-11-04 · GBR/TOP700 价格反转族（analyst_revision_horizons）从 0.82 打到 1.78

起点：用户已有一条 `-ts_rank(price_change_30d_long_term, 22)`（GBR/TOP700/d1/SUBINDUSTRY，
QUICK 模式 S=0.82 / F=0.33 / TO=26.1%，CONCENTRATED_WEIGHT + LOW_2Y_SHARPE 双挂）。

**一、⚠️ QUICK 模式的 Sharpe 在 GBR 上系统性高估 0.4–0.5，不可用于定稿**

同一表达式 QUICK vs FULL 实测（13 组对照，全部同 settings 只改 `simulationMode`）：

| 表达式 | QUICK S | FULL S | 差 |
|---|---:|---:|---:|
| `rank(-ts_rank(短+中+长,126))` d5 | 1.94 | 1.43 | −0.51 |
| `rank(-ts_tscore(短+中+长,126))` d5 | 1.92 | 1.47 | −0.45 |
| `rank(-ts_rank(长,126))` d10 | 1.74 | 1.30 | −0.44 |
| `rank(-ts_rank(短+中+长,126))` d10 INDUSTRY | 1.95 | 1.52 | −0.43 |

逐年看，差异集中在 2014（1.00 vs 0.58）、2020（3.36 vs 1.55）、2023（1.58 vs 0.61）——
QUICK 的抽样显然在波动大的年份偏乐观。**⇒ SKILL §5.1.4 ⑧ 的「QUICK 指标与 FULL 完全相同」
只在个别样本成立，不能当通则。定稿必须 FULL 重跑；QUICK 只用来判断方向。**

**二、决定性杠杆是 `ts_rank` 窗口，不是 decay**

同一 `-ts_rank(price_change_30d_long_term, N)` 的 QUICK 扫描：

| N | 22 | 66 | 126 | 168 | 189 | 252 | 378 |
|---|---|---|---|---|---|---|---|
| S | 0.82 | 1.36 | **1.68** | 1.61 | 1.56 | 1.63 | 1.59 |
| TO | 26.1% | 19.4% | 17.9% | 17.2% | 16.9% | 16.4% | 15.9% |

把 22 天窗拉到 126 天，Sharpe 直接翻倍、换手降 1/3；之后再拉长已无增益（168–378 都在 1.56–1.63）。

**三、GBR 专用冷门字段：`*_vs_ftse100_30d_*` 与 52 周高低点（alphaCount 9–50）**

同一数据集 `analyst_revision_horizons` 内的冷门字段（均在 GBR 可用）：

| 字段 | alphaCount | 单独成腿 FULL S |
|---|---:|---:|
| `price_change_vs_ftse100_30d_{short,medium,long}_term`（3 腿求和） | 9–20 | 1.54 |
| `pct_change_from_52week_high_long_term`（**反号**） | 37 | 1.32 |
| `pct_diff_200day_moving_average_long_term`（**反号**） | 15 | 1.31 |
| `pct_diff_50day_moving_average_long_term`（**反号**） | 25 | 0.94 |
| `pct_change_from_52week_low_long_term`（**正号**，即原方向） | 12 | **−1.23**（反号后 ≈ +1.23） |

- **英国大盘是「反 52 周高点」的**：`+rank(ts_rank(pct_change_from_52week_high))` 使 0.5/0.5 混合
  从 +1.43 直接翻到 **−0.23** ⇒ 该腿单独 Sharpe ≈ −1.9。反号后才是可用腿，与文献（52 周高点动量）相反。
- 换成 ftse100 相对口径（去掉指数 beta）比裸价格好：裸 3 腿求和 1.43 → ftse 相对 1.54。
- 分析师修正类字段（`analyst_revision_percentile_score_long_3` 0.34、
  `model_score_change_30d_long` 0.16、`recommendation_change_component_long` −0.19）
  **单独都不可用**，本数据集里能承载信号的是价格分量，不是修正分量。

**四、最终形态：三腿等权/近似等权，全部检查通过**

```
0.4*rank(-ts_rank(ftse100 相对 短+中+长, 126))
+ 0.3*rank(-ts_rank(pct_change_from_52week_high_long_term, 126))
+ 0.3*rank(-ts_rank(pct_diff_50day_moving_average_long_term, 126))
decay=5, SUBINDUSTRY, truncation=0.08, maxTrade=ON, FULL
```

FULL 实测 `O0ANYnG1`：**S 1.78 / F 1.57 / TO 12.44% / Ret 9.71% / DD 4.81% / 2Y 1.65 / subU 0.90(limit 0.84) / CLUSTER 1.38**，
IS checks 全 PASS（只剩 SELF/PROD_CORRELATION 为 PENDING）。对比起点：S 0.82→1.78、F 0.33→1.57、TO 26.1%→12.4%、
与原 alpha 日收益相关仅 **0.246**（不是同一条曲线的微调）。

同批可选项（全部 IS PASS，供 A/B）：`ftse_h52_med` 1.75/1.51（DD 7.8% 偏差）、
`ftse_h52_low52` 1.71/1.46（subU 1.11 最稳）、`triple` 1.68/1.45（TO 10.5%、DD 4.3%）、
`ftse_h52` 1.70/1.47。

**五、参数邻域不稳，别把它当成"万能骨架"**

w126/d5 是实测峰值，邻域退化明显：`fh50_w168` 2Y 检查 FAIL、`fh50_d10` S 1.78→1.70、
`triple_d10` 1.68→1.61、`ftse_h52_w252` 1.70→1.40。⇒ 交付时报"峰值 + 邻域"，
不要只报单点；且这三腿高度同源（都吃价格），PROD_CORRELATION 预期偏高，提交前按 §9.1 的拥挤度先验分级。

---

### 2026-11-04（第二轮）— `PROD_CORRELATION 0.7621` 被拒 → 换族混腿 → `ZYQbbVnj` ACTIVE

**一、被拒现场**

上一轮定稿的 GBR/TOP700 三腿价格反转 `O0ANYnG1`，IS checks 全 PASS
（S 1.78 / F 1.57 / TO 12.44% / subU 0.90(limit 0.84) / CLUSTER 1.38），
`POST /alphas/{id}/submit` **第 1 次 POST 就 403**：

```
PROD_CORRELATION = 0.7621 (limit 0.7)   ← 唯一 FAIL
SELF_CORRELATION PASS
```

**配额没有消耗**（403 且 `REGULAR_SUBMISSION` 未 FAIL）。三腿全部来自
`analyst_revision_horizons`（`model` category）的**价格分量**，即整个表达式只有
"GBR 大盘价格反转"这一族信号——同族短周期反转在全局池的参考值是 **0.9673**。

**二、第一步：一次扫清 GBR/TOP700 的全部字段**

`/data-fields` 不带 `dataset.id`、`limit=50`（**200 会被 400 拒绝**）+ `offset` 翻页：

| 指标 | 值 |
|---|---|
| 字段总数 | **10,000** |
| dataset 数 | **138** |
| `type=MATRIX` | **6,094** |
| `MATRIX` 且 `coverage≥0.5 且 alphaCount<200` | **1,750** |

⇒ "没有别的族可换"是错误前提。真正的问题不是没有字段，而是**没按族筛过**。

**三、第二步：跨族单腿 FULL 实测排座次（20 条候选）**

设置统一：GBR/TOP700/delay=1/decay=5/SUBINDUSTRY/truncation 0.08/maxTrade ON，
表达式统一 `rank(±ts_rank(field, 126))`（部分改 `group_rank` / 去掉 `ts_rank`）。

| 腿 | dataset / category | 表达式 | FULL S | F | TO |
|---|---|---|---:|---:|---:|
| `breakaway_gap_up_mean_simscore_lookback60` | pattern_scores / pv | `rank(-ts_rank(f,126))` | **1.11** | 0.52 | 18.8% |
| `breakaway_gap_up_dynamic_simscore_lookback60` | pattern_scores / pv | 同上 | **1.05** | 0.47 | 19.4% |
| `common_gap_down_mean_simscore_lookback120` | pattern_scores / pv | `rank(ts_rank(f,126))` | **−1.36** | −0.88 | 10.9% |
| `mean_similarity_continuation_v_bottom` | pattern_scores / pv | 同上 | −0.98 | −0.40 | 22.3% |
| `mdl250_lmt_open_eq_score` / `mdl250_hc_eq_short` | model250 / model | `rank(f)` | 0.46 / 0.47 | 0.11 / 0.22 | 38.8% / 12.4% |
| `credit_risk_leverage_score_d1` | model36 / model | `rank(ts_rank(f,126))` | 0.36 | 0.12 | 9.7% |
| `default_risk_global_percentile_d1_2` | model36 / model | 同上 | 0.10 | 0.02 | 9.3% |
| `mdl238_sector_rank` | model238 / model | `group_rank(f,subindustry)` | 0.23 | 0.07 | 7.3% |
| `mdl238_region_owner_rank` | model238 / model | 同上 | −0.11 | −0.02 | 3.7% |
| `mdl25_eq_ro_v4_2_1_v21` | model25 / model | `rank(ts_rank(f,126))` | 0.23 | 0.06 | 4.2% |
| `mean_loan_rate` / `loaned_share_count`（shortinterest） | model | 同上 | CANCELLED（字段不可用） | — | — |
| `count_institutional_holders_security` / `market_value_*_disposed`（institutions6） | model | 同上 | −0.17 / −0.12 | — | 10% |
| `avg_secondary_top_buy_shares` / `avg_secondary_top_sell_shares`（insider） | model | 同上 | 0.30 / 0.00 | — | **141% / 150%** |
| `directional_indicator_*`（insider） | model | 同上 | −0.31 / 0.18 | — | 115–120% |

结论：

- **全 GBR 非价格池里，单腿 FULL S > 1.0 的只有 `pattern_scores` 这 2 条**
  （`breakaway_gap_up_*`）；其余全在 −0.3 ~ 0.5。
- 但**混腿不需要单腿强**：0.3–0.5 的腿只要"加进来不拖后腿"就有价值。
- **insider / shortinterest 这类腿换手 110–150%**，直接违反 TO < 70%，连混腿都别考虑。
- 反转号检验：`gap_down_mean` 原方向 −1.36，反号后 ≈ +1.36，**比 breakaway 还强**——
  这是下一轮的现成线索（本轮未测）。

**四、第三步：混腿权重梯度（同一骨架，只动权重与正交腿窗口）**

骨架 = `price_change_vs_ftse100_30d_{short+medium+long}`（下称 ftse）+ `pct_change_from_52week_high`（52w）
+ 正交腿 ps（`breakaway_gap_up_mean_simscore_lookback60`）。
设置 decay=5 / SUBINDUSTRY / truncation 0.08 / maxTrade ON 全不变。

| Alpha | 表达式 | 价格族权重 | ps 的 `ts_rank` 窗口 | FULL S | IS_LADDER | PROD_CORR |
|---|---|---:|---:|---:|---|---:|
| `O0ANYnG1` | 0.40 ftse + 0.30 52w + 0.30 MA50 | **100%** | — | 1.78 | PASS | **0.7621** |
| `kqNo1nE6` | 4 腿 0.30/0.225/0.225 + 0.25 ps_dyn | 75% | 126 | 1.78 | PASS 2.12/2.02 | **0.7510** |
| `Xg9b7z7a` | 0.40 ftse + 0.30 52w + 0.30 ps | 70% | 60 | 1.82 | PASS 1.84/1.75 | **0.7232** |
| `omELnaov` | 同上 | 70% | 100 | 1.74 | PASS 1.81/1.75 | **0.7236** |
| `JjeN5nrO` | 同上 | 70% | 126 | 1.73 | PASS 1.80/1.75 | **0.7184** |
| `mLomgpd5` | 同上 | 70% | **252** | 1.80 | PASS 2.09/2.02 | **0.7155** |
| `ZYQbbVnj` ✅ | 0.325 ftse + 0.325 52w + **0.35 ps** | **65%** | 252 | 1.78 | PASS 2.07/2.02 | **PASS（< 0.70，无法读出具体值）** |

三条可量化的规律：

1. **权重→corr 是凸的，前段几乎无效**：100%→75%（正交族 25%）只降 **0.0111**；
   75%→65%（正交族 30%→35%）降 **0.0355** 并直接过线。⇒ "混一点点"不是"不够"，是**基本没用**。
   有效区间斜率 ≈ **−0.03 / 5 个百分点**，但**不可线性外推**到高同族权重区。
2. **正交腿的 `ts_rank` 窗口越长，prod corr 越低**（60/100/126/252 → 0.7232/0.7236/0.7184/0.7155），
   而 Sharpe 反而略升（1.82→1.80，波动属噪音级）。加长窗口让这条腿变成"慢变量"，
   与价格反转的高频结构脱钩——**这是零成本的一刀**。
3. **过线时还压了最拥挤那条腿**：ftse 0.40 → 0.325，同时 52w 0.30 → 0.325。
   ⇒ 除了"总同族权重"，**单条最拥挤腿的权重也是旋钮**。

**五、第四步：双约束把可行窗口压到很窄**

降权重既降 corr，也**打死 `IS_LADDER_SHARPE`**（断崖，不是线性）：

| 价格族权重 | 65% | 60% | 55% | 50% |
|---|---:|---:|---:|---:|
| FULL S | 1.78 | 1.76 | 1.74 | 1.72 |
| IS_LADDER value / limit | **2.07 / 2.02 ✅** | 1.56 / 1.58 ❌ | 1.53 / 1.58 ❌ | 1.49 / 1.58 ❌ |

（`mLom63KX` / `d5Wb1l2v` / `O0AN8NxR`，S 0.06 的变化对应 ladder 0.5 的崩塌）

⇒ **`PROD_CORRELATION ≤ 0.70` 与 `IS_LADDER_SHARPE ≥ 1.58` 的可行交集只有 65%~70%**。
"继续压权重"不是出路，出路是**把正交腿本身做强**。

**六、反例：不是所有非价格腿都能混**

| 混入方案 | 结构 | FULL S | IS_LADDER | 结论 |
|---|---|---:|---|---|
| `pattern_scores` ps1 | 0.325/0.325/0.35 | **1.78** | PASS | ✅ 唯一可用 |
| 4 腿 `model250` + ps1 | 0.25×4 | **0.72** | FAIL 0.08 | ❌ ML 综合分与价格反转反向抵消 |
| 只留 1 条价格腿 | 0.45 ftse + 0.30 ps1 + 0.25 ps_dyn | 1.52 | FAIL 1.28 | ❌ 打散过头 |
| 1 条价格腿 + 0.45 ps1 | 0.30/0.25/0.45 | 1.63 | FAIL 1.48 | ❌ 同上 |
| ps1 套 `group_rank` | 0.40/0.30/0.30 | 1.60 | FAIL 1.43 | ❌ 额外中性化吃掉信号 |
| 换 pattern 字段 `adaptive_similarity` | 0.40/0.30/0.30 | 1.50 | FAIL 1.47 | ❌ 同族内部也分强弱 |

**七、最终形态与验收**

```
0.325*rank(-ts_rank(price_change_vs_ftse100_30d_short_term
                    + price_change_vs_ftse100_30d_medium_term
                    + price_change_vs_ftse100_30d_long_term, 126))
+ 0.325*rank(-ts_rank(pct_change_from_52week_high_long_term, 126))
+ 0.350*rank(-ts_rank(breakaway_gap_up_mean_simscore_lookback60, 252))
```

GBR / TOP700 / delay 1 / decay 5 / SUBINDUSTRY / truncation 0.08 / maxTrade ON / FULL：

| 项 | 值 |
|---|---|
| Sharpe | **1.78** |
| Fitness | **1.51** |
| Turnover | 12.31% |
| Returns | 8.98% |
| Drawdown | 5.53% |
| LOW_SUB_UNIVERSE_SHARPE | PASS 1.12 / 0.84 |
| IS_LADDER_SHARPE | PASS 2.07 / 2.02 |
| CLUSTER_TEST | PASS 1.47 / 1.0 |
| PROD_CORRELATION | **PASS（< 0.70）** |
| status | **ACTIVE**（`dateSubmitted=2026-11-04T03:47:19`） |

**提交过程特征**（值得记住）：FAIL 的候选 1–3 次 POST 就给 403；
成功的 `ZYQbbVnj` 从 POST#1 一路 200 到 POST#80（147 秒）才在 `GET /alphas/{id}`
里显示 `ACTIVE`。⇒ 成功路径的 POST 次数是失败的 20–80 倍，必须中途查状态才能早退。

**八、遗留线索（下一轮直接可用）**

- `common_gap_down_mean_simscore_lookback120` 反号单腿 ≈ **+1.36**，比本轮用的 breakaway（1.11）更强，
  且同样属 `pattern_scores`（pv）。未测过混腿，优先级最高的下一步。
- 若能把正交腿的单腿 S 提到 1.3+，65% 的价格权重就有余量继续往 60% 压，
  从而把 prod corr 进一步往 0.65 推，而不必担心 ladder 崩塌。

---

### 2026-11-04 — 第二条 GBR alpha：纯 pattern 四腿（`rKRergP3` 提交 ACTIVE）

背景：`ZYQbbVnj`（ftse + 52w + breakaway_gap_up，65% 价格族）已是本账号唯一 ACTIVE。
第二条要能提交，必须同时过 `SELF_CORRELATION`（信号级 0.7）与 `PROD_CORRELATION`（族级 0.7）。

**一、族扫描结论（GBR/TOP700 d1，均 FULL）**

- **GBR 有 `shortinterest3`（18 字段，coverage 0.82–0.87）**，但**所有字段都是 event inputs**：
  `ts_rank` → `Operator ts_rank does not support event inputs`；改用 `ts_backfill` **同样报错**。
  即借券族目前无法接入标准 rank/ts_rank 骨架，暂不可作混腿。
- `institutions*` / `insider*` / `model238` / `model53` / `model36` 单腿 S 全部 0.1–0.4，独立不可用；
  且掺进 pattern 骨架 ≥20% 权重会**打死 `IS_LADDER_SHARPE`**（1.28–1.42 vs 1.58）。
- 可用的第二条强腿都在 `pattern_scores`：

| 字段 | 方向表达式 | 单腿 FULL S | 与 ZYQ 日收益 corr |
|---|---|---:|---:|
| `breakaway_gap_down_mean_simscore_lookback60` | `rank(ts_rank(...,252))` | **+1.06** | +0.48 |
| `cont_v_bottom_mean_simscore_lookback60` | `rank(-ts_rank(...,252))` | **+1.10** | — |
| `common_gap_down_mean_simscore_lookback120` | `rank(-ts_rank(...,252))` | +0.93 | +0.15 |
| `desc_triangle_mean_simscore_lookback60` | 反号 | +0.31 | −0.15 |

> `cont_v_bottom` 用正号时 S = **−1.10**，与 BGD 几乎反向对冲（50/50 混出 −0.13）——符号必须反用。

**二、`PROD_CORRELATION` 实测：同族恒定 0.72–0.77，与权重/配比无关**

6 次提交全部 403，**均未消耗配额**（FAIL 1–13 次 POST 即给判定书），且 **`SELF_CORRELATION` 全部 PASS**
（代理日收益 corr 0.42–0.58）。⇒ 自相关不再是闸门，唯一闸门是 prod corr。

| Alpha | 构成（VB / BGD / CGD / 异族） | S | IS_LADDER | 代理 corr | **PROD_CORR** |
|---|---|---:|---|---:|---:|
| `Xg9JXkO5` | .20 / .45 / .35 / — | 1.75 | 2.27 PASS | 0.558 | **0.7245** ✅最低 |
| `npvPwjq8` | .25 / .45 / .30 / — | 1.78 | 2.32 PASS | 0.573 | 0.7354 |
| `zq3bX2WG` | .30 / .40 / .30 / — | 1.76 | 2.45 PASS | 0.554 | 0.7367 |
| `KPJrqvYg` | .15 / .35 / .35 / 13F .15 | 1.69 | 2.10 PASS | 0.498 | 0.7404 |
| `LLMZq1n2` | .25 / .30 / .45 / — | 1.60 | 2.50 PASS | 0.455 | 0.7592 |
| `O0A8qmVq` | .20 / .35 / .45 / — | 1.64 | 2.40 PASS | 0.478 | 0.7680 |
| **`rKRergP3`** ✅ | .20 / .30 / .25 / **分析师 .25** | **1.76** | **2.32 PASS** | 0.534 | **PASS → ACTIVE** |

读法（重要）：

- **GBR 反转/形态族的 prod corr 有 0.72–0.77 的硬地板**：把代理相关从 0.55 压到 0.42 完全没用
  （0.7592 / 0.7680 反而更高）。⇒ 与自研权重无关，是**族级/风格级饱和**。
- 真正把它压下去的是**换经济风格**：唯一过线的那条是掺了 **25% 分析师下调计数**
  （`predictive_starmine` 的 `analyst_downgrade_count_30d_4`，`rank(-ts_delta(...,20))`），
  同时把 pattern 权重降到 75%、并让 VB 与 BGD 各让出 10–15 个点。
- 13F（`market_value_institutional_shares_acquired/(acquired+disposed)`）在 12–15% 只能微降（≈0.74），
  20% 以上 ladder 崩（1.42）；**分量不够，换不来过线**。

**三、最终提交物（`rKRergP3`，2026-11-04T08:47:37-05:00 提交，status=ACTIVE）**

```fastexpr
0.25*rank(-ts_delta(analyst_downgrade_count_30d_4, 20))
+ 0.20*rank(-ts_rank(cont_v_bottom_mean_simscore_lookback60, 252))
+ 0.30*rank(ts_rank(breakaway_gap_down_mean_simscore_lookback60, 252))
+ 0.25*rank(-ts_rank(common_gap_down_mean_simscore_lookback120, 252))
```
GBR / TOP700 / d1 / decay 5 / SUBINDUSTRY / trunc 0.08 / maxTrade ON / FULL：
S=**1.76**、F=**1.18**、TO=14.75%、Ret=6.64%、DD=5.05%、margin=0.0009、long 420 / short 413；
`IS_LADDER_SHARPE` PASS 2.32/2.02、`LOW_SUB_UNIVERSE` PASS 1.06/0.83、`CLUSTER_TEST` PASS 1.35。
与 `ZYQbbVnj` 的日收益 corr = 0.534。

**四、可复用的两条规则**

1. **GBR 第二条 alpha 的必要条件不是"相关性更低"，而是"经济风格不同"**：同族内怎么调权重都在 0.72–0.77。
   可用的风格切换腿 = `predictive_starmine` 的分析师评级下调计数（`ts_delta` 取变化量，cov 0.946）。
2. **提交探测是廉价进度条**：同族 6 条候选 403 总耗时 < 1 分钟、不消耗配额，
   而每条 200-POST 到 ACTIVE 的成功路径要 10–80 次 POST ⇒ 先用 403 把 prod corr 摸清再决定是否继续。

## 2026-11-05 · `fnd6_miisa`（少数股东损益）族的可用性与跨数据集混腿（EUR/TOP2500）

**一、字段可用性（第一道坑）**

- `fnd6_miisa` 在 **USA 不存在**（USA snapshot 4367 字段里没有该 id）；只有
  EUR（TOP400–2500，coverage 0.50，TOP2500 alphaCount=8）、ASI/MINVOL1M（148）、
  CHN/TOP2000U（2）、GBR/TOP700（0.31）、DEU/TOP500（0.44）、ALL。
- **EUR 的 fundamental6 只有 279 条字段，且只剩 NCI 这一支**：裸名 `fnd6_at` / `fnd6_sale` /
  `fnd6_ib` / `fnd6_ceq` 在 EUR 全部 unknown。想构建比率，分母必须来自别的 dataset
  （`equity_to_equityholders`、`assets_total_2`、`dividends_noncontrolling_interest` 等，
  均属 fundamental23，coverage 0.76–0.89）。这正好把"跨数据集搭配"从可选变成必需。

**二、单腿（EUR/TOP2500/d1，decay 0，SUBINDUSTRY，8 条）**

| 信号 | S | TO |
|---|---:|---:|
| `(fnd6_ibmiisa−fnd6_miisa)/equity_to_equityholders`（母公司 ROE） | 0.88 | 2.4% |
| `(fnd6_ibmiisa−fnd6_miisa)/assets_total_2`（母公司 ROA） | 0.82 | 2.1% |
| `fnd6_miisa/equity_to_equityholders` | 0.71 | 2.0% |
| `fnd6_miisa/ibmiisa`（少数股东分走比例） | 0.67 | 1.9% |
| `mibt/(mibt+equity)` | 0.11 | — |
| 同信号套 `group_rank(ts_rank(...,504))` | 0.25 / −0.29 | — |

⇒ **ts_rank 会把该族信号打散**（与价格/分析师族相反），单腿天花板 0.88，不能单独交付。

**三、混腿梯度（12 条，全部 FULL）**

| 结构 | S | F | TO | IS_LADDER | SUB_UNIV |
|---|---:|---:|---:|---|---|
| 0.50 母公司 ROE + 0.50 反转252（INDUSTRY, d10） | 1.57 | 0.85 | 23.2% | FAIL | FAIL |
| 0.4/0.35/0.25（含 EBITDA/EV）（INDUSTRY, d10） | 1.70 | 1.07 | 18.2% | 1.19 FAIL | 0.62 FAIL |
| 同上换 SUBINDUSTRY | 1.85 | 1.14 | 19.1% | 1.12 FAIL | 0.84 FAIL |
| 同上 + 派息腿 0.20（四腿） | 1.87 | 1.19 | 17.3% | 1.58 边界 | 0.87 FAIL |
| 反转腿 0.28→0.33→0.35→0.38（**最终**，末档叠加 d6） | 1.87→1.96→2.00→**2.24** | 1.14 | 33.0% | **PASS 2.39/2.21** | **PASS 1.19/1.16** |

**四、最终提交物（`RREAx3Na`，2026-11-05T00:20:51-05:00，status=ACTIVE）**

```fastexpr
0.27*rank(ts_backfill((fnd6_ibmiisa - fnd6_miisa)/(abs(equity_to_equityholders)+0.01),60))
+ 0.38*group_rank(-ts_rank(returns,252),subindustry)
+ 0.15*group_rank(ts_rank(fnd17_ebitda2ev_a,126),subindustry)
+ 0.20*group_rank(ts_rank(dividends_noncontrolling_interest/(abs(fnd6_mibt)+0.01),252),subindustry)
```
EUR/TOP2500/d1 / **decay 6** / SUBINDUSTRY / trunc 0.08 / FULL：
S **2.24**、F **1.14**、TO 33.0%、Ret 8.48%、DD 4.89%；`IS_LADDER` PASS 2.39/2.21、
`LOW_SUB_UNIVERSE` PASS 1.19/1.16、`CONCENTRATED_WEIGHT` PASS；
`is.selfCorrelation = 0.0`、**`is.prodCorrelation = 0.6761`**（PASS，距 0.7 仅 0.024）。

**五、可复用结论**

1. **decay 对该混合是双刃**：d10→S 1.75 / d6→S 2.24，ladder 由 FAIL 转 PASS；但再低到 d0 换手会破 70% 的风险上升。
   规律与 §5.1.4 ⑩ 一致：表达式已含 `ts_rank` 时，decay 与内部窗口共用一个平滑预算。
2. **`ts_backfill(...,60)` 是免费提升**：S 1.81→1.88、F 1.17→1.24——因为 `fnd6_miisa` 覆盖率只有 0.5，
   补值让有效票数变多，也顺带缓解 `LOW_SUB_UNIVERSE`。
3. **提权反转腿是同时修 Sharpe 与 sub-universe 的唯一一刀**（0.28→0.38：S +0.36、sub 0.87→1.19），
   而换 neutralization（MARKET / cap 中性）全部更差。
4. **提交耗时再创新高**：`max_posts=100`（182 秒）仍是 200/UNSUBMITTED，再补 10 次才转 ACTIVE ⇒
   成功路径可达约 110 次 POST，脚本上限至少设 150。
5. **prod corr 在 ACTIVE 上这次可读（0.6761）**，推翻了"PASS 后恒为 0.0"的旧说法；读数非 0 时应作为同族基线。

---

## 2026-11-06 · 会议出席 × 经营现金流：2014–2020 全亏的根因与 3 腿改造（USA/TOP3000）

**一、用户原式与年度形态**

```fastexpr
trade_when(vec_count(buyside_attendance_count)>0, rank(operating_cash_flow), -1)
```
USA/TOP3000/d1 / decay 0 / SUBINDUSTRY / QUICK，`xArlllWg`：

| 年 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 |
|---|---|---|---|---|---|---|---|---|---|---|
| S | −0.28 | −0.15 | −0.51 | −0.54 | −0.25 | −0.45 | **+0.42** | **+2.50** | **+1.62** | +0.14 |

全期 S **0.28**、F **0.06**、TO 1.6%。

**二、根因（三条，均经对照仿真证伪/证实）**

1. **`rank(operating_cash_flow)` 是绝对金额排名 ⇒ 规模/龙头暴露**，不是现金流信号。
   对照：把分母换成 `assets_total_2`（S 0.27）或 `cap`（S 0.15）后，**年度形态完全不变**
   （2015–2020 仍全负）⇒ 不是"规模 tilt"这么简单，而是价值/质量 vs 成长的 regime。
2. **`trade_when(...,-1)` 让信号几乎冻结**：只在电话会议事件日换仓，TO 1.2%，
   等于用几次陈旧的大类 tilt 撑整条曲线。去掉门控后同信号 S 0.27→0.46。
3. **`vec_count` 只数"当天有几条会议记录"**，丢掉"来了多少买方"的强度信息；`nanHandling=OFF`。

**三、可用字段（实测元数据）**

| 字段 | dataset | type | coverage | alphaCount |
|---|---|---|---:|---:|
| `buyside_attendance_count` | analyst83 | VECTOR | 0.763 | **1** |
| `count_questions_buyside_qa` / `buyside_word_count_qa` | analyst83 | VECTOR | 0.76 | 1–2 |
| `operating_cash_flow` | fundamental23 | MATRIX | 1.00 | 88 |
| `assets_total_2` | fundamental23 | MATRIX | 1.00 | 48 |

analyst83 的 sentiment 字段 coverage 只有 **0.0086**，不可用。

**四、改造过程（QUICK 筛选 + FULL 定稿）**

| 候选 | S | F | TO | 判断 |
|---|---:|---:|---:|---|
| 单腿 OCF/assets | 0.27 | 0.06 | 1.8% | 太弱 |
| 单腿 OCF/cap | 0.15 | 0.04 | — | 太弱 |
| 单腿 `ts_rank(OCF/assets,504)` grouped | 0.75 | — | 3.1% | 方向对 |
| 单腿 analyst83 出席强度 `vec_sum` ts_mean60 | 0.48 | — | 14.6% | 有独立信息 |
| OCF + 出席 + 反转126（0.4/0.3/0.3，无 decay） | 1.88 | 0.57 | **73.3%** | TO 超限 |
| 同上改反转252 + decay10（35/30/35） | 1.88 | 1.25 | 12.9% | ✅ **`QPvWNOqW`** |
| 同上 0.40/0.30/0.30 | 1.74 | 1.09 | 10.4% | ✅ `N1NKJL6w` |
| 去反转腿（0.4/0.6 或 0.5/0.5） | 1.08–1.13 | <1.0 | 2–3% | ❌ gate FAIL |
| fundamental23 → model109（`analyst_eps_revision_ntm_3m`） | 1.10–1.38 | <1.0 | — | ❌ Sharpe 掉穿门槛 |

**最终形态（`QPvWNOqW`，FULL）**

```fastexpr
0.35*group_rank(ts_rank(operating_cash_flow/assets_total_2, 504), subindustry)
+ 0.30*group_rank(ts_mean(vec_sum(buyside_attendance_count), 60), subindustry)
+ 0.35*rank(-ts_rank(returns, 252))
```
decay 10 / SUBINDUSTRY / trunc 0.08：S **1.88**、F **1.25**、TO **12.9%**、Ret 5.72%、DD 3.34%；
IS checks 全 PASS（ladder 2.68/2.02、sub-universe 1.40/0.81）；年度 **2014 起十年全正**
（1.69/1.89/0.69/0.41/1.28/1.30/1.43/3.49/2.81/2.56）。

**五、兜底：PROD_CORRELATION 0.7588 拒绝，且权重完全无效**

| 权重（OCF/出席/反转） | S | prod corr |
|---|---:|---:|
| 35/30/35（原版） | 1.88 | **0.7588** |
| 30/35/30 | 1.85 | 0.7613（↑） |
| 40/35/25 | 1.80 | 0.7508（仅 −0.008） |
| 10/40/50（放大反转） | 2.15 | **0.8601**（↑↑） |

⇒ **`fundamental23` 与 `pv1` 反转同时在饱和**，改任一腿权重只是换"哪个拥挤源主导"，
不是降 corr。§8.4.3 的 `−0.03 / 5%` 只对「拥挤源是价格族」的骨架成立。
**本次结论：该三腿混合在 USA/TOP3000 不可提交；要救只能换 region 或换掉其中一个饱和族。**

**六、可复用结论**

1. **先验证"信号是不是它自己"**：`rank(绝对值)` 一律先怀疑规模。判据是换分母后年度形态是否改变；
   不变 ⇒ 不是规模问题，是族级 regime，别在窗口/decay 上浪费时间。
2. **事件类字段不要当开关，要当信号**：`vec_sum(...)` 取强度 + `ts_mean(...,60)`，单腿 0.48 但有独立信息。
3. **`trade_when(...,-1)` 的隐性代价是"零独立下注"**：TO 1–2% 意味着整条曲线由个位数调仓决定。
4. **252 日反转腿是唯一能把 2014–2019 翻正的补丁**，但它同时是 prod corr 的第二拥挤源——
   Sharpe 与 corr 在同一处被锁死，这是本次的死局。

**七、换 region 的实测（2026-11-06，同一批字段族）**

| region/universe | 可用字段 | 最好结果 | 结论 |
|---|---|---:|---|
| USA/TOP3000 | `operating_cash_flow`+`assets_total_2`+analyst83 出席 | S 1.88 / F 1.25 | prod corr 0.7588 ❌ |
| GBR/TOP700 | 仅 pv1 + analyst83 出席（cov **0.32**），无任何基本面 | S 0.16–0.63；出席单腿 **−0.47** | ❌ 宇宙太小 + 覆盖率太低 |
| DEU/TOP500 | 同上（cov 0.33） | S 0.78–0.81；出席单腿 0.09 | ❌ |
| EUR/TOP2500 | `fnd23_ofc`(ac 17)+`assets_total_2`(ac 63)+`fnd23_roe`(ac 10)，**无 analyst83** | S 1.55–1.70 但 **IS_LADDER 0.44–0.68 FAIL**、F 0.7 | ❌ 近年失效 |
| KOR/TOP600 | `cashflow_op`(cov 0.70)+`fnd17_fcf1a`(ac 23) | S 1.33 / F 0.89 / ladder 0.66 | ❌ |
| **ASI/MINVOL1M** | `cashflow_op`(ac 3047)+`fnd17_fcf1a`(ac 711)+`returns` | **S 2.09 / F 1.42 / ladder 2.06 PASS** | ✅ **`VkxZg7n0`** |

**关键结论**

1. **`operating_cash_flow` 是 USA 专属**（fundamental23 的该裸名只在美国可用）；EUR 的等价字段是
   `fnd23_ofc`，但**字段名不同 ≠ 族不同**——迁移时必须先用 `field_availability` 逐字段确认。
2. **GBR/DEU 是 fast-factor 区域，只有 pv1**，任何"基本面 + 事件"骨架都迁不过去；
   analyst83 在那里的 coverage 只有 0.32–0.33，事件腿本身变成噪声（单腿负 Sharpe）。
3. **EUR 的 OCF 族单腿能到 1.55–1.70，但 IS_LADDER 全线 0.44–0.68**——与 §4.4 的 EUR 经验一致：
   EUR 近年（2021–2023）对现金流/反转混合不友好，必须靠额外正交腿才能过 ladder（`RREAx3Na` 用了 4 腿）。
4. **ASI/MINVOL1M 是目前唯一同时满足 Sharpe / Fitness / ladder 的区域**：

```fastexpr
0.50*rank(cashflow_op/cap) + 0.50*rank(-ts_rank(returns, 252))
```
ASI/MINVOL1M/d1 / decay 6 / SUBINDUSTRY / trunc 0.08 / **maxTrade ON** → `VkxZg7n0`
S **2.09**、F **1.42**、TO 22.1%、Ret 10.24%、DD 5.83%；ladder **PASS 2.06/2.02**、
SUB_UNIVERSE 2.09/0.62；年度 2014–2023 **全正**（3.30/2.15/2.57/2.01/2.25/2.82/**0.13**/2.11/1.76/2.53）。
`0.45/0.55` 变体 `wpQ3MjXp`：S 2.08 / F 1.36 / ladder 2.04，略差。

**八、提交实测：ASI 的两道门（2026-11-06）**

1. **`VkxZg7n0` 403 判定书 = `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO=1.8(limit=1.88)`
   + `LOW_ROBUST_UNIVERSE_RETURNS=0.0875(limit=0.0922)`**，不是 prod corr；配额未扣。
2. **这两个 limit 恒等于主 universe 指标的 90%**（1.88=0.9×2.09、0.0922=0.9×0.1024）⇒
   检查实质是「robust 子集必须保留主 universe 90% 的收益与 Sharpe」。
   MINVOL1M 上该比例结构性卡在 **0.86–0.87**，改什么都不动：
   | 变体 | 主 S | robust S/limit | robust Ret/limit |
   |---|---|---|---|
   | 50/50 基准 | 2.09 | 1.80/1.88 | 0.0875/0.0922 |
   | 55/45 | 2.06 | 1.77/1.85 | 0.0829/0.0878 |
   | 60/40 | 2.02 | 1.72/1.82 | 0.0783/0.0835 |
   | +fcf 三腿 | 2.02 | 1.73/1.82 | 0.0817/0.0870 |
   | decay 10 | 1.90 | 1.60/1.71 | 0.0755/0.0810 |
   | MARKET 中性 | 1.70 | 1.44/1.53 | 0.0887/0.0935 |
   | SECTOR 中性 | 1.86 | 1.59/1.67 | 0.0911/0.0959 |
   | decay 4 | 2.17 | 1.90/1.95 | 0.0947/0.0983 |
   另：MINVOL1M 上 **`truncation` 0.04 与 0.08 输出完全相同**（疑被平台钳位）。
3. **换宇宙是唯一有效杠杆**：`MINVOL10M` + `SECTOR` + `decay 5` → `qMLObadv`
   S 1.81 / F 1.18 / TO 28.3% / Ret 12.08% / DD 11.8%，robust 两项 **PASS**（1.64/1.63、0.1091/0.1087），
   ladder 2.12 PASS、JPN 1.24 PASS、sub-universe 1.74 PASS，`submit_one.py` 复核 gate PASS。
4. **但 `qMLObadv` 提交 403 = `PROD_CORRELATION=0.876(limit=0.7)`**（POST#59 才出判定书，
   前 58 次 200 全 PENDING 属正常）⇒ **ASI 的「现金流/市值 + 252 日反转」骨架同样已饱和**，
   与 USA 的 0.7588 同源；该族在 prod 里已被同类 alpha 占满，靠调参无法脱困。
5. 可复用结论：**ASI 优先检查 robust universe 比例再谈提交**（门槛 = 主 universe 的 90%），
   MINVOL1M 这类小宇宙先天吃亏；MINVOL10M 能过 robust 但换来的 S/F 更低，且 prod corr 更危险。

**九、按用户方向加「正交第三腿」的一轮（2026-11-06，USA 8 次 + ASI 21 次 FULL）**

目标：给「现金流 × 252 日反转」换一条与拥挤源正交的经济风格腿（分析师修正 / 事件计数）。

（1）USA/TOP3000：三条候选正交腿单腿全废，混合更差（无一条 S > 0.1）

| 腿 | 表达式 | 单腿 S | 混入 3–4 腿后 |
|---|---|---:|---|
| 现金流质量 | `rank(ts_rank(operating_cash_flow/assets_total_2,504))` | 0.09 | — |
| 股权激励负担（fundamental2，ac 3–9） | `rank(-(allocated_sbp_expense_total/(assets_total_2+0.01)))` | −0.25（DD 42%） | 0.03–−0.17 |
| 社媒热度（socialmedia12，ac 120） | `rank(ts_mean(snt_buzz_ret_fast_d1,5))` | −0.35（TO 32%） | −0.09–−0.35 |
| 电话会议出席强度变化（analyst83） | `rank(ts_delta(vec_sum(buyside_attendance_count),5))` | −0.30 | 同上 |
⇒ **USA 这条路线不成立**：单腿全在 0 附近，且 SBC 腿 DD 42%、buzz 腿 TO 32%，
不是「权重没调好」而是信号本身没有方向。

（2）ASI 的 `analyst4` 是可用且极冷的正交源（291 个字段，关键信号 alphaCount 1–3）

| 字段 | ac | cov | 经济含义 |
|---|---:|---:|---|
| `anl4_fs_detail_estimates_basic_af_v4_nd_eps_median` | 1 | 0.94 | 一致预期 EPS 中位数 |
| `..._eps_std` | 1 | 0.55 | 预期分歧（取负向，单腿 −0.09、DD 40%，不可用） |
| `..._eps_number` | 2 | 0.56 | 覆盖分析师数（关注度） |
| `sales_estimate_dispersion` | 3 | 0.54 | 营收预期分歧 |

EPS 修正腿（`ts_delta(eps_median,126)/abs(+0.01)`）单腿 S **0.88**、TO 4.4%，是唯一可用的一条。

（3）三腿扫描（ASI/MINVOL10M/SECTOR，maxTrade ON，全 FULL）

| 权重 CF/修正/反转 | decay | S | F | TO | ladder | JPN | robust |
|---|---:|---:|---:|---:|---|---|---|
| 40/30/30（修正窗口 63） | 6 | 1.82 | 1.39 | 18.4% | PASS | — | FAIL |
| 40/30/30（修正窗口 63） | 5 | 1.87 | 1.37 | 20.8% | PASS | — | FAIL（1.67/1.68） |
| 45/30/25 | 4 | 1.83 | 1.34 | 20.0% | FAIL 1.56 | — | FAIL |
| 40/30/30（窗口 126） | 4 | **1.82** | 1.24 | 23.7% | PASS 2.12 | **0.92 FAIL** | PASS |
| 40/25/35 | 4 | **1.86** | 1.21 | 27.1% | PASS 2.13 | **1.01 PASS** | PASS |

（4）`88RVampX`（40/25/35，decay 4）提交 **403 PROD_CORRELATION=0.7244(limit=0.7)**：
**分析师腿把 prod corr 从同骨架的 0.876 压到 0.7244（−0.15）**，方向是对的，但还差 0.025。

（5）加不动了：分析师腿 25%→35% 时 prod 有望再降，但 **JPN 子区先崩**
（35/35/30 → JPN 0.82、35/40/25 → 0.72、30/40/30 → 0.71），而 JPN ≥ 1 是 ASI 硬门槛。
⇒ ASI 的三腿结构存在 **「prod corr ≤ 0.7 ↔ JPN ≥ 1」的窄窗口**，在 40/25/35 处同时贴线
（JPN 1.01、prod 0.7244）。要真正过线需要**更强的分析师腿**（换 sales 修正/多期限合成），
而不是继续动权重。

**十、更强的分析师腿：sales 修正也不行（2026-11-06，8 + 3 次 FULL）**

单腿（ASI/MINVOL10M/d1，decay 4 / SECTOR）：

| 腿 | 单腿 S | TO | 备注 |
|---|---:|---:|---|
| `median_sales_estimate` 修正 126d | 0.68 | 3.3% | JPN 0.08 |
| 覆盖分析师数变化 `sales_number` 126d | 0.48 | 3.5% | 覆盖度变化太慢 |
| 季度 EPS 修正 `..._qf_v4_nd_eps_median` 63d | 0.77 | 4.7% | robust 两项 PASS，但 JPN 0.58 |
| 三期 EPS 修正合成（63+126+252） | 0.62 | 3.0% | JPN −0.24 |

三腿混合（CF 40% + 分析师 25% + 反转 35%，decay 4）：

| 分析师腿 | alpha_id | S | F | ladder | JPN | prod corr |
|---|---|---:|---:|---|---|---|
| EPS 修正 126d | `88RVampX` | 1.86 | 1.21 | PASS 2.13 | 1.01 | **0.7244** |
| sales 修正 126d | `LLMENAL2` | 1.81 | 1.17 | PASS 2.04 | **1.20** | **0.7394** |
| 覆盖数变化 | `P0ox2dQE` | 1.79 | 1.13 | FAIL 1.51 | 1.27 | — |
| 季度 EPS 修正 | `j2YoAbzj` | 1.76 | 1.09 | FAIL 1.39 | 1.19 | — |
| 三期合成 | `9qx8jLZe` | 1.74 | 1.10 | FAIL 1.47 | 0.92 | — |

把 sales 腿加到 30% 起，ladder 立刻掉线：

| 权重 CF/sales/REV | S | ladder | JPN | robust |
|---|---:|---|---|---|
| 40/25/35 | 1.81 | PASS 2.04 | 1.20 | PASS |
| 40/30/30 | 1.76 | **FAIL 1.56** | 1.14 | PASS |
| 38/30/32 | 1.78 | FAIL 1.49 | 1.15 | PASS |
| 35/35/30 | 1.74 | FAIL 1.49 | 1.07 | FAIL |

⇒ **该骨架的 prod corr 上限是 0.72–0.74，无法在保住 ladder/JPN 的前提下压到 0.70。**
两条实测证据：分析师腿换成更冷的 sales 反而 **prod corr 升高**（0.7244→0.7394），
说明 alphaCount 高低不代表生产池里没有同族；而 analyst4 的 EPS/sales 修正本身属于同一经济族，
换字段不能换族。要脱困必须换到**非 analyst4、非 pv1 反转**的第三族（如 fundamental17 的 FCF 口径、
期权/事件类），代价是当前 Sharpe 组合会被打散——这是下一个方向的入口。

**十一、ASI 的期权/事件族：期权族不存在，事件族太弱（2026-11-06，1 次枚举 + 10 次 FULL）**

（1）**期权族在 ASI 完全不存在**。`GET /data-sets`（ASI/MINVOL10M/d1）全量 158 个 dataset，
无任何 `option*` 数据集；不是"单字段缺失"，是整族不可用。因此 ASI 上"期权第三腿"直接排除。

（2）**事件族字段是 event input**。`ts_backfill(field)`、直接 `ts_*` 一律 400：

```
Operator ts_backfill does not support event inputs.
```

必须先 `vec_avg` 聚合成日频标量才能进时序算子（`ts_mean(vec_avg(f), 20)`）。

可用性与单腿（ASI/MINVOL10M/d1，decay 4 / SECTOR / trunc 0.08）：

| dataset | 可用字段 | cov | ac |
|---|---|---|---:|
| event_stock_model | `earnings_financial_event_score_2` / `corporate_structure_event_score_2` | 0.897 / 0.739 | 4 / 4 |
| news104 | `nws104_marketimpactscore` / `nws104_sentiment` / `nws104_novelty` | 0.680 | 0 |
| news36 | `event_impact_value` / `entity_relevance_score` | 0.597–0.684 | 0 |
| news20 | `nws20_ghc_lna` / `nws20_event_sentiment_score` | 0.57–0.768 | 1–2 |
| corporate_news_index | `general_document_presence_flag` | 0.346 | 5 |
| event_relation | `relation_strength_score_general` | **0.425 / 0.282** | 0–2 |

排除项：`event_relation` cov 0.28–0.43（近 6 成 NaN，截面退化为噪声）；
`news36` 的 `event_effect_magnitude` / `event_influence_score` 官方标注 future feature、cov = 0。

| 单腿 | 表达式 | S | TO | DD | 备注 |
|---|---|---:|---:|---:|---|
| evt_avg | `rank(vec_avg(earnings_financial_event_score_2))` | 0.78 | 28.5% | 4.8% | 2Y 0.35 FAIL |
| evt_avg20 | `rank(ts_mean(vec_avg(同上), 20))` | 0.76 | 4.3% | 6.8% | 2Y 0.14 FAIL |
| news_avg20 | `rank(ts_mean(vec_avg(nws104_marketimpactscore), 20))` | 0.31 | 11.8% | 13.5% | — |
| news_sum5 | `rank(ts_sum(vec_avg(同上), 5))` | −0.05 | 26.7% | 20.4% | 反向 |
| fcf_ttm | `rank(fnd17_fcfmtt / cap)` | 1.08 | 2.6% | 11.8% | ladder 1.57 WARNING |
| fcf_q | `rank(fnd17_fcfq / cap)` | 0.75 | 3.8% | 13.9% | ladder 1.32 FAIL |

（3）结论：**ASI 这条骨架的第三腿空间关闭**。
事件族单腿上限 0.78 且 2Y Sharpe FAIL，混 25% 只会把主腿 1.86 拖到 1.3 量级、TO 抬高，
而正交性无法在提交前验证（prod corr 只在 submit 回算），性价比为零。
`fnd17_fcfmtt` 虽 S 1.08，但 FCF 与主腿 `cashflow_op` 同属现金流经济族——**换 dataset 不换族**，
与第十节的 sales 腿教训一致。叠加第九/十节：ASI 该骨架同时被 **robust 90% 结构与 prod corr
0.72–0.74** 两道天花板锁死，不再继续挖。

**十二、USA `free_cash_flow_to_enterprise_value`：回撤中和成功，PROD_CORRELATION 大类饱和（2026-11-07）**

用户命题：该字段 2020–2022 回撤很大，要求中和后当主信号，最好挖出一条 USA alpha。
本轮 40+ 次 FULL、5 次提交（全部 403，配额未消耗）。

（1）字段事实（`GET /data-fields` + `field_availability`）：dataset **model109**，MATRIX，
USA/TOP3000/d1 coverage **0.8546**，alphaCount **6**（全球极冷）。

（2）回撤根因与中和办法。**慢变估值水平**是元凶：

| 表达式 | S | F | DD | 2020 单年 |
|---|---:|---:|---:|---|
| `rank(F)`（原始 baseline） | 0.30 | — | 37.7% | **−21%** |
| `group_rank(ts_delta(F,126), subindustry)` | 1.19 | — | 5.2% | 转正 |

⇒ 把 level 暴露换成**变化率**即解决回撤；level 腿仍有价值，但必须与变化率/反转并用。

（3）单腿强度（USA/TOP3000/d1，decay 4，SUBINDUSTRY，trunc 0.08）：

| 腿 | S | 说明 |
|---|---:|---|
| `group_rank(ts_delta(F,126)/(abs(F)+0.01))` | **1.21** | 归一化变化率，全场最强 FCF 腿，TO 仅 4.1% |
| `group_rank(ts_rank(F,252))` | 0.90 | level，TO 5.1% |
| `group_rank(F)`（截面） | 0.62 | DD 24%，不可用 |
| `group_rank(ts_rank(F,504))` | 0.84 | 长窗口无增益 |
| `group_rank(-ts_rank(returns,252))` | 1.92 | 反转，TO 60.6% |
| ROE / 毛利率 / FCF率 / FCF权益 | 1.25 / 0.98 / ~0.9 / ~1.1 | 正交腿候选 |

（4）结构实测（全部过 ladder / sub-universe / Fitness ≥ 1.0）：

| alpha_id | 结构（FCF 变化率 / 其他腿 / 反转） | S | F | TO | DD | 本地最高日相关 | 提交 |
|---|---|---:|---:|---:|---:|---:|---|
| `YP1zMYM6` | .65 V + .35 REV | 1.80 | 1.21 | 16.6% | 4.4% | 0.73 | 未提交 |
| `Vkxzd8xM` | .55 V + .45 REV | 1.94 | 1.34 | 17.0% | 4.3% | 0.73 | 403 **SELF 0.711 + PROD 0.8657** |
| `9qxMldzx` | .40 V + .45 ROE + .15 REV | 1.88 | 1.25 | 16.3% | 3.4% | 0.74 | 403 SELF 0.7691 |
| `RREz5dWe` | .45 V + .40 经营利润率 + .15 REV | 1.74 | 1.15 | 16.0% | 4.8% | 0.74 | 403 SELF 0.7423 |
| `O0AzRlMY` | .40 水平 + .40 REV252 + .20 REV63 | 2.07 | 1.12 | 31.5% | 4.7% | **0.611** | 403 PROD 0.8751 |
| `KPJzZX38` | .40 Vn + .40 毛利/总资产 + .20 REV | 1.76 | 1.21 | 13.9% | 3.8% | **0.628** | 403 PROD 0.847 |
| `pwdG9K86` | .30 Vn + .30 FCF/权益 + .20 FCF率 + .20 REV | 1.86 | 1.29 | 13.8% | 4.2% | **0.657** | 403 PROD 0.8157 |
| `mLo7EVqX` | .40 Vn + .35 FCF/权益 + .25 REV | 1.93 | 1.34 | 15.5% | 3.75% | 0.677 | 未提交 |

年度（中和后）：2020 +1.2~+1.7、2021 +2.6~+3.4、2022 +2.3~+2.8；仅 2017 仍为 −0.2~−0.7。

（5）**核心结论：USA 基本面大类的 PROD_CORRELATION 结构性饱和。**
三次判定书 `0.8751 / 0.847 / 0.8157` 对应的本地日相关只有 `0.611 / 0.628 / 0.657`，
**本地 proxy 系统性低估 prod 0.15–0.26**。换腿方向（反转 60% → 毛利/资产 → 全 FCF 族）
每次都换掉了本地最相关对象，prod 却始终 0.81–0.88 ⇒ 生产池被「基本面估值/质量 + 反转」大类占满，
**换字段/换权重/换中性化都不能换族**（与第九–十一节 ASI 的结论同构）。

（6）两类相关性的分工（可复用判断法）：
- `SELF_CORRELATION` 由**自建池**决定：本账户 25 条 ACTIVE 里 ROE 8 条、`est_eps/close` 2 条、
  mood/现金流变化各有代表，所以任何 ROE/毛利率/现金流变化腿都会把 SELF 顶到 0.70–0.77。
- `PROD_CORRELATION` 由**全站生产池**决定：它对 USA 基本面骨架几乎恒为 0.81–0.88。
⇒ 想让 USA 基本面 alpha 过 prod，只能引入**非基本面腿**（期权/新闻/情绪/价量结构）把信号拉出该大类；
仅靠基本面内部正交无解。

（7）保留待用：`pwdG9K86`（S 1.86 / F 1.29 / DD 4.2%，本地 0.657）、`mLo7EVqX`（S 1.93 / F 1.34 / DD 3.75%）。
两者只差 PROD 一关；若后续引入非基本面腿，可在这两条骨架上叠加再做提交。

（8）规则建议（已上提 SKILL.md §8.4）：USA 区字段若属于 fundamental/model 估值族，
**提交前先默认 prod corr ≈ 0.82**，不要用本地日收益相关做乐观判断；
一轮内同族提交 ≥2 次仍为 403 即应停止换腿，转非基本面第三腿或换区域。

## 十三、2026-11-07 GLB 迁移：COUNTRY 中性化修好 EMEA，反转腿才是 prod 拥挤源

（1）字段可用性（`GET /data-fields/free_cash_flow_to_enterprise_value` 的 `data[]`）：

| region/universe | coverage | alphaCount |
|---|---:|---:|
| HKG/TOP800、TOP500 | 0.734 | 0 |
| KOR/TOP600 | 0.885 | 0 |
| GLB/TOP3000、MINVOL1M、MINVOL10M、TOPDIV3000 | 0.831 | 28 |
| GBR/TOP700 | 0.472 | 0 |
| DEU/TOP500 | 0.534 | 0 |
| USA/TOP3000 | 0.855 | 6 |

EUR / ASI / CHN / AMR / IND **不存在**该字段。

（2）单腿 FULL（GLB 与其余区同设置：decay 4、SUBINDUSTRY、trunc 0.08、maxTrade ON、nanHandling ON）：

| region/universe | CHG126 | LVL252 | REV252 | 50/50 混合 |
|---|---:|---:|---:|---:|
| HKG/TOP800 | −0.20 | −0.28 | 0.20 | 0.04 |
| KOR/TOP600 | 0.60 | 0.46 | 0.99 | 1.28 / F 0.70 |
| GBR/TOP700 | −0.02 | −0.03 | 0.87 | 0.32 |
| DEU/TOP500 | −0.50 | −0.32 | 0.67 | −0.16 |
| GLB/TOP3000 | 1.17 | 1.28 | 1.77（TO 70.5%）| **2.35 / F 1.21** |

⇒ 该族只有 GLB 有信号；HKG/GBR/DEU 连方向都不稳定，KOR 不够门槛。

（3）**COUNTRY 中性化修复 GLB 的 EMEA 门槛**（同一条 50/50 骨架，只换 neutralization）：

| neutralization | S | F | TO | ladder | AMER | APAC | EMEA |
|---|---:|---:|---:|---|---:|---:|---:|
| SUBINDUSTRY | 2.35 | 1.21 | 32.7% | PASS | 1.31 | 1.56 | **0.70 FAIL** |
| SECTOR | — | — | — | — | — | — | **0.63 FAIL** |
| INDUSTRY | — | — | — | — | — | — | **0.67 FAIL** |
| **COUNTRY** | **2.23** | **1.07** | 30.9% | 2.01/1.90 PASS | **1.40** | **1.59** | **1.38 PASS** |

⇒ 历史「GLB 三子区结构性不可达（15 条候选 EMEA ≤0.77）」的结论**只对 SUBINDUSTRY 成立**。
去国家 beta 是有效一刀，价格/基本面腿都受国家暴露拖累。

（4）GLB 候选矩阵（d1 / COUNTRY / decay 4）：

| alpha | universe | 结构 | S | F | TO | ladder | AMER/APAC/EMEA | 本地SELF | 提交结果 |
|---|---|---|---|---:|---:|---:|---|---:|---|
| `1YNP1XX6` | TOP3000 | .50 CHG+.50 REV | 2.23 | 1.07 | 30.9% | PASS | 1.40/1.59/1.38 | 0.53 | 未提交 |
| `E56LYpR1` | TOP3000 | .60 CHG+.40 REV | 2.02 | 1.05 | 23.0% | PASS | 1.27/1.46/1.20 | 0.55 | 未提交 |
| `P0o861Xw` | TOP3000 | .35 CHG+.25 LVL+.40 REV | 2.09 | 1.09 | 24.2% | 2.03/2.02 | 1.30/1.50/1.34 | 0.56 | **403 PROD 0.7903** |
| `O0AVoLa1` | MINVOL10M | .35/.25/.40 | **2.31** | **1.37** | 25.0% | 2.05/2.02 | 1.60/2.06/1.49 | 0.661 | 未提交 |
| `Xg9ep9Q1` | MINVOL10M | .30/.20/.50 | 2.52 | 1.35 | 34.0% | 2.47/2.37 | 1.72/2.28/1.62 | 0.641 | 未提交 |
| `rKRVobb3` | MINVOL10M | .25/.15/.60 | **2.68** | 1.31 | 44.4% | 2.48/2.37 | 1.81/2.43/1.69 | 0.594 | **403 PROD 0.829** |

（5）**决定性的因果：prod corr 随反转权重单调上升，FCF/EV 不是拥挤源。**

- FCF 60% / REV 40%（`P0o861Xw`）→ prod **0.7903**（本地 0.56）
- FCF 40% / REV 60%（`rKRVobb3`）→ prod **0.829**（本地 0.594）
- 斜率 ≈ **+0.039 / 每 +20% 反转权重**

⇒ 想压到 0.70 需 FCF 权重 ~100%，而纯 FCF 单腿只有 1.2–1.6 Sharpe，不可行。
GLB 剩下三条同族候选（`O0AVoLa1`/`Xg9ep9Q1` 等）不要再提交。

（6）GLB 无可用第三正交族（单腿 FULL，COUNTRY/d4，全部实测）：

| 族 | 字段/表达式 | S |
|---|---|---:|
| analyst_revision_horizons | 修正幅度净值（4 个口径） | 0.40 / −0.28 / 0.04 / 0.10 |
| sentiment22 | 情绪净值 | −0.18（TO 102%）|
| sentiment22 | 情绪净值 20 日平滑 | −0.24（TO 12.8%）|
| sentiment22 | 情绪动量 20 日 | 0.59（TO 90.1%）|
| fundamental44 | `fnd44_fscore` | −0.43 |
| fundamental44 | `−fnd44_mscore` | −0.36 |
| fundamental44 | `−fnd44_yoon_wc_accruals` | −0.44 |
| model28 | distance-to-default（反向） | −0.26 |
| institutions6 | 机构净买入 | 0.32 |
| institutions18 | 机构持仓比例 | 0.10 |

⇒ GLB 的第三腿空间关闭；「alphaCount=1 ≠ 有信号」再次成立。

（7）新增规则：

- GLB 候选**先跑 COUNTRY**，不要用 SUBINDUSTRY 的 EMEA 判死；
- GLB 的 `MINVOL10M` 通常比 `TOP3000` 强（S +0.2、EMEA 余量 +0.15）；
- 骨架含 ≥40% `ts_rank(returns,252)` 时默认 prod ≈ 0.79–0.83，不提交；
- 同族两次 403（0.7903 / 0.829）即停手，本轮 GLB FCF/EV 族封闭。



## 十四、2026-11-07 AMR/IND 小宇宙：INDUSTRY 中性化把反转腿抬过门槛，IND 交出一条

**区域可用性**：AMR 只有 TOP600（delay 0/1），IND 只有 TOP500（delay 1）。

（1）反转骨架 FULL（d4 / trunc 0.08 / maxTrade ON / SUBINDUSTRY）单腿实测：

| 区域 | 表达式 | S | F | TO |
|---|---|---:|---:|---:|
| AMR | `group_rank(-ts_rank(returns,126),subindustry)` | 1.09 | 0.79 | 11.8% |
| AMR | `group_rank(-ts_rank(returns,252),subindustry)` | 1.25 | 0.97 | 11.8% |
| AMR | rev504 / rev756 | 1.17 / 1.11 | 0.89 / 0.82 | 11.8% |
| AMR | delay 0（rev63/126/252） | 0.69 / 0.64 / 0.73 | — | 11.6% |
| AMR | decay 10（rev252） | 0.80 | 0.51 | 10.7% |
| IND | `group_rank(-ts_rank(returns,126),subindustry)` | 1.39 | 0.80 | 21.8% |
| IND | rev63 / rev504 / rev756 | 1.05 / 0.78 / 0.60 | — | 21.8% |

（2）**换 INDUSTRY 中性化是决定性一步**（同窗口、同 d4）：

| 区域 | SUBINDUSTRY | INDUSTRY | 备注 |
|---|---|---|---|
| AMR rev126 / rev63 / rev252 / rev504 | 1.09 / — / 1.25 / 1.17 | **1.37 / 1.39 / 1.38 / 1.23** | AMR 封顶≈1.39 |
| IND rev126 | 1.39 | **1.71（F 1.10，robust 1.06 PASS）** | 首次过 S/F 双门槛 |
| IND rev126（SECTOR） | — | 1.40 | SECTOR 无效 |

（3）IND 反转 + EPS 修正（`rank(mean_estimate_change_pct_fy1_earnings_7d_3)`）在 INDUSTRY 下：

| eps 权重 | S | F | TO | IS_LADDER | robust |
|---|---:|---:|---:|---|---|
| 0.10 | 2.13 | 1.56 | 21.2% | 2.19/2.02 PASS | 1.19 PASS |
| 0.15 | 2.17 | 1.60 | 21.1% | 2.08/2.02 PASS | 1.26 PASS |
| 0.15 + d6 | 2.21 | 1.73 | 19.5% | 2.30/2.02 PASS | 1.22 PASS |
| 0.20 | 2.21 | 1.65 | 20.9% | 2.09/1.88 PASS | 1.29 PASS |
| 0.25 | **2.25** | **1.70** | 20.6% | 2.09/1.88 PASS | 1.35 PASS |

> `RREKPjQ1`（eps 0.25）已提交并 **ACTIVE**：prod 0.6684、self 0.0，只用了 10 次 POST。
> 说明小宇宙里「126 日反转 + 25% EPS 修正」在本账号的 prod 池内可用。

（4）新 check：`LOW_ROBUST_UNIVERSE_SHARPE`（limit 1）

- 只在 INDUSTRY 中性化的 alpha 上出现；`<1` 即 FAIL（IND 纯反转 SUBINDUSTRY 0.67、SECTOR 0.85 都被它判负），
  但 `wq_api.py` 的 `BLOCKING_CHECKS` 目前不含它——本地 gate 会误报 GO，提交前需人工看数值。
- `IS_LADDER_SHARPE` 并非每條都有：同一批 SUBINDUSTRY 混合腿出现 1.09/1.58 FAIL，
  而 INDUSTRY 变体多数不出现或出现即 PASS（TO<30% 时 limit 折到 1.88/2.02）。

（5）AMR 正交腿全部实测（FULL / INDUSTRY 不变，单腿 `rank(field)`）：

| 字段 | S |
|---|---:|
| `star_eps_surprise_prediction_fq2` | 0.59 |
| `mdl26_smahistory_revisions` | 0.59 |
| `anl4_afv4_cfps_median / close` | 0.51 |
| `mdl31_a1_roe_pct_t4q` | 0.44 |
| `mdl38_iv_growth_ear` | 0.22 |
| `star_val_dividend_projection_fy11` / `anl4_afv4_div_median/close` | 0.17 / 0.14 |
| `star_cr_dist_to_default` / `mdl37_credit_textscore` | 0.10 / 0.09 |
| `mdl31_a1_acc_prior_qtr` / `mdl31_a1_erq_re_rk_prior_qtr` / `mdl25_rliq_5v` | −0.08 / −0.04 / −0.03 |
| `anl11_rocsoptic` / `mdl50_bk_fund_stab` | −0.31 / −0.31 |

**混腿会打崩 AMR**：0.40 rev252 + 0.20 surp + 0.15 sma + 0.15 cfps + 0.10 roe 实际 S=0.79
（离线「PnL 加权」算出来 1.64，是错的——各腿 PnL 绝对量纲不可比，务必以真实仿真为准）。
⇒ **AMR 反转族封顶 1.39，正交腿全弱，本轮 AMR 关闭。**

（6）新增规则：

- 小宇宙（AMR/IND）先试 **INDUSTRY 中性化**，比 SUBINDUSTRY 高 0.1–0.3 Sharpe；
- IND 的可用第三腿只有 EPS 修正族（`analyst_revision_horizons` / `predictive_starmine`），
  情绪（bull −0.12）与日内（−0.09）单腿全废；`pv30` 只有聚类标签，不能做信号；
- 不要把「离线 PnL 按权重相加」当混腿预测器（量纲不同），必须真实仿真；
- AMR 的 `delay 0` 比 `delay 1` 弱约 0.5–0.7，不要为省延迟换 d0；
- 提交前额外看 `LOW_ROBUST_UNIVERSE_SHARPE ≥ 1`，它在 `gate_report` 里不阻断。

**补记（2026-11-08）**：昨日同族后备 `LLMr3x3v`（eps 0.15 / d6，S 2.21 / F 1.73 / TO 19.5%，
全部 IS check PASS）提交 **403**：`SELF_CORRELATION = PROD_CORRELATION = 0.9535 / 0.7`。
它与已 ACTIVE 的 `RREKPjQ1` 只差 eps 权重（0.15 vs 0.25）与 decay（6 vs 4），同属
「IND 126 日反转 + EPS 修正」族 ⇒ **族内换权重/decay 对 SELF/PROD 都无效**（再次验证 §10 第 8/16 条）。
⇒ 同一区域同族的后备候选不要排队提交，额度不会白扣（403 不消耗配额），但纯属浪费 POST。
IND 想继续出货必须换骨架（非反转主腿，或换 AMR/其他区的新族）。

---

## 十五、2026-11-08 换族扫描：IND 非反转主腿 / AMR 新族全部撞死在 ladder+2Y

按 §8.4.2 SOP 走完「扫全字段 → 单腿 FULL → 权重 sweep」，共提交 114 条 FULL、
成功出结果 106 条（8 条因字段在该区不存在被 CANCELLED），**0 条可提交**。
设置统一：`delay 1 / neutralization INDUSTRY / decay 4 / truncation 0.08 / FULL`
（IND `universe=TOP500`，AMR `universe=TOP600`）。

### 15.1 字段池规模（`type=MATRIX`，`order=alphaCount` 翻页 1000 条后本地过滤）

| 区域 | MATRIX 总数 | `coverage≥0.5 且 alphaCount<500` | 主要 dataset（字段数） |
|---|---:|---:|---|
| IND/TOP500 | 1000 | 877 | analyst_revision_horizons 287、predictive_starmine 194、mmp_nlp_sentiment 154、intraday_pv_feats 146、pv30 39、ai_news_scores 35、model28 9、fundamental89 6 |
| AMR/TOP600 | 1000 | 977 | fundamental28 722、fundamental23 65、analyst4 55、fundamental6 41、analyst11 28、model31 13、model38 12、model25 10、model26 6、model30 6、model16 3、model50 3、model28 3 |

> ⚠️ **`GET /data-fields` 的 `dataset_id=` 参数不生效**（传了返回空），必须翻页后在本地按
> `(f["dataset"] or {}).get("id")` 过滤。另外 `f.get("alphaCount") or 9999` 会把 0 当成缺失，
> 写成 `9999 if f.get("alphaCount") is None else f.get("alphaCount")`。
> 翻页时 `limit` 上限 50，`offset` 到 950 为止；前 500 条会把 IND 的 ai_news_scores 从 35 个截成 5 个。

### 15.2 IND 非反转单腿实测（`rank(field)`，INDUSTRY）

| 字段 | dataset | S | F | TO | 结论 |
|---|---|---:|---:|---:|---|
| `forecasted_earnings_surprise_fy1_long` | analyst_revision_horizons | **1.35** | 0.94 | 4.9% | 本轮最强非反转腿 |
| `mean_estimate_change_pct_fy1_earnings_7d_3`（20 日均） | predictive_starmine | 1.18 / 1.02（原值） | 0.76 | 8.5% | 次强 |
| `projected_earnings_fy5_3 / close` | predictive_starmine | 0.62 | 0.31 | 2.9% | 弱 |
| `analyst_upward_revision_count_fy1_earnings_14d_3` | predictive_starmine | 0.63 | 0.29 | 12.0% | 弱 |
| `peg_ratio_industry_percentile_f12m_long_term`（反向） | analyst_revision_horizons | 0.69 | 0.44 | 3.2% | 弱 |
| `price_to_mean_estimate_fy1_earnings_long_term_2`（反向） | analyst_revision_horizons | 0.49 | 0.28 | 2.6% | 弱 |
| `price_to_estimate_ratio_next_12m_operating_long`（反向） | analyst_revision_horizons | 0.53 | 0.33 | 2.3% | 弱 |
| `neutral/positive/negative_score_*`（ai_news_scores，35 个） | ai_news_scores | 0.27 / 0.18 | ≤0.09 | 9% | 全废 |
| `mean_slippage_60m_pre_close_2` / `mean_bid_price_interval` 比值 | intraday_pv_feats | −0.08 / −0.14 | — | 7–18% | 全废 |
| `mdl28_sm_structural_*_pd_percent`（反向） | model28 | 0.02 | 0.00 | 2.5% | 全废 |
| `resource_efficiency_subsector_rank` | analyst11 | 0.22 | 0.07 | 25% | 全废 |
| `growth_next_vs_this_year_earnings_weighted_long_4` | analyst_revision_horizons | **−0.44** | −0.16 | 14% | 方向为负，成长族反向 |

⇒ **IND 非反转可用池只有「盈利惊喜 + 一致预期修正」两张牌**，其余（情绪、日内微结构、违约概率、ESG）单腿全部 ≤0.27。

### 15.3 IND 惊喜族的天花板：S 够，ladder/2Y 不够

单腿 `group_rank(field, industry)`（比 `rank` 高 0.3–0.4）：

| 表达式 | S | F | IS_LADDER | LOW_2Y | LowRobust |
|---|---|---:|---|---|---|
| `group_rank(surprise_fy1_long, industry)` | **1.69** | 1.33 | 不出现在 checks | **WARNING 0.80** | FAIL 0.73 |
| 同上 decay 10 / 20 / 30 | 1.66 / 1.62 / 1.60 | 1.30/1.26/1.25 | — | 0.79 / 0.82 / 0.86 | 0.72/0.72/0.75 |
| `group_rank(ts_mean(surprise,20), industry)` | 1.61 | 1.24 | — | 0.91（最好） | 0.71 |
| `group_rank(surprise, subindustry)` | 1.48 | 1.07 | — | 0.60 | 0.78 |

混腿（surprise : rev_up，全部 INDUSTRY/d4 除非标注）：

| 权重 | S | F | IS_LADDER | LowRobust |
|---|---:|---:|---|---|
| 0.8 : 0.2 | 1.79 | 1.47 | WARNING 0.97 | FAIL 0.77 |
| **0.7 : 0.3** | **1.83** | **1.54** | WARNING 1.07 | FAIL 0.77 |
| 0.6 : 0.4 | 1.86 | 1.59 | WARNING 1.15 | FAIL 0.73 |
| 0.7 : 0.3，SUBINDUSTRY | 1.63 | 1.23 | **WARNING 1.32（最高）** | FAIL 0.68 |
| 0.7 : 0.3，d10 / d20 / d40 | 1.79 / 1.72 / 1.66 | 1.49/1.41/1.35 | 1.03 / 1.00 / 0.98 | 0.73/0.71/0.76 |
| 0.6 : 0.4，d20 | 1.76 | 1.47 | WARNING 1.09 | FAIL 0.69 |
| 0.5 : 0.5（配 20 日均 EM） | 1.57 | 1.21 | WARNING 1.30 | FAIL 0.61 |

读法（与 §8.4.4 同构，但换了约束面）：

- **纯单腿时平台只跑 `LOW_2Y_SHARPE`，混腿时只跑 `IS_LADDER_SHARPE`** —— 这两项在同一批 results 里互斥出现，所以两条路径各有各的墙。
- **S 与 ladder 反向**：正交腿权重从 0.2 加到 0.4，S 从 1.79 升到 1.86，ladder 从 0.97 升到 1.15；但**即使最好一格也只有 1.32/1.58**，压权重到 0.5 反而把 S 打到 1.57（低于顾问线）。
- **decay 20/40 对 ladder 无效**（1.00/0.98），因为 ladder 问的是「分年度子样本一致性」，不是平滑度。
- **SUBINDUSTRY 是 ladder 最高的一格（1.32）但 S 掉 0.2**，与 §14 的「IND 用 INDUSTRY」结论方向相反——只在 ladder 口径下成立，S 口径下仍是 INDUSTRY 优。
- 结论：**IND 惊喜族的可行域为空**（ladder ≥1.58 与 S ≥1.58 无交集），与 §8.4.4「65% 是唯一可行窗口」是同一种结构，区别是这次正交腿本身不够强，连窗口都不存在。

### 15.4 AMR 全池实测：天花板 0.90

| dataset | 最好字段 | S | 备注 |
|---|---|---:|---|
| model30 | `group_rank(star_eps_surprise_prediction_fy1, industry)` | **0.90** | 单 `rank` 0.76；`LOW_2Y` 1.48（最接近门槛但仍 FAIL） |
| model30 | `star_eps_surprise_prediction_fq2` | 0.51 | SubU PASS 0.58 |
| fundamental28 | `fnd28_value_08221`（Total Debt % Total Capital） | 0.51 | 2Y 0.35；其余 ratio 全 ≤0.32 |
| fundamental28 | 毛利率 −0.45、营业利润率 −0.20、quick −0.02、current 0.02、利息保障 −0.09、EPS 增长 0.09、净利增长 0.14 | ≤0.14 | **13 个 ratio 全部 2Y FAIL** |
| analyst4 | `anl4_qfv4_median_eps / close` | 0.31（ts_rank252 0.43） | SubU 全部 ≤0.3 |
| analyst4 | `anl4_qfv4_eps_flag`（revision/new 标志位） | 0.32 | TO 7.3%、2Y −0.11 |
| analyst4 | `0.6·eps/close + 0.4·eps_flag` | 0.42 | 混腿最好的一条，仍远低于门槛 |
| model31 | `mdl31_a1_*`（erq/acc/oe/pb/cf） | 全部 ≤0.05 或负 | §14 记的 roe 0.44 本次未复测；`fnd28_prof_value_08371`（ROE per share）实测 0.27 |
| model28 | `star_cr_region_rank` / `star_cr_dist_to_default`（反向） | 0.05 / −0.06 | 违约风险族在 AMR 无信号 |
| model50 | `mdl50_bk_fund_stab`（反向） | 0.01 | 基本面稳定性族无信号 |
| fundamental23 | 未单独实测（65 字段，与 fundamental28 同类切面） | — | 本轮判定同族不必再烧 |

**混腿互毁**：`0.6·debt_cap + 0.4·fscore_momentum` → **S = −0.46**（两者方向相反）；
`ts_rank(debt_cap,252)` → −0.12，`ts_rank(...,126)` → 0.25，拉长窗口继续掉。

⇒ **AMR 除反转骨架外全族无效**：972 个低拥挤字段扫下来，非反转单腿天花板 0.90，
且 `LOW_2Y_SHARPE` 全线 FAIL（最好 1.48 / 1.58）。AMR 到此彻底关闭。

### 15.5 新增规则

1. **`LOW_2Y_SHARPE` 与 `IS_LADDER_SHARPE` 在同一批仿真里互斥出现**：单腿（含 `group_rank` 单腿）
   只出 2Y，混腿只出 ladder。所以「单腿 S 很高但 2Y 挂」和「混腿 S 够但 ladder 挂」是同一族的两面，
   不要以为换写法能绕开——它们问的都是跨年度一致性。
2. **`group_rank(field, industry)` 比 `rank(field)` 在 IND 高 0.3–0.4**（1.35→1.69、1.02→1.49），
   但当 S 过 1.58 后 2Y 反而更差（0.94→0.80）。**加中性化能抬 S，不能抬 2Y**。
3. **AMR 的 `fundamental28`（722 个 `alphaCount=0`、`coverage=0.50`）是「零拥挤、零信号」**，
   财报比率静态值在该区没有 alpha；`coverage` 恰好 0.50 说明只有一半股票有值，作者可能是
   用了不同的财报口径对齐，导致截面排序被数据缺失结构污染。
4. **字段名出现在 `/data-fields` 列表 ≠ 该区可用**：`forecasted_earnings_surprise_fy2_long`
   （非 `_pct_` 版）在 IND 仿真直接 `unknown variable`，而同族的
   `forecasted_earnings_surprise_pct_fy2_long`、`anticipated_earnings_surprise_q1_short` 可用。
   列表是按 dataset 全局返回的，区域切片不可见 ⇒ **单腿验证仍是必需的**。
   多仿真批次里一条 ERROR 会 **CANCELLED 同组其它 payload**，所以新字段先 `batch_size=1/2` 试。
5. **IND 的 surprise 族里只有 FY1 long 有信号**：`_pct_fy2_long` −0.04、`_q1_short` 0.12、
   `_pct_fy1_short` 0.21，而 `forecasted_earnings_surprise_fy1_long` 1.35 —— 同一 dataset 内
   换 horizon 不是等价替换，要扩面得回 `predictive_starmine` 的 `revision_count` 族（单腿最高 0.63）。
6. **AMR 非反转族权重 sweep 没有意义**：单腿最高 0.90，混进去只会拉低 S（§14 的「离线 PnL 相加
   不是预测器」再次成立）。AMR 唯一能出线的仍是 126/252 日反转 + INDUSTRY（封顶 1.39）。

## 十六、2026-11-08 EUR / CHN 首轮：字段池很宽，信号全反，方向翻转不可信

### 16.1 字段池（首次扫描，delay=1）

| 区域 | universe | 全量字段 | 前 500 条内低拥挤（cov≥0.5、cnt<500） |
|---|---|---:|---:|
| EUR | TOP2500 | 10000 | 480 |
| CHN | TOP2000U | 10000 | 486 |

两区都不存在 IND/AMR 那种「只有几十个可用字段」的窄池。EUR 的低拥挤池被两个
**非同源数据集**占据：`other460` 274 个（财报科目的趋势预测概率/分类标签）、
`other455` 168 个（Node2Vec 竞争者网络的聚类标签，与 IND `pv30` 同类，预期 unit 问题）。
CHN 则是 `fundamental27` 315 个（现金流量表科目）+ `fundamental5` 121 个（比率）。

### 16.2 EUR 单腿实测（INDUSTRY, d4, TOP2500）

| 表达式 | S | F | TO | 2Y |
|---|---:|---:|---:|---|
| `rank(oth460_3l_caic)` 收入趋势预测概率 | −0.50 | −0.18 | 5.5% | 0.37 FAIL |
| `rank(oth460_cmin_l1)` 少数股东损益趋势概率 | 0.05 | 0.01 | 4.5% | 0.27 FAIL |
| `rank(oth460_ciac_class)` 趋势分类标签 | CANCELLED | — | — | — |
| `rank(fnd28_newq_value_03151q)` 营运资本 | CANCELLED | — | — | — |
| `rank(nws20_multiple_comp_d1_qep)` 新闻情绪 | **ERROR** `Operator rank does not support event inputs` | — | — | — |
| `rank(nws20_multiple_comp_d1_bam)` | 同上 ERROR | — | — | — |
| `rank(anl9_..._cashflowstatement_dataitemvalue)` | 同上 ERROR | — | — | — |

结论：EUR 的「趋势预测概率」族方向为负且 2Y 极差，`_class` 类标签直接 CANCELLED。
**新闻情绪与分析师一致预期在 EUR 是 event 类型，不能直接 `rank`**，必须先做事件聚合
（`ts_backfill` 也不够，需要事件算子），这一族本轮未验证。

### 16.3 CHN 单腿 + 翻符号实验（INDUSTRY, d4, TOP2000U）

| 表达式 | S | F | TO | 2Y |
|---|---:|---:|---:|---|
| `rank(fnd27_..._cash_pay_goods_purch_serv_rec_value / ts_mean(...,252))` | −0.82 | −0.42 | 5.1% | −0.83 FAIL |
| 同上加负号 `rank(-...)` | −1.60 | −1.16 | 5.0% | 0.02 FAIL |
| 同上 `-rank(ts_backfill(...))` | −1.60 | −1.16 | 5.0% | 0.02 FAIL |
| `rank(fnd5_cur_212_21_af_si)` 净利率 | −0.19 | −0.09 | 6.8% | −1.03 FAIL |
| `rank(anl14_high_opp_fy2)` | −0.50 | −0.34 | 2.5% | −1.01 FAIL |
| `rank(-anl14_high_opp_fy2)` | −0.19 | −0.08 | 2.4% | 0.81 FAIL |
| `-rank(anl14_high_opp_fy2)` | −0.19 | −0.08 | 2.4% | 0.81 FAIL |
| `rank(ts_backfill(anl14_high_opp_fy2, 250))` | −0.29 | −0.15 | 1.9% | — |
| 混腿 `0.34purch + 0.33anl14 + 0.33mdl31` | −0.48 | −0.29 | 4.4% | Ladder 0.70 FAIL |

**最重要的发现：加负号不翻符号。** `rank(x)`、`rank(-x)`、`-rank(x)` 三者同号
（`anl14` 分别 −0.50 / −0.19 / −0.19），而对照组 `-rank(ts_backfill(close,1))` 正常给出
+0.80 —— 说明不是全局现象，而是 **`rank` 对 NaN 的填充不对称**：NaN 股票在
`rank(x)` 里落在下界、在 `rank(-x)` 里落在上界，负号并不能把它们整体镜像。
`ts_backfill` 也救不了（−0.27），因为回填改变了信号本身。

→ 由此得两条硬规则（已写进 ledger §3）：

1. **不要靠推导翻方向**。想让一个字段做反向暴露，必须实测翻转版；同号同幅出现的
   字段直接判定无效。
2. **event 类型字段（`nws20`、`anl9`）不能直接 `rank`**，需要事件聚合算子先行。

### 16.4 本轮净结果

- EUR：7 条 → 2 条 CANCELLED / 3 条 event ERROR / 2 条跑通但 |S| ≤ 0.50
- CHN：9 条 → 最高 −1.60（负向），无一条正向可用；混腿 −0.48
- 两区合计 0 条可提交候选，今日额度仍 0/1
- 唯一值得下一轮追的是 **EUR event 族**（新闻情绪 + 分析师一致预期），但必须先解决
  event 输入的聚合方式，否则连单腿都跑不起来

### 16.5 event / VECTOR 字段的正确用法（2026-11-08 实测确定）

`nws20` / `analyst9` 的元数据是 `type=VECTOR`，但引擎报的是
`Operator <op> does not support event inputs`。逐个算子实测结果：

| 包装算子 | 结果 |
|---|---|
| `rank(f)` | ERROR not support event inputs |
| `rank(ts_backfill(f,250))` | 同上 |
| `rank(ts_mean(f,20))` / `ts_rank` / `ts_count_nans` / `days_from_last_change` | 同上 |
| **`rank(vec_avg(f))`** | **OK**（EUR qep 单腿 S=0.38、TO 23.6%） |
| `rank(vec_sum(f))` | OK（S=0.30） |
| `rank(vec_count(f))` | OK（S=0.09） |

→ **规则：VECTOR/event 字段必须先 `vec_avg` / `vec_sum` / `vec_count` 聚合成标量，
之后才能进入普通算子链。** 任何 `ts_*` 直接包在原始字段上都会报 event 拒绝。

EUR 新闻情绪族实测（INDUSTRY, d4, TOP2500）：

| 表达式 | S | F | TO |
|---|---:|---:|---:|
| `rank(vec_avg(nws20_..._qep))` 正向/负向新闻分 | **0.38** | 0.09 | 23.6% |
| `rank(vec_sum(nws20_..._qep))` | 0.30 | 0.08 | 18.3% |
| `rank(ts_mean(vec_avg(nws20_..._qep),20))` | 0.26 | 0.06 | 6.6% |
| `rank(ts_mean(vec_avg(nws20_..._bam),20))` 新闻情绪 | 0.26 | 0.06 | 7.1% |
| **`rank(vec_avg(anl9_sconsensusv2span_cashflowstatement_dataitemvalue))`** | **0.49** | 0.21 | 24.4%（2Y 1.41 FAIL） |
| `0.5 qep + 0.5 bam`（均 20 日平滑） | 0.32 | 0.08 | 7.6% |

→ `news20` 天花板 0.38，判定 **CLOSED**（平滑降 TO 的同时也降 S）。
`analyst9` 单腿 S=0.49、**2Y=1.41**（距 1.58 仅差 0.17，是本轮唯一接近门槛的指标），
但 TO 24.4% 偏高、S 仍只有 0.49。该族 25 个字段只测了 1 个，**保持 OPEN，下一轮方向**。

### 16.6 analyst9 全族扫描（28 个字段）：天花板 0.52

28 个字段里只有 **7 个 `dataitemvalue`** 是信号，其余 21 个是 `effectivetime` /
`totime` / `splitfactor`（元数据字段，无预测含义）。7 个 value 字段全部用
`rank(vec_avg(...))`（INDUSTRY, d4, TOP2500）：

| 数据项 | S | F | TO | 2Y |
|---|---:|---:|---:|---|
| cashflowstatement | **0.49** | 0.21 | 24.4% | **1.41** |
| incomeeps | 0.41 | 0.15 | 21.7% | 1.41 |
| balancesheet | 0.42 | 0.14 | 24.2% | 0.50 |
| incomeebt | 0.38 | 0.14 | 21.4% | 0.44 |
| incomeothers | 0.38 | 0.13 | 23.0% | 1.11 |
| others | 0.23 | 0.06 | 21.6% | 0.77 |
| sdetail | 0.14 | 0.03 | 23.1% | 0.10 |

按市值/价格归一化（剔除「绝对金额水平不可比」的干扰）：

| 表达式 | S |
|---|---:|
| `vec_avg(cashflowstatement) / cap` | **0.52** |
| `vec_avg(balancesheet) / cap` | 0.30 |
| `vec_avg(incomeebt) / cap` | 0.20 |
| `vec_avg(incomeeps) / close`（远期盈利收益率） | −0.11 |

结论：**归一化几乎不改变结果（0.49 → 0.52）**，说明该族的弱点不是量纲而是信息本身——
一致预期「水平的截面差」在 EUR 只有约 0.5 的解释力。7 条 2Y 全部 FAIL，最好 1.41 也差 0.17。
判定 **CLOSED**；不再做多报表明混腿（各腿同源、相关性高，混合不会抬 S）。

---

### 2026-12-12 — AMR 主题：`p` 是截面集中度旋钮、SECTOR 是零成本降相关、库存要过三层筛

背景：AMR/TOP600/d1 主题（×2.0 + MODEL Pyramid ×1.6）内连挖四轮，低换手价值锚族
（`mdl31` 季度估值比 + `gm_pct` 毛利率变化 + `mdl26` 分析师动能）在 F 1.74 卡住。
第三轮已证明 **时间轴**调参（decay 2/4/8/16、`ts_mean` 5/20、权重微调）全部无效。

做法与结果（同一表达式，只动一个旋钮）：

| 变体 | S | F | TO | Ret | DD |
|---|---:|---:|---:|---:|---:|
| p=4（第三轮基线） | 1.83 | 1.74 | 8.3% | 11.3% | 8.5% |
| p=6 | 1.82 | 1.91 | 7.2% | 13.8% | 9.1% |
| p=8 + INDUSTRY | 1.89 | 1.97 | 9.1% | 13.5% | 9.7% |
| p=8 + **SECTOR** | 1.85 | **2.01** | 7.6% | 14.8% | 9.7% |
| p=10 | 1.87 | 1.99 | 9.5% | 14.2% | 10.3% |
| p=12 | 1.84 | 1.99 | 9.8% | 14.7% | 10.8% |
| p=14 | 1.80 | 1.97 | 10.1% | 15.0% | 11.3% |

三条结论：

1. **`signed_power(rank(x), p)` 的 p 是截面位置集中度**，不是形状参数：p 单调抬 Returns
   （11.3%→15.0%）、温和抬换手（8.3%→10.1%）、**Sharpe 在 p≈8 见顶，F 在 p=10–12 见顶**。
   与第三轮「调参无效」不矛盾：那是时间轴，这是截面轴，两个维度。
2. **低换手族 F≥2.0 不是结构性不可达**：TO 7.6% + Ret 14.8% 时 F = 1.85×√(0.148/0.125) = 2.01。
   真正要改的是「TO 抬过 12.5% 地板 + 抬 Ret」，而不是继续降换手。
3. **SECTOR 同时抬 F 又降族内相关**：与 INDUSTRY 版相关从 0.96 掉到 0.86 —— 同一信号、
   换分组维度就能同时拿到更好的 Fitness 和更低的 SELF。SUBINDUSTRY 1.45 / MARKET 1.53 明确更差。

随后做库存盘点，发现**「能交几条」被高估了两层**：13 个落盘文件 1521 条记录 → 1104 条唯一表达式
→ 零 FAIL 38 条 →（剔 28 条 QUICK，平台 `400 Cannot submit QUICK mode alphas`）→ FULL 10 条
→（SELF 0.614 逐条占位）→ **2 条**。p 族彼此 0.97–0.999、`kqv8102k` 与 p 族 0.88–0.96、
`P0xPg6WE` 与 `wp3Nb1ml` 0.921 —— 换 p / 换中性化 / 换相邻骨架都是同一赌注不同集中度。
唯一突破 0.7 的第二条方向是换 EPS 惊喜 + FCF 腿的 `E5NmVp3K`（与已选 0.42/0.58），但它是 QUICK，
需 FULL 复跑。

沉淀：`scripts/stock_take.py`（三层筛 + 相关矩阵 + 贪心占位）、SKILL §8.3.1 与经验 72–76。
详见 `references/candidates_2026-12-12_amr_stocktake.md`。

### 2026-12-12 夜 · 主题面板实测：全局只有 AMR + ASI

- 四区域 FULL 探针（USA/TOP3000、USA/TOP1000、EUR/TOP2500、ASI/MINVOL1M）的
  `MATCHES_THEMES` **只出现 AMR/D1(x2.0) 与 ASI/D1 Power Pool(x1.0)**，USA / EUR 无任何主题。
- AMR 主题累计倍率实测：`A1eLN8WE` = **2.6**（AMR/D1 2.0 + MODEL 1.6）、
  `9q8l7Zkq` = **2.4**（2.0 + PV 1.4）—— 原则 43 的叠加在 AMR 确认。
- **QUICK 不算主题**：QUICK 7 项 checks vs FULL 31 项；400 条 QUICK 记录里
  `MATCHES_THEMES` 出现 **0** 次。⇒ 探主题必须 FULL，否则假阴性。
- ASI/TOP2500 不可用，ASI 用 MINVOL1M。
- 沉淀：SKILL 经验 77-79、ledger §21。

### 2026-12-12 深夜 · 主题倍率开关修正为「数据集 ≤2」+ 分析师预期族发现

- 从账户 1000 条 AMR 库存里按 `-is.fitness` 倒排，发现一整族**分析师预期估值** alpha：
  `price_to_smartest_estimate_ratio_year2_revenue` + `global_percentile_score` +
  `count_analyst_upward_revision_year_earnings_14d` + `expected_surprise_quarter_earnings`，
  S2.2–2.4 / TO14–19% / **DD仅4–8%** —— 形态远好于 model31 价值族（DD11.6% 且 DD>Ret）。
- 该族 12/14 拿到 **×3.6**（主主题 3.0 + MODEL 金字塔 1.6），确认主主题 3.0 的开关是
  **数据集个数 ≤2**，不是"单数据集"；加 `close` 等 PV 字段会掉到 2.0+PV1.4=×2.4。
- fitness 算术：`F=S·√(Ret/max(TO,0.125))`。这族 TO>12.5% 地板不生效，压换手直接提 F；
  model31 族 TO<12.5% 地板生效，只能靠 S，所以两族的优化手段相反。
- 两个参数陷阱：**truncation 在 AMR/TOP600 上被忽略**（0.04/0.06/0.08/0.10 结果逐位相同）；
  **decay 在该族等比压 Ret 与 TO**，F 反降（1.90→1.82），与 model31 线相反。
- `signed_power` 也是族相关：model31 上抬 Ret，分析师族上 Ret 恒 11.4% 而 S 单调降。
- 当前最佳 ×3.6 候选：`W_A40` omRRg9jm（S2.19/F1.97/TO13.9%/DD6.4%/零FAIL）；
  唯一 F≥2.0 的是 `M3_a3` 2r997g3x（F2.05）但倍率仅 2.6。
- 明细见 `references/ledger.md` §22。

## 2026-12-13 上午 · AMR 创新批（r13→r21，约 75 条）

**起点**：`I_5` YP887JMw，全线性五腿，S2.12 / F2.04 / DD8.1% / ×3.6。
权重、decay、p、中性化在 r7d–r12 已全部跑尽，最佳 F 卡在 2.04。

**六个语义方向，一存五废**（r13，19 条）：
营收惊喜成立（F2.07）；净修正、分析师分歧度、`ts_rank`、`group_rank`、
估值偏离历史、连续修正幅度、增长维度、评级动量、EBITDA 惊喜 全部否证。
其中分歧度乘法门控 S1.12/F0.77 是本轮最差，`ts_rank` 是"不损 S 只损 F"的算子。

**唯一成立的语义方向是营收**（r14/r15，33 条）：权重 0.08→F2.11，且单调递减，
0.20 时掉到 1.89 ⇒ 营收端是边际正交信息不是主腿。时窗 fy1≈f12m>fy2>>fq1。

**转折点**：r16 尾部一个"把 ARM 腿平方"的偶然变体，把 DD 从 9.1% 压到 7.8%。
顺着扫（r17，14 条）发现压缩弱腿可累加：PEH²+CR² → F2.18 / DD7.4%。

**归因被推翻**（r18d）：把权重最高的估值腿 PE_fy2 也平方，F 直接 2.19→**2.26** / DD6.2%。
⇒ 压缩的分界不是权重而是**信号类型**：估值类（右偏连续）压缩有益、计数类（离散有界）有害。

**指数定标**（r19–r21）：PE_fy2 最优 p=3、PE_hist 最优 p=3、ARM_rank 最优 p=2，
惊喜度与计数类不压。上限来自换手：PE 指数 2→TO12.3%、3→12.5%、4→12.7%、5→12.8%，
`max(TO,0.125)` 地板使 **p=3 成为结构最优点**。

**终局**：`MPdznql6`（PE³+PEH³+CR^1.5）S2.30 / **F2.31** / TO12.5% / Ret12.7% / **DD6.8%** /
×3.6 / 零 FAIL / preflight GO / margin 0.2025% / 最大 ACTIVE 相关 **+0.534**。

**净效果**：F +13.2%（2.04→2.31），DD 相对改善 -17%（8.2%→6.8%），
而字段、权重、执行参数基本未动 —— 收益全部来自聚合形状。

**平台侧新坑**：单批 >8 条时 `CANCELLED` 成片出现（13 条取消 10 条、10 条取消 8 条），
与并发数和请求频率无关，是平台调度取消；拆成 3–4 条 × 并发 2 连续 6 批零失败。
另：`hump` 本平台只接受 1 个位置参数；`delay=0` 下 model26 字段不可用。

---

## 2026-12-14 下午 · 「加大强度」轮：1142 条 QUICK 跑满，结论是 PROD 全灭（附三个方法论纠错）

**背景**：`GrX560wZ`（mdl31_a1 估值族，S1.84/F2.10/Σ2.6）已于当日 14:42 提交并 ACTIVE。
用户要求「加大强度、创建更多表达式来模拟」。当日主主题倍率已从 ×2.0 上调到 **×3.0**，
`MODEL Pyramid ×1.6` 仍在，多数据集 Σ 倍率 = **3.6**。战场锁定 `AMR / TOP600 / delay 1`。

**做法**：两份 plan 经 `gen_matrix --diversity-report`（方言熵 3.35 / 3.06 bit）与
`novelty_audit` 过滤后合并 1142 条——Plan A 纯 `model26`（10 骨架 × 5 wrapper，1030 条）、
Plan B `model26+model31` 混族（复用 `GrX560wZ` 强骨架，112 条）。
`sim_drain` 跑 6 轮 66 分钟全部跑完，零错误。

**结果**：零 FAIL 且 `S≥1.58` 命中 299 条；达质量线 19 条（去重 18 条，聚成 3 个独立赌注）。
把 3 条簇代表送 FULL 定稿，**全部命中 Σ3.6**，QF 跳到 7.52–7.85。然后 18 条逐条读 PROD：

| alpha | 簇 | F | Σ倍率 | PROD 真值 | 判决 |
|---|---|---:|---:|---:|---|
| `9q85A0o2` | B | 2.18 | 3.6 | **0.7773** | FAIL |
| `kqvpLlRd` | A | 2.10 | 3.6 | **0.9017** | FAIL |
| `9q85A0oV` | C | 2.09 | 3.6 | **0.7702** | FAIL |
| `3q1vlOb0` | — | 2.07 | — | **0.7369**（全场最好） | FAIL |

18 条区间 **0.7369–0.9059，0 条 <0.7**，最好一条离闸门仍差 0.037。
⇒ 质量、倍率、结构多样性三关全过，**只有 PROD 这一关全灭**。§30.4 的预言被完整实证。

**三个方法论纠错**（都是我自己先判错、后被数据推翻）：

1. **「A/B novel 是未跑的资产」—— 错**。磁盘上 6 份 `round_0*_results.json` 共 1142 条、
   1142 个 `alpha_id`、零错误，早就跑完了。多余的探针被技能静态检查拦住，未白烧额度。
2. **「头部 ID 是历史复用占位」—— 错**。抽验 25 条 `GET /alphas/{id}`，
   `regular.code` 逐字匹配 **25/25**，`dateCreated` 全在本轮，读数可信。
3. **「纯 model26 拿不到主题倍率，Plan A 前提错了」—— 错，而且这条最有价值**。
   QUICK 根本不输出 `MATCHES_THEMES`，显示 ×1.0 是假阴性；FULL 后全部命中 ×3.0+×1.6。

**三条可复用的新规则**（已上提到 SKILL.md 208–211）：

- **PROD 在 QUICK（未 FULL）的 alpha 上就有真值**，18/18 全部读到 ⇒ 漏斗应改为
  `QUICK → 免费 PROD 全筛 → 只对 <0.7 者烧 FULL`。本轮先 FULL 再筛，白烧 3 条。
- **后置 wrapper 有恒等变换**：`winsorize(rank(x),4)` 作用在已 rank 的腿上是 no-op，
  造成成对指标完全相同；1142 条读数只有 934 个唯一签名（**18% 冗余**）。
  且本批 299 条过闸 wrapper 分布 W0=299、W1–W4=0 —— 强腿上加 wrapper 全面失效。
- **`alphaCount=0` ≠ 有信号**：`fundamental23`（500 字段、median_alpha 0、cov 0.72、mult 1.80）
  48 条单腿侦察最高 **S 0.370**、中位 −0.02、50% 为负、DD 28–48%。
  资产负债表存量做 `rank` 等于选规模（市值代理），只能当中性化条件。

**净结论**：`AMR / TOP600 / d1` 已无「质量够 + PROD 达标」的交集。交掉 `GrX560wZ` 后，
同族变体随生产池一起被顶过 0.7，与 §30.4「下一条必须换区域」完全一致。
下一条路只有：换区域（唯一真正新增名额，但 §21 已证无主题倍率只能 ×1.0）、
换 universe（TOP3000，ROI 未验证）、或对 `3q1vlOb0` 做定向微调（差 0.037，成功率低但成本极小）。

---

## 2026-12-14 晚 · analyst10 排空：1181 条 QUICK 换来两个否定结论、一条活口与一次数据可信度险情

**背景。** 上一轮把 `AMR/TOP600/d1` 的混族路走死了（§31：18/18 PROD ≥0.7369）。
用户要求「继续挖，把今天的仿真额度消耗完」。于是换方向：去做**全站几乎无人碰**的 `analyst10`。

**先做零额度的战场测绘（关键，省掉几千条盲烧）。**

1. `preflight --themes` 显示主主题已从 ×3.0 **回落**到 `AMR/D1 ×2.0`（+MODEL ×1.6 ⇒ Σ2.6）。
2. 用 12-14 的字段快照按「MATRIX + cov≥0.85 + age≥500d + ≥5 字段」硬筛数据集，
   12 个 pass 里 9 个已被 ledger 标 CLOSED，**真正未测且能提交的只剩 `analyst10` / `analyst39` / `analyst69`**。
3. `redflag.py --dataset` 对这五个族全部「未命中」⇒ 从没被测过。
4. `analyst10` 273 个可用字段，`alphaCount` 中位数 1、`userCount` 中位数 1、896 天、cov 0.94 —— **处女地**。
5. 摸清命名体系：`anl10_<metric><构造>_<尾号>`，19 个财务口径 ×
   `{ff, fy1/fy2_consensus, fy1/fy2_pred_surps_v0/v1/v2, fy1/fy2_smart_ests_v0/v1/v2, smun_1qf/2qf/1yf/2yf}`。
   注意 `ndt` 是**预期公告日期**不是财务量；`fcf/grm/tbv` 只有 `ff`。

**第一波（167 条单腿 RAW）就把话说清了。**

| 形态 | 最好 S | 均值 S | 说明 |
|---|---|---|---|
| `smart_ests/consensus ÷ cap` | **1.09 / 1.05** | 0.63 | ebt、sal 最强；三者指标几乎相同 |
| `pred_surps_v0/v1` | **1.16**（cps） | 0.44 | 唯一有新意的强形态 |
| `ff ÷ cap` | 0.77 | 0.44 | TO 143–149% |
| `smun` 覆盖人数 | 0.34 | **0.05–0.09** | 四个期间口径全灭 |

**然后免费读 PROD（35 条），得到本轮最有用的对照：**

```
smart_ests ÷ cap   S 1.09  PROD 0.749     ← 就是生产库的价值因子
consensus  ÷ cap   S 1.05  PROD 0.748
pred_surps_v0 cps  S 1.16  PROD 0.703
pred_surps_v1 cps  S 1.07  PROD 0.690
ff ÷ cap (dps)     S 0.77  PROD 0.344     ← 新颖，但信号弱
ff ÷ cap (net)     S 0.63  PROD 0.225
```
**「财务含量的浓度」与 PROD 单调同向，中间没有甜点区。**

**第二波（360 条）验证「低 PROD 的新颖口径是不是被换手掩盖了」——不是。**

30 条低 PROD 腿 × 6 种平滑/时序骨架 × 2 decay。结果 `ff` 族**一条都没进 Top-40**（最高 <0.6）；
且平滑把 `P0cps` 从 RAW 1.16 打到 M20 0.83、M60 0.66。**换手压下去的同时信号也被压死了。**

**第三波（278 条）换赌注，造四个新经济变量。**

- **C1 预期误差 `(ff - smart_ests)/cap`**：全负，最好 −0.11、最差 −1.08。取反后能到 +1.08，
  但 **DD 93.8% / Ret 8.1%** —— PnL 是数据跳变伪影。**弃。**
- **C2 修正动量 `Δ smart_ests / cap`**：**ebt R de0 → S 1.000 / F 0.68 / TO 5.2%**。第二强方向。
- **C3 惊喜加速度 `Δ pred_surps`**：最好 0.79。一般。
- **C4 强腿换中性化**：`P0cps × SECTOR → S 1.240 / F 0.84 / TO 7.2%`，**全轮最强**。
  但读 PROD 是 **0.781**，过不了闸。

**第四波（210 条）定向放大，找到唯一活口。**

`P1cps × SECTOR`：**S 1.11 / F 0.71 / TO 7.4% / PROD 0.673** —— 本轮唯一同时过「S>1.1」与「PROD<0.7」的条目，
且在 Wave C / Wave D 两次独立仿真里指标完全一致。
同旋钮对 `P0cps` 是反效果的（PROD 0.703 → 0.781）⇒ **换中性化能不能降 PROD 必须逐条读真值，不能外推。**

**第五波（165 条）把第二强方向做厚，并顺手炸出一个数据可信度问题。**

按 Wave D 的读数，`roe 修正动量 × MARKET de4` 看着有 **S 1.19 / F 0.89**，本该是比 `P1cps` 更值得推的候选。
于是铺了 120 条纯修正动量（15 口径 × 3 中性化 × 2 decay + 核心 5 口径 × 3 骨架），
结果**纯 roe 修正动量只有 S 0.09–0.42**，全族最好也只有 1.02 —— 和 Wave D 的 1.19 完全对不上。

于是回头核 `GET /alphas/{id}`，发现 **Wave D 的 24 条高位读数里只有 7 条的表达式与声称的一致，17 条错位**：

```
声称 D3MARK_roe_de4 的 2r9g8d3P → 真身是 rank(0.5*P1cps + 0.5*Δsal/cap)   ← blend！
声称 D3SECT_prr_de4 的 LLEvVWa2 → 真身是「cps 惊喜 + Δebt」的 blend
声称 D1MARK_P2sal_de4 的 E5Nj5ONG → 真身是 group_rank(P0cps, cap十分位)
```

指标与 alpha_id 本身自洽，**只有"名字"是错的**——事后统计完全看不出问题。
所以那不是「roe 修正动量强」，而是 **「cps 惊喜 + 修正动量」的跨赌注 blend 强**。

纠正后的真相（全部 SECTOR/decay 0，已回核平台代码）：

| alpha | 真实表达式 | S | F | TO |
|---|---|---|---|---|
| `2r9g8d3P` | `0.5·P1cps + 0.5·Δsal/cap` | **1.19** | **0.89** | 7.8% |
| `2r9g8dYP` | `0.5·P1cps + 0.5·Δnet/cap` | 1.14 | 0.84 | 7.6% |
| `LLEvVWa2` | `0.5·P1cps + 0.5·Δebt/cap` | 1.12 | 0.83 | 7.3% |
| `QPOxZXwK` | `0.3·P1cps + 0.7·Δsal/cap` | 1.07 | 0.80 | 7.0% |
| `KPvAA1Vk` | `rank(P0cps_v0)` | 1.24 | 0.84 | 7.2% |
| `88V0m3Eo` | `rank(P1cps_v1)` | 1.11 | 0.71 | 7.4% |

经济含义成立：**"意外好" × "预期还在往上修" = 盈利动量**，`F 0.89` 是全族最高。
**唯一缺的还是 PROD**（端点排队极其严重：整轮全扫 10 轮 × 25s 只 1/19 就绪；对 2r9g8d3P 单独做 8 轮 × 20s 的耐心串行仍返回空 body）。

**四条方法论踩坑（已上提 SKILL 212–215）：**

1. **额度读数不是线性预算**：1016 条 QUICK 期间读数 `5000 → 4488 → 4258 → 5000 → 3966`，
   同一条 alpha 的成本差 10 倍以上，还会回补。真正约束是吞吐（并发 4 ≈ 19–21 条/分钟）。
   ⇒ 排空计划按分钟算。**今天跑满 1181 条 ≈ 65 分钟净仿真时间。**
2. **`/correlations/prod` 的"未就绪"是 200 + 空 body + `Retry-After: 1.0`**。
   短轮询（6×8s）把 36 条读成 28 条 NONE，差点得出「这批没有 PROD」的错误结论。
   正确做法是整轮全扫、每轮 25–30s、连跑 8–10 轮；端点排队时可能 9 分钟无响应，此时应改日补读。
3. **并发 4 出现 8 对 `alpha_id` 复用**（201 条读数 192 个唯一 id）。
   每批收尾必须 `len(set(alpha_id)) == len(rows)`。
4. **`alpha_id` 不复用也不代表对齐正确**（本轮最严重）：24 条里 17 条名字是错的。
   ⇒ 任何要进账本的数字，提交前必须用平台 `regular.code` + `settings` 反查一次。
   **变体名只是猜测，平台代码才是事实。**

**未完成 / 次日首要任务。** 上面四条 blend 的 PROD 还没读到。它们 F 比 `P1cps` 高 0.12–0.18、
经济含义不同、且 S 都在 1.07 以上，**是比 `P1cps` 更值得推的候选**。

---

## 2026-12-14 深夜 · 复盘读到 `metrics.checks`：整轮 1171 条零通过，问题设定本身错了

上面那节写完之后，我做了一次本来只是想"顺手核一下"的操作：把 `wave*.results.json` 里的
`metrics.checks` 读出来看看。**1171 条读数，0 条通过。**

### 我一直在追一个不是瓶颈的东西

`checks` 里写着这条赛道的真实门槛：

```
LOW_SHARPE    >= 1.58
LOW_FITNESS   >= 1.0
0.01 < turnover < 0.70
```

而本轮 1171 条 `analyst10` 读数的 Sharpe 分布是：

```
最大值   1.24     (距 1.58 差 0.34)
中位数   0.33
S >= 1.0  52 条
S >= 1.3   0 条
S >= 1.58  0 条
```

也就是说，**这一族最好的那条腿（`P0cps × SECTOR`，S 1.24 / F 0.84）离提交线还差 0.34，
而且 F 也差 0.16。** 它跟 PROD 是多少毫无关系。

我整轮的工作假设是"PROD 是唯一瓶颈"，于是把大量精力投在 `/correlations/prod` 上：写轮询改造、
处理 200 空 body、两次并发调参、20 分钟端点排队、35 条真值、还留着"次日补读 4 条"的任务。
**这些工作全部无效**——因为在它们之前还有一道闸，而我从来没查过。

最刺眼的是：`metrics.checks` 就存在 `simulate_batch.py` 的输出 JSON 里，**读它零成本、
零额度、不需要任何额外请求**。我跑了 1181 条，每一批都存了盘，然后只用了 `sharpe` / `fitness` / `turnover` 三个字段。

### "唯一活口"不是活口

上一节我把 `P1cps × SECTOR`（PROD 0.673）记成"唯一活口"、"本轮唯一同时过 S>1.1 与 PROD<0.7 的条目"。
读 checks 才发现它 **S 1.11 / F 0.71，两条硬检查同时 FAIL**。它不是活口，它是一条
"PROD 恰好低、但本来就不可能提交"的腿。同理，"第二强"的 blend（S 1.19 / F 0.89）也一样双 FAIL——
**所以我为它留的"次日补读 PROD"任务可以直接撤销。**

真正算得上"差一点"的，反而是账本 §31 里那条：`3q1vlOb0`，**S 2.03 / F 2.06，全闸门 PASS，
只差 PROD 0.037**。同一账户里还有已提交的 `GrX560wZ`：S 1.84 / F **2.10**。
两条都出自 mdl31_a1 × mdl26 混族。

### 顺带查清的三件事

1. **`PROD_CORRELATION` 不在 `checks` 里**——连已 ACTIVE 的 `GrX560wZ` 的 13 条 checks 里都没有。
   所以"从 alpha 详情白拿 PROD 数值"这条捷径不存在，`/correlations/prod` 仍是唯一来源。
2. **1.58 / 1.0 是全局常数，不随 region / universe 变。** 我用一条纯粹用来读阈值的废腿
   `rank(ts_delta(close,5))` 去跑：AMR/TOP600 上它 S=−1.00，USA/TOP3000 上 S=−1.60，
   **两个 scope 都返回 `LOW_SHARPE limit 1.58`**。对负 Sharpe 的垃圾腿也给 1.58 ⇒ 与信号质量无关的静态常数。
   顺带撞出 AMR 的 universe 边界：`TOP3000` / `TOP1000` / `TOP200` 全部
   `400 Universe TOPxxx is not available for instrument type EQUITY and region AMR`。
   ⇒ **换区域换不来更低门槛，只换得来新颖性池。** 一个 S 1.2 的族搬到哪个区域都还是 S 1.2。
3. **`LOW_SUB_UNIVERSE_SHARPE` 是自指的。** 它的 limit 精确等于自身 Sharpe × **0.532**
   （0.59/1.11、0.66/1.24、0.63/1.19、0.98/1.84、1.08/2.03 五条全部吻合）。
   它只说明"子universe 与全universe 一致"，**不携带绝对质量信息**——
   S 1.19 的腿因为 limit 也跟着降到 0.63 而轻松 PASS。拿它当"这条有 alpha"的证据是误用。

### 流程改成"闸门优先"

```
QUICK 落盘 → 立刻读 metrics.checks → 按 LOW_SHARPE/LOW_FITNESS 筛
           → 过闸者才读 PROD → 过闸者才铺量做 FULL
           → 第一步零通过 = 整批 CLOSED，一条 PROD 都不读
```

已回灌 SKILL 原则 **216**（checks 优先于 PROD）、**217**（1.58/1.0 全局常数，换区域不降门槛）、
**218**（`LOW_SUB_UNIVERSE_SHARPE` 自指）。参考实现 `rescreen.py`。

### 这一轮到底买到了什么

否定的部分是扎实的：`analyst10` 的价值口径就是生产库（PROD 0.715–0.749）、原始填报口径没有信号
（S 天花板 0.77）、覆盖人数全灭、预期误差是伪影、修正动量单独不成赌注。**五条否证都成立。**

但正面产出是零，而且**归因归错了**：我把"交不出"归到 PROD 饱和，实际是归到
**`analyst` 基本面族根本给不出 F≥1.0 的形状**。近两轮唯一够到门槛的只有 model 类混族。
下一轮该回到 model 混族 + 换区域找新颖性，而不是继续在 analyst 冷门族里堆条数。

---

## 2026-12-15 上午：model 类处女地（§33）—— 一天拿到第一条全绿灯的 model 混腿

上一段结尾的结论是「回到 model 混族」。这一天照着做了，而且比预想更顺：

**1) 先修地基：本地快照漏了 60% 的数据集。**
快照里只有 25 个 model 数据集，实时 `/data-sets` 有 61 个。补拉时踩到
`/data-fields` 的 limit 上限是 50（传 100 直接 400）。筛出 14 个自由族 / 553 字段，
其中 **4 个账本 grep 零命中**：model33（营收 SmartEstimate）、model29（EBITDA 同构）、
shortinterest6（Smart Holdings rank）、model27（Credit Risk）。

**2) 单腿侦察 65 条：天花板 1.12，和 analyst 族一模一样。**
最好的两条腿是 `star_ebitda_surprise_prediction_fy1`（S 1.12）和
`star_ebitda_smart_estimate_fy1/cap`（S 1.07）。这验证了 §32 的判断：
分析师预期类字段的单腿天花板就是 1.0–1.1，**换字段没用，只有混腿**。

顺带两个副产品：`shortinterest6` 与 `model238` 是同一份数据的两个封装
（5 对字段拿到相同的 alpha_id，平台 code 全是 mdl238_*）；model25 是基本面镜像，alphaCount 3000+。

**3) 混腿第一轮就破 1.58 —— 但卡在 ladder。**
估值腿 × 修正腿（同数据集 model29 内）在 76 条里给出 S 1.67，但 `IS_LADDER_SHARPE` 只有 1.30。
反过来「S 只有 1.46」的那条 ladder 是 1.58。两条腿在路上互相拉扯。

**4) 转折点是中性化。**
抱着试一试的心态把 `neutralization` 从 INDUSTRY 换成 SECTOR，**ladder 直接从 1.3 跳到 2.24**。
同一批里所有 SECTOR 版本 ladder 都在 2.2–2.3，而 INDUSTRY 版本全是 1.2–1.4。
这是这一轮最有价值的单一发现：**ladder 的免费倍增器不是加腿，是中性化粒度**。
代价是 `LOW_SUB_UNIVERSE_SHARPE` 从 1.3 掉到 1.0–1.1（limit 自指，仍 PASS）。

**5) 然后被 PROD 拦，才学会 PROD 怎么读。**
第一条全绿候选 `d5YNjjwx`（S 1.69 / F 1.64 / LAD 2.24）PROD 0.7752。
把每条单腿的 PROD 单独读（免费）后，看到同族内 0.53–0.88 的巨大差异：
mdl30 EPS surprise 0.8777（脏）vs model33 营收 surprise fy2 0.5312（近乎无人）。
接着 4 轮定向改造——换腿、压权重、加第 4 腿、换 y1→y2、换 e12→e2——
把 PROD 从 0.7752 一路压到 **0.6723**（S 1.60 / F 1.51 / ladder 2.11）与 **0.6800**（S 1.62 / F 1.54 / ladder 2.33）。

**6) FULL 定稿两条，等授权提交。**
`LLE05VE1`（1.62/1.54/LAD 2.33/DD 15.2%/PROD 0.680）与 `XgVdRmvm`（1.60/1.51/LAD 2.11/PROD 0.6723）。
主题是 `AMR/D1 Theme ×2.0 + PV Pyramid ×1.4 = Σ2.4`——跨了三个数据集的代价。
纯 model29 那条（Σ3.6）PROD 0.7876 过不了，**匿名性与倍率在这族不可兼得**。

**这一轮的方法论收获（已回灌 SKILL 219-221 / 账本 §33）：**
- `IS_LADDER_SHARPE` FAIL → **先换 SECTOR 中性化**；
- **PROD 是「结构×权重」的响应面**，用免费单腿读数反向配比，别把它当族级常数；
- 本地快照会漏 60% 数据集，实时 `/data-sets` + `/data-fields?limit=50` 才是全集；
- 同源封装的两个数据集（shortinterest6 / model238）会共用 alpha_id，只测一个。

---

## 2026-12-15 中午 · model25 骨架 × 分析师预期 × ARM 修正动量：从「差 0.09 过闸」到 S 2.20 / F 2.26

**1) 用户说「先不提交，还没到下午一点，继续挖」。先找最强单腿。**
82 条 model25 单腿（QUICK，73 条落地）：`mdl25_is_9v /cap`（EBITDA yield）
**S 1.49 / F 1.33 / TO 4.6% / Ret 10.0% / DD 8.3%**，唯一 FAIL 是 `LOW_SHARPE 1.58`——
离过闸只差 0.09，是 model 类挖到现在最强的单腿。8 条别的腿全在 1.2 以下。

**2) 同族混腿三波（40+40+35）：S 1.78 / F 1.68。**
四腿骨架 `0.5*E + 0.25*NID + 0.15*MAR + 0.10*S`（EBITDA yield / NI 1Qtr Diff% / Pretax Margin /
Revenue yield）先到 S 1.75，同表达式换 `SUBINDUSTRY` 到 1.78。
踩过的坑：`LOW_SUB_UNIVERSE_SHARPE` 的 limit 是 `0.532×S` 自指 → S 抬太猛反而卡死；
结论是挑 SubU 比值高的腿当缓冲（price/sales 类比值 0.83–0.95）。

**3) 跨族：把 §33 的 StarMine 预期三腿 A3 拖进来 → S 1.85 / F 1.93。**
`0.35 M25A + 0.65 A3`（A3 = 0.3*EBITDA SE FY2 + 0.4*EPS surprise 12m + 0.3*Rev surprise FY1，
SECTOR）→ S 1.83 / F 1.93，PROD 后来读到 **0.6856**；0.30/0.70 INDUSTRY 版 S 1.85 / F 1.81，
**PROD 0.6337**（更轻）。

**4) 加正交腿，F 第一次破 2.0。**
`+0.10 SI_GC`（Smart Holdings 全球变动 rank）→ 1.92 / 2.07；`+0.10 IRATE`（CCR 隐含评级）→ 1.91 / 2.08；
再叠加两者（D5）→ **S 2.02 / F 2.22**（`vRpKKA9w`，FULL 后 verify ✅，**PROD 0.675 PASS**）。

**5) model26 的 ARM 修正动量是「性价比最高正交腿」。**
`mdl26_arm_score_change_60/90/7`、`mdl26_sma_arm_score_change_30`、`star_arm_score_change_1m`
每条**只给 5% 权重**就 +0.03~0.12 S、F 稳在 2.2+：
`+ARM60 05` → 2.09 / 2.24；`+ARM30 05` → 2.10 / 2.21；`+ARM60 05 + ARM7 05` → **2.20 / 2.12**；
`M25A33/A3 42 + ARM60 05` → 2.09 / **2.26**。INDUSTRY 版 2.19 / 2.07 但 **DD 只有 6.91**、ladder 2.38。
⚠️ `mdl26_arm_score_change_30` 不存在（只有 `sma_` 前缀），别照名字类推。

**6) PROD 端点今天中午「熄火」了 30 分钟。**
12:14–12:40 对任何 alpha（含 ACTIVE）都是 `200 + 空 body + Retry-After 1.0`，0.3s 返回。
12:31 后开始按创建时间逐条就绪（约 10–20 分钟后）。踩的坑：**两个 poller 进程同时写同一个
`prod_poll.json`（read-modify-write）会互相覆盖丢结果** → 改 append-only `prod_found.jsonl` + 单进程。

**这一轮的收获（已回灌 SKILL 222-224 / 账本 §34）**：
- model25 = model 类最强骨架（`mdl25_is_9v/cap` 单腿 1.49）；
- 破 F 2.0 要「三层叠加」：基本面收益质量 × 分析师修正 × 正交腿（持仓变动 / 隐含评级 / ARM 动量）；
- ARM 修正动量 5% 权重即见效，是本轮最划算的正交腿；
- PROD 空 body 是**全局**的，不是候选问题；轮询要 append-only，一条都没读到就别谈提交。



