# plans/ —— 可复用的变体矩阵计划

一份 plan 展开后就是几千条变体，是「把当天 5000 次仿真额度跑满」的燃料。
这里放**已经验证过结构合法、且与当前主题对齐**的 plan，供 `sim_drain.py --plan-dir plans` 直接调用。

| plan | 展开条数 | 家族 | 状态 | 说明 |
|---|---:|---|---|---|
| `amr_m31_quality.plan.json` | 5628 | model31 盈余质量（AMR/TOP600/d1） | **[已跑空 · 0 过闸]** 2026-12-09 跑了 4901 条（98% 额度），最好 S1.43/F1.06 | 24 个**未验证**的零拥挤原子腿 × 20 骨架 × W/G/decay 轴。反面教材，见 SKILL 经验 121 |
| `amr_m31_refine.plan.json` | 8424 | 同上，四腿加权混合 | **部分废腿**（8 条替换口径腿中 CF3/AU2/AU3/BP2 侦察仅 0.05–0.50，见 ledger §101） | 围绕已落地骨架做权重/口径/窗口精修；要跑请先按 §101 剔掉废腿 |
| `amr_m31_verified4.plan.json` | 3456 | 同上，**只含侦察过关的 8 条腿** | **[已跑空]** 2026-12-09 跑完 3456 条，53 条平台可提交，头部 S1.74/F1.52（ledger §104） | 9 权重骨架 × W[10,30,60,120] × decay[0,2,4,8] × neut[IND,SUBIND]；槽位 `{MS}∈{MS1,MS2,MS3}` `{CF}∈{CF1,CF2}` `{AU}={AU1}` `{BP}∈{BP1,PB1}` |
| `amr_m31_retboost.plan.json` | 2772 | 同上，三腿加权（**剔除 AU**）+ 中性化粒度轴 | **[已跑空]** 2026-12-10 跑完 2382 条，69 条平台可提交，天花板仍 F1.52（ledger §105） | 14 骨架 × W[10,15,20,30,40,60] × neut[IND,SECTOR,COUNTRY]。截断轴与 nanHandling 轴已被证伪并移除 |
| **`amr_bridge_m31_m26.plan.json`** | **9720** | model31 单数据集（×3）+ model31×model26 跨数据集（×2）双族 | **在用**（2026-12-10 起主力） | 见下节 |
| **`amr_idioms.plan.json`** | 11808（合法，`--max-complexity 14 --max-same-op 4`）· **结构仅 483** | AMR/TOP600 价值+质量原子腿 × **9 种结构方言** | **[半废]** 原子腿 MS1/CF1 已被 2026-12-10 提交的 `Wj3V3pwx` 占用，静态检查按 ACTIVE 池拦截；且 PB1 侦察仅 0.64 | 18 骨架 / 5 族 / 5 wrapper。方言熵 **5.68 bit**。**用它之前必须先换掉 CF1 并把 MS1 换成自由腿**，见 SKILL 经验 126/138 |
| **`amr_idioms_w.plan.json`** | 4208（合法）· **结构 424** | AMR/TOP600 **全自由腿**：PB 价值锚（0.73/0.79）× 修正族（1.10/0.86）+ 固定 15% PV 反转腿 | **[已跑空 · 该族封顶 F0.81]** 2026-12-10 跑完 424 结构 + 1344 settings，最好 F0.81/S1.29/TO19.4%，平台线 0 条 | 18 骨架 / 5 族 / **7 wrapper**。封顶原因是物理性的（经验 141）：Ret/TO 只有 0.40，在 TO>12.5% 区间无论怎么调 decay 都只能沿曲线滑。**不要再跑** |
| `amr_m31_free_recon.plan.json` | 96（16 腿 × 3 骨架 × 2 decay） | **侦察用**：model31 剩余 230 个自由字段的代表腿 | **[已完成]** 只有 PB 两口径 PASS（0.79 / 0.73），质量/杠杆/现金流/应计全 ≤0.29 | 结论见 SKILL 经验 139；这是「换锚必须换数据集」的直接证据 |
| `amr_newengines_recon.plan.json` | 120（20 腿 × 3 骨架 × 2 decay） | **侦察用**：model26 StarMine/ARM 子分 + model239 融券 | **[已完成]** 4 PASS / 10 FAIL / 6 无结果（其中 5 条是网络瞬断） | 融券全废（S −0.59~0.32），见 SKILL 经验 142 |
| `amr_newengines_recon2.plan.json` | 30（5 腿 × 3 骨架 × 2 decay） | **侦察用**：重跑上轮 5 条瞬断腿 | **[已完成]** 5 条全 PASS，挖出整轮最强腿 `mdl26_sma_arm_country_rank`（S1.22/F0.94） | 见 SKILL 经验 143：没数值≠没信号，先读 message |
| **`amr_armgl_anchor.plan.json`** | 27888 → **结构 1876** | AMR/TOP600 model26 ARM 排名族当锚 + 惊喜/价值/修正/PV 分散 | **[半废 · 骨架形式选错]** 锚骨架写成 `rank(ts_backfill({A},{W}))`，而实测该包装吃掉 1/3 Sharpe（经验 145） | 23 骨架 / 7 族 / 5 wrapper。§14 全绿但**主干形式错**，开 10 批后停机，由 `amr_arm_raw` 取代 |
| **`amr_arm_raw.plan.json`** | 36064 → **结构 2604** | 同上，但 **ARM 族一律裸用**（`{A}` / `rank({A})` / `group_zscore`），只有量纲差大的基本面腿才 `rank()`，**全程不用 `ts_backfill`** | **[部分跑完 · 裸腿路线已否]** W0 子集 126 条：裸腿单腿 QUICK 强，但 FULL 后 DD 20%、`CONCENTRATED_WEIGHT` 0.5~0.99 全挂（经验 148） | 22 骨架 / 6 族 / 5 wrapper。**裸腿 + 多腿组合这条路已关闭**，多腿必须回模板形态 |
| **`amr_tpl_swap.plan.json`** | 24（单骨架 × 槽位组合） | **照抄账户唯一全绿 alpha 的模板形态**，只换三个槽位腿：价值 × 变化/修正 × 综合排名 | **★ 在用（2026-12-10 晚起主力）** 24 条 FULL 里 **8 条 IS 检查全绿**，`ZYgEqg11` 已提交 **ACTIVE**。第 2 轮 48 条**结构岔开**只活一族：权重 0.35/0.25/0.30/0.10 出 5 条全绿（`E5NGb6vG` S1.97/F1.31），**待提交队列** `1YOpLZpk → Wj3AdeVj → xAVNQr3p → LLEG6QL6 → E5NGb6vG` | 必须 **FULL** 跑（QUICK 会把 S 抬高 34~38%，经验 147）。判据先看 `DD/Ret < 1`。流程见经验 149，岔开规则见**经验 150**（动 PV 窗口 → ladder 整族 FAIL；`group_rank(subindustry)` 当外层 → S 砍半） |
| `amr_newengines3_recon.plan.json` | 144（24 腿 × 3 骨架 × 2 decay） | 侦察 4 个从未挖过的数据集（`ai_equity_alpha`/`model28`/`analyst15`/`analyst10`） | **[已完成]** 仅 3 PASS：`A10C` S1.09、`AFC` 0.71、`AIR2` 0.71；model28 违约风险与 analyst15 行业聚合全废 | 冷门引擎 alphaCount≤16，`AIR2` 后来成为第一个新槽位 |
| `amr_surprise_recon.plan.json` | 108（18 腿 × 3 骨架 × 2 decay） | 沿 `A10C` 扩展 analyst10 预测惊喜家族 | **[已完成]** 2 PASS：`GP1` S0.90、`ET1` S0.72 | 预测惊喜只有现金流/毛利/税前利润三个口径有效 |
| **`amr_value_alt_recon.plan.json`** | 90（15 腿 × 3 骨架 × 2 decay） | 找与 PB 不同源、小盘也有效的价值腿 | **★ [已完成·本轮关键]** 8 PASS：`MSLY` 1.18 / `MSPY` 1.09 / `MBPY` 1.07 / `EY2` 1.02 … | 用它换掉 PB 后，108 条 FULL 出 **57 条全绿**，本地相关从 0.72 降到 **0.54**（经验 151）。候选清单见 `references/candidates_2026-12-10_lowcorr.md` |
| `amr_armk3.plan.json` | 2220 → **结构 336** | 沿「锚腿主导 + 对冲腿点缀」加第 3/4/5 条低相关腿（PB / 修正 / 惊喜 / PV），扫锚腿权重 0.50~0.85 | **[已跑完 · 结论被 QUICK 高估作废]** QUICK 报 4 条过线（最好 S1.59/F1.31），**FULL 复算只有 S1.18/F0.96** | 12 骨架 / 4 族 / 4 wrapper（含 `hump`）。QUICK 排名只能做族比较，不能判过线（经验 147） |
| `amr_orthogonal_recon.plan.json` | 144（24 腿 × 3 骨架 × 2 decay） | 侦察两个正交数据集：`model50` 国家中性化综合评分 + `continuation_score`/`pattern_scores` K线形态相似度 | **[已完成 · 全废]** model50 十腿全 S0.44~0.46；形态族仅 `CS_DSCH` 0.77 过线但 TO 37%，其余看涨形态为负（反转同源） | 纯技术面形态与基本面正交的假设**未成立** —— 图形形态本质仍是反转族，与 10 日 PV 腿经济同源，别当异源分散腿用 |

`[已跑空]` 的 plan 不要再拿去烧额度：结果已经证明它的原子腿没有信号，
重复跑只会命中缓存或产出同样的 S1.4 档。要复用它，先按 SKILL 经验 121 换掉原子腿。

**新规矩（2026-12-10，经验 138）**：看这份表时请同时看两列 —— 「展开条数」和「结构数」。
两者差 20 倍以上时，用 `python scripts/struct_dedup.py plans/x.json out.json` 压成
「一结构一条」再喂 `sim_drain.py --variants`，否则额度会全花在窗口/decay/权重上。

---

## 2026-12-10 提交落地：`amr_bridge` 的候选全被 PROD 拦，救活的是「+10% PVR」

今天从 `amr_bridge_m31_m26` 第 1 轮（640 条 QUICK）里挑出 **23 条 checks 全绿**的 alpha，
去重后 FULL 复算 5 条，逐条试提交 —— **PROD_CORRELATION 全部在 0.706–0.795**（limit 0.7），一条都交不出去。
再把 model26 estimate/surprise 族（S2.02/F1.82）和 SECTOR/SUBINDUSTRY/STATISTICAL 变体各试一遍，
PROD 反而更高（0.79–0.81）。**唯一活下来的是给三腿价值复合掺了 10% 的价量反转腿**：

```
rank(0.30*rank(ts_backfill(-1*market_to_sales_ratio_last_quarter,10))
   + 0.30*rank(ts_backfill(cashflow_factor_score_change_1q,10))
   + 0.30*rank(ts_backfill(global_percentile_rank_score,10))
   + 0.10*rank(-1*ts_delta(close,10)/close))
```

AMR / TOP600 / D1 / INDUSTRY / decay 0 / trunc 0.08 →
**`Wj3V3pwx` ACTIVE（2026-12-10）**：S **2.09** / F **1.92** / TO 14.0% / Ret 11.8% / DD 8.0% /
ladder 2.28(2.02) / SubU 1.34(1.11) / **SELF 0.6075、PROD 0.6855** / 主题 ×2.0 + ×1.4 /
`POOL_ORTHOGONAL −2.29`。对照的纯三腿版 `kqvZJ7Kl`：S1.87 / F1.71 / PROD **0.7063**（差 0.006 就是交不出去）。

**结论（已写进 SKILL 经验 128）**：
1. 下一份 plan 的骨架里**必须留一个 PVR 槽**（`rank(-1*ts_delta(close,W)/close)`），
   它是目前唯一被实测证明能同时抬 S、压 PROD 的腿；
2. 调权重 / 换 backfill 窗口 / 换中性化 / 换 decay **都压不动 PROD**
   （decay 2/4 还会把 ladder 打到 1.53–1.56 直接 FAIL）；
3. QUICK 出来的 alpha 交不上去（400 `Cannot submit QUICK mode alphas`），
   每条候选要交必须**去掉 `simulationMode` 再跑一次 FULL**（1 次额度）；
4. 试提交用 `scripts/submit_try.py <id...>`：被 403 拦下不消耗每日 1 条额度，命中 ACTIVE 即停。

---

## amr_m31_retboost —— 为什么这样设计（2026-12-10）

承接 ledger §104 的三条优先级，并修正一个**昨天整轮跑错的口径**。

### 0. 最重要的一条：昨天 3447 条是 `nanHandling=ON` 跑的

回查 `drain3` 里所有 alpha 的 `payload.settings`，`nanHandling` 全是 `"ON"` ——
这正是 SKILL §8.6.4 明令禁止的反模式（实测能把同一条 alpha 从 S1.83 压到 1.19）。
`sim_drain.py` 从不显式传 `--nan-handling`，于是用了 `DEFAULT_SETTINGS` 的 `ON`。

**本 plan 把 `nanHandling: ["OFF"]` 写进 `settings_axes`**，让每条变体都强制 OFF。

**免费的因果验证**：本 plan 的 `L_403030` 与昨日 `W40_30_30` 权重/结构完全相同，
在 `trunc0.08 / decay0 / IND / W∈{10,30,60}` 上有 **36 条严格配对**
（如 `L_403030__BV1_CF1_MS1_30_naOFF_tr0p08` ↔ 昨日 `N1LO88Zq`）。
两边只差 `nanHandling` 一个字段，跑完即可零额外成本地算出 ON 的真实代价。

### 1. 骨架按「怎么提收益」分类，而不是按权重分类

TO 只有 4.3%，远低于 fitness 地板 12.5%，`F = S·√(Ret/max(TO,0.125))` 的除数是地板，
**所以抬 F 的唯一路径是抬 Ret（年化收益）**。按这个目标切开六个族：

| 族 | 骨架 | 提收益的机制 | 条数 |
|---|---|---|---:|
| 基线 | `L_403030 / L_353035 / L_452520 / L_303040` | 权重细网格，锁定 §104 最优区（对照点） | 1440 |
| 时序标准化 | `Z_403030_250 / Z_403030_60` | `ts_zscore` 让慢变基本面的截面分布更均匀，极端值权重更合理 | 720 |
| 时序分位 | `R_403030_250 / R_403030_60` | `ts_rank` 抗异常值，等价于稳健版 z-score | 720 |
| 纯变化量 | `D_403030_60 / D_403030_20` | `ts_delta` 只吃「季度改善」，波动大 → 收益与换手同升 | 720 |
| 水平+变化混合 | `LD_64_60 / LD_73_60` | `0.6·水平 + 0.4·变化`，在保 Sharpe 的前提下加杠杆式提收益 | 720 |
| 两腿边际测试 | `P_MSBV / P_CFBV` | §104 说过「多腿族要专门测去掉一条」，这里直接测两腿 | 300 |

### 2. 轴只留两个真正有信息的

- `W ∈ [10,15,20,30,40,60]`（§104 显示 W30/W10 最优、W60 已偏弱，所以加密低端）；
- `truncation ∈ [0.05,0.08,0.12,0.15,0.20]` —— **截断是直接控制集中度的旋钮**，
  上限抬到 0.20 就是在不换信号的前提下提高收益，这是本轮最主要的实验变量；
- **刻意不给 `decay` / `neutralization` 留轴**：§104 的 3456 条已证明 `decay=0`、
  `IND` 全面占优，再花 8 倍预算去扫这两个已知答案的轴是纯浪费。

### 3. 跑之前必须带的两条闸门参数

`LD_*` 族的复杂度是 **17.5**（7 个 `rank` + 6 个 `ts_backfill` + 3 个 `ts_delta`），
已跑头部的复杂度是 9.0。默认闸门 `--max-complexity 8 --max-same-op 2` 会把整族拦掉，
用 `--max-complexity 14` 则会拦掉 576 条（= LD 两族全部）。**必须显式放行**：

```bash
uv run --with requests --with numpy python3 scripts/sim_drain.py \
  --plan plans/amr_m31_retboost.plan.json --workdir <dir> \
  --floor 100 --concurrency 8 --round-cap 640 --quick \
  --max-complexity 18 --max-same-op 8
```

同时 **不要**依赖脚本默认的 `nanHandling`——`sim_drain` 不传这个参数，
本 plan 靠 `settings_axes` 把它钉成 OFF，改 plan 时别把这一行删掉。

### 4. 预算分配

4620 条 ≈ 一天额度的 92%，剩 ~380 留给「当日头部候选转 FULL」（每条 1 次）
以及下一轮侦察。跑空后再按新结论写下一份，不要把它当一次性计划反复重跑。

约定：

- 文件名必须以 `.plan.json` 结尾，`sim_drain.py --plan-dir plans` 才能自动发现；
- 展开规模用 `gen_matrix.py --plan <f> --dry-run` 先确认，**单份 ≥ 3000 条**才有排空价值；
- `rationale` 必须覆盖所有非价量字段，否则静态检查会把整批拦下；
- 主题变了就换 plan，不要改旧 plan —— 旧 plan 是历史留档。

---

## amr_bridge_m31_m26 —— 为什么换数据集（2026-12-10 下午）

`retboost` 跑完后 model31 已被彻底榨干：**2772 条变体的峰值全部落在 S1.73 / F1.52**，
14 个骨架只差在均值（0.23–0.90）。按经验 121，这不是「骨架不够」，是**信号源单一**。
所以本轮换的不是骨架，是**信号族**。

### 1. 两个族装在一份 plan 里，靠骨架前缀区分

| 族 | 骨架前缀 | 组成 | 主题倍率 |
|---|---|---|---|
| A（单数据集） | `A*` | model31 的 MS/CF/PB/PS 四条腿 | **×3**（单数据集 + 零拥挤字段） |
| B（跨数据集） | `B*` | model31 的 MS/CF/PB/PS + **model26 分析师修正腿** | ×2 |

判倍率不需要算：平台上 `MATCHES_THEMES` 检查里的 `extra.themes[].multiplier` 就是答案（3.0 / 2.0）。

### 2. model26 = Analyst Revisions，是真正正交的族

现有 6 条 ACTIVE 的骨架全在 model26（分析师估值/修正/意外）+ model31 的 AU 上，
说明这个族的信号是真实存在的；但也因此 **model26 的热门字段全部被静态检查拦下**
（`已在你的 ACTIVE 池中使用，撞 SELF_CORRELATION 风险高`）。
本轮 20 条候选腿里有 **11 条**被这条规则拦掉——这不是障碍，是**正确保护**：
用 ACTIVE 已用字段搭新 alpha，提交时必然撞 SELF。

剩下 9 条自由字段侦察（54 次仿真），**4 过 5 死**：

| 腿 | 字段 | 单腿 S | F | TO | 判定 |
|---|---|---:|---:|---:|---|
| `GPRS` | `global_percentile_rank_score` | **1.17** | 0.92 | 12.3% | PASS（本轮最强新腿） |
| `APCE7` | `avg_pct_change_estimate_next_year_earnings_7d` | 1.10 | 0.37 | 51.4% | PASS（换手偏高，权重封在 0.30） |
| `AUC14` | `count_analyst_upward_revision_next_year_earnings_14d` | 0.89 | 0.40 | 24.0% | PASS |
| `ARE7` | `count_analyst_upward_revision_year_revenue_7d` | 0.86 | 0.39 | 22.6% | PASS |
| `AUQ30` / `ADV30` / `DGR7` / `AUNQ14` / `MDLPSTV` | 上/下调计数其余口径 | 0.25–0.54 | — | — | FAIL |

**注意 GPRS 的 S1.17 比 model31 任何单腿都高**（MS1=1.03、CF2=1.12），
但它属于另一个数据集，只能进 B 族（×2）。这就是本轮的取舍：**用倍率换天花板**。

### 3. 轴与前缀的对应关系

- `W ∈ [10, 20, 30, 60, 120]`；
- `settings_axes`：`decay [0,2,4]` × `neutralization [INDUSTRY, SECTOR]`
  （§105：IND 与 SECTOR 是唯二有事的两档；SUBINDUSTRY/COUNTRY 在 568 组对比里几乎全面落后）；
- 9720 条 = 324 个表达式 × 5 窗口 × 3 decay × 2 中性化，**约 2 天额度**，跑不完的明天命中缓存续跑。

### 4. 跑它的命令

```bash
uv run --with requests --with numpy python3 scripts/sim_drain.py \
  --plan plans/amr_bridge_m31_m26.plan.json --workdir <dir> \
  --floor 100 --concurrency 8 --round-cap 640 --hours 5 --quick \
  --max-complexity 20 --max-same-op 10
```

`--max-complexity 20` 是给 `B60BLOCK`（双层 `rank` 嵌套）留的余量；实测 0 条被拦。

---

## amr_bridge_free_d1211 —— 原 bridge 被 ACTIVE 池锁死后重建（2026-12-11）

**为什么必须重建**：2026-12-11 13:40 用 `amr_bridge_m31_m26.plan.json` 起排空，第 1 轮 640 条全部命中
12-10 的缓存（`remaining` 未动），随后 `simulate_batch` 退出码 1。根因不是 plan 语法，而是
**`.active_fields_cache.json` 的 ACTIVE 池从 157 涨到 159，新增了本 plan 的核心腿**：

| 原子腿 | 字段 | 状态 |
|---|---|---|
| `MS1` | `market_to_sales_ratio_last_quarter` | **BLOCKED** |
| `CF1` | `cashflow_factor_score_change_1q` | **BLOCKED** |
| `REV1` | `global_percentile_rank_score` | **BLOCKED** |
| `REV2` | `avg_pct_change_estimate_next_year_earnings_7d` | **BLOCKED** |
| `MS2/MS3/CF2/BP1/PB1/PS1/REV3/REV4` | — | free |

`CF1` 出现在原 plan **全部 11 个骨架**里 ⇒ 原 plan 的 7656 条未跑变体**全部不可用**（不是跑空，是被静态检查锁死）。

**新 plan 的设计**（`amr_bridge_free_d1211.plan.json`，展开 **8640** 条，复杂度拦截 0）：

1. **原子腿只保留 8 条 free 腿**（全部已通过单腿侦察，无需重跑 recon）；
2. **wrappers 补结构**（§8.6.5 第 ③ 条，唯一零成本的方言来源）：`W0` 恒等 / `W1` `signed_power(rank(·),3)` /
   `W2` `ts_zscore(·,250)` / `W3` `group_zscore(·,industry)`；
3. **加两个 PVR 骨架**（经验 128：`rank(-1*ts_delta(close,W)/close)` 是唯一实测能同时抬 S、压 PROD 的腿），
   即 `P30_30_30_10PVR` / `P35_25_30_10PVR`，对应已 ACTIVE 的 `Wj3V3pwx` 形态；
4. **`nanHandling: "OFF"` 写进 defaults**（§8.6.7 反模式；原 bridge plan 一直是脚本默认的 ON，
   等于整族 S 被系统性压低——这是 12-10 那 9720 条天花板只有 F1.92 的可能原因之一）。

**两道零额度闸门读数**：

| 闸门 | 读数 | 判定 |
|---|---|---|
| 方言熵 | **3.01 bit** | ✅ ≥2.0 |
| 平均两两相似度 | **0.61**（P90 0.78） | ✅ ≤0.75 |
| 最大族占比 | **8%** | ✅ ≤40% |
| novelty（vs 历史） | 中位 0.73 | ✅ ≥0.35 |
| 换皮组占比 | **93%** | ❌ >30% |

换皮占比这一项**在「8 条腿 × 5000 条额度」的约束下无法消除**：8640 条里 1120 条落在 80 个
「只差权重/窗口/decay」的簇内。这是声明 ④（跑满额度）与声明 ⑤（≤30% 换皮）的**结构性冲突**，
不是本 plan 的设计缺陷。取舍：**先保额度，再在簇内只取 F 最高的一条进提交队列**。

跑它的命令（与 bridge 相同闸门参数）：

```bash
uv run --with requests --with numpy python3 scripts/sim_drain.py \
  --plan plans/amr_bridge_free_d1211.plan.json --workdir <dir> \
  --floor 100 --concurrency 8 --round-cap 640 --max-hours 4.5 --quick \
  --max-complexity 20 --max-same-op 10
```


---

## amr_bridge_dialects_d1212 —— 换方言，不换原子腿（2026-12-12）

**触发条件**：`amr_bridge_free_d1211` 的 6246 条未跑变体按 640 条/轮约 3.3 小时耗尽，
而当日额度窗口还有余量。按 §8.6.5 的优先级①（**换方言**）写这一份 —— 换结构指纹，
不换信号源。

### 1. 原子腿原样继承，零侦察成本

8 条腿全部是 `free_d1211` 已跑通、已过静态检查的 free 腿（MS2/MS3/CF2/BP1/PB1/PS1/REV3/REV4），
**没有任何新字段**，所以不需要跑 `recon_legs.py`（经验 121 只在引入新腿时才要求）。
与 ACTIVE 170 字段池取差集：8 个字段全 free；`volume` / `close` / `returns` 虽在 ACTIVE 池里，
但属 `static_check.py` 的 `BASE_PRICE_FIELDS` 豁免集，不会被拦。

### 2. 15 个骨架 × 4 个 wrapper = 方言而非参数

| 方言 | 骨架 | 结构含义 |
|---|---|---|
| `GATE` | `G1VOL` / `G2VR` / `X1XINT` | `trade_when` 门控，改的是**持仓时点**（方言 C/H） |
| `SPRD` | `S1MSPB` / `S2CFPS` / `S3REVCF` | 两个口径相减，消共同因子（方言 D） |
| `ACC` | `A1ACC` / `A2ACCREV` | 二阶差分，看「变化的变化」（方言 G） |
| `BUCK` | `B1BUCK` | 换分组维度 sector/subindustry（方言 F） |
| `RES` | `R1RES` | 跨数据集残差：分析师修正 − 市净率（方言 A） |
| `TSDR` | `T1TSDR` | 时序自残差，手写 `delta/(std+0.001)`（方言 B） |
| `K` | `K1VALID` | `ts_corr` 信号-收益耦合（方言 K） |
| `MIX` | `M1REV` / `M2MUL` / `M3RATIO` | 均值回归残差 / 乘法交互 / 比值（方言 D/H） |

wrapper 层：`W0` 恒等、`WA` `ts_zscore(·,250)`、`WB` `group_zscore(·,industry)`、
`WC` `trade_when(ts_delta(volume,5)>0,·,-1)`。

### 3. 三道零额度闸门读数

| 闸门 | 读数 | 判定 |
|---|---|---|
| 展开规模 | **3072** 条（原始 4096，复杂度拦截 1024） | ✅ ≥3000 |
| 方言熵 | **4.66 bit** | ✅ ≥2.0 |
| 平均两两相似度 | **0.50**（P90 0.82） | ✅ ≤0.75 |
| 最大族占比 | **8%** | ✅ ≤40% |
| novelty（vs 历史） | 单条中位 0.67 | ✅ ≥0.35 |
| 换皮组占比 | **100%**（160 组 / 3072） | ❌ >30% |

**换皮 100% 的口径真相**（比 `free_d1211` 的 93% 更极端，原因值得记下来）：
`novelty_audit` 的「换皮组」按**结构指纹**聚类，而**窗口轴（W 8 档）不改变指纹** ——
所以同一骨架的 8 个窗口天然落进同一组。这不代表"整批是一个 alpha"：
批内方言熵 4.66 bit、两两相似度 0.50 说明结构面是散的。
**结论：声明④（3000+ 铺量）与声明⑤（换皮 ≤30%）在"必须有窗口轴"时结构性互斥**，
与 `free_d1211` 记录的是同一个冲突。取舍同前：**先保额度，簇内只取 F 最高的一条进提交队列**。

### 4. 跑它的命令

```bash
uv run --with requests --with numpy python3 scripts/sim_drain.py \
  --plan plans/amr_bridge_dialects_d1212.plan.json --workdir <dir> \
  --floor 100 --concurrency 8 --round-cap 640 --max-hours 2 --quick \
  --max-complexity 20 --max-same-op 10
```
