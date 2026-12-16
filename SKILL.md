---
name: wq-alpha-research
description: "Use for WorldQuant BRAIN alpha research: confirming the user's active themes and multipliers before mining, designing WQ Alpha expressions, selecting fields/operators, diagnosing simulation and IS check failures, tuning Sharpe/Fitness/Turnover, submitting alphas, and building low-correlation alpha portfolios. Covers the BRAIN HTTP API (auth, multi-simulation, rate limits, recordsets), consultant-tier submission thresholds, theme/multiplier priority, ATOM alpha mining, and the self-evolution loop. Also use for 中文 requests about WorldQuant、BRAIN、WQ Alpha、主题、themes、倍率、multiplier、ATOM alpha、顾问权限、因子表达式、回测、提交、换手、Fitness、Sharpe。"
---

<!-- 路由器：本文件只保留决策所需的常驻规则。细节在 references/，按需读一个文件即可。 -->

# WQ Alpha 研究 Skill

> 结构化 playbook：字段 → 表达式 → 回测 → 检查 → 提交 → 组合。融合 WorldQuant BRAIN 文档知识与 USA TOP3000 实证经验。

---

## ⚠️ 硬性声明 ①：开挖前必须先确认用户的 themes，并按倍率排序

**任何挖掘动作（选字段、套模板、跑仿真）之前，第一步必须是列主题。没有主题清单就不许开工。**

```bash
python scripts/preflight.py --themes        # = brain.active_themes()，不耗仿真额度
```

**为什么这条排在最前面**：主题决定 multiplier，multiplier 直接乘在分数上。同一份工作量放在 ×2.0
的主题里价值是 ×1.0 的两倍；而**主题外跑出来的 alpha 一律拿不到 multiplier**
（判定书原话 `Theme EUR/D1 TOPCS1600 Theme does not match with multiplier of 2`）。
2026-11-15 的教训是硬代价：连续三天全在 GLB/D1 Power Pool（×1.0，且额外三道子区闸门）上
挖了 20+ 条仿真，而账户里 5 个主题中 4 个是 EUR、最值钱的 ×2.0 也是 EUR——方向整个选错。

**开工三步（缺一步就停下问用户）**：

1. **列主题** → 记下每个主题的 `name / multiplier / scope(region·delay·universe) / result`。
2. **排序选战场** → 按「倍率 × 可达性」排，不是只按倍率。可达性由 §8.5.2 的门槛结构决定：
   子区检查只存在于 GLB，EUR 只查 S / 2Y / SubU / Ladder。
3. **确认作用域一致** → 之后所有 `recommend_fields.py` / `simulate_batch.py` / 提交都必须落在
   选定主题的 `region × delay × universe` 上。**换 region/universe 前先回到第 1 步重列主题。**

**主题清单为空、或有多个同倍率主题无法区分、或用户明确说要某个主题之外的区域时，
先问用户，不要自己假设。** 用户的口径永远优先于本 skill 的排序建议。

完整 SOP（含 2026-11-16 实测的 5 主题快照、门槛结构对照、ATOM 骨架选择）见 **§8.5**。

---

## ⚠️ 硬性声明 ②：构造 alpha 前必须运行 recommend_fields.py（在主题作用域内）

**任何 alpha 表达式的构造，第一步必须是运行 `recommend_fields.py` 获取低拥挤字段池。**
**调用时必须带上第 ① 步确认的主题 scope（region / universe / delay），不允许用默认值蒙。**

```bash
python scripts/recommend_fields.py --theme        # 自动跟随第 ① 步里倍率最高的主题作用域
# 或显式指定（必须与主题 scope 一致）：
python scripts/recommend_fields.py --region <region> --universe <universe>
```

**原因**：直接使用常见高 alphaCount 字段（如 `operating_income/equity`、`est_eps`、`implied_volatility_*`）会导致 alpha 反复卡在 PROD_CORRELATION < 0.7 的闸门，浪费仿真额度。从低拥挤字段池中选择信号字段是从源头降低撞墙概率的唯一有效手段。

**规则**：
1. 信号字段必须从 `recommend_fields.py` 输出中选取
2. 每个信号字段必须能写出一句话经济学解释（`simulate_batch.py --field-rationale` 强制校验）
3. 仿真前 `simulate_batch.py` 会自动检查字段拥挤度，高 alphaCount 字段会被拒绝
4. 模板 A–G 中的示例字段仅演示语法，**直接使用会撞 PROD_CORRELATION**
5. **禁止把 `alphaCount == 0` 当成筛选门槛。** 零拥挤只是「仿真不计入每日 5000 次额度」的
   省钱手段，**不是信号质量判据，也不是 alpha 来源**。把池子限死在零字段上会砍掉一个数量级的
   候选（EUR/TOPCS1600 零字段 773 个，放宽到 `≤80` 后仅分析师估计值一类就从十几个扩到 62 个），
   而且已验证的唯一 Sharpe 引擎用掉之后本身就变成非零字段。
   **唯一硬阻断是 `alphaCount > 5000`**；0–500 属于正常可用区间，100–500 尤其不要跳过。
   额度充裕（≥3000）时不做任何零字段过滤；只有额度接近耗尽时才把零字段作为**优先级**（而非门槛）使用。

详见 §4.2「低拥挤字段优先策略」与 `references/templates-core.md` §4.2.1。

---

## ⚠️ 硬性声明 ③：提交需要显式授权，且每天最多 1 条

**未经用户在本轮对话中明确下达"提交"指令，禁止调用 `POST /alphas/{id}/submit`。**
"混出候选""跑仿真""看看能不能过线"都不构成提交授权；也**禁止用提交去探测 `PROD_CORRELATION`**（即便 403 不消耗配额）。

**每日提交配额：硬上限 1 条/天，无任何自动例外。**

1. 每个 BRAIN 自然日（API 返回的 `dateSubmitted` 字段为 **EST / UTC-5**，`-05:00` 后缀）**最多提交 1 条 alpha**。
   - **BRAIN 日界 = EST 00:00 = 北京时间 13:00 重置**。北京时间 00:00–12:59 提交的 alpha，BRAIN 都算前一天。
   - **计数必须直接解析 `dateSubmitted` 的日期字符串**（即 EST 日期部分），禁止用本地时区 / `Asia/Shanghai` 做换算。
2. **没有"候选多就可以多提交"的例外**（2026-12-09 教训：把"候选池 ≥10 条"当自动解锁条件，导致同日提交 2 条）。
   一天只有 1 个名额，**候选再多也只是在同一天里挑一条最好的**；下一条必须等下一个 BRAIN 日。
   任何超出 1 条/天的动作，必须由**用户在当轮对话里显式说"今天再提交一条"**，
   并在命令里显式加 `--force-daily-limit`（脚本默认拒绝）。
3. **计数口径**：提交前先按 `dateSubmitted` 的 EST 日期部分统计"今日已提交条数"，满额即停，不得跨日预支。
4. **交互要求**：每次提交前把**质量排序表**（`pick_best.py` 输出：QF / F / S / TO / Margin / DD / 倍率 / 是否入池）
   与"今日剩余额度"报给用户确认，并说明**为什么第一条是最优**；提交后回报判定结果。
   只报一条候选、不报它排第几 = 无法证明这是当期最优（硬性声明 ⑦）。
5. **机器闸门（不可绕过）**：`scripts/submit_alpha.py` 在发出任何提交请求前先跑 `today_submissions()`，
   满额直接 `sys.exit(3)`；读不到今日提交数时 `sys.exit(2)` 保守中止。
   **禁止绕过该脚本直接 `POST /alphas/{id}/submit`**，也禁止为"省事"临时改写闸门。

违反此条 = 越权操作，必须先回滚认知（说明已提交了什么）再继续。

---

## ⚠️ 硬性声明 ④：每天 5000 次仿真额度，跑满才算收工（2026-12-09 升级为可执行 Loop）

**提交额度是稀缺的（1 条/天），仿真额度是廉价且每日清零的（5000 条/天）。两者必须分开对待。**

**从 2026-12-09 起，"跑满"不靠自觉，靠 `scripts/sim_drain.py` 这个循环。**
默认工作方式（无需用户再提醒）：

1. **每次挖掘会话的第一动作是「排空」，不是"写几条表达式跑跑看"。**
   一次性把 plan 铺足够大（几份 plan 也行），然后交给排空器：
   ```bash
   python scripts/sim_drain.py --plan <plan.json> --floor 100 \
       --concurrency 8 --round-cap 700 --quick --workdir <本次工作目录>
   ```
   它会**自己一轮接一轮地跑**：选没跑过的变体 → 调 simulate_batch → 读回真实 remaining
   → 不够就继续，直到 `remaining ≤ --floor`、池子跑空、或到 `--max-hours`。
   人不需要守着，也不需要每轮手敲命令。
2. **会话结束前必须交一张利用率账**：`python scripts/sim_drain.py --status`。
   当日利用率 < 90% = 没干完 —— 要么继续跑，要么明确写出为什么跑不动
   （池子跑空 / 撞 30 次每分钟请求闸门 / 平台限速），不许含糊收工。
3. **不许"跑一轮 300 条就收工"**。一轮只是 1/6 天。目标是把手里的 remaining 打到 ≤100。
4. **报告口径**：500 条结果只报「过闸门的」+「按 Fitness 排序前 10」，不要把原始指标全表贴给用户。
5. **提交与仿真彻底解耦**：排空器**没有** `--submit`。提交仍然每天 1 条，必须过
   `scripts/submit_alpha.py` 闸门（声明 ③ 不变）。

**为什么这条要单独立法**：2026-12 之前的实际利用率不到 20%（每轮 300–600 条、
手工管批次、跑完一轮就以为收工了）。额度不累积、不结转，**留着就是纯损失**；
而"怕烧额度所以少跑"是彻头彻尾的误解 —— 真正的风险是撞 `PROD_CORRELATION`，
那要用 `GET /alphas/{id}/correlations/prod` 预筛，不是靠少跑。

**零字段免额度是「加速器」，不是「搜索空间本身」**：只跑零字段确实能在额度不变的前提下无限铺量，
但那等于把探索范围压缩到「最新上架的少数数据集」。正确用法是**两者并行**：
- 先用零字段池打底铺量（免费，随便试）；
- 一旦零字段池的边际收益掉下来（例如连续两轮最高 Sharpe 都不到门槛的 60%），
  **立刻切到 `alphaCount ≤ 500` 的常规池**吃额度，而且要吃满。
- 判断标准是「上轮最好结果 / 门槛」，不是「额度还剩多少」。

完整吞吐算术、日程模板、分诊口径见 **§8.6**。

---

## ⚠️ 硬性声明 ⑤：铺量前必须过「原创性审计」，否则 5000 条 = 1 条（2026-12-10 新增）

**额度不缺，缺的是结构上互不相同的候选。** 2026-12-10 复盘：
`amr_m31_retboost` 的 14 个骨架、2772 条变体，**方言熵只有 0.3 bit、平均两两相似度 0.9+**。
它们是同一个 alpha 的 2772 个参数点 —— 跑完 53 条"平台可提交"，去提交时
`PROD_CORRELATION` 0.71–0.81 全拦（limit 0.7）。**能交的那条是掺了 10% PV 反转腿的，
不是这 2772 条里的任何一条。**

所以从今天起，**写 plan 之后、开跑之前**，两个零额度检查必须做：

```bash
# ① 结构多样性（族占比 / 方言熵 / 两两相似度）
python scripts/gen_matrix.py --plan p.json --budget 1200 --dry-run --diversity-report \
    --max-complexity 14 --max-same-op 4

# ② 原创性（vs 跑过的所有表达式）
python scripts/novelty_audit.py --variants v.json --min-novelty 0.35 \
    --write-filtered v.novel.json --drop-reskin
```

硬门槛（**全绿才允许开跑**）：

| 指标 | 门槛 | 不达标说明 |
|---|---|---|
| 方言熵 | ≥ 2.0 bit | 整批是同一方言换参数 |
| 平均两两相似度 | ≤ 0.75 | 会成批撞 `SELF_CORRELATION` |
| 最大族占比 | ≤ 40% | 抽样滑回单一骨架 |
| novelty（vs 历史） | ≥ 0.35 | 在重复跑过的东西 |
| 换皮组占比 | ≤ 30% | 权重/窗口轴开太多，结构没变 |

**不达标的唯一正确修法**：加 `wrappers`（后置变换）、换**方言**（`references/idioms.md` 的 A–L）、
加 `families`。**不是加窗口、不是调权重、不是换 decay** —— 那三样都不改变结构指纹。

---

## ⚠️ 硬性声明 ⑥：算子预算 —— 最小充分，不是越少越好（2026-12-11 新增）

**写表达式时默认要"能省一个就省一个"，但省到装不下经济结构就开始亏。** 全账户 1000 条实测：

| 本地 `stage_check` 算子数 | 对应平台 `operatorCount` | 实测过 IS 门槛率 | 判定 |
|---|---|---|---|
| ≤ 8 | ≤ 15 | **6~9%** | 太瘦，装不下结构（裸 `rank(单字段)` 只有 6%） |
| 9–13 | 16~25 | 10~20% | 可用，通常缺一条正交腿 |
| **16–20** | **29~34** | **69%** | **黄金区间**（7 腿紧凑复合的天然大小） |
| 21–22 | 36~51 | —— | 顶格：只允许**已验证过的族**进入（QPObY3NW = 22/36 就在这） |
| ≥ 23 | 45+ | 6% | **禁止**：TO 会翻倍，F 直接崩 |
| 平台 > 64 | —— | —— | 平台直接 ERROR `exceeds limit of 64` |

### 口径：以本地 `stage_check` 自查，跑完再用平台数校准

- **本地口径** = `stage_check.py` 数的「阶内算子」（`rank`/`ts_*`/`group_*`/`trade_when`），
  **不数算术符与字面量**，所以永远小于平台数。
- 平台口径 `regular.operatorCount` 可从 `GET /alphas` 列表直接读（**零成本**，不用逐条 GET），
  实测对应关系：本地 13→平台 24、19→31.5、20→32、21–22→36~51。
  ⇒ **写表达式时按本地 ≤ 20 自查即可**，对应平台 31–34，正好落在过线率 69% 的箱里。

### 三条执行规则

1. **加法之前先减法。** 任何候选在加腿/加整形之前，先问「删掉哪个算子读数不变」。
   删完重跑 1 次 FULL，**ΔS ≤ 0.02 且 ΔF ≤ 0.02 且 TO 不升 ⇒ 采用短版**（1 次额度换永久更短的结构）。
2. **同读数取最短。** 两个候选 S/F 打平（差 < 0.05）时，**永远选算子少的**：
   它 TO 更低（F 分母受益）、`SELF_CORRELATION` 更低、后续迭代空间更大。
3. **Eff 闸门**：`Eff = (F/S)² = Ret / max(TO, 0.125)`。**Eff < 0.45 直接弃** ——
   这类候选是靠堆算子把换手堆上去的，不是靠信号。分箱实测 Eff 中位（平台口径）：
   `平台 11–15 → 0.57 / 21–25 → 0.66 / 31–40 → 0.61 / 41+ → 0.36`。

### 减法清单（按性价比排序，都是"免费省 op"）

| 可删的结构 | 原因 |
|---|---|
| `rank(rank(x))` 的外层 `rank` | rank 单调，双层只改分布不改排序（**除非**后面要 `signed_power` 整形） |
| `signed_power(rank(x), 1)` | p=1 等价于 `rank(x)`，纯浪费 1 op |
| 等权腿上的 `0.33*` / `0.5*` / `0.25*` 权重 | `rank(Σ rank(x_i))` 已隐含等权，权重只在**不等权**时有信息 |
| `group_rank(x, subindustry)` 外面再套 `rank` | `group_rank` 出口已是 [0,1] 均匀分位 |
| `*1` / `+0` / `-1 * ts_backfill(-1*x)` 的双重取负 | 直接消掉 |
| `trade_when(cond, <同一主体>, <同一主体>)` 写两遍 | 主体重复直接触发 64 op 上限（实测 143 op），门控只能单遍 |

**不要为了省 op 牺牲的东西**：每腿的 `ts_backfill`（缺它是 NaN 爆炸的根源）、
`trade_when` 门控（省掉会让风险暴露回来）、以及 `signed_power` 的外层整形（p≥2 是降相关主力，§14）。

> ⚠️ **别和 §13 的"一阶算子 ≤ 3"混淆**：那条约束的是**层内 `ts_*` 的种类数**（避免阶内堆砌），
> 本条约束的是**全表达式总算子数**。两者同时成立：一阶 `ts_*` 种类 ≤ 3，总数 ≤ 22（本地口径）。

完整普查数据（分箱 / 换算 / 41+ 崩塌真因）见 `references/op_budget_2026-12-11.md`，结论：经验 181。

---

## ⚠️ 硬性声明 ⑦：提交必须交「当期质量最高的一条」（2026-12-13 新增）

**提交额度是 1 条/天，所以真正的问题从来不是「手上这条能不能交」，而是「池里哪一条最值这一刀」。**
**质量优先于数量：宁可空一天，也不要用稀缺额度交一条平庸的 alpha。**

### 7.1 入池资格（硬门槛，任一不满足即淘汰，不许「先交上去看」）

| 项 | 门槛 | 说明 |
|---|---|---|
| Fitness | **≥ 2.0** | 平台线 1.0 只是「允许交」，低质量会拉低 Value Factor |
| Margin | **≥ 10‱**（0.001） | 收益盖不住手续费 |
| Drawdown | **≤ Returns** | `DD > Ret` 的形态本身就是负贡献 |
| IS checks | **零 FAIL**（ladder 类 `WARNING` 且 `value < limit` 同样算 FAIL） | |
| 字段年龄 | 最年轻字段 **≥ 500 天**（选字段时的保守先验） | ⚠️ **不是提交必拒条件**：`dateCreated` 是代理值，410–420 天字段实测可 ACTIVE（原则 226）。低于 500 天只会降低优先级，**不要据此直接判候选死刑**；候选稀缺时逐条真提交试（拒交不耗当日额度） |
| 主题 | **至少命中一个 PASS 主题**（拿得到 multiplier）。同一 alpha 上那些作用域不符的 `WARNING`/`PENDING` 主题条不影响判定——AMR 账户每个 alpha 都会带一条 ASI Power Pool 的 WARNING |

### 7.2 排序：唯一允许的选优方式

**质量分 `QF = Fitness × Σ主题倍率`** —— 倍率直接放大该 alpha 对组合的贡献，而且**带时限**，所以必须进分子。

排序键，**严格按顺序逐级比较，不得跳级**：

1. `QF` 降序
2. `Fitness` 降序（同 QF 时选裸质量高者：倍率会到期，F 不会）
3. `Margin` 降序
4. `DD / Returns` 升序
5. 算子数升序（同读数取短，接硬性声明 ⑥）

**提交的必须是排序第一。** 若因 `PROD_CORRELATION` 顺延到第二/第三，必须把「顺延了几位 + 各条 PROD 实测值」写进提交记录。

**禁止用下列任一理由选条**：先跑出来的、PROD 最低的、表达式最短的、字段最新的、上一轮最熟悉的那条。

### 7.3 PROD 是资格，不是指标

`PROD_CORRELATION` 只决定「能不能交」，**不参与质量排序**。顺序永远是：

```
按 QF 排序 → 取前 N（默认 5）→ 逐条读 GET /alphas/{id}/correlations/prod
            → 取「排序最靠前 且 PROD < 0.7」的那条
```

**严禁为了让 PROD 好看而交一条 QF 明显更低的 alpha** —— 那是拿稀缺额度换一次不撞线，不是换质量。

### 7.4 没有合格候选 ⇒ 当天不交

池里没有任何一条同时满足 7.1 全部门槛 **且** PROD < 0.7 时，**当天不提交**，继续挖。
额度不累积，但「交了一条平庸的」代价是长期的（拉低 Value Factor，并与后续候选互相占位）。

**唯一例外**：用户当轮显式要求「今天就交一条」⇒ 走 7.5 的降级顺序，并在 ledger 记明打的是哪一级、为什么。

### 7.5 候选断供时的降级顺序（2026-12-13 新增，§29 实战沉淀）

7.4 的唯一例外是**用户当轮显式要求「今天就交一条」**。此时按顺序找，前一级找到就停，**不许跳级**：

1. `F≥2.0` + `PROD<0.7` + 7.1 全绿 —— 正常提交。
2. 同上但 `PROD` 落在 0.68–0.70 —— **必须读真值**（`GET /alphas/{id}/correlations/prod`），
   不许用本地值拍板。AMR 的真值 ≈ 本地（§8.5.4），EUR 要 +0.086。
3. 以上都没有 ⇒ 在 `PROD<0.7` 且 7.1 其余全绿的条目里取 **F 最高**者，
   用 `submit_one.py --no-quality` 提交，并在 ledger 记明降级理由（写明这是折中，不是新标准）。

**降级前必须先排掉的两类假候选**（2026-12-13 各踩一次）：

- **字段年龄陷阱**：`pick_best.py` 的 `--skip-duration` 不能省。r26 三条
  `F≥2.0 + PROD PASS` 曾因「最年轻字段 407 天 < 500 天」被本地判死——
  2025-11 那批新字段（`market_to_sales_ratio_last_quarter`、`global_percentile_rank_score`、
  `cashflow_factor_score_change_1q`、`accrual_factor_score_current`）要到 2027-03 才满 500 天。
  ⚠️ **但该判断是本地保守先验，不是平台实测**：2026-12-16 同批 410 天字段
  （`market_to_sales_ratio_current`、`market_to_book_ratio_prev_year`）真提交成功 ACTIVE（原则 226）。
  ⇒ 这里只降优先级、**不删候选**；本地判 0 时保留这批做真提交试，别再提前报「无候选」。
- **家族自占位**：账户在 AMR 已有 12 条 ACTIVE，任何「某条 ACTIVE 的变体」本地相关都 0.83–1.00
  （`Wj3V3pwx` 族改压缩后 0.965–1.000）。⇒ 造候选前先把全部 ACTIVE 的族列出来
  （`GET /users/self/alphas?status=ACTIVE` 看 `regular.code`），**新结构必须与全部 ACTIVE 都不同族**。

### 7.6 机器闸门

```bash
python scripts/pick_best.py <alpha_id...>                    # 排序 + 推荐 + 顺延建议
python scripts/pick_best.py --from-json r22.results.json     # 从批次结果里直接排序
```

- `pick_best.py` 输出**入池资格 / QF 排序表 / 推荐提交对象 / 若第一条 PROD 不过时的顺延顺序**，
  它是 §8.2 的唯一执行入口。
- `submit_one.py` 内置 `F≥2.0 / Margin≥10‱ / DD≤Ret` 质量闸门。`--no-quality` 仅当
  **该族 F 结构性到不了 2.0**（例如 `TO<5%` ⇒ `F≈S×0.94`）**且用户当轮显式同意**时才可用；
  用后必须在 ledger 记下「为何允许低于质量线」。

违背本条 = 用 1/1 的额度换了一条本可以更好的 alpha，属可避免的损失。

---

## 0. 路由表（先看这里）

| 你要做什么 | 去哪 |
|---|---|
| **开工第一步：确认主题与倍率** | `python scripts/preflight.py --themes` → 本文件 §8.5 |
| **把 5000 次/天的额度跑满（默认动作）** | `python scripts/sim_drain.py --plan plan.json --floor 100 --concurrency 8 --quick` → 本文件 §8.6 |
| **看今天到底跑了多少 / 交利用率账** | `python scripts/sim_drain.py --status` → 本文件 §8.6.1 |
| **写 plan（唯一的人工环节）** | `python scripts/gen_matrix.py --plan plan.json --dry-run` 先看展开规模 → 本文件 §8.6.4 |
| **⚠️ 铺量前必做：原创性审计（零额度）** | `gen_matrix ... --diversity-report` + `novelty_audit.py --min-novelty 0.35` → 声明 ⑤ / §14 |
| **想不出新结构了 / 全批都在换皮** | `references/idioms.md`（12 个结构方言 A–L）+ `scripts/expr_structure.py` 看指纹 → §14 |
| **不确定某个算子能不能用** | `python scripts/op_probe.py --region AMR --universe TOP600 --idioms E,J,K`（缓存到 `references/op_availability.json`） |
| **⚠️ 铺量前必做：判断原子腿有没有信号** | `python scripts/recon_legs.py --plan plan.json --out recon/`（48 条/8 腿，占额度 1%）→ 经验 121 |
| **手上已有一条 IS 全绿候选，要走完落地** | 经验 149（抄死模板 → FULL 24~48 条 → `submit_try.py`）；**别用 QUICK 判过线**（经验 147），先看 `DD/Ret < 1`（经验 148）|
| **要给明天那条提交备候选（结构岔开以躲 `SELF_CORRELATION`）** | 经验 150（权重档安全）、**153/154（首选 `signed_power(rank(inner),p)` 外层权重整形，p 2→4 同时降相关/降DD/升F）**；动 PV 窗口 → ladder 整族 FAIL，`group_rank(subindustry)` 当外层 → S 砍半 |
| **⚠️ run_many 批量跑完要归因结果** | 经验 153 踩坑#1：**别用 `zip(cands,results)`**（并发乱序，实测 18/19 错配），必须用 `alpha_id` 回查 `regular.code`；模板见 `tmp/d1210b/full_spow.py` |
| **一次铺出几百条变体** | `python scripts/gen_matrix.py --plan plan.json --budget 0 --out v.json` → 本文件 §8.6.4 |
| **批量跑仿真（并发 + 额度预算 + 增量落盘）** | `python scripts/simulate_batch.py --file v.json --concurrency 8 --target 700 --jsonl run.jsonl` |
| **在主题内挖 ATOM / 选骨架 / 压相关** | 本文件 §8.5 |
| **判一条表达式的阶数、查跨阶污染** | `python scripts/stage_check.py "<expr>"` → 本文件 §13 |
| **⚠️ 写/改表达式时必看：算子数超没超预算** | `stage_check.py` 会打印「算子=N（≈平台 31~34）」；目标本地 16–20、硬顶 22 → **硬性声明 ⑥** |
| **开跑前先看账户里还有多少现成全绿没交（零额度）** | `python scripts/inventory.py --full-green` → 经验 182 |
| **⚠️ 一轮跑完要报「现在能交几条」，不是「跑了多少条」** | `python scripts/stock_take.py --results-dir <批次> --pnl-cache <缓存>`（账面分层 + 相关矩阵 + 占位去重）→ §8.3.1 / 原则 75 |
| **该不该上三阶 / 该删哪一层** | 本文件 §13.4 |
| 查「这个族/字段试过没」 | `python scripts/redflag.py <关键词>`（账本 `references/ledger.md`） |
| 找社区模板 / 论坛方法 | `python scripts/kb.py search <关键词>` / `kb.py templates`（中文走子串、英文走 FTS；空格分隔即 AND，多写几个词能显著提准） |
| 扫新族、单腿排序、混腿 SOP | 本文件 §8.4 |
| 某条 IS 检查 FAIL 不懂含义 | `references/checks.md` |
| 写 API 调用 / 分页 / 轮询 | `references/api.md` |
| 套模板、要模板全文、一致性门槛代码 | `references/templates-core.md` |
| **⚠️ 提交时「该交哪一条」——必须质量择优** | `python scripts/pick_best.py <id...>` → **硬性声明 ⑦** + §8.2 |
| 提交前逐项自检 | 本文件 §9 |
| 历史实证与推理过程 | `references/empirical-log.md`（叙述；结论查 ledger） |

## 1. 快速决策树

```
开始
  └── Step 0: 【强制】列主题，按「倍率 × 可达性」选战场
              python scripts/preflight.py --themes
              └── 无主题 / 多主题难分 / 用户指定区外 → 停下来问用户
              └── 记下所选主题的 region × delay × universe（后续全部落在它上面）
  └── Step 0.1: 在主题作用域内运行 recommend_fields.py 获取低拥挤字段池
              python scripts/recommend_fields.py --region <主题region> --universe <主题universe>
              └── 从输出中按经济学维度选择信号字段
  ├── 拉取所有 alpha 列表 ──→ 只看 ACTIVE；算 **日收益** 相关，>0.7 则修改或放弃
  │                          （EUR 安全线：本地 max corr ≤ 0.61，平台 ≈ 本地 + 0.086，见 §8.5.4）
  ├── 设计新因子
  │    ├── **Step 0.5: 先查结论账本** ──→ python scripts/redflag.py <字段或 dataset>
  │    │                                命中 CLOSED/BLOCKED（退出码 1）→ 换族，别重烧
  │    ├── 字段已验证？ ──否──→ 查第 2 节（本地字段文件搜索 / 模拟 rank(field)）
  │    └── 是 ──→ 若套模板，先过 4.1.1 数据集一致性门槛
  │               （模板信号字段与用户字段同一 dataset，否则混信号 → 停止执行）
  │         ├── **Step 0.6: 定层次** ──→ 这条 alpha 要走到几阶？（§13.2）
  │         │                            零阶裸字段有没有 PnL 形状？没形状就别急着上 ts_*
  │         │                            `python scripts/stage_check.py "<expr>"` 查污染/复杂度
  │         ├── ATOM 单腿骨架 ──→ 先判换手：TO < 8% 说明骨架死了，换 `ts_delta`（§8.5.3）
  │         ├── 基本面 ──→ group_rank + ts_rank, SUBINDUSTRY, decay=0
  │         ├── 分析师 ──→ group_rank + ts_rank, INDUSTRY/SUBINDUSTRY, decay=0–4
  │         ├── 技术 ────→ 高 decay(10–30) 或混合基本面降低换手
  │         └── 情绪 ────→ nanHandling=ON, 小窗口谨慎
  ├── Step 1: 【铺量】写 plan → 一次展开几千条变体（零额度，§8.6.4）
  │         python scripts/gen_matrix.py --plan plan.json --budget 0 --dry-run   # 先看规模
  │         python scripts/gen_matrix.py --plan plan.json --budget 0 --out v.json
  ├── Step 2: 【排空】一条命令跑到底，直到 remaining ≤ floor（§8.6.0）
  │         python scripts/sim_drain.py --plan plan.json --floor 100 \
  │             --concurrency 8 --round-cap 700 --quick --max-hours 6 --workdir .
  │         ⚠️ 跑一轮就收工 = 没干完；结束前必须 `sim_drain.py --status` 交利用率账
  ├── Step 3: 【分诊】只看 SubU 比值 ≥0.532 / Fitness / TO，其余不看（§8.6.6）
  ├── 提交被拒 ──→ 看判定书
  │    ├── PROD_CORRELATION FAIL ──→ **换族混腿**（§8.4：扫全字段 → 单腿 FULL 排序
  │    │                               → 正交族权重 25%→35% sweep → 双筛 → 依次提交）
  │    │                              ⚠️ 改窗口/decay/同族字段名对 prod corr 无效
  │    ├── IS_LADDER_SHARPE FAIL ──→ 增大 decay（GBR 实测 d0/d3 FAIL、d5 PASS）
  │    └── SELF_CORRELATION FAIL ──→ 与已有 ACTIVE 的信号级重叠，换数据族
  └── 提交后 ──→ 验证 status == ACTIVE（要等 40–80 次 POST，§7.7.2 坑五）
```

**提交前必过 `preflight.py`（§9.1）——指标全绿不等于能提交。** 一次被拒的代价是
一次提交额度，而拒因（`IS_LADDER_SHARPE` 的 WARNING→FAIL、`PROD_CORRELATION` 只在提交时回算）
在仿真结果里看不出来。

**如果这条 alpha 的信号族已经在 §9.1 的"饱和族"名单里，别裸提交**——直接按 §8.4 混
≥35% 正交族再跑，能省掉 2–3 次提交配额。

---

## 2. 字段速查（本地数据集）

本 SKILL 已内置 USA TOP3000 delay=1 的完整字段列表（共 4367 个），无需每次从网页/ API 拉取：

- `references/fields_usa_top3000_delay1.json`：完整字段元数据数组
- `references/fields_index.json`：多区域快照索引
- `references/wq_usa_top3000_delay1_data_fields_summary.json`：分类统计与示例字段

> **首选方式**：直接运行 `recommend_fields.py` 获取按维度分组的低拥挤字段池，无需手动搜索。手动搜索仅用于补充验证。

字段分布：

| 类别 | 数量 | 说明 |
|------|------|------|
| fundamental | 1652 | 财务报表、附注科目 |
| analyst | 1324 | 分析师预期、一致预期 |
| news | 996 | 新闻、财报事件 |
| pv | 195 | 价量、ADV、VWAP 等 |
| option | 138 | 期权隐含波动、Put/Call 等 |
| model | 40 | 模型因子 |
| socialmedia | 22 | 社交媒体情绪 |
| univ1 | 6 | Universe 相关 |

### 2.1 本地搜索字段

```python
import json
from pathlib import Path

# 假设在 skill 目录下运行；如在其他位置，改为实际路径
skill_dir = Path(".")
field_dir = skill_dir / "references"
data = json.loads((field_dir / "fields_usa_top3000_delay1.json").read_text(encoding="utf-8"))

keyword = "operating_income"
matches = [
    f for f in data
    if keyword.lower() in f["id"].lower()
    or (f.get("description") and keyword.lower() in f["description"].lower())
]

for f in matches[:10]:
    print(f"{f['id']} | {f.get('category',{}).get('name')} | {f.get('dataset',{}).get('name')} | coverage={f.get('coverage')} | alphaCount={f.get('alphaCount')}")
```

### 2.2 按类别筛选

> **默认按 alphaCount 升序排列**，优先查看低拥挤字段。

```python
category = "pv"  # 或 fundamental / analyst / news / option / model / socialmedia
fields = [f for f in data if f.get("category", {}).get("id") == category]
print(f"{category}: {len(fields)} fields")
# 按 alphaCount 升序（低拥挤优先）
for f in sorted(fields, key=lambda x: x.get("alphaCount", 0))[:10]:
    print(f"  {f['id']} | alphaCount={f.get('alphaCount')} | coverage={f.get('coverage')}")
```

### 2.3 字段验证

拿到候选字段后，**先用简单表达式模拟验证**字段是否真的可用：

```python
payload = {
    "type": "REGULAR",
    "settings": {
        "instrumentType": "EQUITY", "region": "USA", "universe": "TOP3000",
        "delay": 1, "decay": 0, "neutralization": "MARKET",
        "truncation": 0.08, "pasteurization": "ON", "unitHandling": "VERIFY",
        "nanHandling": "ON", "language": "FASTEXPR", "visualization": False,
    },
    "regular": "rank(my_candidate_field)",
}
resp = session.post("https://api.worldquantbrain.com/simulations", json=payload)
# 201 表示字段可用；非 201 通常表示字段不存在或参数不匹配
```

### 2.4 何时需要重新拉取

本地字段集已覆盖 USA TOP3000 delay=1。以下情况才需要重新从 BRAIN 拉取：

- 换 Region（如 CHN、EUR）
- 换 Universe（如 TOP500、TOP1000）
- 换 Delay（如 0）
- BRAIN 平台字段列表明显更新（可对比 `dateCreated` 与本地）

---

## 3. 运算符速查表

| 类型 | 算子 | 作用 |
|------|------|------|
| 截面 | `rank(x)`, `zscore(x)`, `normalize(x)`, `scale(x)`, `winsorize(x, std=4)` | 每天对所有股票标准化 |
| 时序 | `ts_mean`, `ts_std_dev`, `ts_delta`, `ts_rank`, `ts_corr`, `ts_decay_linear`, `ts_backfill`, `ts_zscore` | 单只股票历史窗口计算 |
| 分组 | `group_rank(x, group)`, `group_neutralize(x, group)`, `group_zscore(x, group)`, `group_backfill(x, group, N)` | 组内中性化 |
| 条件 | `if_else(cond, a, b)`, `trade_when(x, cond, delay)` | 条件暴露 |
| 向量 | `vec_avg(a, b, c)`, `vec_sum(a, b, c)` | 多字段逐元素平均/求和 |

**黄金组合**：`group_rank(ts_rank(signal, N), subindustry)`

> **VECTOR / event 字段（如 EUR 的 `nws20`、`analyst9`）必须先 `vec_avg` / `vec_sum` / `vec_count`
> 聚合成标量，才能进入普通算子链。** 任何 `ts_*`（含 `ts_backfill`）直接包原始字段都会报
> `Operator X does not support event inputs`。实测见 empirical-log §16.5。

---

## 4. 因子模板库

> **正文已迁至 [`references/templates-core.md`](references/templates-core.md)**（286 行，按需读）。
> 什么时候读：要套现成模板 / 想复用别人的结构 / 需要 4.1.1 数据集一致性门槛的判定代码 / 查社区模板检索方式。

子节目录：
  - 4.1 高胜率模板
  - 4.1.1 数据集一致性硬门槛（套模板前强制，先于一切构造）
  - 4.1.2 模板库（已标注 dataset）
  - 4.1.3 历史库命中率（2026-10-30 统计，alpha_db.json 127 条，顾问门槛口径）
  - 4.1.4 社区 ATOM 模板的通用化（`compare_op × ts_op × (d1,d2)` 插槽扫描）
  - **4.1.5 骨架对照扫描：`ts_delta` 解开换手死锁（7 骨架实测 + 边界）**
  - 4.2 低拥挤字段优先策略
  - 4.2.1 字段拥挤度分层
  - 4.2.2 三道筛选闸门（`recommend_fields.py` 自动执行）
  - 4.2.3 11 个经济学维度
  - 4.2.4 强制在线模式
  - 4.2.5 仿真前静态检查
  - 4.2.6 快照有效期
  - 4.3 推荐默认设置
  - 4.4 少数股东损益族（`fnd6_miisa`）：可用性与已验证结构（2026-11-05）

## 5. 指标与检查

> **正文已迁至 [`references/checks.md`](references/checks.md)**（450 行，按需读）。
> 什么时候读：某条 IS 检查项报警，需要知道含义与阈值（如 LOW_2Y_SHARPE、IS_LADDER_SHARPE、LOW_ROBUST_UNIVERSE_SHARPE）。

子节目录：
  - 5.1 核心指标
  - Fitness 公式的两个实战推论（2026-10-30 实测校准，重要）
  - 5.1.1 提交阈值：顾问账号 vs 普通账号（易踩坑）
  - 5.1.2 Power Pool Alphas（低 Sharpe 通道，Sharpe ≥ 1.0 即可）
  - 5.1.3 PP 候选的构造准则：(A − B) / mean(A, B) 结构
  - 5.1.4 PP 提交机制实测：`POWER_POOL` tag 怎么打、缺什么会退回常规通道
  - 5.1.5 PP 的真正开关是「活跃 theme 的作用域」——以 `preflight.py --themes` 当前输出为准（2026-11-23 实测为 ASI/D1）
  - 5.2 IS 检查清单（真实 check 名称，2026-09 顾问面板实测）
  - 5.2.1 IS Sharpe Ladder（D1）
  - 5.3 失败统计

## 6. 问题诊断与修复

| 症状 | 可能原因 | 修复 |
|------|----------|------|
| **Fitness < 1.0 且 TO < 12.5%** | 分母被 0.125 地板锁死，降 TO 无效；缺的是 Returns | **第一顺位：把 neutralization 从 SUBINDUSTRY 换成 INDUSTRY**（2026-10-30 同一表达式实测 F 0.95→1.08、Returns 4.47%→5.32%、TO 只从 8.0% 动到 7.4%）。第二顺位提 Sharpe。❌ 不要靠降 decay 提 TO（见 §5.1 推论 2） |
| Sharpe < 1.25 | 信号弱 | 拉长窗口、group_rank、换字段 |
| TO > 50% | 信号变化太快 | decay 10–30、trade_when、混合 |
| **TO 恒定在 150%+ 且平滑无效**（低覆盖率数据集，cov < 0.85） | **换手来自「覆盖空缺」而非信号波动**：NaN 日持仓进出 → 先查：**去掉 `rank` 直接用原始分数看 TO 是否下降**；不降即证实是可得性问题。此时平滑只会杀掉信号，唯一手段是 `ts_backfill`（可能翻转符号）或 `trade_when` 持仓保持（可能变成反向暴露）——两者都会改变经济含义，须各跑 1 条对照确认符号。实测见 ledger §20 |
| DD > 15% | 波动大/杠杆高 | 增大 decay、降 truncation、混合低波信号 |
| CONCENTRATED_WEIGHT FAIL | 稀疏/极值 | rank()、truncation 0.05、ts_backfill |
| Sub-Universe FAIL | 小票依赖 | 避免 `rank(-assets)`，用 group_rank、加流动性过滤 |
| 新闻/事件类信号 TO > 60%（如 Bull Trap：`news_pct_1min` 斜率 × `news_max_up_ret`） | 事件驱动字段日间跳变 + 短窗斜率相乘、无平滑（2026-08 实测：TO=65%、Fitness 0.93 FAIL） | **0.3 新闻 + 0.7 基本面**：`0.3*新闻信号 + 0.7*group_rank(ts_rank(operating_income/equity,126),subindustry)` → TO 65%→26%、Sharpe 1.57→1.73、DD 15.4%→5.9%；新闻部分再包 `ts_decay_linear(信号,5)` → TO 15.3%、Fitness 1.24（INDUSTRY 中性化）。**不要**拉长回归窗口（5→20 伤 Sharpe 至 1.41）或设置层 decay=15（Sharpe 打穿至 1.18）；新闻信号配 SUBINDUSTRY 反而 Fitness FAIL（0.98） |
| simulation_error | 字段不存在/算子参数错误 | 先 rank(field) 验证字段，检查算子参数个数 |
| trade_when 零交易 | 条件过严 | 放宽条件或用 if_else |

---

## 7. BRAIN API 自动化

> **正文已迁至 [`references/api.md`](references/api.md)**（573 行，按需读）。
> 什么时候读：要写 BRAIN API 调用：认证、字段分页、仿真轮询、批量提交、缓存、错误码。

子节目录：
  - 7.0 只保留一套实现：`scripts/wq_api.py`
  - 7.1 认证与权限
  - 7.2 获取已提交 Alpha 并计算相关性（双层护栏）
  - 7.3 仿真提交（settings 权威字段）
  - 7.4 多仿真（MULTI_SIMULATION）
  - 7.5 每日额度与限流
  - 7.6 记录集（recordsets）
  - 7.7 提交与二次确认
  - 7.7.1 相关性数值的两个位置（读错就会以为"平台不暴露"）
  - 7.7.2 提交配额：201 吞提交 vs 403 硬封锁
  - 7.8 重复仿真去重（省额度）
  - 7.9 拉取最新官方文档（保持同步）
  - 7.9.1 搜官方文档 / 找「社区工具」时能到哪、到不了哪（2026-10-31 实测）
  - 7.9.1.1 顾问论坛读取三步法（2026-10-31 打通，务必按此走）
  - 7.9.2 官方 `ace_lib.py` vs 社区 `machine_lib.py`（常被混为一谈）
  - 7.9.3 `cnhkmcp` 的客户端选择（2026-10 核实）
  - 7.10 字段可用性探测（区域 × 宇宙 × 拥挤度）
  - 7.10.1 一次扫清某宇宙的全部字段（换族找腿的第一步）
  - 7.11 常见 API 错误

## 8. 组合构建规则

### 8.1  diversified 组合示例

| 簇 | 代表表达式 |
|----|------------|
| 盈利能力 | `group_rank(ts_rank(operating_income/equity, 126), subindustry)` |
| 分析师 | `group_rank(ts_rank(est_eps/close, 252), subindustry)` |
| FCF | `group_rank(ts_rank(free_cash_flow_reported_value/equity, 126), industry)` |
| 低相关混合 | `0.5*rank(-(close/open-1)) + 0.5*rank(ts_rank(operating_income/equity, 126))` |
| 质量组合 | `0.5*group_rank(ts_rank(oi/equity,126),subindustry) + 0.5*group_rank(ts_rank(est_eps/close,126),industry)` |

### 8.2 提交优先级（质量优先，2026-12-13 重写，取代旧版「候选池 ≥10 可多交」）

**一天只有 1 个名额，问题不是「能不能交」，而是「池里哪一条最值这一刀」。完整规则见硬性声明 ⑦。**

0. **先过配额**：硬上限 **1 条/天**，**没有「候选池够大就多交」的例外**（旧版此处的「≥10 条解锁」已作废，与硬性声明 ③ 冲突；同日多条必须用户当轮显式要求 + `--force-daily-limit`）。
1. **入池资格**（淘汰制，任一不满足即出局）：`F ≥ 2.0`、`Margin ≥ 10‱`、`DD ≤ Ret`、零 FAIL、最年轻字段 ≥ 500 天、至少一个主题 PASS。
2. **排序键**（严格逐级比较）：`QF = F × Σ倍率` ↓ → `F` ↓ → `Margin` ↓ → `DD/Ret` ↑ → 算子数 ↑。
3. **提交对象 = 排序第一**。若第一条 `PROD ≥ 0.7`，按排序顺延，并记录顺延位数与各条 PROD 实测值。
4. **同簇只算 1 条**（不只是 SELF：交掉一条会把整族 PROD 顶过 0.7，见经验 207）：提交前先跑 `stock_take.py` 把账面条数压成占位条数（§8.3.1）——同一赌注换 p / 换中性化 / 换相邻骨架，整簇只算 1 条；交掉一条后，簇内其余 >0.7 的全部作废。
5. **无合格候选 ⇒ 当天不交**（硬性声明 7.4），继续挖而不是降标准交。

**推荐执行顺序**：

```bash
python scripts/pick_best.py <候选 id...>     # 或 --from-json <批次结果>
python scripts/stock_take.py ...             # 确认这族只算 1 条
python scripts/submit_one.py <id> --do-submit   # 过质量闸门 → 过配额 → 提交
```


### 8.3 相关性的真相

对 ACTIVE alpha 的日收益做相关分析，发现：

- **同一信号簇内相关性极高**：
  - 两个 open-close 反转 + OI/Equity 混合（权重不同）日收益相关 **0.84**
  - 两个分析师 EPS 相关 **0.74**
  - 两个杠杆/质量因子（`-equity/assets` vs `liabilities/assets`）相关 **0.84**
- **跨簇也不一定能分散**：基于 `scl12_buzz` 的情绪 alpha 与基于 `est_eps/close` 的分析师 alpha 相关仍达 **0.59–0.67**。
- **累计 PnL 相关性严重失真**： alpha 的累计 PnL 两两相关普遍 **> 0.90**，容易让人误以为所有因子都一样。

**结论**：

- 换窗口、换权重、换 neutralization **不能创造真正的低相关**。
- 真正的低相关来自 **完全不同的数据来源或经济逻辑**（如：宏观事件、期权流、跨境、另类数据）。
- 在常规 USA TOP3000 基本面/价量/分析师池子里，"低相关" 往往是 **0.3–0.6 的日收益相关**，不要追求 0。
- ⚠️ **WQ 的 SELF_CORRELATION 检查用信号级相关（≈0.9+），不是日收益相关**。两个 alpha 若共享同一核心 `group_rank(...)` 信号（如 `0.6*sg + 0.4*OI` 与纯 `sg`），日收益相关可能只有 0.4–0.5，但信号级相关 0.93，提交必 FAIL（"above cutoff of 0.7 and Sharpe not better by 10%"）。**提交前必跑信号成分重叠护栏**（见 7.2/7.5），日收益相关只是 proxy。

---

### 8.3.1 候选**之间**也互相占位：账面条数 ≠ 可交条数（2026-12-12 AMR 实测）

§8.3 讲的是「候选 vs 已交 ACTIVE」，但同样重要的是**候选 vs 候选**：`SELF_CORRELATION = 0.7`
是**逐条占位**的 —— 交掉一条，与它相关 >0.7 的所有同族候选当场作废。所以「我这轮跑了 N 条
零 FAIL」不能直接读成「N 条可交」。

实测（AMR/TOP600/d1，1104 条唯一表达式）：

| 层面 | 条数 |
|---|---|
| 仿真记录 | 1521 |
| 唯一表达式（去重后） | 1104 |
| 零 FAIL（全部 IS 检查 PASS，F≥1.0） | 38 |
| ├ 其中 **QUICK 模式**（平台 `400 Cannot submit QUICK mode alphas`，只能算「值得 FULL 复跑」） | 28 |
| └ 其中 **FULL 模式**（可直接交） | 10 |
| **FULL + 本地 0.614 贪心占位后** | **2** |

⚠️ 少筛掉任何一层都会高估：不剔 QUICK 会数出 3 条（多出来的 `E5NmVp3K` F1.55 是 QUICK）；
不做占位会数出 10 条（p 族 6 条彼此 0.97–0.999，交一条其余全废）。

候选两两日收益差分相关（`A1eLN8WE` 为 p8+SECTOR 版）：

```
A1eLN8WE ↔ 其余 p 族（p6/p8/p10/p12/p14 × w5/w22）  0.82–0.87
p 族内部                                            0.97–0.999
kqv8102k（换骨架 S_INT + p4）↔ p 族                  0.88–0.96
wp3Nb1ml ↔ P0xPg6WE（换价值腿）                      0.921
zqgAr7wX ↔ 58rGjKR5（E_DEC 换结构）                  0.994
```

⇒ **换 p、换中性化、换相邻骨架，产出的都是同一赌注的不同集中度**（这也解释了为什么
「再换一个排列」永远拿不到第二条）。唯一例外是 `A1eLN8WE`：它靠 SECTOR 中性化把与
INDUSTRY 版的相关从 0.96 压到 0.86，是所有 p 族里最独立的一条。

**命令（零仿真额度，读接口只花请求）**：

```bash
# 账面分层：多文件合并 + 表达式去重 + F 分桶（秒级，纯离线）
python scripts/stock_take.py --results-dir .workbuddy/tmp/<批次>

# 加占位层：用已有 PnL 缓存算相关矩阵 + 贪心去重（本地闸门默认 0.614）
python scripts/stock_take.py --results-dir .workbuddy/tmp/<批次> \
    --pnl-cache .workbuddy/tmp/<批次>/pnl_cache.json

# 缓存不全时联网补齐（pnl_series 不耗仿真额度）
python scripts/stock_take.py --results-dir ... --pnl-cache ... --pull --json stock.json
```

输出三件事：分桶表、相关矩阵、**「最多能交 N 条」的贪心组合**（每条标 `撞 <id> <corr>` /
`QUICK 需 FULL 重跑` / `无 PnL`）。缺 PnL 的候选标 `无 PnL`，不静默丢弃 —— 否则会误以为
它们已经评估过；QUICK 候选默认也不进可交集合（`--allow-quick` 仅复盘用）。

**这个矩阵同时是下一轮的地图**：想要第 4 条，必须找与已选 3 条都 <0.61 的**新数据族**，
再换参数只是在同一格子里画圈。

---

### 8.4 换族混腿：把 `PROD_CORRELATION` 从 0.76 打到 0.70 以下

> 2026-11-04，GBR/TOP700 价格反转骨架 `O0ANYnG1`，IS checks 全 PASS 但
> `PROD_CORRELATION 0.7621 / 0.7` 一次提交即 403，**1 次 POST 出结果、配额未消耗**。
> 该族（"GBR 大盘价格反转"）在全局生产池已拥挤，同族短周期反转参考值 **0.9673**。

#### 8.4.1 为什么只有"换族"有效

`PROD_CORRELATION` 是**按信号族（dataset × 经济逻辑）算的**，不是按你的数值相关性算的。
所以：

| 尝试过的动作 | 对 prod corr 的效果 |
|---|---|
| 换 `ts_rank` 窗口（22→126） | 0（只是 Sharpe 的杠杆） |
| 换 decay / neutralization / truncation | ≈ 0 |
| 同族换字段名（52 周高 → MA50 → 200 日均线） | ≈ 0（都是价格反转） |
| **加一条不同 dataset 的腿**（`pattern_scores`） | **唯一有效，且可量化** |

#### 8.4.2 五步 SOP

1. **扫全字段**（§7.10.1）：`type=MATRIX` + `coverage ≥ 0.5` + `alphaCount < 500` + 非同族。
2. **单腿 FULL 实测**（不是 QUICK，GBR 上 QUICK 系统性高 0.45，§5.1.4 ⑧）：
   跨族腿**不要求单腿强**，只要能"加进来不拖后腿"。本次 20 条跨族候选里
   只有 2 条单腿 S > 1.0（`pattern_scores` 的 `breakaway_gap_up_*`，S=1.11 / 1.05），
   其余多在 0.3–0.7，直接当独立 alpha 都是废的——但作为混腿素材完全够用。
3. **权重 sweep**：正交腿从 25% 起，按 5% 递增（25/30/35/40），价格腿按比例压缩。
4. **双筛**：`IS_LADDER_SHARPE` 的 value ≥ limit **且** gate（S>1.58 / F>2.0 / Margin≥10‱ / TO 1–70%）同时 PASS 才进提交池。
5. **按"预期 prod corr 最低"的顺序依次提交**，用 FAIL 数值当前进进度条。

#### 8.4.3 实测权重梯度（同一骨架，只动权重与正交腿窗口）

| Alpha | 表达式构成 | 价格族权重 | 正交腿 `ts_rank` 窗口 | FULL S | IS_LADDER | PROD_CORR |
|---|---|---:|---:|---:|---|---:|
| `O0ANYnG1` | 0.40 ftse + 0.30 52w + 0.30 MA50 | **100%** | — | 1.78 | PASS | **0.7621** |
| `kqNo1nE6` | 4 腿：0.30/0.225/0.225 + 0.25 ps2 | 75% | 126 | 1.78 | PASS 2.12/2.02 | **0.7510** |
| `omELnaov` | 0.40 ftse + 0.30 52w + 0.30 ps1 | 70% | 100 | 1.74 | PASS 1.81/1.75 | **0.7236** |
| `Xg9b7z7a` | 同上 | 70% | 60 | 1.82 | PASS 1.84/1.75 | **0.7232** |
| `JjeN5nrO` | 同上 | 70% | 126 | 1.73 | PASS 1.80/1.75 | **0.7184** |
| `mLomgpd5` | 同上 | 70% | 252 | 1.80 | PASS 2.09/2.02 | **0.7155** |
| `ZYQbbVnj` ✅ | 0.325 ftse + 0.325 52w + **0.35 ps1** | **65%** | 252 | 1.78 | PASS 2.07/2.02 | **PASS（<0.70）** |

读法：

- **权重→corr 是凸的（这是最反直觉的一条）**：100%→75% 只降 **0.0111**（几乎无效），
  75%→65% 却降 **0.0355**（真正起作用的正是这一段）。所以"混一点点"不是"不够"，
  而是**基本没用**；到 35% 正交重量才开始见效。
- 换算成斜率：有效区间内 **≈ −0.03 / 5 个百分点**（走廊值），别按线性外推。
- ⚠️ **这条斜率只对「拥挤源是价格族」的骨架成立（2026-11-06 反证）**：当拥挤源是 `fundamental23`
  （OCF/资产）或 `pv1` 252 日反转、且两者同时在场时，改任一腿的权重对 prod corr **几乎无效**
  （35%→30% 反而 +0.0025，→25% 只降 0.008，见 §12 2026-11-06）。此时唯一有效动作是**换掉拥挤族本身**，
  不是调权重。
- **正交腿的 `ts_rank` 窗口越长，prod corr 越低**（60/100/126/252 → 0.7232/0.7236/0.7184/0.7155），
  而 Sharpe 反而略升（1.73→1.80）。加长窗口 = 让这条腿更像"慢变量"，与价格反转的高频结构脱钩。
- **过线那一刻还压了最拥挤那条腿**：ftse 腿 0.40 → 0.325，同时 52 周腿 0.30 → 0.325。
  即在"总价格权重"之外，**单条最拥挤腿的权重也是一个旋钮**。

#### 8.4.4 双约束：65% 是唯一可行的一小段窗口

降价格权重既能降 corr，也会**直接打死 `IS_LADDER_SHARPE`**（顾问面板必查）：

| 价格族权重 | 65% | 60% | 55% | 50% |
|---|---:|---:|---:|---:|
| FULL S | 1.78 | 1.76 | 1.74 | 1.72 |
| IS_LADDER value / limit | **2.07 / 2.02 ✅** | 1.56 / 1.58 ❌ | 1.53 / 1.58 ❌ | 1.49 / 1.58 ❌ |

⇒ **`PROD_CORRELATION` 要 ≤ 0.70，`IS_LADDER_SHARPE` 要 ≥ 1.58，两者的可行交集只有 65%~70%**。
Sharpe 看起来只掉 0.06，但 ladder 是断崖式 FAIL——所以**不能靠继续压权重蒙过去**，
要么把正交腿本身做强（换更好的族/更好的算子），要么接受这一族暂时交不出去。

#### 8.4.5 反例：不是所有"非价格腿"都能混

同一骨架上换别的族，直接崩：

| 混入的族 | 结构 | FULL S | IS_LADDER | 判断 |
|---|---|---:|---|---|
| `pattern_scores`（ps1） | 0.325/0.325/0.35 | **1.78** | PASS | ✅ 唯一可用 |
| `model250`（ML 综合分）+ ps1 | 4 腿 0.25×4 | **0.72** | FAIL 0.08 | ❌ 灾难，ML 分与价格反转反向抵消 |
| 只留 1 条价格腿 + 2 条 pattern | 0.45/0.30/0.25 | 1.52 | FAIL 1.28 | ❌ 打散过头 |
| pattern 腿套 `group_rank` | 0.40/0.30/0.30 | 1.60 | FAIL 1.43 | ❌ 额外中性化吃掉信号 |
| 换 pattern 字段（`adaptive_similarity`） | 0.40/0.30/0.30 | 1.50 | FAIL 1.47 | ❌ 同族里也有强弱之分 |

⇒ 换族要**先用单腿 FULL 实测排座次**，再混；不要以为"只要不是价格的就行"。

#### 8.4.6 GBR/TOP700 可用族地图（138 个 dataset 里的关键几张）

| dataset | category | 可作混腿的字段 | 单腿 FULL S |
|---|---|---|---:|
| `analyst_revision_horizons` | model | `price_change_vs_ftse100_30d_*`、`pct_change_from_52week_high_long_term`、`pct_diff_*moving_average*` | 1.32–1.54 |
| **`pattern_scores`** | **pv** | `breakaway_gap_up_mean_simscore_lookback60`、`breakaway_gap_up_dynamic_simscore_lookback60` | **1.11 / 1.05** |
| `model250` | model | `mdl250_lmt_open_eq_score` | 0.46（混进去崩） |
| `model36` / `model53` | model | `credit_risk_leverage_score_d1`、`default_risk_*` | 0.3–0.7 |
| `model238` | model | `mdl238_region_owner_rank`、`mdl238_sector_rank` | 0.3–0.7 |
| `model109` | model | `debt_to_market_cap_ratio`、`float_turnover_ratio` | 0.3–0.7 |
| `shortinterest*` / `institutions*` / `insider_agg_matrix` | model | `mean_loan_rate`、`count_institutional_holders_security` 等 | 0.3–0.7 |
| `fundamental72` / `continuation_score` | fundamental / pv | 覆盖率不足，GBR 上多不可用 | — |

> 这张表只对 GBR/TOP700/delay=1 成立；换区域要重扫（§7.10.1）。

#### 8.4.7 USA 基本面/估值族：prod corr 恒 ≈0.82，族内换腿无效（2026-11-07）

`free_cash_flow_to_enterprise_value`（model109，alphaCount 6）在 USA/TOP3000 上做了
一整套"换族混腿"，**三次判定书全部卡在 prod corr 0.8 量级，且与本地日收益相关完全脱节**：

| 结构（FCF 变化率 / 第二腿 / 反转） | S | 本地最高日相关 | PROD 实测 |
|---|---:|---:|---:|
| .40 水平 + .40 反转252 + .20 反转63 | 2.07 | **0.611** | **0.8751** |
| .40 变化率 + .40 毛利/总资产 + .20 反转 | 1.76 | **0.628** | **0.847** |
| .30 变化率 + .30 FCF/权益 + .20 FCF率 + .20 反转 | 1.86 | **0.657** | **0.8157** |

- **本地 proxy 低估 prod 0.15–0.26**：本地 0.61–0.66 对应 prod 0.82–0.88。凡属
  fundamental / model 估值族，提交前**默认 prod ≈ 0.82**，不要拿日收益相关当乐观依据。
- **换腿会换掉"本地最相关对象"却不换 prod 族**：反转 60% → 毛利/资产 40% → 全 FCF 族腿，
  每次 top-1 相关对象都变了（pwN5e7KX→9q7nYrZe→…），prod 仍锁在 0.81–0.88。
  ⇒ 基本面内部再正交也没用，必须引入**非基本面腿**（期权/新闻/情绪/价量结构）。
- **SELF 与 PROD 的分工**：SELF 由自建池决定（本账户 ROE 8 条、`est_eps/close` 2 条，
  故 ROE/毛利率/现金流变化腿会把 SELF 顶到 0.70–0.77）；PROD 由全站生产池决定。
  一轮内同族 ≥2 次 403 即停手，不再换权重。

#### 8.4.8 换区域：只有 GLB 成立，COUNTRY 中性化修好 EMEA；但反转腿是 prod 拥挤源（2026-11-07）

字段 `free_cash_flow_to_enterprise_value` 在 USA 之外仅 HKG/TOP800、KOR/TOP600、GLB/TOP3000、
GBR/TOP700、DEU/TOP500 可用（EUR/ASI/CHN/AMR/IND 不存在）。单腿 FULL 实测：HKG/GBR/DEU 全废
（|S| ≤ 0.87 且方向混乱）、KOR 混合最高 1.28/F 0.70、**只有 GLB 的 `CHG126 + REV252` 混合过线**。

**关键一刀：GLB 用 `COUNTRY` 中性化把 EMEA 从 0.70 拉到 1.38**（同骨架 SUBINDUSTRY 下
EMEA 0.70 / AMER 1.31 / APAC 1.56；COUNTRY 下 1.38 / 1.40 / 1.59，S 2.23 / F 1.07、ladder PASS）。
SECTOR（EMEA 0.63）与 INDUSTRY（0.67）均无效。⇒ 「GLB 三子区不可达」的旧结论只对 SUBINDUSTRY 成立，
**去国家 beta 是有效手段**；判断 GLB 候选必须先跑 COUNTRY。

`MINVOL10M` 比 `TOP3000` 更强、EMEA 余量更大（同骨架 S 2.31 / F 1.37 / EMEA 1.49）。

**但本轮两次 403 揭示了 prod 的真实拥挤源是反转腿，不是 FCF/EV**：

| alpha | universe | FCF / REV 权重 | S | F | TO | 本地SELF | PROD 实测 |
|---|---|---:|---:|---:|---:|---:|---:|
| `P0o861Xw` | TOP3000 | 60% / 40% | 2.09 | 1.09 | 24.2% | 0.56 | **0.7903** |
| `rKRVobb3` | MINVOL10M | 40% / 60% | 2.68 | 1.31 | 44.4% | 0.59 | **0.829** |

⇒ **反转权重 ↑ 20% → prod ↑ 0.039**。按此外推，要压到 0.70 需 FCF 权重接近 100%，
而纯 FCF 腿只有 1.2–1.6 Sharpe，不可行。GLB 的可提交候选（`O0AVoLa1` S 2.31/F 1.37/EMEA 1.49、
`Xg9ep9Q1` S 2.52/F 1.35）都属同一族，**不要再提交**。

GLB 无可用第三正交族（全部单腿 FULL，COUNTRY/d4）：分析师修正幅度 0.40/−0.28/0.04/0.10、
`sentiment22` 情绪净值 −0.18（TO 102%）、`fundamental44` fscore −0.43 / mscore −0.36 / accruals −0.44、
`model28` distance-to-default −0.26、机构净买入 0.32、机构持仓比 0.10。冷门 ≠ 有效再次成立。

规则：GLB 候选一律先试 COUNTRY；含 ≥40% `ts_rank(returns,252)` 的骨架默认 prod ≈ 0.79–0.83，不提交。

---

## 8.5 主题驱动 ATOM 挖掘 SOP（2026-11-16 定稿，挖之前必读）

> 这一节回答一个问题：**在有限的仿真额度里，怎样把 ATOM 类的单腿小 alpha 挖到主题内、且倍率最高的那个主题里。**
> 全部数字来自 2026-11-15/16 两天的 40+ 条实测（完整账本见 `references/ledger.md` §17–§18）。

### 8.5.1 第一步永远是列主题，不是选字段

```bash
python scripts/preflight.py --themes        # = brain.active_themes()，不耗仿真额度
```

输出即「作用域 + 倍率 + 状态」三件套，**已按倍率降序排好并以「← 建议优先」标出第一条**，
末尾还会直接打印下一步该跑的命令（`recommend_fields.py --theme`）。
**2026-11-16 本账户实测快照**（会变，每次开工重跑）：

| 主题 | 倍率 | 状态 | scope | 门槛结构 |
|---|---:|---|---|---|
| **EUR/D1/TOPCS1600** | **×2.0** | PASS | EUR · d1 · TOPCS1600 | 无子区检查（§8.5.2） |
| EUR/D1/ANALYST Pyramid | ×1.3 | PASS | EUR · d1 | 按字段 category 命中 |
| EUR/D1/FUNDAMENTAL Pyramid | ×1.1 | PASS | EUR · d1 | 按字段 category 命中 |
| EUR/D1/PV Pyramid | ×1.1 | PASS | EUR · d1 | 按字段 category 命中 |
| GLB/D1 Power Pool Nov'26 | ×1.0 | WARNING | GLB · d1 | **额外三道子区闸门** |

**两条常被忽略的机制**：

1. **倍率可叠加**。一次提交只要命中多个 PASS 主题，倍率相加：`npaZdvR3` 同时 PASS
   `TOPCS1600 ×2.0` + `FUNDAMENTAL Pyramid ×1.1`，实际拿 **×3.1**。
   ⇒ **选字段时优先选能让「区域主题 + 类别主题」同时命中的字段**（EUR 里就是 analyst / fundamental
   族，而不是纯价量）。
2. **WARNING 既不是失败，也不代表适用**。`MATCHES_THEMES` 会一次返回多条，WARNING 只表示"那条主题不适用于这条 alpha"。
   `npaZdvR3` 上 GLB PP 也是 WARNING，但不影响 ×3.1。判据是「有任一 PASS 即命中」。

**结论口径**：主题清单为空 / 多个同倍率主题无法区分 / 用户明确指定区外 → **停下来问用户**，
不要自己假设（2026-11-15 的真实误判：连续三天按旧交接文档假设主战场是 GLB PP，
而账户里 4/5 个主题、且最高倍率都在 EUR）。

### 8.5.2 「倍率最高」不等于「最容易过」：先看门槛结构

同一账户的两个主题，难度结构完全不同：

| 检查项 | EUR（×2.0） | GLB PP（×1.0） |
|---|---|---|
| `LOW_SHARPE` | 1.58 | 1.58（PP 通道可低至 1.0） |
| `LOW_FITNESS` | 1.0 | 1.0 |
| `LOW_SUB_UNIVERSE_SHARPE` | 0.83–0.86 | 0.8 |
| `IS_LADDER_SHARPE` | **2.02** | 2.02 |
| **`LOW_GLB_AMER/EMEA/APAC_SHARPE`** | **不存在** | **各 ≥ 1（硬门槛）** |

三条推论：

1. **子区检查只存在于 GLB。** EUR 的判定书只有 7 条检查，没有 AMER/EMEA/APAC。
   ⇒ 在 GLB 讨论"美洲过不过 1"对 EUR 完全无意义，别把两个区域的门槛混着用。
2. **两个区域的病根不同，模板不能互借。** EUR 的病是 **2Y 稳定性（ladder）**，
   只有 `analyst15` 族能提供（`cashflow_op/assets` 的 2Y 天花板实测 0.92–1.04，永久排除）；
   GLB 的病是 **分区偏科**（基本面族 AMER 天花板 ≈0.68，无论怎么改公式都上不去）。
3. **EUR 的门槛可以用 QUICK 预判。** `IS_LADDER_SHARPE` 与 QUICK 的 `LOW_2Y_SHARPE` 同源，
   不必花 FULL 的额度（FULL 约 10–20 分钟/条）。**只有需要子区数据时才必须 FULL**（GLB 专用）。

### 8.5.3 ATOM 骨架：先判换手，换手 <8% 说明骨架死了

ATOM 的"标准"骨架是双平滑差：

```
group_neutralize(vector_neut(ts_mean(F,20), ts_mean(F,250)), country)
```

**它在慢变量上有物理性死锁**：两个均值都已经被磨平，相减后几乎不动 ⇒ **TO 恒在 2–5%**，
换字段、做归一化都突破不了（2026-11-15 六条对照实测：归一化前后 TO 全部 3%–5%，一动没动，
而 Sharpe 的上下跳动只是改单位后的随机重排）。

**换手死锁的解法是换 `ts_delta`（直接取增量，不经双重平滑）。** 7 模板对照扫描（同字段同参数，
基线 = 上式，TO 3.9% / S 0.56 / F 0.39）：

| 模板 | 骨架 | S | F | TO | 判断 |
|---|---|---:|---:|---:|---|
| **T1 直接增量** | `rank(ts_delta(F,63))` | **0.63** | **0.48** | **13.8%** | ✅ 三项同时改善 |
| T3 均线增量 | `ts_delta(ts_mean(F,20),63)` | 0.48 | 0.33 | 5.5% | ⚠️ 多一层平滑吃掉一截信号 |
| T6 慢腿+反转 | `0.6·慢 + 0.4·反转` | 0.49 | 0.10 | 71.9% | ❌ 撞换手上限 |
| T7 增量+反转 | `0.7·增量 + 0.3·反转` | 0.16 | 0.02 | 51.1% | ❌ |
| T4 行业内排名 | `group_rank(F, subindustry)` | 0.14 | 0.03 | 2.1% | ❌ 换手不动 |
| T2 长期标准化 | `ts_zscore(F,250)` | 0.02 | 0.00 | 8.8% | ❌ 换手高但无信息 |
| T5 时序分位 | `ts_rank(F,250)-0.5` | −0.05 | −0.01 | 9.8% | ❌ 同上 |

**读法与边界**：

- **判定顺序：先看 TO，再看 S。** TO 抬起来了但 S 归零（T2/T5）= 指针在抖没有信息，不算改善；
  TO 抬起来且 S 涨（T1）= 真改善。**"换手高"本身不是目标。**
- **换公式管换手，换字段管分数**：同一套 T1 骨架下，8 个加工字段的 S 差 2.2 倍，而 TO 全在 7%–18%。
- ⚠️ **快模板不可跨区域套用**：`ts_delta` 在 GLB 把 cfo 从 S 0.56/TO 3.9% 抬到 S 0.63/TO 13.8%，
  但在 EUR 把 a15 从 S 1.35 打到 0.50（2Y 反而 1.79–1.83 仍在）——
  因为 **a15 的信号是水平量（level），取增量等于把水平信息丢掉**；而 GLB 的 cfo 是被双重平滑磨死的。
  ⇒ **模板要按因子自身的频率特性选，先在目标区域做 5–7 个骨架的对照扫描，再扩字段。**
- ⚠️ **`group_rank` 组内化的适用边界**：对**反转族**有效（S +0.24、DD 4.19%→2.83%）；
  对**估值族有害**（2Y 从 1.81 掉到 1.37）。不要无脑套。

### 8.5.4 相关性标定：**按区域分开**，EUR 是 +0.086，AMR 是 ≈1:1

> **2026-12-13 修正（ledger §29.1）：下表是 EUR 的标定，不能套到 AMR。**
> AMR 实测两次：`2r99pwjY` 本地 0.667 → 平台 PROD **0.6598**；`P0xKQGwL` 本地 0.695 → **0.6645**。
> 即 **AMR 上平台 ≈ 本地（略低 0.01–0.03）**。按 +0.086 判，会把本地 0.63–0.69 这段
> 本来能交的候选全部误杀（`P0xKQGwL` 就差点被丢）。
>
> | 区域 | 平台 − 本地 | 安全线（本地） |
> |---|---:|---|
> | EUR | +0.086 | ≤0.61 |
> | **AMR** | **≈ −0.01 ~ −0.03** | **<0.68，0.68–0.70 读真值，>0.70 弃** |
>
> 另注意：`PROD` 与 `SELF` 是两个端点，`PROD` 对照**平台全库**（含自己刚上线的同族），
> 且**没有** SELF 那样的「Sharpe 高 10% 豁免」——见 §28.5 与 §29.3。

EUR 的原始标定（原则 46，代价 1 次提交额度）：

| 候选 | 本地 max corr | 平台 `SELF_CORRELATION` | 偏差 | 结果 |
|---|---:|---:|---:|---|
| `mLearjak6` | 0.658 | **0.7408 / 0.7** | +0.083 | ❌ 被拒 |
| `npaZdvR3` | 0.586 | **0.6754 / 0.7** | +0.089 | ✅ ACTIVE |

⇒ **EUR 标定值 +0.086（±0.003）。选点规则：本地 max corr ≤ 0.61。**
账本旧记的 +0.015 低估了 5.5 倍，按它选点必然被拒（且被拒不耗当日额度，但浪费一次"当日唯一额度"的窗口）。

**压相关的唯一有效旋钮**（EUR 主题实测）：

- `country → sector → industry` 收紧分组：corr 0.826 → 0.716 → 0.629，**但 S 与 2Y 同步掉**——
  存在明确前沿，不能一路收到 industry。
- **降某个腿的权重**：权重转给同族里另一条腿（cfo 0.25→0.15、份额转给 sal）。
- **cfo 的作用是阈值性的**：0.15 足够托住 ladder（2Y 2.29），降到 0 就崩（2Y 1.42）。
  所以"去掉拥挤腿"往往不是选项，"改权重 + 换分组"才是。
- ⚠️ **纯指标最优 ≠ 能过**：`mLearjak6`（S 1.68 / F 1.51）比最终的 `npaZdvR3`（1.62 / 1.39）指标更好，
  但它过不了相关。**主题内的优先级是「相关 > 指标」。**

### 8.5.5 一轮挖掘的标准循环（命令级）

```bash
# 1. 列主题（零额度）。输出按倍率降序，第一条标「← 建议优先」，并直接给出下一步命令
python scripts/preflight.py --themes
# 2. 在选定主题作用域内扩池（离线零额度）。--theme = 自动跟随倍率最高的主题，避免手填错 scope
python scripts/recommend_fields.py --theme
# 3. 查账本，别重烧已关闭的族（零额度）
python scripts/redflag.py <dataset> ; python scripts/redflag.py --region EUR --open
# 4. 【铺量】写 plan → 一次展开几百条变体（零额度，纯本地）
python scripts/gen_matrix.py --plan plan.json --budget 600 --out v.json
# 5. 【跑满】并发 4 批 × 10 条 = 40 条在飞，本轮最多烧 600 条
#    ⚠️ 必须显式写 --nan-handling OFF：脚本默认是 ON，而 ON 会吃掉约 0.5–0.6 Sharpe
python scripts/simulate_batch.py --file v.json --field-rationale-file v.rationale.json \
    --quick --nan-handling OFF --concurrency 4 --batch-size 10 --target 600 --jsonl run.jsonl
# 6. 【分诊】只看三道：SubU 比值 ≥0.532、Fitness、TO；别做全量深读（见 §8.6）
# 7. FULL 定稿（EUR 通常 1 条足够；GLB 必须 FULL 才能看子区），再逐条提交
python scripts/submit_one.py <alpha_id> --no-quality --do-submit
```

**成本纪律**：QUICK 只用来排序，绝不能提交（`Cannot submit QUICK mode alphas`）；
FULL 只用来定稿；提交只在用户显式授权后做（文首声明 ③）。

**字段池纪律**：第 2 步 `recommend_fields.py` 的输出是「`alphaCount ≤ 500` 的低拥挤池」，
**不要自己再加 `alphaCount == 0` 的过滤**（文首声明 ② 规则 5）。只有额度接近耗尽、
想把剩余额度用来"零成本试探"时，才切到零字段池；那属于策略选择，不属于字段筛选标准。

---

## 8.6 额度纪律：每天 5000 次，跑满才算完成（2026-12-09 定稿）

**这一节是硬要求，不是建议。** 账号每日额度 5000 次（EST 日界 = 北京 13:00 重置）。
历史利用率：2026-11 之前 <10%，2026-12 初 ~20%。瓶颈从来不是平台算力，而是
**"手写/手管批次"** —— 一轮 300–600 条跑完人就以为收工了，剩下的 4000 多条当天清零蒸发。

### 8.6.0 一条命令代替手工管批次：`scripts/sim_drain.py`

```bash
python scripts/sim_drain.py --plan <plan.json> [--plan2 ...] \
    --floor 100 --concurrency 8 --round-cap 700 --quick \
    --workdir <本次工作目录> [--max-hours 6]
```

它按「铺量 → 跑 → 读回 remaining → 不够就接着铺下一批没跑过的」循环，直到：

| 停止条件 | 含义 |
|---|---|
| `remaining ≤ --floor` | **正常收工**：当天额度排空 |
| 所有 plan 变体池跑空 | 需要写新 plan（换字段/换骨架/换轴），不是收工 |
| `--max-hours` 到点 | 会话时间到了，记下进度，下次接着跑（缓存免费续跑） |
| simulate_batch 非 0 退出 | 静态检查/阶数检查没过 → 按报错修 plan，别硬跑 |

设计要点（改代码前必读）：
- **每轮写小变体文件**（`round_NN.variants.json`，≤ `--round-cap` 条）。一次性把 5000 条塞进一个文件，只要有一条变体静态检查不过，整轮报销 —— 这是过去"跑一半全灭"的真凶；
- **三重去重**：全局 `simulation_cache.jsonl`（payload sha256）+ 当天 `drain_state.json` 的已发 hash 集合 + 平台自己拒重。所以跨轮、跨会话、隔天重跑都**不会**把额度重复烧在同一条上；
- **展开结果带缓存**（`--workdir/.expand_cache/`）：几千条 plan 的 stage_check 只算一次，第二轮起秒开；
- **绝不提交**：没有 `--submit` 参数。提交走 `submit_alpha.py`（声明 ③）。

### 8.6.1 每日验收标准（不给账不算完成）

```bash
python scripts/sim_drain.py --status        # 读 <workdir>/sim_ledger.jsonl
```

输出形如：

```
=== 每日仿真利用率（额度上限 5000/天，EST 日界 = 北京 13:00）===
EST 日        轮次   发出   剩余    利用率    最好S  过闸  备注
2026-12-09      8   4860     92       97%     1.61     4  额度已排空（剩 92 ≤ floor 100）
```

- **合格线：当日利用率 ≥ 90%**（4500 条以上）。低于此线要么继续跑，要么在报告里明确写出卡在哪。
- 账本是 append-only 的 JSONL，每轮一行（`launched / remaining_after / rate_per_min / best_sharpe / gate_pass`），
  它是"今天到底跑了多少"的**唯一事实来源** —— 平台只在仿真响应头里回 `X-Ratelimit-Remaining`，
  GET 接口只有分钟级闸门，不记账就查不到当天用量。
- `--status` 退出码：今天一条没跑 → 1。它可以直接当"会话结束前"的门禁。

### 8.6.2 吞吐算术（先把上限算清楚）

| 项 | 值 | 来源 |
|---|---|---|
| 每日仿真额度 | **5000** | `X-Ratelimit-Limit`（`brain.remaining_simulations`） |
| 单个多仿真 | 最多 10 个 alpha | 官文档 multi-alpha-simulation |
| 同时进行的多仿真 | **最多 8 个** | 同上。旧注释"保守串行"是错误理解 |
| 在飞上限 | **80 条** | 8 × 10 |
| **单批 10 条耗时** | **1.6–4.0 分钟**（波动 2.5×，2026-12-03 EUR QUICK 实测） | 校准实验 |
| **实测吞吐（并发 4）** | **10–25 条/分钟** | 同上 |
| **跑完 5000 条** | **并发 4 约 3.5–8 小时；并发 8 约 2–4 小时** | —— |

⇒ **一天跑完 5000 是可行的，但要把并发当默认、并且接受耗时波动。**
纯串行（在飞 10）约 2.5–6 条/分钟，需要 14–30 小时 —— 注定跑不完。

**第二个吞吐瓶颈是指标拉取，不是仿真**（2026-12-09 实测）：`simulate_batch` 每轮结束要对每条
新 alpha 发一次 `GET /alphas/{id}`，而 `/users/self/alphas` 这类 GET 也受 **30 次/分钟** 限制。
⇒ 一轮 640 条，光拉指标就可能 **20+ 分钟**（640 ÷ 30 ≈ 21 min），占掉整轮一半时间。
所以**不要用 `--round-cap 2000` 这种大轮**：轮次越大，指标阶段越久，进度越不可见。
`--round-cap 600–800` 是甜点区，既能让每轮 20–40 分钟跑完（进度可见、可断点续跑），
又不会把额度卡在指标队列里。

**另一个必须知道的闸门**：平台除了 5000 条仿真额度，还有 **30 次/分钟的 HTTP 请求上限**
（`X-RateLimit-Limit-Minute: 30`）。所以**不能**靠"把所有未完成仿真每轮全量轮询"来提速。
`wait_many` 已改为**代表性轮询 + 一次性扇出**：只盯第一个 child 等终态，它完成后把剩余 child
并发 GET 一遍。请求量从 O(轮数 × 条数) 降到 O(轮数 + 条数)，实测 12 条规模下总请求 92 次（23 次/分钟）。
**改这块代码时不要退回全量轮询。** `simulate_batch.py` 每轮会打印
`HTTP 请求 N 次（M 次/分钟）`：M > 30 就把 `--concurrency` 从 8 降回 4。

### 8.6.3 一个会话的完整流程（三步，别再拆成十几步）

**① 铺量（唯一的人工环节，5–10 分钟）**
读 `recommend_fields.py` / 数据集字段池 → **先验原子腿** → 写 plan（格式见 §8.6.4）。
一份合格 plan 展开后应该 **5000–15000 条** —— 少于此数，一天烧不完；
多于此数，第二天接着跑（缓存自动续）。

> **⚠️ 先验原子腿，再写 plan（2026-12-09 血账）**
> 原子腿决定**天花板**，骨架只决定**能不能摸到天花板**。
> 2026-12-09 用 24 条「零拥挤但未验证」的腿 × 20 骨架铺了 **4901 条（98% 额度）**，
> 结果 **过闸 0 条、最好 S1.43**（`JjoddmdO`）—— 因为那 24 条腿与已知 S1.58 组合的字段
> **交集只有 1 条**。⇒ 每条腿先花 8 条做单腿侦察（**S ≥ 0.7 才过关**），成本仅 1%，
> 详见经验 **121** 与 §8.6.4 第 1 条。

**② 排空（一条命令，几小时，不需要人）**
```bash
python scripts/sim_drain.py --plan p.json --floor 100 --concurrency 8 \
    --round-cap 700 --quick --max-hours 6 --workdir .
```

**③ 分诊 + 记账（5 分钟）**
按 §8.6.6 只看三道；`--status` 交利用率；过闸门的候选按 §9 走提交链路（**每人每天 1 条**）。

### 8.6.4 怎么写 plan（决定铺量效率的唯一人工环节）

`gen_matrix.py` 吃的是「原子腿 × 骨架 × 参数轴」，写 plan 的时间约等于手写 20 条表达式，
但产出是 400–15000 条。对照检查这四条，plan 就算合格：

```json
{
  "defaults": {"region": "EUR", "universe": "TOPCS1600", "delay": 1,
                "neutralization": "SUBINDUSTRY", "truncation": 0.08},
  "atoms": {"CLV": "(close - low) / (high - low + close * 0.0001)",
            "ATAN": "fnd17_atanbvps"},
  "slot_pools": {"P": ["CLV"], "F": ["ATAN"]},
  "skeletons": {
    "N1": "group_neutralize(rank(group_mean({P}, 1, industry) - {P}), {G})",
    "B1": "rank(0.6*rank(ts_backfill({F},60)) + 0.4*rank(ts_backfill({P},60)))"
  },
  "axes":          {"W": [5, 10, 20, 60], "G": ["industry", "subindustry", "country"]},
  "settings_axes": {"decay": [0, 2, 4, 8]},
  "rationale":     {"fnd17_atanbvps": "每股有形账面价值，衡量净资产被低估的程度"}
}
```

1. **原子腿 6–25 条**，来自同一个数据集（主题 ×3 要求单数据集）或低拥挤池，
   **且必须先通过单腿侦察（单腿 S ≥ 0.7，见经验 121）**——未验证的腿最多占 20%，
   只能与已验证腿混在同一 blend 里；`blends` / `slot_pools` 负责把「主线腿 + 正交腿」
   的权重组合自动展开（这是压 `PROD_CORRELATION` 的主力手段）。
2. **骨架 6–20 个，但必须跨 ≥4 种方言（换算子，不是换窗口）。**
   ⚠️ 2026-12-10 纠正：旧版这里写的是「每个骨架至少跨一个窗口轴 —— 窗口是最便宜的多样性来源」。
   **这句话是错的。** 窗口、权重、decay、中性化**都不改变结构指纹**，
   由此产生的候选彼此相似度 0.9+，是 `SELF`/`PROD` 双杀的直接原因。
   多样性只来自两处：**换算子**（`rank`→`trade_when`/`ts_corr`/`ts_arg_max`/…）
   与**换结构**（线性 blend → 残差/分组/门控/比值/二阶差分）。
   方言词表见 `references/idioms.md`，一个 plan 至少取 4 个不同方言、3 个族。
3. **用 `wrappers` 做机械放大**：同一个骨架代入 `{OUT}` 后被 `ts_zscore` / `signed_power` /
   `trade_when` / `group_zscore` 各重写一次 —— 这是**唯一**能低成本的把 1 个骨架变成
   4 种方言的办法。≥3 个 wrapper 起步，其中至少一个是门控或形状类。
4. **`settings_axes` 只放 2 个轴**（`decay` + `neutralization`），再多就是浪费额度：
   这两项对结果的影响远小于骨架与字段，**而且完全不改变结构**（只会抬高换皮组占比）。
   价值/质量族不要加 `neutralization=STATISTICAL`（会摧毁信号）。
5. **`rationale` 必须覆盖所有非价量字段**，否则静态检查会把整批拦下。
6. **复杂骨架要配 `--max-same-op`**：`rank(0.4*rank(a)+0.35*rank(b)+0.25*rank(c))` 有 4 个 `rank`，
   默认上限 2 会把它当无意义嵌套拦掉。三层混合腿给 `--max-same-op 6 --max-complexity 14`；
   带 `trade_when` 的方言给 `--max-complexity 12` 以上（门控算子权重 2.0）。

**先侦察再铺量**（只有在写不准 plan 时才需要这一步）：新族先用 `--round-cap 60` 跑一轮，
确认这个族有 TO 与 S，再全轴铺量。反过来（直接铺 5000 条再看）只在你对这个族有先验时才可以。

### 8.6.5 池子跑空了怎么办 / 多会话并行

- **池子跑空 = 立刻写下一份 plan，不是收工。** 换维度优先级：
  ① **换方言**（`references/idioms.md` 的 A–L，换算子/换结构，这是唯一能改变结构指纹的）；
  ② 换**原子腿子集**（`alphaCount ≤ 500` 的常规池 / 换数据集但仍在主题内）；
  ③ 同数据集加 **`wrappers`**（把现有骨架重写成新方言，成本最低）；
  ④ 换**窗口/decay**（最弱，而且不改变结构，只在①②③都做过之后才有意义）。
- **多会话并行**：两个会话各拿一片互不重叠的变体，吞吐直接翻倍：
  ```bash
  python scripts/sim_drain.py --plan p.json --shard 1/2   # 会话 A
  python scripts/sim_drain.py --plan p.json --shard 2/2   # 会话 B
  ```
  `--shard i/n` 是**轮转切片**（`pool[i-1::n]`），每片都覆盖全部骨架与轴，不会变成"一片全是首个骨架"。
- **同一个 plan 隔天重跑没问题**：已跑过的 payload 命中缓存，零额度跳过，自动从断点续。

### 8.6.6 分诊口径（500 条结果的唯一读法）

`sim_drain.py` 每轮已按这个口径打印，人工复核时按这三道排序，其余一律不看：

1. **SubU 比值** = `LOW_SUB_UNIVERSE_SHARPE.value / LOW_SHARPE.value`，必须 ≥ **0.532**；
2. **Fitness** ≥ 1.0（平台线），≥1.8 才算好；
3. **Turnover** 落在 1%–70%，且越低越省成本。

`gate_report` 全绿的候选**不等于可提交**：`PROD_CORRELATION` 要另查（§8.4 / §9）。

### 8.6.7 反模式（做过就是错的）

- ❌ **跑一轮就收工**（历史最大浪费）。一轮 700 条 = 1/7 天，收工时 remaining 还有 4000 就是没干完。
- ❌ 手写 20 条表达式就开跑 —— 用 `gen_matrix` / plan，手写只用于 60 条级别的侦察。
- ❌ `--concurrency 1` 或默认串行跑大批 —— 500 条要跑 3 小时以上。
- ❌ 一条一条 `--expr` 跑 —— 每次都要重新登录、过静态检查、串行等。
- ❌ 把 5000 条塞进一个变体文件跑 —— 一条坏变体让整轮静态检查失败，全批报销。
- ❌ 跑完不做分诊就贴一堆指标给用户 —— 只报「过闸门的」和「按 F 排序的前 10」。
- ❌ 因为"怕烧额度"而少跑 —— 额度每天清零，不跑才是浪费。
  **该怕的是撞 `PROD_CORRELATION`**，而那靠 `GET /alphas/{id}/correlations/prod` 预筛解决，不靠少跑。
- ❌ **把 `alphaCount == 0` 当筛选门槛，只跑零字段** —— 免费确实省钱，但会把搜索空间压缩到
  「最新上架的少数数据集」，牺牲的是字段质量。**免费是加速器，不是替代品。**
- ❌ **不写 `--nan-handling OFF` 就跑批** —— 脚本默认 ON，实测把同一条 alpha 从 S 1.83 压到 1.19。
  凡是"结果整体偏低、批量都没过线"的批次，先回头查这个参数，别急着换字段。

---

## 9. 提交硬闸门与 Checklist

### 9.0 先记住：指标全绿 ≠ 能提交

2026-11-03 实测（代价是 1 次提交额度）：一条 EUR alpha `Sharpe 1.80 / Fitness 1.26 / TO 16.02%`，
本地 `gate_report` 判定 True，提交仍被拒。原因是**三道本地看不见的闸门**：

| 闸门 | 仿真后看到的样子 | 提交时的真身 | 能否本地预判 |
|---|---|---|---|
| `IS_LADDER_SHARPE` | `WARNING 0.88 / 1.58` | **`FAIL 0.88 / 1.58`** | 能——按 value<limit 一律当 FAIL |
| `PROD_CORRELATION` | `PENDING`（无值） | `FAIL 0.8314 / 0.7` | 不能——只能用**拥挤度先验**估风险 |
| `REGULAR_SUBMISSION` | `PENDING` | PASS 0 / 4（消耗配额） | 不能——只能记账 |

⇒ **`gate_report` 返回 True 只是必要条件。** 顺序应该是：`preflight.py` 判 GO → 再花额度。

### 9.1 一条命令：`scripts/preflight.py`

```bash
# 判定若干候选（联网，会查拥挤度先验）
python scripts/preflight.py RREmY1Qe KPJG6Jwj

# 从研究结果批量判定
python scripts/preflight.py --from-json .workbuddy/eur_mine3.json

# 机器可读 / 跳过拥挤度查询
python scripts/preflight.py RREmY1Qe --json --skip-crowding
```

退出码 `0` = 至少一个 GO，`1` = 全部 NO-GO。判定口径：

| 项 | 口径 |
|---|---|
| Sharpe / Fitness / Turnover | 按账号权限取阈值（顾问 D1 为 1.58 / 1.0 / 1%–70%） |
| **质量闸门（默认开启）** | **Fitness ≥ 2.0 且 Margin ≥ 10‱**；DD > Returns 也阻断。平台线只是"允许交"，低质量提交会拉低 Value Factor |
| `IS_LADDER_SHARPE` / `LOW_2Y_SHARPE` | **WARNING 且 value < limit ⇒ 阻断**（不信 WARNING） |
| `LOW_SUB_UNIVERSE_SHARPE` / `CONCENTRATED_WEIGHT` / `OLD_SIMULATION` | FAIL/ERROR ⇒ 阻断 |
| `SELF_/PROD_/POWER_POOL_CORRELATION` | 恒 PENDING ⇒ 只作提示，绝不当作 0 |
| 拥挤度先验 | 信号字段 alphaCount ≥ 5000 ⇒ 阻断；1000–4999 ⇒ 提示；< 1000 ⇒ 提示"冷门≠有效" |

**拥挤度先验的标定**（同一字段 `star_val_sector_rank`，同一账户）：
`EUR/TOP2500 alphaCount=19,800` → `PROD_CORRELATION 0.8314` FAIL；
`AMR/TOP600 alphaCount=256` → 未触及相关性闸门。所以它是风险分级，不是概率预测。

> 已知其他族的 prod corr 实测值：EBITDA/EV **0.7785**、短周期反转 **0.9673**、
> `vector_neut(估值, 市值delta)` **0.8314**、GBR 大盘价格反转（ftse100 相对 + 52 周高 + MA50）**0.7621**、
> USA/TOP3000「`ts_rank(operating_cash_flow/assets_total_2,504)` + analyst83 会议出席 + 252 日反转」
> 三腿混合 **0.7588**（权重 35/30/35，d10；改成 30/35/30 与 40/35/25 均不改善）、
> ASI/MINVOL10M「`cashflow_op/cap` 40% + analyst4 EPS 修正 25% + 252 日反转 35%」（decay 4 / SECTOR）
> **0.7244**（最低实测；同骨架去掉分析师腿为 0.876）、
> GLB/TOP3000「FCF/EV 60% + 252 日反转 40%」（COUNTRY/d4）**0.7903**、
> GLB/MINVOL10M「FCF/EV 40% + 252 日反转 60%」**0.829**（反转权重越高 prod 越高）、
> EUR/TOPCS1600「`0.55*rank(ts_delta(anl39_xlcxspemtt,150))+0.45*rank(ts_delta(anl39_qtanbvps,126))`」
> （SUBINDUSTRY/d0，2026-11-29）**0.7431（FAIL）**。加 25% `rank(anl4_sadaf_fcf_mean)` 变成
> `0.4125E+0.3375B+0.25F` 后（同设置）**0.7354（PASS ACTIVE）**——差 0.008 即跨过判定线。
> 注意：判定书展示的 limit 恒为 0.7；历史 2025-11/12 曾实测真实门槛在 0.735–0.743（≈0.74），
> 但 **2026-12-16 本账户 AMR 反证：0.7089 被拒、0.6997 通过，0.7 就是字面硬阈值**（原则 226）。
> ⇒ **一律按 0.7 保守执行，不得拿 ≈0.74 作为放行依据**；这几族裸版本已饱和，要用就按 §8.4 混正交族。

### 9.2 Checklist

**Step 1 — 硬闸门（不过就别提交）**

- [ ] `python scripts/preflight.py <alpha_id>` 返回 **GO**
- [ ] `IS_LADDER_SHARPE` / `LOW_2Y_SHARPE` 的 value ≥ limit（**不看 result 标签，看数值**）
- [ ] 信号字段所在宇宙的 alphaCount < 5000（否则 prod corr 大概率 > 0.7）
- [ ] 信号族不在 §9.1 的"饱和族"名单里；**若在，先按 §8.4 混 ≥35% 正交族**，否则 403 是必然

**Step 2 — 构造与仿真**

- [ ] 已运行 `recommend_fields.py`，信号字段从低拥挤字段池中选取
- [ ] 每个信号字段已写出一句话经济学解释（`--field-rationale`）
- [ ] `simulate_batch.py` 静态检查通过（无高 alphaCount 字段、无 ACTIVE 池已用字段）
- [ ] **仿真命令里显式写了 `--nan-handling OFF`**（脚本默认是 ON，会把 Sharpe 压低约 0.5–0.6）
- [ ] 若套用模板：模板信号字段与用户给定字段**同一 dataset**（4.1.1 硬门槛）
- [ ] `checks` 里没有 `OLD_SIMULATION = FAIL`（否则先重模拟；实测存货重跑 9/9 全灭）
- [ ] `CONCENTRATED_WEIGHT` PASS（单股 < 10%），多空数量合理
- [ ] Drawdown < 15%
- [ ] **★ QUICK 出结果后就先筛 PROD**（`GET /alphas/{id}/correlations/prod`）：
      未 FULL、未提交的 alpha 同样返回真值（2026-12-14 实测 18/18 成功），
      **只对 PROD<0.7 者烧 FULL**。先 FULL 再筛会白烧额度（原则 208）
- [ ] **★ 铺量前已按数据集构成预判主题 Σ 倍率**（单数据集 ×3.0 / 跨数据集 ×2.0 × 金字塔）：
      QUICK 不输出 `MATCHES_THEMES`，`pick_best.py` 报「主题未 PASS → ×1.0」是假阴性（原则 209）

**Step 3 — 提交与确认**

- [ ] **已用 `pick_best.py` 对当期候选池排序，要交的就是 `QF` 排序第一**（或因 PROD 顺延，且已记录顺延位数）
- [ ] **入池资格六项全过**：`F≥2.0` / `Margin≥10‱` / `DD≤Ret` / 零 FAIL / 字段 ≥500 天 / 主题 PASS（硬性声明 7.1）。
      ⚠️ 若整体判 0 且**用户已授权降级**，字段 <500 天一项按原则 226 转「真提交试」清单，不当作绝对否决
- [ ] **已读过这条的 `PROD_CORRELATION` 实测值**（`GET /alphas/{id}/correlations/prod`，< 0.7 才交）；
      严禁用「提交」去探测 PROD
- [ ] 已获取**所有** alpha（含 ACTIVE / UNSUBMITTED），而非只有本次模拟
- [ ] 新因子与已有 ACTIVE alpha **日收益**相关性 < 0.7（按日期交集对齐，不是累计 PnL）
- [ ] **新因子与"今天/明天还要交的其它候选"也做了相关**（`stock_take.py`）：同簇候选交掉一条，其余 >0.7 的全部作废（§8.3.1）
- [ ] 提交用 `submit_verified()`（内部反复 POST，成功路径要 40–80 次，见 §7.7.2 坑五；`max_posts ≥ 60`）
- [ ] 提交后 **再次确认 `status == ACTIVE`**，201/200 都不代表上线
- [ ] 若被 `PROD_CORRELATION` 拦，**记下 FAIL 数值**当下一轮的进度条（0.7621→0.7510→0.7155 是实测梯度），换族混腿后再提

---

## 10. 核心经验（一句话版）

1. **先生成因子前先拉取所有 ACTIVE alpha 的 PnL**，避免高相关重复。
2. **相关性必须算日收益**，累计 PnL 相关会把所有因子看成同一个。
3. **201 响应 ≠ 提交成功**：提交后必须确认 `status == ACTIVE`。
4. **双腿混合 > 单腿**：`operating_income/equity`、`est_eps/close`、`free_cash_flow_reported_value/equity` 是最稳的**腿**，但单独用命中率只有 5.8%；两条正交腿相加的命中率 33.3%。单腿只作探索，不作交付形态。（2026-10-30 按 127 条历史库修正：原「基本面 > 混合 > 技术」的分类型排序误导，真正分层的维度是腿数，不是数据类型。）
5. **group_rank + ts_rank 是黄金组合**。
6. **SUBINDUSTRY 中性化通过率最高**。
7. **Decay 是控制换手的主杠杆**：基本面 0，技术 10–30。
8. **50/50 正交混合能降低换手，但未必能降低相关**。要分两种相关看：**`SELF_CORRELATION` 是同族内信号级相关，权重与窗口基本无效，只能换族**；**`PROD_CORRELATION` 是跨族池相关，正交族权重反而是有刻度的旋钮**（每 5% ≈ −0.03，§8.4.3）。
9. **字段先验证**，无效字段秒级报错。
10. **USA TOP3000 里真正的低相关很难做**；同一数据池的 "不同" 表达式往往高度相关。
11. **套模板先过数据集一致性门槛（4.1.1）**：模板信号字段与用户给定字段不同 dataset = 混信号，立即停止，不模拟不提交。
12. **阈值跟着账号走**：顾问账号 D1 要 Sharpe > 1.58（不是 1.25），并且多两道 `IS_LADDER_SHARPE` / `LOW_2Y_SHARPE`；低换手（TO<30%）能让 IS Ladder 的 PASS 阈值打 0.85 折。
13. **API 字段以 `OPTIONS /simulations` 为准**，文档正文可能是旧版（旧文档里的 `testPeriod`/`maxTrade` 已进 settings，而 `status` 在仿真进行中并不返回，只有 `progress`）。
14. **额度是最硬约束**：所有成功仿真都计数（含多仿真子任务、重跑同一 alpha），必须用 hash 缓存去重。
15. **Fitness 贴线时先换 neutralization，不要先动 decay**：`Fitness = Sharpe × √(Returns / max(TO, 0.125))`（已用 6 条真实仿真反算校准）。TO < 12.5% 时分母被地板锁死，降 TO 零收益；此时 SUBINDUSTRY→INDUSTRY 是性价比最高的一刀（实测 F 0.95→1.08）。decay 只在 TO 已 >12.5% 时才值得动。
16. **腿的独占性按「数据族」判，不按「字段名」判**：换期限（90/120/180/270）、换口径（call-put skew / mean_skew / pcr_oi）都逃不出同一族的 SELF_CORRELATION（实测与同族 alpha 相关仍 0.70–0.94）。要降相关就必须换到池内无人用的数据族。
17. **先清点存货，但别信存货的旧指标**：`scripts/template_hitrate.py --stock` 能免费列出历史库里「曾过门槛但仍 UNSUBMITTED」的 alpha（2026-10-30 实测 9 条），值得先扫一遍；但**这些指标只在仿真当时成立**。实测把这 9 条按原样重跑，平均 −0.42 Sharpe、**9/9 全灭**。所以存货的正确用法是：拿它的**表达式当新因子的候选骨架**，而不是当成能直接提交的资产；只要 `OLD_SIMULATION=FAIL`，重跑就是要花额度的，且大概率掉线（见 §12 2026-10-30 第二条）。
18. **`WARNING` 在提交时会被重新裁定为 `FAIL`**：`IS_LADDER_SHARPE` 仿真后是 WARNING 0.88/1.58，提交判定书里是 FAIL 0.88/1.58 —— 同一组 value/limit，两种裁定。所以**看数值，不看 result 标签**（§9.0）。
19. **降换手要"只钝化对冲腿，不动主信号"**：对市值 delta 中性腿套 `ts_mean(...,10)`（TO 26.3%→15.7%、Fitness 0.78→0.98），再收窄主信号窗口（`ts_arg_min` 120→60，Sharpe 1.51→1.85）。反过来，提高 decay 降 TO 会同步杀 Sharpe（d5→d10：TO 26%→15% 但 S 1.64→1.31）——说明信号衰减快，平滑信号本身就是伤害。
20. **`hump()` 会杀死 rank 化信号**：`hump(alpha, 0.01)` 把 TO 压到 0.8% 的同时把 Sharpe 从 1.64 打到 0.08。rank 后的数值量级太小，阈值吞掉了几乎全部调仓。压换手不要用它。
21. **冷门 ≠ 有效，拥挤 ≠ 无效**：同一字段在 AMR/TOP600（256 个 alpha）Sharpe 0.68、EUR/TOP800（239 个）0.59，而在**很拥挤**的 EUR/TOP2500（19,800 个）有 1.64。冷门字段要配大宇宙才活；相关性风险留给公式形态去化解，不能靠缩宇宙。
22. **多仿真按 5 项不变项分组**：`type/instrumentType/region/delay/language` 不同的 payload 不能同批，跨 region 混排会让整轮脚本在提交阶段 1 秒内死掉。`run_many` 已自动分桶，返回顺序仍与入参一致。
23. **有些算子在某些区域根本不存在**：`ts_decay_exp_window`、`group_median` 在 GLB 不可用（unknown/inaccessible operator）。社区模板照抄前先用 QUICK 模式验证算子栈，别用 FULL 额度试错。
24. **`PROD_CORRELATION` 是族级判定，不是数值相关性**：换窗口/换 decay/换同族字段名对它几乎没有影响；**唯一有效旋钮是「不同 dataset 的正交腿权重」**（完整 SOP 见 §8.4）。
25. **同族权重与 prod corr 的映射是凸的**：100%→75% 只降 0.0111，75%→65% 降 0.0355。⇒"混一点点"基本无效，**要到 ≈35% 的正交重量才开始见效**；只在线性区段可近似 −0.03 / 5 个百分点。完整梯度见 §8.4.3。
26. **降权重会同步打死 `IS_LADDER_SHARPE`，且是断崖式的**：65% 时 2.07/2.02 PASS，60% 时 1.56/1.58 FAIL，而 Sharpe 只从 1.78 掉到 1.76。⇒ prod corr 与 ladder 的可行交集很窄，别指望一路压权重压到过线（§8.4.4）。
27. **可提交性由「长周期检查」决定，不是 Sharpe**：IND 惊喜族 `group_rank` 后 S=1.69（已过 1.58）却同时挂 `LOW_2Y` 0.80 和 `LOW_ROBUST` 0.73；8 组权重 × decay × 中性化扫完后 ladder 最高只有 1.32。**单腿 S 过线 ≠ 能交，先看 2Y / Robust / Ladder 的最小值**（§15.3）。
28. **VECTOR / event 字段必须先 `vec_avg` 聚合**：7 种包装实测，`rank` / `ts_backfill` / `ts_mean` / `ts_rank` / `ts_count_nans` / `days_from_last_change` 全被拒，只有 `vec_avg` / `vec_sum` / `vec_count` 可用（§16.5）。
29. **加负号不翻方向**：同一字段 `rank(x)`、`rank(-x)`、`-rank(x)` 可能同号同幅（EUR `anl14`：−0.50 / −0.19 / −0.19），而 `-rank(backfill(close))` 正常给 +0.80。根因是 `rank` 对 NaN 的填充不对称。**反向暴露必须实测，不能推导**（§16.3）。**边界（2026-11-25，原则 69）**：该反例限于低覆盖 / 含 NaN 的字段；高覆盖（cov 0.89+）字段上 `rank(-x)` 与 `-rank(x)` 都能正常翻转（`mdl77_qvm_eur_composite` 两种写法 S 都由 −2.35 → +2.35），不必因本条放弃取负。
30. **PCA / 聚类分组字段不能当 group 用**：IND `pv30` 41 个字段全是 PCA/聚类成员标签，`group_rank` 报 `expected Unit[Group:1], found Unit[]`，`densify` 也无效；`bucket` 强转后 ladder 从 1.07 掉到 0.63。字段列表里出现 ≠ 该区域可用（§15.6）。
31. **基本面「绝对水平」族的瓶颈是信息量，不是量纲**：AMR fundamental28 13 条单腿最高 0.51，EUR analyst9 7 条最高 0.49；把金额除以 `cap` 只从 0.49 抬到 0.52。别指望归一化能救弱信号（§16.6）。
32. **正交腿的 `ts_rank` 窗口越长，prod corr 越低、Sharpe 反而略升**：60/126/252 → 0.7232/0.7184/0.7155（S 1.82/1.73/1.80）。慢变量更能与高频价格结构脱钩——这是免费的一刀。
33. **跨族腿不要求单腿强**：20 条跨族候选里只有 2 条单腿 FULL S > 1.0，其余 0.3–0.7，但当混腿素材完全够用。**反过来，强腿不一定能混**：`model250` 的 ML 综合分（单腿 0.46）混进 4 腿骨架把 Sharpe 从 1.78 砸到 0.72。
34. **成功提交的 POST 次数是失败的 20–80 倍**：FAIL 通常 1–3 次 POST 就给 403；成功要 40–80 次 200 才转 `ACTIVE`。`max_posts ≥ 60`，且循环内每 5–10 次查一次 `GET /alphas/{id}`，见 `ACTIVE` 立刻收工（§7.7.2 坑五）。
35. **PASS 之后永远读不到 prod corr 的数值**：判定书只在 FAIL 时回传数字，ACTIVE 上 `is.prodCorrelation` 恒 0.0。报告里只能写"已过线"，不能写具体值（§7.7.2 坑四）。
36. **质量优先于数量，别"为了交而交"**：质量差的因子交多了会把 Value Factor 打到 0.10，之后交再多也救不回来。只看 **Fitness / Margin / Returns / Drawdown**：**Fitness ≥ 2.0 才交**（2.5+ 才是好的 regular alpha），**Margin ≥ 10‱**（30‱+ 更佳），DD > Returns 直接否。平台 `LOW_FITNESS=1.0` 只是允许提交，不是值得提交（§5.1.1.1）。
37. **新 onboard 字段攒满 500 天之前高风险，但「必拒」是本地保守先验**：提交时 `LOW_DURATION = 可回测天数 / 500`，而这一项在 QUICK/FULL 的 `is.checks` 里**完全不出现**（2026-11-13 实测 analyst15 `ebg_sector_18mo_marketcap_percent`：仅 50 天历史，S 2.05 / F 2.22 / Margin 65.5‱ 全绿，提交仍被拒）。选字段时用快照 `dateCreated` 年龄先卡 `≥ 500 天`，`preflight` 也会用字段年龄提前阻断。**修正（2026-12-16）**：410–420 天字段实测提交成功（原则 226）；50 天必拒、**410 天灰区只能真提交判定**，禁止仅凭年龄判候选死刑。
38. **开工第一件事是列主题，并按「倍率 × 可达性」选战场**：先 `python scripts/preflight.py --themes`（`MATCHES_THEMES` 的 `themes[].name/multiplier` 是唯一窗口，`/themes` 404；零额度），记下每个主题的 `multiplier / region / delay / universe / result`。**主题外跑出来的 alpha 一律没有 multiplier**（判定书 `Theme EUR/D1 TOPCS1600 Theme does not match with multiplier of 2`）。主题为空、多个同倍率难分、或用户指定区外 → **停下来问用户**。`gate_report` / `preflight` 默认把「主题已生效但未命中」当阻断，复盘时用 `theme=False` / `--no-theme` 关闭。完整 SOP 见 §8.5。
39. **开挖前先检索社区与历史库，骨架按插槽扫描而非照抄单一模板**：先 `python scripts/kb.py search <关键词>` / `kb.py pull "ATOM template" -n 10` 把论坛最新模板入库，再按 `compare_op ∈ {subtract, divide, vector_neut} × ts_op ∈ {ts_mean, ts_rank, ts_zscore} × (d1,d2) ∈ {(5,60),(20,120),(20,250)}` 做插槽扫描（至少 9 条），不要只跑 `vector_neut+ts_mean` 一种。调优旋钮见 `references/templates-core.md` §4.1.4：提 Sharpe 用降噪/rank，降换手用 hump/clamp/加长窗口，提覆盖用 `ts_backfill`（仅限稀疏基本面/新闻，勿用于价量）。
40. **QUICK 模式 alpha 不能提交**：`POST /alphas/{id}/submit` 直接 `400 {"detail":"Cannot submit QUICK mode alphas"}`。选中候选后必须用 **FULL 模式重跑同一表达式**再交（2026-11-14 实测 `zqdX6a0R` → FULL `vRAa38Jb`，指标完全一致，约 4 分钟）。
41. **主题闸门：命中任一主题即放行**：同名 `MATCHES_THEMES` 会同时出现 PASS 与 WARNING 多条，WARNING 只表示"那条主题不适用"。实测 `vRAa38Jb` 同时 PASS `EUR/D1 TOPCS1600`(x2) + `EUR/D1/ANALYST Pyramid`(x1.3)，另有 `GLB/D1 Power Pool` WARNING —— 按"有 WARNING 就阻断"会误杀 x2.3 的 alpha。`theme_blockers` 已改为「有任一 PASS 直接返回空」。
42. **低换手族用 `--no-quality` 显式豁免 Fitness 线**：`F = S × sqrt(|Ret| / max(TO, 0.125))`，TO ≈ 2% 时分母恒为 0.125，F ≥ 2.0 等价于要求 Ret ≥ 19%，该族结构性不可达。等价质量判据改为 **Margin ≥ 30‱ 且 DD < Ret**，提交时用 `python scripts/submit_one.py <id> --no-quality --do-submit`。
43. **倍率可以叠加，一次提交最多吃两张牌**：`npaZdvR3` 同时 PASS `EUR/D1 TOPCS1600 ×2.0` + `EUR/D1/FUNDAMENTAL Pyramid ×1.1` = **×3.1**。⇒ 选字段时优先选能同时命中「区域主题 + 类别主题」的族（EUR 里就是 analyst / fundamental），而不是纯价量（只有 PV Pyramid ×1.1）。
44. **ATOM 双平滑骨架有换手死锁，换手 <8% 就是骨架死了**：`vector_neut(ts_mean(F,20), ts_mean(F,250))` 的 TO 恒在 2–5%，换字段、做归一化都不动（2026-11-15 六条对照实测：归一化前后 TO 全在 3%–5%，Sharpe 的跳动只是改单位后的随机重排）。**换成 `rank(ts_delta(F,63))` 才能解开**（同字段 TO 3.9%→13.8%、S 0.56→0.63、F 0.39→0.48，三项同时改善）。判据顺序：**先判 TO，再看 S**；TO 抬起来但 S 归零（`ts_zscore`/`ts_rank` 版）是"指针在抖没有信息"，不算改善（§8.5.3）。
45. **换公式管换手，换字段管分数**：同一 `ts_delta63` 骨架下 8 个加工字段的 S 差 2.2 倍（GLB model109 族 1.31 / 1.09 / 0.87 / 0.78 / 0.61 / 0.59），而 TO 全落在 7%–18%。⇒ 卡在低换手时改骨架，卡在低分数时换字段，两件事不要混着试。
46. **平台 `SELF_CORRELATION` ≈ 本地日收益相关 + 0.086，不是 +0.015**：`mLearjak6` 本地 0.658 → 平台 **0.7408**（拒）；`npaZdvR3` 本地 0.586 → **0.6754**（过）。旧标定低估 5.5 倍，按它选点必然被拒。**选点规则：本地 max corr ≤ 0.61**。主题内的优先级是「**相关 > 指标**」——指标更好的那条常常过不了相关（§8.5.4）。
47. **子区检查只存在于 GLB；两个区域的病根不同，方案不能互借**：EUR 判定书只有 7 条检查（无 AMER/EMEA/APAC），病根是 **2Y/ladder**；`cashflow_op/assets` 的 2Y 天花板实测 0.92–1.04，低拥挤筛选下只有 `analyst15` 能供 ladder——但放开全部字段后 `analyst39_atanbvps` 在 MARKET/SECTOR 下 2Y **2.02**（§27），是第二个能供 ladder 的族（只是 S 天花板 0.78）。GLB 多三道子区闸门，病根是 **分区偏科**（基本面族 AMER 天花板 ≈0.68，改公式无效，唯一手段是混入价格反转腿，但会撞换手与 prod corr）。⇒ 在 GLB 讨论"美洲过不过 1"对 EUR 无意义。
48. **模板不可跨区域迁移，要先在目标区域做骨架对照扫描**：`ts_delta` 在 GLB 提换手提 Sharpe，但在 EUR 把 `anl15` 从 S 1.35 打到 0.50（2Y 反而 1.79–1.83 仍在）——因为 a15 的信号是**水平量**，取增量等于丢掉水平信息。而 EUR 的 decay 200 会把快模板的换手全部吃掉（TO 只从 2.35%→2.91%），因为 EUR 的 `HIGH_TURNOVER` 0.7 根本不紧。⇒ **先跑 5–7 个骨架 × QUICK 的对照扫描（同字段同参数），再扩字段**，别把 A 区的结论搬到 B 区。
49. **阶是「加工方式」，不是经济逻辑**（2026-11-17 论坛归纳，§13）：零阶预处理 → 一阶 `ts_*` 提信号 → 二阶 `group_*` 去暴露 → 三阶 `trade_when` 门控，四类是**算子族边界**而非金融理论。一条没有经济含义的表达式跑完三阶，只会得到一条过拟合且好看的表达式。⇒ 先选故事，再定层次。
50. **三阶是精炼器不是生成器，默认不开**：论坛实测有作者逐层拆掉三阶结构后 Sharp 0.67→0.85；另一作者流程「默认只跑到二阶，三阶手动触发」。启用三阶的唯一正当理由是「信号已成立，但 turnover / regime 有问题需要修剪」，且**必须保留二阶结果作对照**才能判断这层有没有用（§13.4）。
51. **跨阶污染能在仿真前拦掉，且必须拦**：二阶/一阶算子包裹 `trade_when` = 三阶结果被重套，表达式越滚越长而指标不动。`python scripts/stage_check.py "<expr>"` 已做成闸门并接进 `simulate_batch.py`（**登录前**运行，零额度）。同时检查算子复杂度预算（默认 8.0）与同算子重复（默认 ≤2 次）——后者拦 `zscore(zscore(x))` 这类无意义嵌套。
52. **`group_neutralize` 不总是对，判据是「你要相对同行的溢价，还是全市场的稀缺度」**：对行业性极强的字段（借贷紧张度、做空拥挤、监管敏感行业），neutralize 会把这个行业「本来就该贵」的截面信息一起抹平。§10-6「SUBINDUSTRY 通过率最高」是统计口径的通过率，不是无条件规则。⇒ 这类族先跑 `group_rank` 与 `rank` 的对照再决定（§13.3）。
53. **二阶套二阶 = VF 断崖**（论坛 VF 0.5→0.13 反例）：为过相关性检测而叠 `group_rank(group_rank(...))` 会产生严重过拟合的表达式，VF 直接从 0.5 掉到 0.13，之后交再多也救不回来。**鼠鼠 VF 0.1→0.98 的核心操作就是停止二阶套二阶，只跑一阶**（2026-11 论坛热帖）。
54. **一阶 3 算子以内是稳定性最优**：VF 0.1→0.98 作者经验——把表达式算子限制在 3 个左右且只用到二阶，VF 和 combined 持续提升到 3.13。**算子越多 ≠ 信号越强**，论坛实测堆 5–6 个一阶算子会让 robust 和 prod corr 双双变难看。
55. **真正要盯的是近两年 PnL 走势，不是 IS Sharpe/Fitness 绝对值**：高 VF 作者（VF 0.98）的经验——IS Sharpe 低于 1.5、fitness 低于 1 但近两年 PnL 稳定上升且无大幅回撤的 alpha 也值得提交。**IS 指标只是"允许交"，不是"值得交"**。OS 才是真考。
56. **混信号不是原罪，是强逻辑的来源**（论坛 2026-11-20）：两个不同 dataset 字段用二元操作符组合（`divide`, `subtract`, `vector_neut`）才是真正的混信号——1+1>2 的来源。坏混信号是"给好 alpha 加无关噪音刷塔"，已被平台算法识别限制。强混信号举例：Fundamental + Sentiment（基本面+情绪）、News + PV（新闻+量价）、Earning + Analyst（盈利+预测偏差）。
57. **因子质量提升 ≈ 主题倍率提升**（VF 0.5→0.91 血泪史）：作者某天没有一阶因子可交，payment 立即陷入低谷；拿到新主题时 payment 再次拉高，但**一阶因子的质量提升有时会接近主题倍率的提升**。⇒ 质量是长期复利，数量是短期救济，别为了主题倍率放弃质量。
58. **"低 alphaCount + ≥500 天"只保证能提交，不保证有预测力**（2026-11-23 EUR analyst10 20 条实测）：零 alphaCount 全灭后换 `1≤alphaCount≤10 且 ≥500 天` 的 analyst10（866 候选、cov≈1.00、875 天），最好 S 1.16 / F 0.49 / 2Y 0.22，全部未过线；S 最高的（1.08）2Y −0.33，2Y 最高的（1.23）S 只有 0.62。⇒ 冷门是**准入条件**不是 alpha 来源；EUR 的 2Y/ladder 只有 analyst15 能供，而 analyst15 冷门 cov=0.5 且核心已被 ACTIVE 占用，形成死结。见 ledger §22–23。
59. **`stage_check.py` 的 `anl*` VECTOR 前缀规则已修正**（2026-11-23）：原规则对 `anl*` 整前缀报警，但快照实测 anl* 中 MATRIX 3685 / VECTOR 1023，VECTOR 全是 `*_past_det_*` 明细字段（analyst ID / 时间戳 / 标志位）；analyst10/15 的 `pred_surps`/`innovation_score`/`revise_*` 全是 MATRIX，可直接 `ts_mean`/`ts_delta`。现仅 `_past_det_`/`_det_` 等明细标记才报警。若看到旧报告里 analyst10 字段的 VECTOR 警告，那是误报。
60. **EUR ×2.0 里「ladder 过线」与「低相关」没有交集**（2026-11-24，41 QUICK）：未占用的 `anl15_ebt_gr_18_m_mean`（2Y 1.53）/ `anl15_cps_gr_18_m_mean`（2Y 1.39）相关优于已占用的 bps 载体，但混入 cfo 后 ladder 2.04–2.23 的同时本地 max corr 升到 0.72–0.73（平台 ≈0.81）；把 cfo 降到 0.15–0.25 并换低相关上修腿后 corr 降到 0.586–0.594，ladder 却掉到 1.15–1.51；industry 分组同样杀 ladder。⇒ 三条 ACTIVE 已占满该骨架，停止调权重/分组，不要再看 analyst15+cfo/sal 的权重微调（§25）。
61. **论坛模板跨区三次全败，价值在方法论不在公式**（2026-11-24，中英文论坛 436 帖检索 + 28 QUICK）：① 分析师「水平×交叉 4 周差分」在 DEU/TOP500 有效（2Y 0.89→1.77），照搬到 EUR/TOPCS1600（analyst7 的 `现值−_4wks_ago`）best S 仅 0.81、2Y 多负；② 「双尺度残差复合体」（GLB EMEA S2.64）用原始 analyst15 载体照搬，best S 0.27、TO 1–2% 死锁——它依赖行业回归残差 Res 与交叉分组，不是通用公式；③ `ts_min_diff` 慢速骨架在 EUR 平台**算子不可用**（`ts_min_diff`/`ts_min` 均报 unknown）。⇒ 论坛具体表达式必须先在本区做骨架对照，不能直接套；真正可迁移的是预注册杀死线、2Y 分年诊断、「双尺度分组交叉」的思路。见 ledger §26。
62. **`ts_min` / `ts_min_diff` 在 EUR/D1 平台不可用**（2026-11-24 实测，16 条全 ERROR）：论坛慢速价值骨架 `ts_min_diff(winsorize(ts_backfill(F,120),4),5)` 及等价展开 `F−ts_min(F,N)` 都报 `inaccessible or unknown operator`。与原则 23（算子跨区不可用）同类，列入 EUR 算子黑名单。另 EUR 的 fundamental23 字段用裸名（`equity`/`cashflow_invst`），无 `fnd23_` 前缀。
63. **EUR/TOPCS1600"数据族穷尽"只在低拥挤筛选下成立；放开全部字段后相关瓶颈解除**（2026-11-24，约 50 QUICK）：取消 cov≥0.7/低 alphaCount 三道筛选后，成熟 MATRIX 从几十个扩到 **4,794 个 / 15 dataset**。新族与 ACTIVE 的日收益相关 **max ≤0.29、多数 <0.15**（对比 analyst15+cfo 骨架的 0.72–0.73）——⇒ "EUR 数据族穷尽"是筛选造成的假象，放开后**相关性不再是瓶颈**。但 4 批实测后 S 与 2Y 仍不同条：`analyst39_atanbvps`（2Y 2.02、S 0.64–0.78、TO<1% 年度慢变量）与 `a4_epsspread`（S 1.16、2Y 0.90、TO 14%）频率错配无法混；新族 ESG/违约概率/修正动能全灭。⇒ 真正缺的是**中频（TO 5–15%）且 S>1.2、2Y>1.6 的主腿**，不是相关性。见 ledger §27。
64. **年度更新慢变量（TO<1%）的 S 有结构天花板，且 group_rank / 一阶变换都会破坏它**（2026-11-24）：`rank(anl39_atanbvps)` 的 2Y 2.02 / SubU 0.85，但 S 锁在 0.64–0.78；`group_rank(...,industry)` 把 S 0.78→0.31、2Y 1.80→−0.01（价值信号是全市场稀缺度，行业内化抹平信息，原则 52 再证）；`ts_rank`/`ts_zscore`/`ts_delta` 把 2Y 2.02→0.63–1.0；混中频腿（TO 14%）把 TO 压到 2–3%、S 掉到 0.2–0.76。⇒ 这类字段只能当"2Y 稳定器"低权重配，不能独立交付，也不要试图提 S。
65. **`fields_{region}_{universe}_delay1.json` 快照有 10,000 条硬截断，"本区没字段了"通常是假象**（2026-11-24 EUR 实测 173 dataset / 快照只覆盖 97）：`GET /data-sets?instrumentType=EQUITY&region=EUR&universe=TOPCS1600&delay=1` 列全量，再按 `dataset.id` 用 `fields_of_dataset()` 补拉（34 个新 dataset / 12,456 字段）。但补拉后先卡 `dateCreated ≥ 500 天`——`analyst_revision_horizons`、`analyst_consensus`、`earningscall_sentiment`、多数 news 族**全部字段 onboard 不足 500 天，当前不可提交**；真正可用的新增集中在 `fundamental28`/`pv87`/`fundamental6`/`model26`/`risk62`/`sentiment21`/`model77`/`model39`（§28）。
66. **EUR 首个合格中频主腿是 `rank(mdl39_d1_val_mo_region_rank)`（model39 Val-Mo），S 2.81 / F 2.83 / TO 11.31% / 2Y 1.90 / corr 0.21 / ×3.3 主题，但被 SubU 1.14/1.49 与 CONCENTRATED_WEIGHT FAIL 双闸门拦下**（2026-11-24，15 变体）：`LOW_SUB_UNIVERSE_SHARPE` 的 limit ≈ **0.53×S**，高 Sharpe 反而抬高门槛，过线需 `SubU/S ≥ 0.53` 而该族恒在 0.40–0.42；`truncation` 0.08→0.04 指标完全不变（平台钳位），`scale()` 连续化无法修 CW，`group_rank` 把 2Y 打到 0.68（价值族行业内化第三次证伪，原则 52）。混 `mdl30` surprise 到 0.4/0.6 时 SubU 比例升到 0.944 仍 FAIL，且主腿权重已降到 30%——**Val-Mo 骨架单独不可交付，只能在放弃主腿地位的前提下混腿**（§28）。


67. **`CONCENTRATED_WEIGHT`（CW）在整数排名字段上的根因是并列权重，不是"平台结构性判定"**（2026-11-24）：EUR `mdl39_d1_val_mo_*` 是 1–100 整数排名，1600 股中每档约 16 股并列 → 单腿与混腿 CW 恒 FAIL；同 dataset 的浮点版 `region_value_momentum_rank_float` 单腿 `rank()` **CW PASS**，指标几乎相同。带裸连续字段的变体首次让 CW 暴露数值 **0.484 vs 0.1**（远超阈值）⇒ CW 是**实际单股权重过高**，可数值定位。修复手段必须是"让输入值连续"或"truncation 真正生效"，`rank(V + ε*B)` 只要 V 是整数且占主导就无效（ε 加到 1.0 仍 FAIL）。注意平台对 truncation 0.08→0.04 钳位不改指标，所以不能靠它修 CW。见 ledger §29。

68. **"混腿修闸门"会撞 `LOW_DURATION` 死锁：能修 CW 的连续字段常是新字段（<500 天），年龄够的字段多是整数排名**（2026-11-24 EUR）：`mdl39` 中频主腿被 SubU + CW 双闸门拦下；混 `anl39_atanbvps`（SubU/S>1.0、2Y 2.02）在 0.5/0.5 时 SubU 1.42/1.35 PASS、Ladder 2.24、S 2.54 / F 2.43、本地 corr 0.243、主题 ×2.0+×1.3+×1.3 全过；换浮点版 `region_value_momentum_rank_float` 后 CW 也 PASS，FULL `leao1Rv7` 七项全绿——但该字段仅 **419 天**，`LOW_DURATION` 提交必拒。而所有 ≥500 天的 val_mo 字段（`mdl39_d1_*` 1668 天）都是整数排名、CW 无解。⇒ **混腿前先查 `crowding_prior()['min_age_days']`，把 <500 天的"全绿候选"直接排除，别浪费 FULL 额度**；给出「等字段满 500 天」或「找同龄连续字段」两条明确路线。见 ledger §29。


69. **"能修 CW 的字段太新、年龄够的字段修不了 CW"是选池问题，不是死锁：正确解法是换到「连续值且 ≥500 天」的整族**（2026-11-25 EUR）：`model39` 的 float 版 419 天（CW PASS 但 LOW_DURATION 拒）、`mdl39_d1_*` 1668 天（整数并列 CW FAIL）看似无解；但扫全字段后 `model77` QVM 族给出 `mdl77_qvm_eur_composite`——**连续值 + 1516 天 + ac 8 + cov 0.891**。上一轮判它"在 EUR 反向"（S −2.35）是没试取负：`rank(-x)` 与 `-rank(x)` 都得到 S 2.35 / 2Y 1.63 / CW PASS。混 `anl39_atanbvps` 0.5/0.5 后 FULL `xAlqRmAN` S 2.15 / F 2.00 / TO 7.3% / SubU 1.21/1.14 / Ladder 2.13 / corr 0.312 / 主题 ×2.0+×1.3 / 年龄 1516+1243 天，**preflight GO**。⇒ 遇到 §29 的死锁先做一次「连续型价值动量字段」全池筛选（本轮 298 候选），别急着等字段满 500 天。另注意：正 S 为负的价值族（Value Analyst / Valuation Rank / Earnings Valuation / rvm_pe_wt 等）在 EUR 普遍反向，取负是标配动作。见 ledger §30。

70. **提交额度是稀缺品，仿真额度是消耗品 —— 两者必须分开管**：提交 1 条/天（声明 ③），仿真 5000 条/天且**当天清零不结转**。2026-12 之前的利用率不到 10%，等于每天扔掉 4500 条额度。"怕烧额度所以少跑"是彻头彻尾的误解：真正的风险是撞 `PROD_CORRELATION`，而那靠 `GET /alphas/{id}/correlations/prod` 预筛解决，不靠少跑。⇒ **默认行为是铺量 + 并发，把额度跑到接近 0**；手写 20 条就收工 = 浪费。见 §8.6。

71. **吞吐靠两件事：并发批次 + 矩阵生成；而并发会被 30 次/分钟的请求闸门反噬**：平台允许同时 8 个多仿真（在飞 80 条），实测并发 4 时单批 10 条耗时 **1.6–4.0 分钟**、吞吐 **10–25 条/分钟**、跑完 5000 条约 3.5–8 小时。但除仿真额度外还有 `X-RateLimit-Limit-Minute: 30` 的请求上限，所以"每轮全量轮询所有未完成仿真"（10 条 × 5 秒 = 120 次/分钟）会把自己撞死；`wait_many` 用**代表性轮询 + 一次性扇出**把请求压到 O(轮数+条数)（实测 12 条规模 92 次 / 23 次/分钟）。⇒ 每轮结束要看脚本打印的「HTTP 请求 M 次/分钟」，M>30 就把 `--concurrency` 降回去。

72. **`signed_power(rank(x), p)` 的 p 是「截面集中度」旋钮，不是形状参数**（2026-12-12 AMR 低换手价值锚族实测，同一表达式只改 p）：p=4 → S1.83/F1.74/TO8.3%/Ret11.3%；p=8 → S1.89/F1.97/Ret13.5%；p=10–12 → **F1.99 峰值**；p=14 → S 回落 1.80、DD 升到 11.3%。即 **p 单调抬 Ret（11.3%→15.0%）、温和抬换手（8.3%→10.1%）、Sharpe 在 p≈8 见顶**。与原则 43 合读：**时间轴平滑（decay / ts_mean）杀信号，截面轴集中（p）抬收益，是两个不同维度**——"调参无效"的结论只在时间轴成立。见 §8.3.1 与 ledger §19。

73. **换中性化是零成本降相关，而且常常顺带抬 Fitness**：同一表达式 p=8 时 SECTOR（S1.85/**F2.01**/TO7.6%/Ret14.8%/Margin39‱）优于 INDUSTRY（S1.89/F1.97/TO9.1%/Ret13.5%），SUBINDUSTRY 1.45、MARKET 1.53 明确更差；同时 SECTOR 版与 INDUSTRY 版的相关从 **0.96 掉到 0.86**。⇒ 「既要指标又要独立性」时优先试 SECTOR。边界仍按原则 52：价值/质量族可用 INDUSTRY/SECTOR/SUBINDUSTRY，**别碰 STATISTICAL**。

74. **原则 42 的「低换手族 F≥2.0 结构性不可达」只在 TO ≤5% 段成立**：2026-12-12 AMR 实测，同一价值锚族把 TO 抬到 7.6%、Ret 抬到 14.8% 后 F = 1.85×√(0.148/0.125) = **2.01**，拿到该区域首批 F≥2.0 的候选。⇒ 这一族真正的杠杆是「**TO 抬过 12.5% 地板 + 抬 Ret**」，不是"降换手"；只有 TO 仍卡在 2–5%、Ret 天花板 <19% 的族才适用原则 42 的 `--no-quality` 豁免。

75. **账面条数 ≠ 可交条数：要连过三道筛（FULL 模式 / 占位去重 / 有 PnL）**（2026-12-12 AMR，1104 条唯一表达式）：零 FAIL 38 条 → 剔除 28 条 QUICK（平台 400 拒交，原则 40）→ FULL 10 条 → `SELF_CORRELATION` 逐条占位（交一条，簇内 >0.7 全废）→ **只剩 2 条**。盘点用 `python scripts/stock_take.py --results-dir <批次> --pnl-cache <缓存>`，本地闸门 **0.614**（= 平台 0.7 − 0.086，原则 46）。同一赌注换 p / 换中性化 / 换相邻骨架，**整簇只算 1 条** —— 这就是"再换一个排列永远拿不到第二条赌注"的量化版本。见 §8.3.1。

76. **同簇内选哪一条，看「与已交 ACTIVE 的相关 + Margin + DD」，不看 F 的小数点**：F 2.01 / 2.00 / 1.99 的三条 p 族彼此相关 0.85–0.99，等于同一注；此时该交的是 SECTOR 版（与 55 条 ACTIVE 最大相关 0.49、Margin 39‱、TO 7.6%），而不是 F 略高但拥挤的那条。⇒ 簇内排序口径 = **独立性 × 成本覆盖**，F 只用来确认过线（阈值见原则 36）。

77. **QUICK 模式不输出主题与金字塔检查，用它探主题必然假阴性**（2026-12-12 实测，两次独立验证）：同一 payload 跑 QUICK 只有 7 项 checks（`LOW_SHARPE` / `LOW_FITNESS` / `LOW_TURNOVER` / `HIGH_TURNOVER` / `CONCENTRATED_WEIGHT` / `LOW_SUB_UNIVERSE_SHARPE` / `LOW_2Y_SHARPE`），跑 FULL 有 31 项且**多出** `MATCHES_THEMES` / `MATCHES_PYRAMID` / `MATCHES_CLASSIFICATION` / `MATCHES_COMPETITION` / `CLUSTER_TEST` / `POOL_ORTHOGONAL` / `REVERSION_COMPONENT` / 全套 `HT_*` / `OSMOSIS_ALLOCATION`。实证：400 条 QUICK 记录里含 `MATCHES_THEMES` 的**为 0**。⇒ **要用探针看区域主题，必须 FULL**（QUICK 探针只能看 S/TO/子区/2年，看不到倍率）。`preflight.py --themes` 之所以能反推主题，靠的正是历史 FULL/ACTIVE alpha 的 checks。

78. **主题面板是全局的、跨区域一起评估，所以「哪个区域有主题」可以用一条 FULL alpha 看全**：USA/TOP3000、USA/TOP1000、EUR/TOP2500、ASI/MINVOL1M 各跑一条最简 `rank(-1*ts_delta(close,5))` FULL，四者的 `MATCHES_THEMES` 都只出现 `AMR/D1 Theme`(WARNING) 与 `ASI/D1 Power Pool Dec`26`(WARNING/PENDING)，**USA 与 EUR 区域一条主题都没有**。也就是说 2026-12-12 的生效主题集合就 5 条：AMR/D1 ×2.0 + AMR/D1/MODEL ×1.6 + AMR/D1/PV ×1.4 + AMR/D1/INSIDERS ×1.3 + ASI/D1 Power Pool Dec`26 ×1.0。⇒ **「换区域提高可交条数」在主题倍率这一层是死路**：离开 AMR 就没有任何区域主题，只剩 ASI 的 ×1.0 Power Pool（且额外带子区/2Y 闸门）。

79. **AMR 主题倍率的实测累计值 = 2.6**（原则 43「倍率可叠加」在 AMR 上的落地）：`MATCHES_THEMES` 的 PASS 项自带 `multiplier` 字段，`A1eLN8WE` 为 `2.6`（= AMR/D1 2.0 + AMR/D1/MODEL 1.6），`9q8l7Zkq` 为 `2.4`（= 2.0 + PV 1.4）。⇒ AMR 里选族的优先级排序由倍率决定：**hit 上 MODEL 金字塔（分析师预测类）比 PV 金字塔多 0.2 倍率，比 INSIDERS 多 0.3**；三个金字塔是否命中由字段所属数据集决定，所以「同样的表达力，优先选 analyst/model 族字段」。


---

## 11. 自进化机制

每次与 BRAIN 交互（提交、查询、分析）后，AI 应把新发现写回本 SKILL，使其随实战经验持续进化。

### 11.1 触发条件

以下任一情况发生后，运行一次 `scripts/evolve_skill.py`：

- 提交了一个或多个新 alpha
- 批量回测了一批 alpha
- 查询了 alpha 状态并发现变化（如 UNSUBMITTED → ACTIVE，或被拒绝）
- 发现了新的字段可用性/失效模式

### 11.2 运行方式

**前提**：设置 `WQ_BRAIN_USERNAME` / `WQ_BRAIN_PASSWORD`，或在 skill 目录下放置未跟踪的 `credential.txt`，内容为 BRAIN 账号密码 JSON 数组：

```json
["your_username", "your_password"]
```

```bash
# 1. 预览：生成建议追加的 markdown 片段，不修改任何文件
python scripts/evolve_skill.py

# 2. 提交：追加到 SKILL.md 并更新 alpha_db.json
python scripts/evolve_skill.py --apply

# 首次全量快照时限制 PnL 抓取数量（默认 60，避免 500+ 次串行请求）
python scripts/evolve_skill.py --max-pnl-fetch 30
```

> 注意：**不带 `--apply` 的预览模式不会修改 `alpha_db.json` 和 `SKILL.md`**，你可以先审查再提交。脚本仅依赖 `requests` 和 `numpy`，**不需要 `wq-bus` 项目代码**。数据文件已随 SKILL 分发。
> `alpha_db.json` 现以 `[[date, value], ...]` 存 PnL；旧的纯 float 列表仍可读取（退化为按位置对齐）。

脚本会：

1. 拉取 `/users/self/alphas`（分页）获取全部 alpha。
2. 与本地 `alpha_db.json` 对比，找出 **新增** 或 **状态/指标变化** 的 alpha。
3. 对新 alpha 抓取 `recordsets/pnl`，计算与已有 ACTIVE alpha 的 **日收益相关性**。
4. 自动生成经验条目（指标评价 + 相关评价 + 表达式摘要）。
5. 第一次运行输出**批量快照**；后续运行输出**增量条目**。
6. `--apply` 模式下把条目追加到 `## 12. 实证记录（自动更新）`，并保存本地 `alpha_db.json`。

### 11.3 AI 应如何整理经验

脚本输出后，AI 需要**人工判断**哪些条目值得永久写入 SKILL：

- **保留**：高 Fitness 低换手的成功案例、新的低相关信号簇、意外的失败模式。
- **精简**：大量重复的同一信号簇条目应合并为一句话规律。
- **更新模板/阈值**：如果多次发现某个字段/模板失效，应回到第 4、5、6 节更新。

### 11.4 数据结构

- `alpha_db.json`：本地 alpha 快照库，包含状态、指标、表达式、PnL。该文件会包含个人研究记录，默认被 `.gitignore` 忽略，不应提交到公开仓库。
- `SKILL.md`：最终人类可读 playbook；第 12 节只留决策级结论索引，完整实验记录在 `references/empirical-log.md`。

## 12. 实证记录（已迁至 references/empirical-log.md）

完整记录（含原始指标表与推理链）见 `references/empirical-log.md`。
这里只留**决策级结论**——做判断时看这一页就够，要追溯证据再翻文件。

**运行前先查 `references/ledger.md`（结论账本）**：

```bash
python scripts/redflag.py <字段关键词>        # 这个字段试过没、结论如何
python scripts/redflag.py --region IND --open # 该区还有哪些族没关闭
```

账本按 region × dataset 一行一条，状态 `CLOSED`/`BLOCKED` 命中时退出码为 1。
散文留在 empirical-log，机器可查的结论只在 ledger——**两份不要混，改结论只改 ledger**。

| 日期 | 实验 | 一句话结论 |
|---|---|---|
| 2026-08-13 | cap 回归中性化模板挖掘（YPvlEl0l 提交 ACTIVE） | `bucket(cap)` 回归中性化可产出 ACTIVE；模板能复用，但字段要换族 |
| 2026-08-13 | bucket(cap) × 期权 breakeven × OI 模板挖掘（GrGmXvwx 提交 ACTIVE） | 期权 breakeven × OI 组合可提交；单腿期权数据命中率极低 |
| 2026-08-16 | mdl77_2gdna_actrtn12m × ROE × 资产负债率（VkGQxanA / QPGRvdV5 提交 ACTIVE） | 双基本面腿（ROE × 资产负债率）稳，但同族复用会撞 SELF_CORRELATION |
| 2026-10-29 | 按最新官方文档对齐 API 层（顾问权限） | `OPTIONS /simulations` 才是 settings 权威来源；文档正文会过期 |
| 2026-10-29 | 内置模板 A–F 首次全量实测（顾问账号 USA TOP3000 D1） | 模板本身不保证过线；数据集一致性优先于模板美观 |
| 2026-10-30 | 历史库反查：哪个模板最容易产出可提交 alpha（127 条样本统计，零仿真消耗） | **腿数**才是分层维度，不是数据类型；单腿命中率 5.8%、双腿 33% |
| 2026-10-30 | 存货重跑反证：9 条已过线存货全部掉线（消耗 9 次仿真） | `OLD_SIMULATION=FAIL` 的存货重跑 9/9 全灭（平均 −0.42 Sharpe），存货只能当骨架 |
| 2026-10-30 | 门槛核对：数值未提高，但发现 Power Pool 低门槛通道 | 数值门槛没变；发现 Power Pool 低门槛通道（Sharpe ≥ 1.0） |
| 2026-10-30 | IV skew × ROE（模板 G）优化：Fitness 解法与「换字段」的边界 | Fitness 贴线时先换 neutralization，别先动 decay |
| 2026-10-30 | 提交 E560gqE1 失败：PROD_CORRELATION 0.8045 硬否决，以及「403 响应体才是判定书」 | **403 响应体才是判定书**；本地护栏对 prod corr 无预测力 |
| 2026-10-30 | 换数据源两轮 20 次仿真：0/20，以及「冷门字段」假说的破产 | 20 次仿真 0 命中；「冷门字段 = 好机会」是伪命题 |
| 2026-10-31 | 豁免路径实跑：本账户已饱和，IS 与相关性互斥 | 本账户在已知数据族已饱和：IS 与相关性互斥，无法同时满足 |
| 2026-10-31 | Power Pool 形状的结构性洞察：(A−B)/mean(A,B) 是 ≤3 字段下的唯一高 Sharpe 结构 | `(A−B)/mean(A,B)` 是 ≤3 字段下唯一高 Sharpe 结构 |
| 2026-11-03 | 社区 ARC/GLB 模板复现：GLB 结构性不可达，EUR 打通后被 PROD_CORRELATION 否决（7 批 47 次仿真） | GLB 的 EMEA 门槛不可达（13 次最高 0.77）；EUR 靠"平滑对冲腿 + 收窄窗口"打通，但 ladder 0.88 与 prod corr 0.8314 双双 FAIL |
| 2026-11-04 | GBR/TOP700 价格反转族改造：`ts_rank` 窗口 22→126 是决定性杠杆，加 52 周高/均线相对腿（alphaCount 9–50）后 S 0.82→1.78 | 窗口长度比 decay 重要得多；**GBR 大盘是反 52 周高点**（该腿须反号）；QUICK 的 Sharpe 在 GBR 系统性高估 0.45，定稿必须 FULL |
| 2026-11-04 | `PROD_CORRELATION 0.7621` 被拒后换族混腿：三族 20 条单腿实测 + 权重 sweep，最终 65% 价格族 + 35% `pattern_scores` → **`ZYQbbVnj` ACTIVE**（S 1.78 / F 1.51 / ladder 2.07） | **prod corr 是族级判定，唯一旋钮是正交族权重（每 5% ≈ −0.03）**；65% 是 `PROD_CORRELATION ≤ 0.70` 与 `IS_LADDER ≥ 1.58` 的唯一交集；正交腿 `ts_rank` 窗口越长 corr 越低且 Sharpe 不降 |
| 2026-11-05 | `fnd6_miisa`（少数股东损益）跨数据集混腿：单腿最好 0.88，4 腿混合 `RREAx3Na` 提交 **ACTIVE**（S 2.24 / F 1.14 / TO 33%，prod corr **0.6761**） | **USA 无 `fnd6_miisa`，只能跑 EUR/ASI/CHN/GBR/DEU**；EUR 的 fundamental6 只剩 NCI 一支，分母必须借 fundamental23（`equity_to_equityholders`）；该混合对 decay 敏感（d10→d6 时 S 1.75→2.24、ladder FAIL→PASS），`ts_backfill(...,60)` 可白赚 0.07 Sharpe |
| 2026-11-06 | 用户原式 `trade_when(vec_count(buyside_attendance_count)>0, rank(operating_cash_flow), -1)` 2014–2020 全亏、2020 后转正；改造为 3 腿 `QPvWNOqW`（S 1.88 / F 1.25 / TO 12.9%，十年全正）后提交被 **PROD_CORRELATION 0.7588** 拒 | **`rank(operating_cash_flow)` 是规模暴露不是现金流信号**：换成 `/assets_total_2` 或 `/cap` 后年度形态完全不变 ⇒ 是价值/质量 vs 成长的 regime，不是数据 bug；`trade_when(...,-1)` 把换手压到 1.2% 只是把几次陈旧 tilt 冻住。修复靠 `ts_rank(...,504)` + analyst83 事件强度 `vec_sum` + 252 日反转腿 |
| 2026-11-06 | 上述 3 腿的 prod corr 权重 sweep（35/30/35 → 30/35/30 → 40/35/25，另试 REV 45%） | **权重对 prod corr 无效**（0.7588/0.7613/0.7508/0.8601）；原因是 `fundamental23` 与 `pv1` 反转**同时在饱和**，改任一项都只是换哪个拥挤源主导；§8.4.3 的 −0.03/5% 只适用于「拥挤源是价格族」的骨架 |
| 2026-11-06 | 同一现金流×反转骨架换 region：GBR/DEU（快因子区）、EUR/TOP2500、KOR/TOP600、ASI/MINVOL1M 全测 | **`operating_cash_flow` 是 USA 专属裸名**，EUR 等价物是 `fnd23_ofc`（ac 17）；GBR/DEU 只有 pv1 + 事件数据 cov 0.32 ⇒ 事件腿变噪声（单腿 −0.47）；EUR 的 OCF 族 S 1.55–1.70 但 **ladder 0.44–0.68 FAIL**；**只有 ASI/MINVOL1M 成立：`0.50*rank(cashflow_op/cap)+0.50*rank(-ts_rank(returns,252))` → S 2.09 / F 1.42 / ladder 2.06 PASS，2014–2023 全正** |
| 2026-11-06 | ASI 上面的候选 `VkxZg7n0` 提交 403 = `LOW_ROBUST_UNIVERSE_*`（ratio 1.8/1.88、ret 0.0875/0.0922），非 prod corr | **ASI 的 robust 门槛 = 主 universe 指标的 90%**；MINVOL1M 上该比例结构性地锁在 0.86–0.87，权重/decay/中性化/trunc 全改不动（trunc 0.04 与 0.08 输出完全相同，疑被钳位）。**换 MINVOL10M 才过 robust**：`qMLObadv`（SECTOR/decay 5）S 1.81 / F 1.18 全检查 PASS，但提交 403 **PROD_CORRELATION 0.876** ⇒ ASI 同族也已饱和 |
| 2026-11-06 | 正交第三腿换族（USA: SBC/buzz/attendance；ASI: analyst4 EPS 修正） | **USA 三条正交腿单腿全废**（SBC −0.25 / buzz −0.35 / 出席变更 −0.30），混合后 −0.35–0.03，方向在 USA 不成立；**ASI 的 analyst4 极冷（alphaCount 1–3）、EPS 修正 126 天单腿 S 0.88，混入 25% 后把 prod corr 从 0.876 压到 0.7244**（S 1.86 / F 1.21 / JPN 1.01 / ladder 2.13 / robust 全 PASS），但仍差 0.024；**再加分析师权重会先打死 JPN 子区**（35% → 0.82、40% → 0.71），所以这条路的上限就是「接近但过不去」 |
| 2026-11-06 | 换更强的分析师腿：sales 修正 / 覆盖数变化 / 季度 EPS 修正 / 三期合成 | **sales 修正腿（单腿 0.68）混入 25% 后 `LLMENAL2` S 1.81 / JPN 1.20 / ladder 2.04 PASS，但 prod corr 0.7394，比 EPS 版更差**；其余三条腿（覆盖数、季度 EPS、三期合成）ladder 直接 FAIL。**sales 腿加到 30% 起 ladder 断崖掉线（1.56/1.49）** ⇒ 该骨架 prod corr 天花板 0.72–0.74，无法在保住 ladder/JPN 的前提下压到 0.70；**更冷的 alphaCount 不等于更低 prod corr**，analyst4 的 EPS/sales 修正属同一经济族，换字段不换族 |
| 2026-11-06 | ASI 第三族可用性：期权族 / 事件族 / fundamental17 FCF | **ASI 无任何 `option*` 数据集（158 个 dataset 全量枚举），期权族整族不可用**；**事件族字段是 event input，`ts_backfill`/`ts_*` 直接 400（`does not support event inputs`），必须先 `vec_avg` 聚合**；事件单腿上限 0.78（`event_stock_model.earnings_financial_event_score_2`，且 2Y FAIL），`news104` 0.31；`fnd17_fcfmtt/cap` 1.08 但 ladder 1.57 WARNING 且与 `cashflow_op` 同族 ⇒ **ASI 该骨架第三腿空间关闭，止于 robust 90% + prod corr 0.72–0.74 双天花板** |


---

## 13. 一二三阶框架：什么时候该加层、什么时候该删层

> 来源：2026-11-17 中文顾问论坛 12 篇帖（“一二三阶”）抓取归纳，完整报告见
> [`reports/yiersan-stage-framework.md`](reports/yiersan-stage-framework.md)。
> 机器可查：`python scripts/stage_check.py` / `python scripts/kb.py search "一二三阶"`。
>
> **这一节解决一个我们此前流程里的空白**：§8.5 解决「挖什么」，§9 解决「能不能交」，
> 但没有回答「这条表达式该做几层、每层的职责边界在哪、层数怎么砍」。答案在这里。

### 13.1 各阶的职责边界（唯一口径）

| 阶 | 算子族 | 职责 | 不该做的事 |
|---|---|---|---|
| **零阶** | `ts_backfill` `winsorize` `vec_*` `rank` `zscore` 基础代数 | 把字段变成可加工对象（量纲、缺失、向量聚合） | 不做信号表达 |
| **一阶** | `ts_rank` `ts_delta` `ts_mean` `ts_zscore` `ts_std_dev` … | **提出信号**（水平→动量/反转/偏离） | **不堆超过 3 个算子**（论坛 VF 0.98 鼠鼠经验：3 算子以内最佳；堆 5–6 个 robust 与 prod corr 双双变难看） |
| **二阶** | `group_rank` `group_neutralize` `group_zscore` `group_scale` | **截面重组**（去暴露） | **不叠套**（`group_rank(group_rank(...))` = VF 断崖到 0.13）；不无脑 neutralize（见 13.3） |
| **三阶** | `trade_when` | **门控**（何时持仓 / 何时空仓） | 不是"造"信号的手段；只能是最后一步 |
| 四阶 | `hump` `vector_neut` `regression_neut` `ts_target_tvr` | 组合与风险调整 | 不要用在非顶级候选上 |

**关键性质**：阶数边界 = `ts_*` → `group_*` → `trade_when` 三类算子族的边界，
源头是社区 `machine_lib` 的三个 factory 函数。所以"阶"是**工程分层**，不是金融理论。

**论坛 VF 提升铁律**（2026-11 热帖，VF 0.1→0.98 反哺）：
> - 默认流程：**只跑到二阶，算子 ≤ 3 个**
> - 二阶套二阶 / 二阶套一阶 = VF 断崖（0.5→0.13）
> - 一阶算子信号干净稳定，VF 持续上升

**最重的一句**（论坛原话）：
> 「1、2、3 阶是『加工方式』；[某些数据集] 更缺的是『加工对象选对了没有』。」

⇒ **阶数增加 ≠ 质量提升。** 二三阶是精炼器不是生成器。一条没有经济含义的表达式，
跑完三阶只会得到一条过拟合的、还算好看的表达式。

### 13.2 用 `stage_check.py` 判阶（零额度，仿真前先跑）

```bash
python scripts/stage_check.py "<expr>"              # 人读格式
python scripts/stage_check.py "<expr>" --json       # 机器读
python scripts/stage_check.py --file variants.json --quiet   # 批量
```

`simulate_batch.py` 已内置这道闸门（`--skip-stage-check` 可关，`--max-complexity` /
`--max-same-op` 可调），**它在登录前就运行**——结构错误不该花掉一次登录和一堆字段检查。

它检查四件事：

| 检查项 | 拦什么 | 依据 |
|---|---|---|
| **跨阶污染** | 二阶/一阶算子包裹 `trade_when` | 三阶必须是最后一步，外面再套 `group_*` 只是在给门控结果加噪声 |
| **复杂度预算** | 算子加权总分 > 8.0（默认） | 权重 零阶 1.0 / 一阶 1.5 / 二阶 1.5 / 三阶 2.0 / 四阶 2.0，`ts_rank`/`ts_zscore`/`ts_ir` 等带估计的再加 0.5 |
| **一阶算子数量** | 一阶 `ts_*` 算子 > 3（**推荐**） | 论坛 VF 0.98 鼠鼠经验：3 个以内稳定性最佳；堆 5–6 个 robust 与 prod corr 双双变难看。`--max-first-order 3` 可选 |
| **二阶套二阶** | `group_rank`/`group_neutralize` 或 `group_zscore` 互相包裹（**推荐**） | VF 0.5→0.13 反例：叠套 = 严重过拟合。stage_check 已加 `--no-group-nest` 开关 |
| **同算子重复** | 同一算子出现 > 2 次 | 拦 `zscore(zscore(x))` 这类无意义嵌套 |
| **VECTOR 未聚合** | `ts_*` 直接包裹 `nws*`/`oth*`/`rsk*` 等向量字段 | 会报 `does not support event inputs`（§3 已记录，这里做成自动检测） |

实测样例：

```
$ python scripts/stage_check.py "group_rank(trade_when(volume>ts_mean(volume,20), rank(cashflow_op), -1), subindustry)"
❌ 阶数=3（三阶/门控）  复杂度=5.0  FAIL
   ❌ 跨阶污染：group_rank（二阶/截面）包裹了 trade_when（三阶）。
```

### 13.3 二阶的分歧：什么时候 **不该** neutralize

这是论坛里最反直觉的一条，也是对 §10 第 6 条「SUBINDUSTRY 通过率最高」的重要限定：

> 「借贷紧张在部分行业是常态。`group_neutralize` 能降相关、过检，
> 但也可能把『这个行业就是借不到券』的截面信息抹平。」

**判据**：问自己「我要的是*相对同行的溢价*，还是*全市场的稀缺度*」。
- 前者 → 该 neutralize；
- 后者 → 不该，neutralize 会杀掉信号本身。

§10-6 的「SUBINDUSTRY 通过率最高」是**统计口径的通过率**（因为多数族是行业暴露噪声），
不是无条件规则。对**行业性极强的字段**（借贷、做空拥挤、监管敏感行业），先跑一条
`group_rank` 与一条 `rank` 的对照，再决定。

#### 13.3.1 中性化的**分组**比「要不要中性化」更关键：用市值分桶打 `LOW_SUB_UNIVERSE_SHARPE`

（2026-12-04，EUR/TOPCS1600 实测，一次探测就定案）

`LOW_SUB_UNIVERSE_SHARPE` 是 EUR 最难的门槛，实测门槛值 = **0.532 × 本 alpha 的 Sharpe**。
它衡量的是**小盘/子宇宙**里的表现，而几乎所有价量信号都带规模暴露 —— 于是
「在全样本 Sharpe 很高、在子宇宙很差」，比值被死死压在 0.40–0.49。

**解法不是换信号，是换中性化的分组变量**：把 `country` 换成**市值十分位桶**。

```text
CAP = bucket(rank(cap), range="0,1,0.1")
# 原来：group_neutralize(rank(sig), country)                  → 比值 0.493
# 改成：group_neutralize(rank(sig), CAP)                      → 比值 0.581
```

同一条信号 `(high-close)/range` 的对照（其余设置完全相同）：

| 中性化分组 | Sharpe | SubU | **比值** |
|---|---:|---:|---:|
| `country` | 2.68 | 1.32 | 0.493 |
| **`bucket(rank(cap), 10 档)`** | 2.27 | 1.32 | **0.581** |
| `bucket(rank(cap), 5 档)` | 2.23 | 1.29 | 0.578 |
| `bucket(rank(cap), 20 档)` | 2.29 | 1.35 | 0.590 |
| `industry` 后 `cap 桶` | 2.27 | 1.30 | 0.573 |
| `cap 桶` 外再套 `country` | 2.79 | 1.44 | 0.516（**反而变差**） |

**三条要点：**

1. **10/20 档差别很小**，5 档也够用；关键是从 `country` 换成 `cap` 桶这一步。
2. **不要再在外面套一层 `country`** —— 实测会把 0.581 拉回 0.516。
3. 同样的技巧**对压舱腿同样有效**：`rank(bookvalue_ps)` 用 `country` 中性化比值 0.736，
   换成 `cap` 桶后 **0.924**（接近当年 `fnd17_atanbvps` 的 1.04）。
   压舱腿比值高，合成后整体比值才拉得起来。

**副作用与配套**：换成 cap 桶后**换手会明显上升**（本例 0.65），Fitness 被拖下去。
`decay` 是最好用的补偿杠杆 —— 同一条信号 decay 5→10→20，换手 0.64→0.44→0.30，
**比值同时从 0.58 升到 0.63→0.70**（因为比值随换手下降单调上升）。
但 Sharpe 也会跟着掉（2.29→1.74→1.22），撞到 `LOW_SHARPE=1.58`。
**甜区在 decay 10 附近，或改用 `ts_mean(sig,3)` + 压舱腿把换手压到 0.2 以下。**

### 13.4 该不该上三阶：三条判据

论坛里三阶的采用是**分歧**的，不是共识：

| 证据 | 内容 |
|---|---|
| 某作者流程 | 「默认自动运行到二阶，三阶保留为手动触发」，因为二阶已提供足够候选 |
| 另一作者实测 | 逐层拆掉三阶结构后 **Sharpe 0.67 → 0.85** |
| Option8/9 | 一二阶已无一条达标，作者直接放弃三阶（判断正确，省了配额） |

**启用三阶的唯一正当理由是「带着具体问题去修」，而不是默认打开：**

1. 已有信号是否只在某种状态下有效？（regime）
2. 加门控后，换手 / 收益 / 覆盖分别怎么变？
3. **必须保留二阶结果作对照**——没有对照就无法判断这一层有没有用。

⚠️ **门控方向极易写反**（§10 已有实测记录）：`trade_when` 的 condition 是
「**允许**交易时为真」。写反的后果是趋势真正启动那天恰好被门掉。
写之前先明确：**你希望在什么状态下「不动仓」**，再取反。

⚠️ **降换手不要先想三阶**。优先级：`decay` 微调 → 加长窗口 → `clamp` →
最后才是 `trade_when`。且 `decay` 拉太长会把 edge 一起平滑掉
（实测 turnover 0.55→0.30 但 Sharpe 1.3→0.9，§10-19 同源）。

### 13.5 跨阶污染的两个工程解法

我们的流程是**单条 alpha 手搓 + 批量仿真**，不是社区那种三阶 factory 流水线，
所以不会天然产生「二阶结果被反复重套」的问题。但只要做过**批量变体生成**
（`--file variants.json`），就会踩到同一类坑：

1. **来源标记**：表达式最前面加 `/*T1*/` 形式的注释（不运行、不计入算子数），
   变体生成时按标记隔离，避免"三阶结果又被二阶模板包一层"。
2. **续跑用快照不用游标**：只保存「跑到第几条」不够——重启时重新查询候选，
   列表已经变了，旧进度会错位。**存本轮候选列表快照。**

### 13.6 与本 skill 现有结论的对应关系（避免重复造轮子）

| 论坛说法 | 本 skill 已有的等价结论 | 处理 |
|---|---|---|
| 「先看裸字段有没有 PnL 形状」 | §2.3 字段验证（`rank(field)` 先跑） | 一致，已并入决策树 Step 0.6 |
| 「换手由骨架决定，分数由字段决定」 | §10-45「换公式管换手，换字段管分数」 | **完全一致**，§8.5.3 的 7 骨架扫描就是它的实证 |
| 「复杂度要控制，否则过拟合」 | 无 | **新增**，已做成 `--max-complexity` |
| 「三阶可跳过 / 删层反而更好」 | 无 | **新增**，§13.4 |
| 「相关性调参无效，必须换族」 | §10-24/25/16、§8.4 | **完全一致**，论坛再次印证 |
| 「decay 拉长会杀 edge」 | §10-19 | 一致 |
| 「`group_neutralize` 可能抹掉信号」 | §8.5.3 有 `group_rank` 对反转族有效/对估值族有害 | **补充**：把「分组该不该做」上升为判据（13.3） |
| **「二阶套二阶 = VF 断崖」**（2026-11-20 论坛 VF 0.5→0.13 反例） | 无 | **新增原则 53/54**：只跑到二阶，算子 ≤ 3 |
| **「盯近两年 PnL 走势而非 IS 绝对值」**（VF 0.98 鼠鼠经验） | 无 | **新增原则 55**；IS 允许交 ≠ 值得交 |
| **「混信号是强逻辑来源」**（基本面+情绪、新闻+PV） | §8.4 只谈"混腿降 prod corr" | **补充**：§8.4 扩展混信号为两个不同 dataset 二元操作符 |
| **「一阶因子质量 ≈ 主题倍率提升」**（VF 0.5→0.91 血泪史） | 无 | **新增原则 57**：质量是长期复利，数量是短期救济 |

---

## 14. 原创性工程：让引擎产出「结构上真的不一样」的 alpha（2026-12-10 定稿）

> 这一节解决的是**生成端**的问题。§8.6 解决「跑得够多」，本节解决「跑的东西不一样」。
> 只有两端都成立，额度才不白烧。

### 14.0 一句话

**额度不缺，缺的是结构上互不相同的候选。**
「原创性」在工程上不是一个形容词，是一个可测量的量：
**结构指纹与历史语料的距离**（`scripts/expr_structure.py` / `scripts/novelty_audit.py`）。

### 14.1 证据：旧方法产出的是同一个 alpha 的 N 个参数点

把 `amr_m31_retboost.plan.json` 的 14 个骨架压成指纹，它们几乎完全相同：

| 指纹分量 | 值 |
|---|---|
| 算子集合 | `{rank, ts_backfill}` ∪ `{ts_rank / ts_zscore / ts_delta}` |
| 形状 | depth 3–4，无条件分支 |
| 字段集合 | 3 个槽位，7 个原子腿里轮换 |

结果（2026-12-10 实测）：

| 指标 | 该 plan | 健康线 |
|---|---|---|
| 方言熵 | **0.3 bit** | ≥ 2.0 |
| 平均两两相似度 | **0.9+** | ≤ 0.75 |
| 跑完 2382 条后 | 53 条"平台可提交"，**提交时 PROD 0.71–0.81 全拦** | — |

改权重（0.40/0.30/0.30 → 0.35/0.30/0.35）、改窗口（10→60）、改 decay（0→8）、
改中性化（INDUSTRY→SECTOR）——**四个轴全试过，指纹一个字节都没变**。
它们只是同一个赌注的四种下注量。

⇒ **能改变指纹的只有两件事：换算子、换结构。**

### 14.2 三层生成模型

```
atoms（原子腿，决定经济逻辑）           ← 侦察过，见经验 121
  → skeletons（结构，决定方言）          ← 决定原创性
    → wrappers（后置变换，决定方言再分叉） ← 2026-12-10 新增
```

`wrappers` 是这次升级的核心：骨架算出的表达式代入 `{OUT}`，被外层算子再重写一次。

```json
"wrappers": {
  "W0": "{OUT}",
  "W1": "group_zscore({OUT}, {G})",
  "W2": "signed_power(rank({OUT}), 0.5)",
  "W3": "trade_when(ts_delta(volume, 5) > 0, {OUT}, -1)"
}
```

一个骨架 × 4 个 wrapper = **4 种方言**，成本是改 4 行 JSON。
这比手写 4 个新骨架便宜一个数量级，也是把「1 个骨架 → 4 个族」的唯一廉价手段。

### 14.3 方言配比（一个 plan 的结构预算）

词表在 **`references/idioms.md`**（A–L 十二个方言，每个都给了模板、攻击目标、坑）。
写 plan 时按这张表配：

| 方言 | 每个 plan 至少 | 作用 |
|---|---|---|
| A `RES` 残差正交化 | 1 个骨架 | 直接减掉拥挤因子，压 PROD |
| C `GATE` 条件门控 | 1 个骨架 | 改持仓时点，压 SELF/PROD 最强 |
| E `SHAPE` 时序形状 | 1 个骨架 | 最冷门，原创度最高 |
| D `SPRD` 比值/价差 | 1 个骨架 | 剔除共同因子 |
| G `ACC` 二阶差分 | 1 个骨架 | 抬 TO（AMR 价值族 TO 只有 4.3%，首要问题） |
| L `MIX` 混腿 | ≤ 30% 骨架 | 安全阀，**不是原创性来源** |

参考实现：`plans/amr_idioms.plan.json`（18 骨架 / 5 族 / 5 wrapper，
展开 11808 条合法变体，**方言熵 5.68 bit、平均两两相似度 0.36**）。

### 14.4 两个零额度闸门（强制，见硬性声明 ⑤）

```bash
# ① 结构多样性
python scripts/gen_matrix.py --plan p.json --budget 1200 --dry-run \
    --diversity-report --diversity-json div.json --max-complexity 14 --max-same-op 4

# ② 原创性（vs alpha_db + 昨天所有跑过的表达式）
python scripts/novelty_audit.py --variants v.json --min-novelty 0.35 \
    --drop-reskin --write-filtered v.novel.json
```

`novelty_audit.py` 报四个数，读法如下：

| 数 | 含义 | 怎么用 |
|---|---|---|
| `novelty` | `1 − max(与历史的结构相似度)` | 均值 <0.2 = 换皮，别烧额度 |
| `换皮组` | 归一化（数字抹成 `#`）后同一条的候选组 | >30% = 权重/窗口轴开太多 |
| `本批新算子` | 历史里没出现过的算子 | 这才是原创性的硬证据 |
| `同方言簇` | 相似度 ≥0.95 的组 | **只是提示**，同方言不同赌注可以各跑一条 |

**`换皮组` 是本脚本最该看的数**：`rank(0.4*rank(a)+0.6*rank(b))` 与
`rank(0.35*rank(a)+0.65*rank(b))` 归一化后完全相同 —— 这正是 `retboost` 那 2772 条的病根。

### 14.5 三个反直觉的结论（都是实测来的）

1. **窗口不是多样性来源。** 旧版 §8.6.4 写过「窗口是最便宜的多样性来源」，**这句是错的**，
   已在原文标注纠正。窗口只改变指纹里的 shape 分量（权重 0.10），算子与字段完全不变。
2. **novelty 高不代表能提交。** 它只说明"没试过"，不说明"有信号"。所以顺序是
   `侦察（recon_legs）→ 原创审计 → 铺量 → 分诊 → 试提交`，不能省掉第一步。
3. **同方言簇 ≠ 重复。** 指纹是方言级的（算子集合 + 字段集合 + 形状），看不到代数差异，
   所以 `rank(a−b)` 与 `rank(b−a)` 会落进同一簇。那是两个方向相反的赌注，都值得跑。

### 14.6 什么时候该承认「这个池子没新东西了」

三条同时成立时，别再往同一族加变体，去换数据集或换方言：

- `novelty` 均值 < 0.25，且 `本批新算子 = 0`（说明连新算子都用不上了）；
- 连续两轮铺量的最好 Sharpe < 门槛 × 0.6；
- `op_probe.py` 显示该 region 的高原创方言（E/J/K）**全部不可用**——
  那就只剩 A/C/D/F/G 五种，此时应优先换数据集而不是继续压参数。



70. **PROD_CORRELATION 是族级判定，低 alphaCount 不能当免死金牌：价值/估值/model 综合分族默认 prod ≈ 0.83**（2026-11-25 EUR 提交实测）：`xAlqRmAN`（`0.5*rank(-mdl77_qvm_eur_composite)+0.5*rank(anl39_atanbvps)`）全闸门 GO、主题 ×3.3、两字段 alphaCount **8 / 12**、本地日相关仅 **0.312**，提交 9 次 POST 即 403 `PROD_CORRELATION 0.8294/0.7`。⇒ 本地日相关是 SELF 的 proxy，**与 PROD 无关**；model 综合分/价值估值族在全局生产池已拥挤，与 USA FCF/EV（§8.4.7，prod 0.81–0.88）同源。选池时若信号族属价值估值类，提交前就应预期 prod ≈ 0.83，把「非价值正交腿 ≥35%」当作前置条件而不是可选项；否则 preflight GO 也会白耗一次提交窗口（虽不消耗额度）。见 ledger §31。


71. **QUICK 的 CONCENTRATED_WEIGHT PASS 不能当真，三排序腿混腿必须 FULL 定稿才判 CW**（2026-11-25 EUR）：`0.5*rank(A)+0.5*rank(B)` 的 2 腿在 QUICK 与 FULL 都是 CW PASS；但加第三个排序腿（`2×rank + 1×ts_rank`）后，QUICK 仍 CW PASS，FULL 却全 FAIL——权重实际堆到少数股票，且常伴随 MATCHES_THEMES 掉成 WARNING（三腿混合可能破坏主题命中）。⇒ 混腿筛选时把「≤2 个排序腿」当硬约束，或用 FULL 直接判三腿；别在 QUICK 上看到全绿就推进。另：多腿混的 Fitness 天花板由 Returns 决定（`F=S×√(Ret/max(TO,0.125))`），低 Ret 族（7–9%）调 7 条权重/窗口全在 F 1.37–1.86，必须换更高 Ret 的腿而非调参。见 ledger §32。

72. **冷门字段（αCount=1、age≥1800、非价值族）能结构性化解 PROD_CORRELATION，但在 EUR 撞上 CW+SubU 双死锁**（2026-11-25）：`model26_smahistory_*` 以 35–45% 混入 FCF 取负主腿，Fitness 从 1.71 升到 2.39–2.80、最拥挤字段 αCount 仅 5、主题 ×3.3、IS_LADDER 2.16–2.20 PASS——PROD 拥挤首次被换族（而非调权重）化解。但 FULL 下全部 `CONCENTRATED_WEIGHT=FAIL` + `LOW_SUB_UNIVERSE_SHARPE=FAIL`。**根因对照组**：G7（`rank(F)+rank(ts_delta(F,63))`，同一字段两种变换）CW PASS/SubU 1.42/1.21 PASS；混腿（`rank(F)+rank(冷门腿)`，跨字段双 rank）CW FAIL/SubU/S 恒 0.42–0.49。⇒ ①CW FAIL 来自跨字段双 rank 把权重堆到少数股票（scale()/group_rank/调权重均无效）；②EUR SubU 门槛=0.53×S，冷门腿单腿 SubU 仅 0.57–0.70 拖累组合。选正交腿时须先看**单腿 SubU/S**，≥0.6 才可能过 EUR 子区闸门；冷门≠高子区稳健。见 ledger §34。


73. **加中等热度字段/常见模板救不了整数排名主腿的 CW，且会额外丢主题**（2026-11-25 EUR Jj86QWMO）：`mdl39_d1_val_mo_sector_rank`（1–100 整数排名）主腿的 CW FAIL 是并列权重问题，加 0.3–0.4 连续字段（eps/bvps/acfo/dvm）、降主腿权重到 0.5、套 ts_rank252/group_rank/ts_delta 模板共 11 条落库，**CW 11/11 全 FAIL、SubU/S ratio 0.31–0.49 全<0.53**，且 **EUR×2.0 主题全丢**（MATCHES_THEMES 掉成 ASI PP WARNING）。⇒ 整数主腿的 CW 死锁无法靠"加腿/调权/套模板"化解，只能换连续主腿（如 mdl77_qvm，原则69）。另：批量 MULTI_SIMULATION 卡 progress=0.15 时，单条 POST /simulations 可绕过落库，但平台队列仍可能卡 26 分钟。见 ledger §35。


74. **压 PROD_CORRELATION 有第二条独立路径：价值族 level 腿改成 ts_delta 变化量（2026-11-28 EUR 首个 ACTIVE）**：此前原则 70 得出"价值族 prod 恒 0.83，必须混非价值正交族 ≥35%"；但 `9qGv1g82`=`0.7*rank(ts_delta(-mdl77_rvm_pfcfmtt,63))+0.3*rank(anl39_atanbvps)` 把 FCF 主腿从 level 改成 63 日增量，仅配 30% anl39（仍带估值语义），提交 **prod 0.712/0.7 PASS、self 0.2178、ACTIVE**（同族 G7 的 level+delta 混腿 prod 0.7986 FAIL，`xAlqRmAN` 纯 QVM level prod 0.8294 FAIL）。降幅 0.087 远超调权重/换同族字段的 0.03。机理：level 是全局价值族拥挤源，ts_delta 把"估值高低"变成"估值变化动量"，脱离静态价值族结构——与 §8.4.3「正交腿 ts_rank 窗口越长 prod 越低」同源（慢变量/变化量脱钩高频结构）。⇒ 今后价值族 prod 卡线时，先试 ts_delta/ts_rank 把 level 转变化量，再考虑换非价值族。另：**全量存货清点法**——零仿真成本分页拉全部 alpha，按 region/universe/mode/status + is.checks 直读筛全绿存货，能捞回"被针对性否决但从未提交"的候选；API 分页 JSON 与 is.checks 都时 dict 时 list，主题判定只看 settings.region/universe 不看顶层 themes。

75. **本地日相关对 PROD_CORRELATION 无预测力，低 αCount 也不是护身符（2026-11-29 EUR analyst39）**：`N1KO59b7` 双 `ts_delta` 组合（EPS 上修 150 日 + 有形账面 126 日）本地对 6 条 ACTIVE 的 max 日相关仅 **0.330**，字段 αCount 29/69，按「+0.086」应约 0.42；提交 56 次 POST 后判定书 **`PROD_CORRELATION 0.7431 / 0.7` FAIL**，缺口 +0.41。⇒ 原则 74 的「level→delta 压 prod」只对 mdl77 FCF 那条路径成立，analyst39 双 delta 无效；盈利-估值语义只要还在，prod 就按全局池判定。另：同一骨架的 4 条 FULL 候选彼此日相关 0.923–0.998，**改交另一条不是有效下一步**，必须换真正正交族或重做结构。一条 403 仍不消耗当日额度，但会占掉当日唯一提交窗口。

76. **PROD_CORRELATION 的 `limit=0.7` 不是字面硬阈值，真实门槛 ≈0.74（2026-11-29 EUR 双案例）**：同一 analyst39 骨架，`N1KO59b7` 双 delta prod **0.7431 FAIL**，混入 25% `anl4_sadaf_fcf_mean` 的 `QPWQV88X` prod **0.7354 PASS ACTIVE**，两者仅差 0.0077。⇒ 判定书 checks 里 `PROD_CORRELATION limit=0.7` 恒定显示值，不能当作"必须 <0.7"的目标；0.735 已在安全区，避免为压到 <0.7 做多轮无效优化。另：alpha 转 ACTIVE 后 `is.checks` 会**移除** PROD/SELF_CORRELATION 项，真实值只在顶层 `is.prodCorrelation` / `is.selfCorrelation` 读取，复核时别再从 checks 找。

77. **`IS_LADDER_SHARPE` 与 `LOW_2Y_SHARPE` 才是真墙，ratio 早就不是了（2026-12-04，252 FULL 实证）**：`STRICT_BLOCKING_CHECKS = {"IS_LADDER_SHARPE","LOW_2Y_SHARPE"}` 两项在 `gate_report` 里按 `WARNING→FAIL` 严格判，因为**提交时平台会把同样数值重判为 FAIL**。`IS_LADDER_SHARPE` 稳定在 **0.75~0.87 × 主 Sharpe**（主 1.75→梯 1.30；主 1.68→梯 1.25），而门槛是 1.58 ⇒ **主 Sharpe 必须做到 ≈2.0 梯子才自动过**；它不是一个能单独优化的指标，是 Sharpe 量的函数。`LOW_2Y_SHARPE`（门槛 1.58，模拟区间 2014-01-01~2023-12-31 故 2Y=2022–2023）则判死了整个 CLV 日内反转族：全样本 Sharpe 1.85 但近两年只有 0.71（衰减率 0.38），W10 整批 60 条全 FAIL 且与 Sharpe 高低无关。**选族时先算「2Y/全样本」衰减率，低于 0.6 的族直接放弃**，别在参数上挣扎。见 ledger §51。

78. **纯基本面 alpha 的 `LOW_2Y_SHARPE` 返回 `None`（不可算）而非 FAIL，不构成阻塞——这是绕过「近两年有效性」墙的唯一结构性解法（2026-12-04）**：W11 换族诊断（17 族 × 2 decay）显示价量族普遍 2Y 有值且低（MOM12 0.42、VOLTR −0.11），而 `income/assets`（ROA）、`fnd23_roe`、`operating_income/assets`、`assets` 增速等基本面族的 2Y 全是 None。ROA 单腿即 **S 1.37 / ROB 1.01（PASS）**，只差 Sharpe +0.21。⇒ **当价量族被 2Y 判死时，立刻换基本面族，不要继续调价量参数**。（附：AGROW 资产增速、CAPXG 资本开支增速在 EUR 是**反向**的，与美股 investment factor 相反，不要照搬教材符号。）

79. **`simulate_batch` 落盘的 `metrics` 是「仿真完成那一刻」的检查子集，判闸门必须用 `scripts/check_report.py` 从 `/alphas/{id}` 全量重取（2026-12-04）**：`metrics = (r["alpha"] or {}).get("is", {})`，之后 `/alphas/{id}` 会补算 `IS_LADDER_SHARPE` / `LOW_ROBUST_UNIVERSE_SHARPE` / `CLUSTER_TEST` 等项，且同一项在 `metrics` 里可能是 `None` 而实表有值——把「缺失」读成「0」会造成两轮完全反向的误判（本例先误判「全闸门通过」、后误判「2Y Sharpe 全为 0」）。`check_report.py` 并发拉取、折叠 blocking/pending、支持 `--csv`，是本项目判闸门的唯一口径。

80. **`ACC = -(income - cashflow_op)/assets`（应计异象）是 EUR 性价比最高的一腿；`equity/cap`（BP）是最好用的 Sharpe 放大器（2026-12-04，W12+W13）**：ACC 单腿 **ratio 0.722**（项目历史最高之一，Sharpe 1.44、F 0.82），给足 ratio 余量后混 ROA 得 **S 1.75 / F 1.37 / ratio 0.537 / ROB 1.16**。再叠 `BP = equity/cap`——**它单腿 Sharpe 只有 0.18，但正交性极强**——三腿 40/30/30 直接到 **S 1.87 / ratio 0.615**，四腿加 GPA/CFOL/EBITDAA 可到 **S 1.94~1.96 / F 1.41~1.47 / ratio 0.59~0.60**。⇒ 找正交腿不要看单腿 Sharpe，要看「单腿很弱但混进来能抬 Sharpe」的**低相关腿**；BP 是典型。代数上 `ACC = CROA − ROA`（CROA=`cashflow_op/assets`），故「ROA+ACC」实质是现金口径 ROA，但两腿各自 rank 后再加权是非线性的，不会退化。

81. **低换手基本面族用 `group_zscore` 替代 `rank` 是免费增益（2026-12-04）**：`group_neutralize(group_zscore(x, CAP), CAP)` 把 `CROA` 单腿从 F 1.30/ratio 0.520 提到 **F 1.47/ratio 0.632**，`CROA+BP 60/40` 提到 **ratio 0.672**，且 TO 仅从 0.025 升到 0.030（远低于 0.7 上限）。同一技巧在价量族上收益不明显，**是基本面低换手族专属**。

82. **`decay` 是唯一被实测验证能压低 PROD_CORRELATION 的旋钮，但幅度温和（2026-12-04，三次提交实测）**：同一 C3 骨架（CROA+ACC+BP）只改 decay，提交判定为 `decay 20 → 0.7820 / 0.7835`、`decay 60 → 0.7583`、`decay 200 → 0.662`（**ACTIVE**）。即 decay 20→60 换 −0.024，60→200 再换 −0.096。机理：PROD 比的是日 PnL，长 decay 把 PnL 变成季度级慢漂移，脱离高频拥挤结构。对照无效手段：**往骨架加 10~20% 正交腿只降 0.0015**（`legY1Znx` 0.7835 → `kq8MM9Wz` 0.782，第 4 腿从 GPA 换成 RETEQ 完全没用）。⇒ 卡在 prod 时**先拉 decay，别换腿**；但要同时盯 ratio（长 decay 会压 SubU ratio，`d150` 已掉到 0.529 破线），所以要用 ratio 本身高（≥0.65）的骨架去承载长 decay —— `group_zscore` 版正好比 `rank` 版高 0.06~0.08。另：`truncation` 在 TOPCS1600 上是**非约束项**（1600 只票、持仓数百，单票权重远低于 4%），0.04 与 0.08 PnL 完全相同，别把它当自由度；平台 `neutralization` 倒是有效杠杆（SUBINDUSTRY 1.87 → INDUSTRY 1.76 → SECTOR 1.65 → MARKET 1.59 且 ROBUST 掉到 0.68 失败）。

83. **拿到第一条 ACTIVE 之后，约束会从 PROD_CORRELATION 切换到 SELF_CORRELATION，且同族微调必然撞死（2026-12-04）**：`0mG2bWN2`（`0.5*zscore(CROA)+0.5*zscore(BP)`，decay 200，prod 0.662 / self 0.2471）转 ACTIVE 后，紧接着提交 `N1Kl1Wwe`（把 BP 换成 `fnd17_atanbvps/close`，ratio 0.741、其余全绿）被判 **SELF_CORRELATION = 0.7589 / 上限 0.7** 拒。⇒ 账面价值族内部互换（`equity/cap` ↔ `fnd17_atanbvps/close`）**不构成有效差异**，二者 PnL 高度同源。扩产时要同时拉开三条轴：**去掉与已命中 alpha 共享的经济维度**（本例须彻底不用账面价值）、**换平台中性化档位**（SUBINDUSTRY↔INDUSTRY↔SECTOR 改变持仓）、**换 decay 量级**。只调权重或 decay 小步移动都不够。见 ledger §53。

84. **SELF 与 PROD 两个相关性都能在提交前读到真值，不用赌提交（2026-12-04，双端点均经真值校准）**：
    **(a) SELF**：`GET /alphas/{id}/correlations/self` 返回 `{"schema":{"name":"selfCorrelation"}, "records":[[...]]}`，**records 是数组的数组，列序为**
    ```
    [alphaId, name(null), instrumentType, region, universe,
     correlation, sharpe, returns, turnover, fitness, margin]
    ```
    **取 max(records[i][5]) 即提交时判定的 SELF_CORRELATION**。校准：`0mG2bWN2` 该端点算出 0.2471，与平台提交返回的 `SELF_CORRELATION = 0.2471` 完全一致。它是**逐条列表**，能直接读出「跟哪一条撞、撞多少」，可操作性高于 prod。
    **(b) PROD**：`GET /alphas/{id}/correlations/prod` 响应顶层带 **`"max"`** 字段，**这个 max 就是提交判定的 PROD_CORRELATION 真值**：`vRYEgYMA` 端点 `max=0.7814`，平台判定 `PROD_CORRELATION=0.7814`，完全一致。
    ⇒ **不要再用「直方图最高非空桶 n>0.7 有几个」来猜**。实测 `vRYEgYMA` 的 `n>0.7 = 2` 对应真值 **0.7814**（不是侥幸落在 0.70~0.74）。只要 `max ≥ 0.74` 就必然被拒，提交是纯浪费。
    注意两点：(a) 首次响应可能只有 `schema` 骨架，`records`/`max` 为空时要继续轮询（`Retry-After` 5~10 秒，整轮回算 1~3 分钟），**不要因为 body 有内容就当数据到了**；(b) 端点会整体进入回算排队、长时间返回空 body（曾出现 9 分钟无响应），此时才退回「提交取真值」这一兜底。

85. **字段名的免费获取通道：从自己的历史 alpha 反推 + 单字段直查（2026-12-04）**：`/data-sets` 端点极易被 **429** 锁死（持续数十分钟不恢复），`/data-fields` 列表接口翻页极慢。两条可用通道：
    (a) **反推**：`GET /alphas/{id}` 读 `regular.code`，正则抽标识符并减去算子名，得到真实字段名。一次就拿到了 `anl39_xlcxspemtt` / `anl39_qtanbvps` / `anl4_sadaf_fcf_mean`。
    (b) **直查**：`data_field(b, fid)` 判存在（404 = 不存在），`field_coverage(b, fid)` 给各 region 的 `coverage / alphaCount / userCount`，**21 个候选约 0 额度、几十秒**。
    **`alphaCount` 与 `userCount` 是 PROD_CORRELATION 的先验指标**——个位数使用者的字段拥挤度必然远低于 `cashflow_op` 这种人手一个的字段，选字段时应把它作为第一筛选条件。
    实测（EUR/TOPCS1600/d1）：`anl4_sadaf_ebit_mean` cov 0.962 / 13 alpha / 11 users；`anl39_qtanbvps` cov 0.917 / 70 / 59；`anl39_xlcxspemtt` cov 0.914 / 30 / 25；`anl4_sadaf_fcf_mean` cov 0.878 / **8 / 8**；`anl4_ebit_mean` 等 **EUR 无覆盖**。
    **工程坑**：`BrainSession()` 之后必须显式 `b.authenticate()`，否则请求会静默挂死（外部表现为 `SIGTERM`/`Exit 137` 超时，极易误判成被限流）。

86. **analyst 前瞻字段在 EUR 单独不具备 alpha 强度，冷门 ≠ 有效（2026-12-04，W27 31 条全灭）**：拿到 4 个极冷门的 analyst 字段后，做 level / ts_delta / 修正强度 / 前瞻盈利×有形价值 等 31 种组合（`group_zscore` + C5 分桶 + decay 20/100/200），**最高单腿 Sharpe 仅 0.80**（`anl4_sadaf_fcf_mean/assets`），多数落在 0.0~0.4，`anl4_sadaf_ebit_mean/assets` 甚至为 **−0.17**。全部死于 LOW_SHARPE。⇒ **「用户数少」只说明 prod 干净，不说明有 alpha**；分析师预测是低频率阶梯数据，`ts_backfill` 后经截面变换信息量很低。冷门字段只应作为**正交配重腿**（10~30%），不能当主腿。
    另注意**前瞻盈利水平与回报负相关**（高 EBIT 预期 ⇒ 高估值 ⇒ 后续低回报），这既是价值效应的镜像，也意味着把 analyst level 直接当多头信号是方向性错误；真要利用它需要取负或做修正动量（`ts_delta`），但修正动量在 EUR 也只有 0.38~0.41。

87. **`decay` 是 PROD 与 SELF 的「反向双向旋钮」，扩产时必须找交点而不是单调拉长（2026-12-04，W29+W30 实测）**：
    同一 rank 版 C3 骨架，只改 decay，两个相关性往**相反方向**走：

    | decay | SELF_CORRELATION | PROD_CORRELATION |
    |---|---|---|
    | 20 | **0.5585 / 0.6517**（`88GZZXJv` / `0mGLL5N6`） | ≈0.78（超 0.74） |
    | 200 | **0.7061**（`gJrlEbVQ`） | ≈0.66 |
    | 300 | **0.7082**（`MPgEoaNz`） | ≈0.65 |

    机理：长 decay 把 PnL 平滑成季度级慢漂移，脱离生产池的高频拥挤结构（prod 降）；
    但同时让它与**同样用长 decay 的自家赢家**更像（self 升）。已 ACTIVE 的 `0mG2bWN2` 正是 decay 200，
    所以「拉长 decay」在加仓阶段是**自伤**。
    ⇒ 正确姿势是**联合求解**：目标区间 ≈ decay 100~140（self 预计 0.66~0.70、prod 预计 0.68~0.72）。
    判断顺序固定为：先看 IS 全绿 → 再跑 self 预筛（原则 84）→ 再查 prod 直方图 → 最后才提交。
    三个门槛里 **self 是最容易被忽略、也最容易被 decay 悄悄推破的那个**。

88. **`IS_LADDER` 的高低是骨架属性，选骨架时就该定下来（2026-12-04）**：同一批 43 条 FCF 变体 ladder value 集中在 0.99~1.17，而 C3 族 26 条集中在 **2.34~2.55**；`value` 与主 Sharpe 无关（S 1.67 的 `0mG2bWN2` value 2.27，S 1.72 的 `d59MAp8E` 只有 1.17）。⇒ **先挑 ladder value 高的骨架，再谈调参**。目前实测高 ladder 骨架：C3 全族（`0.40·rank(CROA)+0.30·rank(ACC)+0.30·rank(BP)`）及其稀有腿变体。
    另外 **`group_zscore` 会显著压低 ladder**（FCF 族从 rank 的 2.7+ 掉到 1.0~1.2），所以「zscore 提 ratio」与「rank 保 ladder」是硬 trade-off，不能同一骨架两全。

89. **`EUR/D1/TOPCS1600` 的有效维度只有「现金流盈利 × 账面价值」，且被 self 锁死为只能出 1 条（2026-12-04，约 400 FULL 探尽）**：连续把七个方向跑到底，全部撞墙，记录如下以免重复投入：

    | 方向 | 实测上限 | 死因 |
    |---|---|---|
    | 盈利口径替换（ROA/GPA/EBITDA/RETEQ/应计正向） | Sharpe 1.40 | 换掉 `cashflow_op` 就失去唯一 Sharpe 引擎 |
    | 截面→时序（`ts_zscore`/`ts_rank`） | Sharpe 0.93 | ratio 冲到 1.14 但 alpha 归零 |
    | analyst 前瞻字段（4 个冷门字段 31 变体） | Sharpe 0.80 | 季度阶梯数据，信息量极低 |
    | 杠杆/周转/存货/留存/成长（7 字段 27 变体） | Sharpe **1.09** | EUR 上"质量因子"几乎没有 alpha |
    | FCF1A 修 ratio | ratio 0.581 可行 | 但 zscore 把 ladder 打到 1.0~1.2（rank 版 ratio 死锁 0.469） |
    | `truncation` | — | **0.02 与 0.08 结果完全相同**，持仓极分散，全是非约束项 |
    | `SECTOR` 中性化 | Sharpe 1.47 | 破 1.58 |

    两条关键反直觉事实：
    - **rank 版 C3 的 prod 是常数 0.78**（82 条实测仅 0.7679~0.7965），权重/decay/稀有腿/cap 桶/中性化全都调不动。
    - **zscore 不是 prod 的解，反而更糟**：zscore 版 C3 prod **0.8849**。`0mG2bWN2` 的 0.662 来自「只有两腿 + decay 200」，不是来自 zscore —— 从此反推「zscore 降 prod」是**幸存者偏差**。加 `ACC` 是 prod 暴涨的直接原因（两腿 0.662 → 三腿 0.88）。

    ⇒ 该主题下不要再指望第二条基本面 alpha。要扩产请**换 universe**（拥挤度与 self 基准都会重置），或转去精修已有 ACTIVE（提 margin/稳健性）而不是求数量。

90. **★★ 换 universe 是突破 self 锁死的最有效手段，且 `EUR/TOP2500` 是唯一可用的第二战场（2026-12-04，14 次模拟 + 1 次提交即命中第 3 条 ACTIVE）**：把同一个骨架 `0.5·wz(CROA)+0.5·wz(BP)` 原样投到 5 个 EUR 宇宙，结果断崖分化：

    | universe | Sharpe | ratio | 判定 |
    |---|---|---|---|
    | **TOP2500** | **1.87** | **0.551** | **全绿 → ACTIVE** |
    | TOP1200 | 0.85 | 0.694 | SHARPE/FITNESS/IS_LADDER 全灭 |
    | TOP800 | 0.72 | 0.208 | 全灭 |
    | TOP400 | 0.47 | 0.000 | 全灭 |
    | TOP500 | — | — | 仿真 400：`Universe TOP500 is not available for EQUITY/EUR` |

    三条关键结论：

    **(a) EUR 的宇宙全集只有 6 个**：TOP2500 / TOP1200 / TOP800 / TOP400 / TOP500 / TOPCS1600，全部 d0+d1（实际只用 d1）。`/simulations/settings` 是 **404**，唯一可靠枚举法是读任一字段的 `/data-fields/{id}` → `data[]` 里 `region=="EUR"` 的条目。注意 **coverage 里出现 ≠ 可仿真**，TOP500 就是典型反例，以 400 报错为准。

    **(b) 基本面截面因子在小池子里会失效**：TOP1200 就掉到 0.85、TOP400 只剩 0.47。机理是 zscore 分组后组内同类公司太少，信号被噪声淹没。这**推翻了「低 alphaCount = 蓝海」的直觉**——在 EUR 基本面族上恰好相反，池子越大越有 alpha（同时越拥挤）。所以换宇宙时不要贪冷门，要用 TOP2500 这种宽池。

    **(c) `LOW_2Y_SHARPE` / `LOW_ROBUST_UNIVERSE_SHARPE` 不是 universe 属性，而是「算得出才出现」**（2026-12-04 修正，勿再误读为换宇宙红利）：TOP2500 上的低换手基本面族（TO 0.03）确实不出现这两项、`S2Y` 显示 nan；但**同一宇宙、同 delay、同中性化下的价量族（TO 0.21~0.32）照样出现 2Y 检查且照样 FAIL**（`p_rank_CLV` S2Y 1.37/1.58、`p_CLV_d20` S2Y 0.49）。机制是 2Y 子样本 Sharpe 需要足够的持仓变化量才能算出来——基本面因子持仓几乎不动，统计量不足，平台直接不出这一项。
    ⇒ 正确表述是「**低换手率本身就绕开了 2Y 墙**」，而不是「某个宇宙没有 2Y 墙」。这条区别很关键：选低换手因子比挑宇宙更本质。附带证据：U6 价量族在 TOP2500 上 margin 仅 0.0003~0.0011、TO 0.21~0.32，即使 Sharpe 达标也贴着交易成本。
    另外 `MATCHES_PYRAMID` 在 TOP2500 上仍 PASS，**金字塔 ×1.1/×1.3 乘数照拿**，只失去 TOPCS1600 的 ×2.0 主题分。

    **(d) 换 universe 只解决「能不能产出第一条」，不解决「能不能产出第二条」**：TOP2500 上拿到 kq8wZWKP 后，三次加仓尝试全部撞 self——`omPbLqN5`（cap10 三腿，SUBINDUSTRY）SELF **0.884**、`KPVomaGx`（同结构，INDUSTRY）SELF **0.851**，limit 均为 0.7。**中性化只降 0.033，救不回来**。根因是所有变体共享 `cashflow_op` 主腿，而它是 EUR 全宇宙唯一的 Sharpe 引擎（非 CROA 单腿最高只有 ROA 1.23，最好组合 `nC_ROA_BP` 1.59 且 SubU+Ladder 双失败）。

    **(e) 换 universe 会重排有效因子集，旧宇宙的排名不可直接搬运**：`return_equity/assets` 在 TOPCS1600 有 S 2.04，在 TOP2500 只有 **1.47**；`PFCF` 从 1.31 略升、`EBITDA` 1.55 持平。反过来 `cap 10 档分桶` 在 TOP2500 上优于 5 档（S 2.00 vs 1.87），而 TOPCS1600 上 5/10/20 档几乎等价。**中性化同理**：TOP2500 上 INDUSTRY 同时提升 Sharpe/Fitness/SubU 三项（cap10 三腿 S 2.00→2.05、F 1.45→1.55、ratio 0.595→0.639），而 TOPCS1600 上 INDUSTRY 是掉 Sharpe 的（1.87→1.76）。⇒ 换宇宙后**必须重新标定因子与中性化，不能照搬**。

    两个必须记住的操作差异：
    - **PROD 门槛确认是 ≈0.74 而非 0.7**：`kq8wZWKP` 以 prod **0.7409** 被判 ACTIVE，而 0.7814 / 0.7835 / 0.8849 全被拒。目标区间写 `< 0.74`，不要为压到 0.70 做无效迭代。
    - **TOP2500 上不能用长 decay**（与 TOPCS1600 相反）：decay 20 → ratio 0.551 过，decay 200 → ratio 0.491 破线。因为不缺 2Y 关卡、不需要长 decay 换稳健性，而长 decay 直接压 ratio。**可用窗口约 15~60**。

    另：alpha 转 ACTIVE 后 `is.prodCorrelation` 与 `is.selfCorrelation` 会被填成**同一个值**（本例都是 0.7409），从顶层字段无法区分二者，要分开知道必须看提交当时的判定书。

91. **★ 不要把 `alphaCount == 0` 当筛选门槛 —— 它只是省额度手段（2026-12-05 定型，推翻本项目 2026-11/12 的主流做法）**：平台确实规定「只用 `Alphas = 0` 数据字段的仿真不计入每日 5000 次额度」，但据此把字段池限死在零字段上会付三项代价：
    **(a) 样本砍掉一个数量级**。EUR/TOPCS1600 零字段 773 个；放宽到 `alphaCount ≤ 80` 后，仅「分析师估计值」一类就从十来个扩到 **62 个字段**，覆盖 eps / ebitda / ptp / grossincome / capex / cff / sales / ptpr / epsr 共 **9 个财务口径**。这正是打破「EUR 只有一个信号引擎」的必要前提 —— 而单一引擎意味着所有候选彼此相关性 ≈0.8，实际只能提交 1–2 条。
    **(b) 零字段池系统性偏向新上架数据集**。781 个零字段中 543 个是 2026-03 才入库的，历史长度与覆盖度都偏薄。实测 655 个零字段全量扫描，过门槛的只有 4 个字段（全是 `anl4_..._netprofit(a)_mean/median`）。
    **(c) 自相矛盾**。唯一验证有效的引擎在被自己用过一次之后 `alphaCount` 就 ≥1，继续按「必须为 0」筛会把自己刚验证过的字段排除掉。
    ⇒ **口径**：`alphaCount` 是**风险分级**（0–100 首选 / 100–500 正常可用 / 500–5000 慎用 / >5000 阻断），**唯一硬阻断是 >5000**。额度 ≥3000 时不做任何零字段过滤；零字段只作为「额度将尽时继续试探」的**优先级**，不是准入条件。同一逻辑的另一面见原则 58（冷门是准入条件不是 alpha 来源）与原则 70/75（低 αCount 也不是 PROD 免死金牌）。

92. **★★ `nanHandling` 是 Sharpe 的隐藏开关，默认值就是错的那个（2026-12-05 定位，影响面覆盖此前全部扫描）**：`scripts/wq_api.py` 的 `DEFAULT_SETTINGS["nanHandling"] = "ON"`，`simulate_batch.py` 不显式传 `--nan-handling OFF` 就全走 ON。实测同表达式、同 region/universe/neutralization/decay/delay，仅此一项不同：
    | alpha | nanHandling | Sharpe | Fitness |
    |---|---|---|---|
    | `blxwoxMN` | **OFF** | **1.83** | 1.34 |
    | `9qGNXkeo`（同代码重跑） | **ON** | 1.19 | 0.67 |

    即 **ON 吃掉约 0.5–0.6 Sharpe**。机理：稀疏字段（分析师估计、低频基本面）有大量 NaN，`ON` 把它们填充成参与排序的值，等于把「无预期覆盖」的股票塞进了分组 zscore，污染横截面。
    影响面：凡是含大量 NaN 的字段族（analyst / 低频基本面 / 事件类），ON 下的结果**不可与前批直接并表**；覆盖率接近 1 的计数类字段影响很小（同批 `analyst_count_*` 在 ON/OFF 下差异不足 0.05）。
    ⇒ **规则**：(a) 所有挖掘批一律显式写 `--nan-handling OFF`，不依赖默认值；(b) 看到「整批都偏低、几乎全灭」先查这个参数再换字段；(c) 中途改过该参数的批次必须重扫，不能混着比。
    另附一条工程坑：`simulate_batch.py` 的 `--jsonl` 与 `--cache` **只在整轮 `run_many` 结束后一次性写入**（`write_jsonl` 位于其后），所以运行中查看文件必然是空的 —— 这**不代表进程崩了**。确实丢失本地结果时，用「按表达式从 `/users/self/alphas` 反查 alpha_id + 直读 `GET /alphas/{id}`」回捞即可，**不要重跑烧额度**。

93. **★★ 卡 `PROD_CORRELATION` 时，唯一有效的手段是「加一条极冷门腿」，不是调权重/窗口/decay（2026-12-05 首次提交实战定型）**：把 S/F/margin/TO 调到极致的候选（`58r8mvoN`：S 2.38 / F 2.06 / margin 30‱ / 全部 IS 检查 PASS）提交时仍被判 `PROD_CORRELATION = 0.7626 / limit 0.7` 拒绝。同日系统性实测：
    **(a) prod 随腿数单调下降——这是最可靠的结构性规律**：
    | 结构 | alpha | prod max |
    |---|---|---|
    | 单腿分析师 | `A1e1037g` | **0.8673** |
    | 单腿回购 | `2r9rmKEZ` | **0.8355** |
    | 双腿（分析师+回购） | `JjojoqAE` | 0.7913 |
    | 三腿（+形态） | `58r8mvoN` | 0.7626 |

    每加一条**真正正交**的腿降 0.03–0.07。注意「正交」= 不同数据集 + 不同经济含义：在 C3 骨架内部换同族字段（如 BP↔atanbvps、GPA↔RETEQ）只降 0.0015（原则 82 已证），完全无效。
    **(b) 第四腿要按 `userCount` 挑，越冷门越强**（原则 85 的 `userCount` 先验在此得到验证）：`anl4_sadaf_capex_mean`（EUR **1 个用户**）与 `anl4_sadaf_cff_mean`（**2 个用户**）各 0.13 权重、取负号，把三腿的 0.7512 压到 **0.6756**，降幅 0.076——**超过 decay 0→400 的全部效果（0.044）且无副作用**。
    **(c) 反直觉：权重不是杠杆，冷门度才是。** cff 权重 0.15→0.22 时 prod 反而从 0.7005 微升到 0.7050。不要再靠加权重。
    **(d) `decay` 是双向代价旋钮，单靠它过不了 prod。** decay 0→400 降 prod 0.044，但同时：TO 5.8%→1.3%（逼近 `LOW_TURNOVER` 的 1% 下限）、Ret 9.4%→8.6%、**DD 5.5%→10.2%（反超 Ret）**、F 2.01→1.73。机理是低换手族 `F = S·√(Ret/max(TO,0.125))` 在 TO<12.5% 时分母恒为 0.125，F 只能靠 Ret 撑，而长 decay 恰好在削 Ret。**结论：decay 只用于最后 0.02 以内的微调，主力杠杆留给冷门腿。**
    **(e) 提交前必跑预筛**：`GET /alphas/{id}/correlations/prod` 顶层 `max` 与判定书数值完全一致（0.7626 对 0.7626），零额度、1~3 分钟出值。`max ≥ 0.74` 必然被拒，不要拿提交去试。
    **配套脚本**：`.workbuddy/tmp/d1204/probe_prod.py`（批量预筛 prod）、`probe_self.py`（self 逐条列表，取 `max(records[i][5])`）。
    **成果**：按此规律做出的 `d5Ykpbdw`（三腿 + capex/cff 双冷门腿、decay 0）一次提交即 **ACTIVE**：S 2.04 / F 1.73 / TO 8.1% / DD 7.4%<Ret 9.0% / margin 22.3‱ / LADDER 2.28 / **prod 0.6756 / self 0.4239**。同族 `qMO98xnO` prod 0.6860 留作下一轮备选（但 self 会撞）。

94. **★★ FULL 定稿必须在变体 settings 里显式写 `"simulationMode": "FULL"`（2026-12-08 踩坑，浪费 3 轮额度）**：`simulate_batch.py` 不会帮用户把 QUICK 翻成 FULL。若变体是从 QUICK 结果复制出来的，`settings.simulationMode=QUICK` 会被原样提交，**命令行不加 `--quick` 也无效**——返回的仍是 QUICK，检查表只有 7 项，缺 `PROD_CORRELATION` / `SELF_CORRELATION` / `MATCHES_THEMES` / `IS_LADDER_SHARPE` / `CLUSTER_TEST` / `POOL_ORTHOGONAL`，会让人误以为"没有 FAIL 就能提交"。
    ⇒ **判定法**：跑完先看 `payload.settings.simulationMode` 必须是 `FULL`，且 `metrics.checks` 长度 FULL≈17 / QUICK=7；不满足就别读指标，先修变体文件再跑。另注意 FULL 与 QUICK 是新 alpha_id（不是同一次仿真换视图），不要拿 QUICK 的 id 去提交。

95. **★ AMR 只有 TOP600 一个 universe，且 d0/d1 是两套几乎不重叠的字段世界（2026-12-08）**：`/data-fields` 列表端点被 429 锁死时，用 `wq_api.field_coverage(b, fid)` **单字段**端点取 `data[]` 并集即可枚举（与 §40 枚举 EUR 宇宙同款方法，已实测有效）。7 个探针结论：AMR universe 全集只有 **TOP600**（delay 0/1），与 §14 记录一致。字段按 delay 严格分层：`model26` / `price_to_mean_earnings` / `anl69 4wk` 只有 d1；`close` / `volume` / `cap` / `returns` 才同时有 d0。d0 用基本面字段直接 `unknown variable`（不是 universe 不可用），换成 PV 字段则仿真正常 COMPLETE。
    ⇒ 换 universe 在 AMR 内物理不可行；d0 虽可当"准换宇宙"，但必须弃 `AMR/D1 Theme ×2.0` 且只能用 PV 字段，性价比低。第 5 条不要从 AMR 换宇宙入手。

96. **★ 主题必须实时查，不要凭账本记忆（2026-12-08）**：`preflight --themes` 当时只有 `AMR/D1 ×2`、`AMR/D1/MODEL ×1.6`、`ASI/D1 ×1(WARNING)`；**EUR 无任何有效主题**，FULL 检查表 `MATCHES_THEMES=None` 也印证。换 EUR 拿不到主题倍率，这是硬事实；旧记录里 EUR 主题（TOPCS1600 ×2）在 12-06 已结束。

97. **★★ EUR/TOP2500 的第二引擎与新的死锁（2026-12-08，S27–S29 共 76 条）**：避开被 `kq8wZWKP` 占用的 `cashflow_op` 后，`mdl26_smahistory_revisions`（cov 0.99 / ac 54）与 `mdl26_smahistory_recommendations`（cov 0.98 / ac 19）是账本 §58 从未测过的 **StarMine 修正/推荐历史**，与 14 条 EUR ACTIVE 的本地 self 只有 **0.36–0.58**（远低于 0.70），确实破除了 self 锁死——这是 AMR 四轮都没做到的。
    但混高 SubU 稳定腿（`anl39_atanbvps` / `bank_borrowings_total`）后撞上新墙：SubU 可修到 PASS（0.81/0.78），但 **S 与 `IS_LADDER_SHARPE` 无交点**——w48 时 S 1.55 / ladder 1.47，w60 时 S 1.29 / ladder 1.55；`CLUSTER_TEST` / `POOL_ORTHOGONAL` 全程不达标。
    ⇒ **TOP2500 第一条易、加仓难**：死法从 self 变成质量检查，不是调权重能解的。若要追第 5 条，应换 region（USA/GLB/ASI）而不是在 TOP2500 上继续 sweep。

98. **★★★ 冷门字段必须「先单因子筛，再组合」——这是 S23–S26 全灭与 S30 出 9 条零 FAIL 的唯一差别（2026-12-09，S30A–S30C 共 133 条）**：在没测过裸信号的字段上做排列组合，等于在噪声上做排列组合（S23–S26 共 167 条最高 S1.16）。正确顺序是三轮：
    **(a) 单因子筛查（1 轮，与组合同价但信息量高一个量级）**：每个字段跑 `rank(ts_backfill(f,60))`，**裸 Sharpe 直接给出方向与强度**——负 Sharpe 取 `-1` 即可用，不需要正负两个变体（省一半额度）。同时天然清掉「coverage 说可用但 FASTEXPR 里不存在」的字段。
    **(b) 只从有信号的字段里按经济含义组合**；(c) 围绕 FULL 通过的骨架做权重/decay/窗口/腿数精扫。
    ⇒ 本轮 AMR 冷门字段读数：`score_change_model_7d` **1.37**（TO54%）、`global_percentile_score` **1.17**（TO12%）、`count_analyst_upward_revision_year_earnings_14d` **1.16**；`avg_change_analyst_recommendation_*d` **全为负（-0.41~-0.77）**⇒ 取 -1 = 评级上调有效；`price_to_mean_estimate_ratio_year2_revenue` **-0.83 且 TO 仅 3.6%**⇒ 取 -1 得极低换手估值腿。

99. **★★ `field_coverage` 元数据不保证变量在 FASTEXPR 里可见（2026-12-09，10/45 条这样死）**：`count_analyst_recommendation_upgrades_60d/90d`、全部 `count_analyst_*_downgrades_*`、`avg_pct_change_estimate_12m_earnings_14d`、`avg_pct_change_estimate_next_year_earnings_30d`、`avg_pct_change_estimate_12m_revenue_14d/30d`、`avg_pct_change_estimate_year_ebitda_30d` 在 `field_coverage` 里明明白白写着 AMR/TOP600/d1 可用（cov 0.85~0.93），仿真却报 `Attempted to use unknown variable`。
    ⇒ 不要因为 coverage 绿灯就把它写进组合表达式；单因子筛查轮就是最便宜的可用性验证。另一坑：`wq_api.field_coverage` 是**模块级函数 `(brain, field_id)`，不是 `BrainSession` 的方法**——写成 `b.field_coverage(fid)` 会 AttributeError 被 except 吞掉，静默产出空结果（本轮第一版就踩了这个，`lowprod_amr.json` 是 `[]`）。

100. **★★★ AMR 的结构检查与 EUR 完全不同：`IS_LADDER_SHARPE` / `CLUSTER_TEST` 在 AMR 根本不出现，唯一杀手是 `LOW_2Y_SHARPE`（2026-12-09，FULL 19 条实测）**
    **(a)** EUR 是 ladder + CLUSTER + POOL 三项锁死；AMR FULL 检查表里 ladder/cluster 直接缺项，`POOL_ORTHOGONAL` 全是负数（-1.2~-2.0，WARNING 但方向健康），**只有 `LOW_2Y_SHARPE` 会 FAIL**。
    **(b)** group_rank/subindustry 骨架（子行业内中性）在 AMR **系统性 2Y 判死**：三条 `D_*` 候选 2Y 只有 0.91/0.93/0.98，而同字段的普通 `rank` 版 2Y 1.6~1.8。⇒ **AMR 要过 2Y 必须用普通 rank，不要 group_rank**（与 EUR 需要 group_rank 压 SubU 的经验相反）。
    **(c)** 全市场 `rank` 版 9 条 FULL **零 FAIL**，SubU 1.50~1.78 轻松过。

101. **★★ 主题倍率会变，且 AMR 现在是 ×3.0 + Pyramid ×1.6（2026-12-09 实时核实）**：`AMR/D1 Theme` 已从账本记的 ×2.0 升到 **×3.0**，同时 `AMR/D1/MODEL Pyramid Theme ×1.6` 也 PASS，**组合倍率 ×4.8**。本轮 19 条 FULL 候选全命中双主题。⇒ 挖 AMR/D1 的性价比远高于 §86 时代；反之也说明「按账本记忆写死倍率」会系统性低估 AMR 的价值。
    低相关打法（对 4 条 AMR ACTIVE 本地 self 只 0.37~0.46，而 §86 时代 FULL 候选是 0.84~0.95 全判死）：**换的是「估值锚 + 质量锚」两个族**，不是换权重——
    ```
    V = -1*rank(ts_backfill(price_to_mean_estimate_ratio_year2_revenue,60))   # 营收口径 FY2 市销率，TO 3.6%
    Q =  rank(ts_backfill(global_percentile_score,60))                        # StarMine ARM 综合分，TO 12%
    + rank(ts_backfill(count_analyst_upward_revision_year_earnings_14d,60))   # 修正广度
    + rank(ts_backfill(expected_surprise_quarter_earnings,60))                # 预期 surprise
    ```
    ACTIVE 用的是 PE/SMN + asset_utilization + PRS；换成「营收市销率 + ARM 综合分」这两个不同族的锚，才把 self 从 0.9 打到 0.4。**同族换字段无效（原则 82），换族才有效。**
    **Fitness 天花板**：`F = S·√(|Ret|/max(TO,0.125))`，TO 已低于 0.125 地板时只能抬 Ret。**decay 是纯负向的**（D_e_02→D_e_14：S 1.97→1.58、Ret 10.0%→8.2%、F 1.76→1.28）——提升 Fitness 要靠**加低换手高收益腿**（本轮 V 腿 TO 仅 3.6%），不要靠 decay。

102. **★★★ 真正的提交瓶颈常常是 `PROD_CORRELATION`，而不是 `SELF_CORRELATION`——而且 PROD 无法本地预估（2026-12-09，试提交 4 条：2 条被 PROD 判死、1 条 ACTIVE）**
    本地 SELF 全部只有 0.37~0.46（远低于 0.70），按"本地指标最优"排序提交，前两条却全挂在 PROD 上：
    ```
    wp3Lq1eY  S2.21 F1.93  →  FAIL PROD_CORRELATION=0.7282(limit 0.7)
    xAVRqQnJ  S2.28 F1.91  →  FAIL PROD_CORRELATION=0.7392(limit 0.7)
    j2o1vXZe  S2.40 F1.48  →  ACTIVE ✅（本轮 S/F 最差的那条）
    ```
    ⇒ **(a)** PROD 与 Sharpe/Fitness/SELF 之间**没有任何单调关系**，把候选按本地指标排队试提交是错的；(b) 403 判定书本身不消耗仿真额度，所以**试提交就是唯一的 PROD 探针**，正式提交前应把它当作"第 4.5 道筛"来用，而不是当成一次性动作。

103. **★★★ `price_to_smartest_estimate_ratio_*` 是 PROD 杀手；降 PROD 靠「水平腿 + 动量腿」配对，不靠换字段族（2026-12-09）**
    - 含 `price_to_smartest_estimate_ratio_year2_revenue` 的两条全超线（0.728 / 0.739）；换成 `price_to_mean_estimate_ratio_year2_revenue` 后一次通过。→ **smartest（最乐观分析师口径）与生产池的分析师一致预期 alpha 高度共线，均值口径才有信息增量**。凡是要降 PROD，先怀疑 `*_smartest_*`、`*_high/low` 这类极值口径。
    - 通过的 j2o1vXZe 多了一条 `score_change_model_7d`（ARM 综合分的 **7 日动量**，裸 S1.37 最强）。动量是时序差分，与静态估值/水平腿天然正交 —— **"水平腿 + 动量腿"是比"换字段族"更直接的降 PROD 手法**；代价是 TO 从 16% 升到 31%。

104. **★★★ 一条 ACTIVE 会把整个同骨架族清零，所以一轮只能落 1 条（2026-12-09，实测）**
    j2o1vXZe 落地后，剩余 8 条候选对 5 条 AMR ACTIVE 的 SELF 从 0.37~0.43 **跳升到 0.767~1.011**，全部判死（最优 0.767 仍 >0.70）：
    ```
    wp3Lq1eY 0.778 | zqgOZjWG 0.882 | xAVRqQnJ 0.855 | 3q1zwx7Z 0.911
    KPvk36bx 1.006 | MPdkOXpk 0.911 | pwx8mE6j 0.767 | mLdZpA81 0.936
    ```
    ⇒ **(a)** 批量 FULL 出 N 条零 FAIL 候选 ≠ N 次提交机会，而是**一次选择机会 + N−1 条陪跑**；N 越大只是提高"选中一条"的期望质量。**(b)** 要落第 6 条，必须**换掉至少两个族**（估值锚、质量锚），同族调权重毫无意义。**(c)** 提交脚本必须"成功即停"（`submit30.py` 的 `if res == "ACTIVE": break`），否则成功后的下一条必然被自己的新 alpha 判死，白烧判定。

105. **★★★ 换 `neutralization` 是绕过 PROD/SELF 的第二把刀，且只有 `STATISTICAL` 是质变（2026-12-09，同一条表达式两种命运）**
    S30C 已确认的强骨架（S2.2+）只改中性化，QUICK 实测与提交结果：
    ```
    中性化        S         2Y          SubU      本地 SELF
    INDUSTRY     2.28      1.70        1.66      0.855
    SUBINDUSTRY  2.35~2.41 1.61~1.63   1.74~1.76 0.701~0.726
    STATISTICAL  2.03~2.07 1.95~2.19   1.24~1.38 0.436~0.586   ← 质变
    MARKET       1.46~1.55 1.42~1.62   0.98~1.18 —
    ```
    提交实测（**同一条 `Q4_d` 表达式**）：
    ```
    INDUSTRY      → FAIL PROD_CORRELATION=0.7392
    STATISTICAL   → ACTIVE ✅（一次通过）
    SUBINDUSTRY   → FAIL SELF_CORRELATION=0.7134（S2.41/F1.90，指标最强的那条）
    ```
    ⇒ **(a)** `STATISTICAL` 把统计因子暴露（size/value/momentum 主成分）整体剥掉，PnL 与生产池/自己旧 alpha 的重叠被切断，**PROD 与 SELF 同时掉到安全区**；`SUBINDUSTRY` 只是切得更细的行业中性，相关结构不变，仍踩线（0.71~0.74）。**(b)** 顺序上应「换字段族 → 换中性化 → 试提交」：换中性化零成本（表达式一字不改）、见效最直接，是性价比最高的一张牌。**(c)** 各中性化的强项不同：想要 S/F 用 SUBINDUSTRY，想要 2Y 用 STATISTICAL（2.0+ 很容易过线），MARKET 全面变弱。

106. **★★★ `Cannot submit QUICK mode alphas`（400）：QUICK 出来的 alpha 根本不能提交（2026-12-09，3 条候选全军覆没）**
    即使 QUICK 指标达标（S2.41/F1.90），提交端点也直接返回 400 拒绝。必须先 `simulationMode=FULL` 重跑同表达式、拿到**新的 alpha id** 才能提交。⇒ **定稿必须走 FULL**；QUICK 只能当侦察，任何"QUICK 结果看着不错就去提交"的流程都是浪费一轮 POST。另：`LOW_SUB_UNIVERSE_SHARPE` 的 limit **随中性化变化**（INDUSTRY 1.27 / STATISTICAL 1.1），不能按记忆比大小，要看判定书实时值。

107. **★★ 三条新数据源实测：AMR 冷门数据集与 ASI Power Pool 都是弱信号区（2026-12-09，共 108 条）**
    - **`behavioral_signals`（AMR，7 字段）**：单因子最强 `consecutive_return_streak_length` **S1.71**、shape 0.88 / crc 0.78 / curv 0.67——**信号是真的**，但 TO 52%~99%；组合后 2Y 能到 2.0~2.35（罕见），全期 S 却只有 1.39 且 TO 86.8%。降换手就丢信号（decay20：S0.94/TO35%；decay60：S0.64/2Y0.75）。⇒ **价格路径形态因子的信息全在短周期，与 0.70 TO 门槛结构性不兼容**，不要再往这个坑里投。
    - **`finnews_nlp_scores`（AMR，105 MATRIX，ac≈0）**：16 条全弱（|S|≤0.43，positive 情绪是反向指标），且 cov 0.53 导致 `CONCENTRATED_WEIGHT` 系统性 FAIL。cov < 0.6 的新闻类数据集在 TOP600 上不可用。
    - **ASI Power Pool（mult 1.0，奖金池 1.5 万美元）**：字段质量顶级——`mmp_nlp_sentiment` **521 个 MATRIX / cov 0.91~1.00 / ac 1~4**、`price_signal_dl` 28 个 / cov 0.92 / ac 1~3；但 59 条单因子筛**全线弱**（最强 −0.82，DL trend 7 条直接失败），**2Y 普遍 0.1~0.9**。ASI universe 只有 TOP500 / MINVOL1M / MINVOL10M。⇒ 亚洲市场 NLP 情绪映射到 TOP500 大盘股后几乎没有 alpha，短期不值得投入。

108. **★★ 两个之前一直没用的元数据端点（比盲猜字段省一个数量级）**
    - `GET /users/self/themes`：返回主题全量，含 **`requirements`、`multiplierDescription`、`recommendedDatasets`（带 id+name）**。`multiplierDescription` 直接写明 ×3 条件：**"Single Dataset Alphas … use at least one underutilized datafield"**。
    - `GET /data-sets?region=&delay=&universe=`：返回该组合下**全部数据集**（AMR/TOP600 有 203 个），带 `fieldCount` / `alphaCount` / `userCount` / **`valueScore`**，按 `(-valueScore, userCount)` 排序即可直接找出"高价值 + 没人用"的料（如 AMR 的 `event_relation` ac=7/uc=3/v=7）。
    ⇒ 挖新方向先看这两个端点，再决定要不要投字段筛。



109. **★★★ 分析师修正信号的方向是"区域属性"，跨区移植必须先重测符号（2026-12-09，实测 5 轮共 100+ 条）**
    同一批修正类字段在不同 region 的符号**完全相反**：
    - **AMR / EUR**：修正是**动量**（上调 → 后续强），所以 AMR 的 6 条 ACTIVE 里 `mdl26_sm_mn_stmt_prc_rt_fy1_rnngs` 一律乘 `-1`（ARM 是"反应强度"，取负才是"低估修正"）。
    - **USA / TOP3000**：修正类字段**全部是反转**。单因子实测（INDUSTRY）：`rank(ARM 反应)` **S=−0.67**、`rank(anl15_bps 12→1 月修正动量)` **−0.45**、`rank(FY1 EPS 7 日一致预期变化)` **−0.45**、净上调广度 `rank(inc−dec, 14d)` **−0.84**、7/14/30 三窗口广度加权 **−1.02**。
    ⇒ **把 AMR 骨架原样搬到 USA，S 会从 +1.3 直接掉成 −0.8**；S35A 的 21 条组合全负就是这个原因。移植的正确姿势是**先跑 3~5 条单因子确认符号**，再组骨架。反过来，反转后的净广度（`rank(dec−inc)`）在 USA 单独就有 **+0.84**，是那里最强的修正类腿。

110. **★★★ 新人最容易忽略的瓶颈：Fitness 是换手率的函数，不是 Sharpe 的函数（USA 实测）**
    `F = S·√(Ret / max(TO, 0.125))`。S37 的骨架 S 已经 **1.40**，但 TO 43% → F 只有 **0.40**；同一骨架加 `ts_mean` 平滑后 S 1.34 / TO **13.2%** / F **0.70**（**TO 砍 70%，S 只掉 4%**）。
    - **能压 TO 的：`ts_mean` 平滑信号**（保住截面信息）> **decay**（EMA 平滑仓位，S 掉得快：decay20 把 S 1.40→0.96）。
    - **压 TO 的收益是分段的**：TO 在 0.125 之上时 F 只看 `Ret/TO` 比值（**加杠杆无效**，S、Ret、TO 同比例放大）；TO 在地板以下时 `F ≈ S·√(8·Ret)`，此时抬 Ret 才有效。
    - **判定"要不要继续压 TO"**：先算 `Ret/TO`。S37C_BBP 是 0.08（垃圾换手），S38B_SM10_55 是 0.27 —— 后者才值得继续调权重。

111. **★★ `analyst_revision_horizons` = 覆盖率 0.96~1.00 的 1095 字段修正广度库，但 USA 里是反向的（2026-12-09）**
    命名规整：`analyst_count_{increasing|decreasing}_{annual|quarterly|next_quarter}_{eps|revenue|ebitda}_{7d|14d|30d}_{后缀}`，共 56 个可归一组合；`alphaCount` 只有 1~37（对比 `model26` 的 53,714 条 = 重度拥挤 + PROD 风险）。**字段本身极干净，但 USA 的净广度是反转信号**（见经验 109）。用它做 USA alpha 必须取负；做 AMR/EUR 仍按动量用。

112. **★ 近零拥挤数据集（uc<10）不等于有 alpha（2026-12-09，17 条实测）**
    `earnings_risk`（uc=9，事件波动率/IV 价差/预测财报涨跌幅）、`stock_cluster_dl`（uc=8，PCA 特征）、`fundamental67`（uc=32，盈余预测标签/类别概率）、`model41`（uc=1，CDS 模型）——**全部无信号**：最高的 `fnd67_coverage_days` 只有 0.55 且 `CONCENTRATED_WEIGHT` FAIL，事件波动率族 TO 50% 但 S 0.1~0.4，类别概率字段甚至出现 −17.4% 年化收益/反向。共同点是 **cov 只有 0.28~0.50**：覆盖率不足的低拥挤集，在 TOP3000 上做不出可分组的截面信号。⇒ 选料顺序应是 **cov ≥ 0.7 优先于 uc 低**。

113. **★★★ ×3 倍率的真实条件被核实了：主题内 6 条 ACTIVE 全部是「单数据集」，且全在 model26（2026-12-09 核实，纠正此前误判）**
    主题原文：`3X for Single Dataset Alphas that meet the theme requirements and use at least one underutilized datafield`。
    此前误判为"跨数据集混腿"，实测核对 `j2o1vXZe` / `QPOE7wqr` 的 8 个字段名，**全部命中 model26 的 668 字段清单**——它们本来就是单数据集 alpha。这解释了两件事：
    - 为什么能拿 ×3.0；
    - 为什么 SELF 会封死：**同一数据集内的字段高度共线**，换个骨架仍在同一张相关矩阵里。
    **判定 ×3 的零成本探针**：FULL 仿真的 `MATCHES_THEMES` 检查里 `extra.themes[].multiplier` 直接给出倍率（3.0 = 单数据集命中，2.0 = 跨数据集）。注意字段级 `themes` 数组标的是"该字段属于主题数据集"（309/314 字段都带），**不是 underutilized 标记**，别拿它做判定。

114. **★★★ 要拿新主题 alpha，正确路径是「换数据集」而不是「换骨架」或「换 region」（2026-12-09，AMR 实测）**
    SELF 共线的根源是数据集级字段相关，同数据集内无论怎么换骨架都逃不掉：AMR model26 跑到第 6 条后，剩余候选 SELF 全部 0.77~1.01。
    换成 model31（盈余质量，233 字段、cov 0.983、ac=0 有 99 个）后，**SELF 立刻回落到 0.50~0.52**，且天然满足单数据集 ⇒ 稳定拿 ×3.0。
    选料三条硬条件：**① cov ≥ 0.9**（覆盖不足做不出截面信号，见经验 112）；② **字段 ≥100 且 ac 中位数为 0**（有组合空间又低拥挤）；③ 数据集 `themes` 含目标主题。
    注意：换 region（如去 USA）虽然也能降 SELF，但**主题倍率直接归零**（USA 无任何主题），等效收益打三折，属于下策。

115. **★★ model31（盈余质量）是 AMR 上第二个可用的基本面族，且换手天然极低（2026-12-09，82 条实测）**
    单腿裸信号（`rank(ts_backfill(f,60))`，AMR/TOP600/d1/INDUSTRY）：
    | 腿 | 符号 | S | TO | 2Y |
    |---|---|---:|---:|---:|
    | `market_to_sales_ratio_last_quarter` 市销率 | −1 | **1.16** | 2.2% | 1.47 |
    | `cashflow_factor_score_change_1q` 现金流分位季变 | +1 | **1.12** | 5.8% | 0.72 |
    | `market_to_book_ratio_last_quarter` 市净率 | −1 | 0.64 | 2.3% | **1.63** |
    | `accrual_factor_score_current` 应计 | −1 | 0.55 | 3.7% | 1.10 |
    | `asset_utilization_ratio_trailing_4q` / `book_value_per_share_prev_year` / `free_cash_flow_trailing_4q` | +1 | 0.18~0.39 | 1.7~2.2% | 1.05~1.19 |
    **组合最优**（`0.40*MS + 0.35*CF + 0.15*AU + 0.10*BPS`）：S **1.61** / F **1.29** / TO **4.8%** / 2Y **1.86** / SubU 1.20 / 本地 SELF 0.504。
    **关键取舍：MB 必须去掉**——MB 与 MS 同属价值族、高度共线，只占权重不贡献增量（含 MB 的骨架 S 1.41~1.49，去掉后跳到 1.58~1.61）。同理 `AU` 权重边际在 0.15~0.20 见顶（0.25/0.30 不再涨）。
    这族的 **TO 只有 4~5%**（model26 那批是 15~30%），而 `F = S·√(Ret/max(TO,0.125))` 在 TO<0.125 时只看 Ret ⇒ 同样的 Sharpe 能换到高一截的 Fitness。

116. **★★ 中性化选择要看因子族，STATISTICAL 会摧毁价值/质量腿（2026-12-09，纠正经验 106 的适用边界）**
    经验 106 说 STATISTICAL 能切断 PROD/SELF，但那是在 model26 修正族上。**在 model31 价值/质量族上完全相反**：同表达式换 STATISTICAL 后 S 1.58→**0.99**、2Y 1.85→**1.17**、F 1.27→**0.51**，全项 FAIL。
    原因是 STATISTICAL 中性化剥掉的正是 size/value/momentum 这类统计暴露，而价值腿的全部信息就在那里。
    ⇒ **规则**：修正/动量族优先试 STATISTICAL（降相关）；**价值/质量/基本面族必须用 INDUSTRY 或 SUBINDUSTRY**，不要碰 STATISTICAL。

117. **★ 预测收益类数据集在 AMR 不可用：信号弱 + 换手爆炸（2026-12-09，28 条实测）**
    `multifactor_return_pred`（669 字段、cov 0.8252、ac 中位 0，含 57 个 `*_regression_pred*` 直接预测收益、233 个 q5、197 个 q1）看起来是理想料，实测：
    - 单因子最高 `short_pred_seasonal_5d_regression_pred_solar` S **0.87**，其余 0.01~0.78，一半为负；
    - **换手率 27%~99%**，`analyst_signal_120d_quantile5` 达 73% 直接 `HIGH_TURNOVER` FAIL；
    - q5−q1 多空价差反而更差（−0.84~0.42），价差放大了噪声。
    机理与 behavioral_signals 同一死法：**预测值每日重算 ⇒ 排序每日翻转 ⇒ 高换手**，而 TO 门槛 0.70 与 `ts_mean` 平滑会同时抹掉短周期信息。
    ⇒ 结论：**"预测收益"字段看着最像 alpha，实际是换手陷阱**；AMR 上可靠的仍是慢变基本面比率（model31/model26 类）。

118. **★★★ 额度用不完的真因是「没有自动续跑」，不是额度不够——`sim_drain.py` 把它变成一个循环（2026-12-09 定稿）**
    过去的循环是**人肉**的：写 plan → 跑一轮 300–600 条 → 看结果 → 收工。一天 5000 条里跑掉 300~1000 条，
    剩下 4000+ 条在北京时间 13:00 清零蒸发。加并发、写更大的 plan 都治不了，因为**停止点是人的注意力**，不是平台。
    `scripts/sim_drain.py` 把停止点交给数据：跑完一轮读回真实 `remaining`（`simulate_batch --quota-out` 回写，
    因为额度只出现在**仿真响应头**里，GET 接口只有分钟级闸门），`remaining > floor` 就继续铺下一批**没跑过**的变体。
    三个设计细节缺一不可：
    - **每轮只写 ≤`--round-cap` 条的小变体文件**：一次性把 5000 条塞一个文件，一条变体静态检查失败就整轮报销（真凶）；
    - **三重去重**（全局 payload 缓存 + 当天已发 hash + 展开缓存）：跨轮/跨会话/隔天重跑都不重复烧额度，所以"跑不完明天接着跑"是零成本的；
    - **账本 `sim_ledger.jsonl` + `--status`**：平台不提供"今天用了多少"的查询接口，不记账就无法验收利用率。
    ⇒ 硬规则：**会话结束前必须 `sim_drain.py --status`，利用率 < 90% 不算完成**。

119. **★★ 静态检查会因为「区域没快照」整批拦下，而快照本来是能自动拉的（2026-12-09 修）**
    `simulate_batch.py` 旧逻辑是 `if snapshot_exists(...) then load else field_lookup={}`，
    于是新区域（如 AMR/TOP600/d1）第一次跑必然得到"字段不在本地快照中，无法验证拥挤度"，整批 0 条发出。
    改为 `load_snapshot(..., brain=brain)` 自动从 `/data-fields` 分页拉一次并落盘到 `references/`；
    拉取失败时退化为「跳过拥挤度校验」而不是拦截（`allow_unknown=True`）。
    代价是一次性 ~3–5 分钟（30 次/分钟请求闸门 × 100 页），换来此后每次都能做拥挤度预筛。

120. **★ `--shard i/n` 是并行排空的关键，但必须是轮转切片而不是连续切片（2026-12-09）**
    两个会话同时排空时，若按连续区间切（`pool[:n/2]` / `pool[n/2:]`），第一片会全是最靠前的骨架，
    多样性塌掉；用 `pool[i-1::n]` 轮转切片，每片都覆盖全部骨架与轴取值。
    `gen_matrix.py --shard 1/2` 与 `sim_drain.py --shard 1/2` 都按这个语义实现。

121. **★★★ 铺量之前必须先验证原子腿——原子腿选错，5000 条和 500 条一样是 0（2026-12-09，4901 条实测）**
    当天把额度利用率从 <10% 拉到 **98%（4901/5000）**，但 **过闸门 0 条**，最好只有 S1.43/F1.06（`JjoddmdO`）。
    诊断结论不是"骨架不够多 / 参数轴不够密"，而是**原子腿选错**：
    - 已跑 plan 的 24 条原子腿全是 `mdl31_*` / `*_score_*` 口径（都取自 `alphaCount == 0` 的零拥挤字段）；
    - 而同一数据集上手工搭出的 S1.58–1.61 组合用的是 `market_to_sales_ratio_last_quarter` +
      `cashflow_factor_score_change_1q` + `asset_utilization_ratio_trailing_4q` + `book_value_per_share_prev_year`；
    - 两者交集只有 1 条（且是**年度**口径 `cashflow_factor_score_change_1fy`），MS / AU / BV 三条腿**根本不在池里**。
    ⇒ 20 骨架 × W[5,10,20,60] × G[industry,subindustry,sector,country] × decay[0,2,4,8] 的 1280 倍放大，
    全部乘在一个没有信号的基底上。**骨架是放大器，原子腿是信号源：放大器再强也放不出不存在的信号。**

    **规则（写死）**：
    1. 新 plan 的每条原子腿**必须先做「单腿侦察」**：`decay ∈ {0,2}` × `neutralization ∈ {INDUSTRY, SUBINDUSTRY}`
       × `W ∈ {5,60}` ≈ 8–16 条，成本可忽略（相对 5000 额度是 0.3%）；
    2. 通过标准：单腿最高 **Sharpe ≥ 0.7**（门槛 1.58 的 45%）**或**该字段已出现在某个已知幸存表达式里；
    3. 未通过侦察的腿**最多占 plan 原子腿的 20%**，且必须与已验证腿**混在同一 blend** 里探正交性，
       **不许单独成群成族**（否则就是一整族炮灰）；
    4. 跑空的 plan 要在 `plans/README.md` 标注 `[已跑空 · 0 过闸]`，避免下个会话重复烧额度。

    零拥挤是**必要不充分**条件。这也是 §8.6.4 那条反模式（只跑 `alphaCount == 0`）的深层代价：
    不只是搜索空间变窄，而是**连"有没有信号"都没验证，就开始乘 1280**。

122. **★★★ 平台 `remaining` 与「发出条数」不是 1:1 —— 本地账本会把额度误判成"已耗尽"（2026-12-09 实测）**
    同一 EST 日发出 **5301 条**（8 轮 4901 + 2 轮 400），本地账本算 `remaining = max(0, 5000 - 5301) = 0`，
    于是判定「额度已排空」收工；但平台响应头当时报 **`remaining = 3585`**，即**平台只扣了 1415**（约扣 27%）。
    ⇒ QUICK 批量仿真的计费与"发出条数"不成正比（一个 multi-simulation 批次内 10 个子 alpha 未必各算 1 次，
    或按权重/时长折算 —— 具体规则待核实）。**每批的扣减量只有响应头知道，条数推不出来。**

    危害比"跑不够"更隐蔽：**它让"其实还剩 70% 额度"看起来像"已经跑满了 98%"**。
    旧逻辑 `remaining = min(platform, local)` 会因此提前几小时收工，还打印一个漂亮的利用率。

    **修正（已生效）**：
    - `sim_drain.py` 的决策路径改为**平台 `remaining` 唯一权威**；本地账本只在平台值缺失时兜底；
    - 只有响应头**连续两轮完全相同**且本轮确有发出，才判为"滞后"，按发出量自行扣减；
    - `--status` 的利用率改为 `(5000 − 平台remaining)/5000`，**条数只作吞吐参考**
      （旧口径曾算出 `5301/5000 = 106%` 这种荒谬值，反证条数不是额度）。

    ⇒ 验收口径必须改：**看平台 `remaining`，不看发出条数。**
    "跑了 5000 条"≠"额度用完了"；"额度用完了"也可能只跑了一千多条。
    每轮结束打印的那行 `剩余额度: N` 才是唯一可信的进度条。

123. **★★★ 「0 过闸」可能只是闸门口径错了——质量线不能当平台线用（2026-12-09）**
    `sim_drain.py` 原先用 `gate_ok`（内含**自设质量线 Fitness ≥ 2.0**）统计过闸数，
    于是当天 1280 条排空全部显示「过闸 0 条」，看起来整个 plan 又报废了。
    逐条查平台才发现：`rK9W8mm1` 的 `is.checks` **七项全 PASS**
    （S **1.74** / F **1.50** / TO 4.33% / SubU 1.35 / 2Y **1.60**）。
    按平台线（F ≥ 1.0）这一批实际有 **22 条可提交**（第 1 轮 12 + 第 2 轮 10）。

    ⇒ **闸门必须拆成两级，混用会把"能交"记成"不能交"**：
    - **可提交** = 平台线（S/F/TO 达标 **且** `is.checks` 无 FAIL/ERROR）→ 决定"能不能交"；
    - **优质** = 本地质量线（F ≥ 2.0、Margin ≥ 10‱）→ 决定"值不值得交"。

    **为什么这条比"跑不够"更危险**：AMR 基本面族的 Fitness 普遍落在 1.3–1.6，够不到 2.0。
    拿质量线当闸门，这个族**永远显示 0 产出**，于是下次会错误地"换方向"，
    把真正有效的搜索空间整族扔掉 —— 而它其实一直在稳定产出可提交 alpha。

    固定口径（已写进 `sim_drain.py`）：`gate_pass` = 平台可提交数，`quality_pass` = 达质量线数，
    分诊表并列两个标记（`✅` 可交 / `★` 优质）。质量线保留，但它只影响标记，**不影响计数**。

124. **★★★ 骨架不是杠杆，原子腿才是——14 个骨架的峰值全落在同一个数字上（2026-12-10，2772 条实测）**
    `amr_m31_retboost` 用 14 个骨架（权重网格 4 + `ts_zscore` 2 + `ts_rank` 2 + `ts_delta` 2 +
    水平变化混合 2 + 两腿 2）× 6 窗口 × 3 中性化，跑完 2362 条有指标的结果，
    **峰值一律是 S1.73 / F1.52**，只有均值不同（F 0.23–0.90）。
    ⇒ 当一个族的峰值在几十个骨架之间**完全重合**时，结论不是"再换骨架"，而是
    **这条信号已经被榨干，必须换信号族**。判断指标：`峰F / 均F` 的比例越大
    （本例 1.52/0.90 = 1.7），说明效果完全由腿组合决定，骨架只是同一批数字的不同排列。

125. **★★ `nanHandling` 与 `truncation` 在"ts_backfill + TOP600"这两种情形下都是死参数（2026-12-10）**
    - `nanHandling`：3 组严格配对（同表达式同设置，仅 ON/OFF 不同）ΔS = ΔF = **0.00**。
      `ts_backfill(x, W)` 已在因子层填满 NaN，平台兜底开关轮不到生效。
      ⇒ 经验 110 那条"S 1.83→1.19"**只适用于 EUR 价量族的裸字段**，不能外推到慢变基本面。
      别为它专门设轴（保留 OFF 无害，但别指望收益）。
    - `truncation`：0.05/0.08/0.12/0.15/0.20 五档给出**完全相同**的 S/F/TO（小数位一致）。
      TOP600 等权仓位仅 0.17%，5–20% 的上限从不触发。要动集中度得换小 universe，
      或直接把单腿权重压过 0.4。
    **教训**：设轴之前先用 2–4 条配对变体验证这个轴"动不动"，
    成本 4 次仿真，能省下成百上千次打在死轴上的额度。

126. **★★★ 静态检查会拦截"ACTIVE 池已用字段"——这是保护，不是障碍（2026-12-10）**
    20 条 model26 候选腿里 **11 条**被拦：`字段 X 已在你的 ACTIVE 池中使用，撞 SELF_CORRELATION 风险高`。
    如果强行 `--allow-unknown-field` 绕过去，等于**故意造一条和自己已有 alpha 高相关的候选**，
    提交时必然撞 `SELF_CORRELATION`。
    ⇒ **侦察前先做集合差**：候选字段池 − ACTIVE 池（`.active_fields_cache.json`，157 个字段）。
    这一步零成本，能把"侦察多少条腿"从 20 降到 9，省下 66 次仿真。
    剩下的自由字段才是有价值的方向——它们**天然与现有 alpha 正交**。
    侦察结果：9 条里 4 条通过（`GPRS` S1.17 / `APCE7` 1.10 / `AUC14` 0.89 / `ARE7` 0.86），
    其中 `GPRS` 的 1.17 比 model31 任何单腿都高——**换族比调参更能抬天花板**。

127. **★★★ `IS_LADDER_SHARPE` 是最紧的闸门：全样本 S1.9 也会因为它卡死（2026-12-10，640 条实测）**
    QUICK 模式的平台检查只有 7 项（`LOW_SHARPE / LOW_FITNESS / LOW_TURNOVER / HIGH_TURNOVER /
    CONCENTRATED_WEIGHT / LOW_SUB_UNIVERSE_SHARPE / IS_LADDER_SHARPE`），失败频次依次是
    505 / 193 / — / — / — / 0 / **496**。
    **头部候选全部以 0.01–0.03 之差卡在 ladder 上**：

    | alpha | 全样本 S | F | ladder S | 门槛 |
    |---|---:|---:|---:|---:|
    | `vRZvNWZv` | 1.93 | 1.84 | **1.56** | 1.58 |
    | `O0RxGGxR` | 1.95 | 1.79 | **1.55** | 1.58 |

    ⇒ 分诊不能只看 S/F。**按 F 排序的前 N 名里，绝大多数是 ladder 不达标的高换手/高不稳定性候选**，
    真正能提交的是「全绿 23 条」那一档（本轮最好 `omRgNnwk` S1.87/F1.71）。
    排序时请直接看 `gate_pass` 列表（`sim_drain` 的 `submit_ok` 已含 checks），
    不要自己拿 S/F 排——否则会把一批交不出去的 candidate 当成果汇报。

    **ladder 与换手/权重的关系（可用于反推怎么修）**：把最强但换手最高的腿
    （如 `global_percentile_rank_score`，TO 12%）权重从 0.30 压到 0.15–0.20，
    全样本 S 会降 0.05–0.10，但 ladder 会回升，往往净效果更好。
    换更平滑的同族腿（`count_analyst_upward_revision_next_year_earnings_14d`，TO 24% 但信号更平）也能达到同样目的。

128. **★★★ 降 `PROD_CORRELATION` 唯一有效的手段是「掺一条 PV 反转腿」，不是调权重/换中性化（2026-12-10，13 条试提交实测）**
    同一天把 13 条 **S≥1.58 / checks 全绿** 的 FULL alpha 拿到提交口，**12 条被 `PROD_CORRELATION` 拦下**，
    实测值分布：**0.7063 – 0.8095**。逐项排除后结论明确：

    | 试过的改法 | 结果 |
    |---|---|
    | 价值复合换权重（0.45/0.25/0.30、0.35/0.35/0.30） | S 1.86–1.89，PROD 仍在 0.70+ |
    | 换 `ts_backfill` 窗口（5 / 10 / 20） | S 1.86，无差别 |
    | 换 `neutralization`（SECTOR / SUBINDUSTRY / STATISTICAL / MARKET） | SECTOR 1.78、SUBIND 1.76（ladder 1.58 FAIL）、STAT 1.49、MARKET 1.23 |
    | 换 `decay`（2 / 4） | **ladder 从 2.05 掉到 1.56–1.53，直接 FAIL** |
    | 换族（model26 estimate/surprise 复合） | S 2.02 / F 1.82 最好，PROD **0.8095（更高）** |
    | **掺 10% PV 反转腿** | **S 1.87→2.09、PROD 0.7063→0.6855 → ACTIVE** |

    配方（今日唯一 ACTIVE `Wj3V3pwx`，dateSubm 2026-12-10）：
    ```
    rank(0.30*rank(ts_backfill(-1*market_to_sales_ratio_last_quarter,10))
       + 0.30*rank(ts_backfill(cashflow_factor_score_change_1q,10))
       + 0.30*rank(ts_backfill(global_percentile_rank_score,10))
       + 0.10*rank(-1*ts_delta(close,10)/close))            # ← 这一腿是钥匙
    ```
    AMR/TOP600/D1, INDUSTRY, decay 0, trunc 0.08 → S **2.09** / F **1.92** / TO 14.0% / Ret 11.8% /
    DD 8.0% / ladder 2.28(2.02) / SubU 1.34(1.11) / **SELF 0.6075、PROD 0.6855** /
    主题 ×2.0 + ×1.4 / `POOL_ORTHOGONAL = −2.29`（极端正交）。
    ⇒ 机理：纯基本面复合的持仓和全行业生产池高度同构；掺一条**高频正交**（10 日反转）会同时
      **抬 S（分散化）** 和 **压 PROD（改变持仓结构）**，而这正是经验 103 说的"水平腿 + 动量腿配对"，
      只是权重可以很小（10% 就够）。**判据：先加 10% 反转腿再谈调参。**

129. **★★ `PROD_CORRELATION` 与本地 SELF 预筛**完全不相关**，别再拿 `local_self_corr.py` 的 est 当替身（2026-12-10）**
    实测对照（同一批候选）：

    | alpha | 本地 est | 平台 SELF | 平台 PROD | 结局 |
    |---|---:|---:|---:|---|
    | `akeE1xMW`/`LLEd5jk9` | **0.407** | — | **0.750** | 拦 |
    | `omRgNnwk`/`kqvZJ7Kl` | **0.671** | — | **0.7063** | 拦（最接近） |
    | `Wj3V3pwx` | 0.60 量级 | **0.6075** | **0.6855** | **ACTIVE** |

    本地 est 最低的那条 PROD 反而最高（0.75）。原因是参照集不同：本地比的是**自己的 ACTIVE**，
    平台 PROD 比的是**生产池**（远大于自己的池）。⇒ 本地预筛只能排 SELF；
    **PROD 只能靠"试提交"探底**——好在被 403 判定书拦下**不消耗每日 1 条额度**（status 仍 `UNSUBMITTED`），
    所以「造 5–10 条结构不同的候选，逐条试提交，读到 PROD 就换下一条」是合法且低成本的策略。
    需要批量化时用新增的 `scripts/submit_try.py`（依次 POST，命中 ACTIVE 即停）。

130. **★★ VECTOR/事件型字段不能用 `ts_backfill`，而且一个坏变体会毒死整批（2026-12-10）**
    报错 `Operator ts_backfill does not support event inputs`。快照里 `type=VECTOR` 就是事件型
    （如 `analyst16` 的 `anl16_actsurprise`），`type=MATRIX` 才能进 `ts_backfill`。
    **代价不对称**：multi-simulation 一批 4–6 条，其中 1 条非法字段会让**整批**返回 ERROR/`n/a`，
    看起来像"信号不行"，实际是配方写错。⇒ 拼 plan 前先 `ftype.py` 过一遍 `type`，
    并把 VECTOR 字段改成裸 `rank(F)` 或干脆换 MATRIX 同义字段。

131. **★ 多仿真批次撞 `ProxyError` 会整批 CANCELLED，`--concurrency 1` 明显更稳（2026-12-10）**
    现象：日志里 `! 批次异常：ProxyError('Unable to connect to proxy', RemoteDisconnected(...))`，
    随后该批 4–7 条结果全是 `n/a`，**额度照扣**。
    同一份变体文件重跑即恢复（缓存会命中已完成的那几条）。
    实测 `--concurrency 2` 时撞断连的概率明显高于 `--concurrency 1`，
    ⇒ 提交日/小批次（≤8 条）一律用 `--concurrency 1`，把稳定性放在吞吐前面。

132. **★★★ 决定天花板的是「方言熵」，不是额度利用率——2772 条一个方言，等于 1 条（2026-12-10，纠偏）**
    把 `amr_m31_retboost` 的 14 个骨架压成结构指纹（算子集合 + 字段集合 + 形状），
    它们**几乎完全一致**：算子恒为 `{rank, ts_backfill}` ∪ `{ts_rank/ts_zscore/ts_delta}`。
    据此算出的方言熵只有 **0.3 bit**、平均两两相似度 **0.9+**。
    后果是完整的因果链，不是巧合：结构同源 → 日收益高度相关 → 彼此撞 `SELF_CORRELATION`，
    且与市面上所有 rank-blend 价值 alpha 撞 `PROD_CORRELATION`（实测 0.71–0.81）。
    而**改权重/改窗口/改 decay/改中性化这四个轴全试过，指纹一个字节都没变**。
    ⇒ 从今天起，「多样性」的验收指标是 `gen_matrix --diversity-report` 的三个数
    （方言熵 ≥2.0 bit、平均相似度 ≤0.75、最大族占比 ≤40%），而不是「今天跑了多少条」。
    能改变指纹的只有两件事：**换算子、换结构**。词表见 `references/idioms.md`。

133. **★★★ `wrappers` 后置变换层是「1 个骨架 → N 种方言」唯一的廉价手段（2026-12-10 新增能力）**
    在 plan 里加一段 `"wrappers": {"W1": "group_zscore({OUT},{G})", "W3": "trade_when(...,{OUT},-1)"}`，
    骨架算出的表达式代入 `{OUT}` 被外层重写。改 4 行 JSON 就把 1 个骨架变成 4 种方言，
    而手写 4 个新骨架的认知成本高一个数量级。
    实测 `plans/amr_idioms.plan.json`（18 骨架 × 5 wrapper × 方言）：
    方言熵 **5.68 bit**、平均两两相似度 **0.36**、最大族占比 32%，
    对照 `retboost` 的 0.3 bit / 0.9+。
    坑：`{OUT}` 是保留占位符，wrapper 里其余 `{}` 必须来自 `axes`，否则 `gen_matrix` 直接报错；
    叠 `trade_when` 后复杂度会破 8，必须 `--max-complexity 12~14 --max-same-op 4`。

134. **★★ 每个 700 条的小轮都必须是「全方言切片」，否则随机洗牌会把它洗成单一方言（2026-12-10 修）**
    `sim_drain.py` 原来对整池做 `random.shuffle` 再切前 N 条 —— 一个 700 条的轮次
    很可能整轮落在同一两个骨架上，于是"今天跑了 700 条"实际上是 1 个 alpha 的 700 个参数点。
    已改成**两级轮转**：先骨架之间轮转，再在同一骨架内对 wrapper 轮转，
    保证**任意长度的前缀切片都先覆盖全部骨架**（实测 40 条的小轮即可覆盖 18 个骨架 / 5 个族）。
    `--sample-seed` 仍然保留（显式要随机时用），但不再是默认。
    ⇒ 判断「这一轮有没有意义」的标准是：轮次文件里骨架数 = plan 的骨架数。
    可用 `python3 -c` 数轮次文件的 `name.split('__')[0]` 去重个数。

135. **★★ `novelty_audit.py` 的「换皮组」才是真信号，「同方言簇」只是提示（2026-12-10）**
    两件事容易被混为一谈：
    * **换皮组** = 把表达式里的数字全抹成 `#` 后完全相同 → `rank(0.4*rank(a)+0.6*rank(b))`
      与 `rank(0.35*rank(a)+0.65*rank(b))` 是同一件事。这是**该砍**的（占额度不产出信息）。
    * **同方言簇** = 结构指纹相似度 ≥0.95 → `rank(a−b)` 与 `rank(b−a)` 会落进同一簇，
      但它们是方向相反的两个赌注，**都值得跑**。
    实测 `amr_idioms` 400 条：换皮组 41 组/110 条（27.5%，全部来自窗口与权重轴）、
    同方言簇 76 组/217 条（正常，因为 wrapper 与骨架本就同方言）。
    ⇒ 换皮组占比 >30% 时，正确动作是**砍掉权重轴、加方言**，不是继续铺量。
    `--drop-reskin` 会把每组只留第一条，配合 `--write-filtered` 直接产出可跑的变体文件。

136. **★★ 算子可用性随 region/universe/账号等级而变，旧探针结论不能跨场景复用（2026-12-10 立规）**
    `references/empirical-log.md` 记着 2026-08-13 USA TOP3000 的一次逐条探针：
    `regression_neut`/`group_normalize`/`ts_ir`/`ts_percentage`/`ts_entropy`/`group_median`
    等一大批报 `unknown operator`；可是同一份仓库里 `ts_ir`、`group_median` 在别的日期
    又被成功用过。⇒ 可用性是 `(region, universe, 账号等级, 平台版本)` 的函数，不是算子的属性。
    规矩：**某 region 第一次用某个方言前，先 `python scripts/op_probe.py --region X --universe Y --idioms E,J,K`**
    （每个算子 1 次额度 = 0.02% 日额度，30 个才 0.6%），结果缓存到
    `references/op_availability.json`，之后所有 plan 直接查缓存（`--show` 零额度）。
    这比"写了一整份 plan 结果整批 unknown operator、一条坏变体毒死 4–6 条批次"便宜三个数量级
    （与经验 130 同源）。

137. **★★★ `static_check` 的字段抽取对 `-1 * field` 这类最常见写法返回空集，ACTIVE 护栏与拥挤度护栏双双失明（2026-12-10 修）**
    症状：`extract_signal_fields("rank(ts_backfill(-1 * market_to_sales_ratio_last_quarter,10))")`
    返回 **`set()`** —— 因为递归进入 `-1 * field` 后内部**没有任何函数调用**，
    旧实现的 `func_pattern` 循环空转，直接返回空集。
    后果不是"少报一个字段"，而是**两条最重要的仿真前护栏对 `-1 * 字段` 完全失效**：
    ACTIVE 池撞车检测不到（会白跑一批注定撞 SELF 的变体）、
    拥挤度检测不到（会白跑高 alphaCount 字段）。
    修法：递归时若整段没有函数调用，按「标识符 − 算子名 − 基础价量 − 命名参数名」兜底收为信号字段
    （`std=4` 这种 kwargs 必须先剃掉，否则会把 `std` 当成字段）。
    ⇒ **改了这段代码必须回归三条用例**：`-1 * field` 抽到字段、`winsorize(..., std=4)` 抽不到 `std`、
    `rank(-1*ts_delta(close,10)/close)` 抽空（纯价量合法豁免）。

138. **★★★ 「展开条数」不是「真赌注数」：11808 条展开只有 483 个结构（2026-12-10 度量）**
    把 `amr_idioms` 全量展开后按「数字抹成 #」归一化去重，得到 **483 个结构**，
    平均每个结构 **24.45 条**（×2 窗口 × 2 中性化 × 3 decay × 权重组合）。
    也就是说，一份写着"11808 条变体、方言熵 5.78 bit"的 plan，**真实的独立赌注只有 483 个**。
    这和 `amr_m31_retboost`（2772 条 / 方言熵 0.3 bit）是同一个病，只是隐蔽得多：
    plan 层的多样性指标（骨架间相似度）合格，**展开层的倍数全在数值轴上**。
    ⇒ 铺量前除了 `--diversity-report`，还要跑一次**结构去重统计**：
    `python dedupe_struct.py plans/p.json out.json` —— 输出的「结构 N 个」才是今天真正的赌注数。
    正确顺序是：**先跑 N 个结构各一条（省额度、信息密度最高），等某几族冒头后再回头扫它们的 settings**。
    反过来（一上来把 24 倍 settings 全摊开）等于用 24 倍额度换 1 倍信息。

139. **★★★ AMR model31 的自由字段里只有 PB 族有信号，质量/杠杆/现金流/应计全死（2026-12-10，16 腿 96 条侦察）**
    前提：ACTIVE 池已占 `market_to_sales_ratio_last_quarter` / `cashflow_factor_score_change_1q` /
    `global_percentile_rank_score`（就是昨天交的那条），所以 model31 只剩 230 个自由字段。
    挑 16 条覆盖 7 个经济维度做单腿侦察（`rank(ts_backfill(f,60))`，AMR/TOP600/d1/INDUSTRY）：

    | 腿 | S | TO | 判定 |
    |---|---:|---:|---|
    | `market_to_book_ratio_last_year`（PBY，取负） | **0.79** | 1.8% | PASS |
    | `market_to_book_ratio_prev_quarter`（PBQ，取负） | **0.73** | 1.7% | PASS |
    | `dividends_per_share_last_quarter` | 0.29 | 2.3% | FAIL |
    | `mdl31_roe_pct_t4q` / `_last_y` / `return_on_equity_percent_last_year` | 0.27 / 0.11 / 0.11 | 2% | FAIL |
    | `mdl31_om_pct_last_qtr`（经营利润率） | 0.26 | 3.0% | FAIL |
    | `book_value_per_share_last_year` / `mdl31_bv_share_prior_qtr` | 0.27 / 0.23 | 2% | FAIL |
    | `mdl31_erq_re_rk_prior_qtr`（盈余质量排名） | 0.02 | 2.4% | FAIL |
    | `mdl31_fcf_mm_last_y`（取负） / `mdl31_acc_chg_1_qtr`（取负） | −0.07 / −0.26 | 2–5% | FAIL |

    ⇒ **model31 只有一个引擎（PB 价值），而 PB 与已被占用的 MS 同属价值族且高度共线**
    （经验 115 早就写过"MB 必须去掉，与 MS 共线"）。所以这一族的第二条 alpha 不是换骨架能解的，
    必须**换数据集**（经验 114）。另附一条成本课：`recon_legs.py` 的 rationale 门槛是 **≥10 字**，
    文案写短了会整批被静态检查拦下（`book_value_per_share_last_year 缺少经济学解释`），
    白白多花一次登录 + 一轮准备。

140. **★★ `sim_drain.py --variants` 把「原创性审计」接到「排空循环」上（2026-12-10 新增）**
    之前 `--write-filtered` 的产物只能喂 `simulate_batch --file`，而排空循环只吃 plan，
    于是"审计 → 过滤 → 排空"中间必须手工搬运，实务上就没人做。
    现在：`python scripts/sim_drain.py --plan p.json --variants filtered.json ...`，
    排空器不再展开 plan，只从过滤后的变体文件建池（plan 仅提供 defaults / rationale / 门槛），
    并且仍然给每条算 payload hash 去重。⇒ 换皮组（同一结构换权重/窗口）可以在**进入额度之前**就砍掉。
    限制：`--variants` 必须与 `--plan` 搭配（变体文件不带 region/universe/neutralization）。

141. **★★★ Fitness 的分段阈值：TO ≤ 12.5% 之后，再降换手对 F 一分钱也不值（2026-12-10 定量确认）**

    `F = S · √(Ret / max(TO, 0.125))`。分母里有 `max(TO, 0.125)`，所以：

    - **TO > 12.5%**：降 TO 直接抬 F，这是唯一杠杆 —— 但代价是 S 同步掉。
    - **TO ≤ 12.5%**：分母锁死在 0.125，**再降 TO 对 F 零收益**。此时唯一杠杆是抬 S。

    这条把「平台线 S≥1.58 & F≥1.0」拆成两个完全不同的战场：

    | TO 区间 | S=1.58 时 F=1.0 所需的 Ret | 该打什么 |
    |---|---|---|
    | 30%（旧 PB+修正族） | 14.0% | 抬收益（几乎不可能） |
    | 19% | 9.0% | 降 TO + 抬收益 |
    | **≤12.5%** | **5.0%** | **只抬 S（分散化）** |

    ⇒ 这解释了 2026-12-10 那两轮的全部结果：PB+修正族最好 S1.58/TO35.5%/Ret7.6% → F0.73；
    decay 精扫把 TO 压到 19.4% 但 S 掉到 1.29 → F0.81，**沿 F=S√(Ret/TO) 曲线滑，永远够不到 1.0**。
    也解释了为什么 decay 16/30 是纯损耗（中位 S 0.65/0.70，TO 6.5%/9.0%，F 反而 0.38/0.41）。
    **战术结论：先找 TO ≤12.5% 的低换手信号，然后只做一件事 —— 用低相关腿部分散化把 S 从 1.1 抬到 1.58。**

142. **★★★ AMR 近两周最强的新引擎是 model26 的 SmartEstimate/ARM 排名族（2026-12-10，两轮 155 条侦察）**

    第一轮（20 腿 × 3 骨架 × 2 decay = 120 条）+ 补侦察（5 腿 30 条），单腿侦察线 S≥0.71：

    | 腿 | S | F | TO | Ret/TO | 备注 |
    |---|---:|---:|---:|---:|---|
    | `mdl26_sma_arm_country_rank` | **1.22** | **0.94** | 13.1% | 0.593 | 最强，单腿已贴住 F=1.0 |
    | `mdl26_arm_arm_global_rank` | **1.13** | **0.88** | 12.3% | 0.607 | |
    | `star_arm_pref_earnings_score` | 0.87 | 0.59 | 12.2% | — | |
    | `star_arm_revenue_score` | 0.82 | 0.52 | 11.3% | — | |
    | `star_arm_region_rank_decimal` | 0.81 | 0.53 | 7.7% | — | |
    | `mdl26_prsprise_pct_fy2_earnings` | 1.02 | 0.66 | 10.9% | 0.61 | |
    | `mdl26_prsprise_pct_fy1_earnings` | 0.79 | 0.45 | 10.7% | — | |
    | `star_arm_recommendations_score` | 0.77 | 0.39 | 3.9% | — | |
    | `mdl26_arm_score_change_90` | 0.71 | 0.31 | 16.5% | — | |

    **三个反直觉的细节：**

    1. **最好的变体全是 `RAW`**（骨架 = `{A}`，字段裸用，不加 `rank(ts_backfill(...))`）。这些字段本身
       已经是 0~1 的百分位排名，`rank` 近乎幂等，`ts_backfill` 只是把信号冻成陈旧值，纯亏。
    2. **`mdl26_arm_score_change_30` 不存在**（`unknown variable`），别照名字类推 `_90` 一定在。
    3. **融券 model239 六个口径全废**：`aggregated_lending_contract_count` 0.12 / `daily_short_interest_model_score`
       0.32 / `average_contract_age_aggregated` 0.03 / `cross_sectional_activity_difference_agg` −0.06 /
       `aggregated_loan_rate_non_cash_collateral` −0.18 / `activity_change_aggregated_metric` **−0.59**。
       "与基本面正交所以 PROD 风险低"这个理由很好，但**信号本身就负**，正交没有意义。

143. **★★ 侦察里成批的 `ProxyError` / `CANCELLED` 是网络瞬断，不是字段不存在 —— 必须看 message 再决定弃腿（2026-12-10）**

    第一轮 20 条腿里 6 条没出结果，其中：
    - `mdl26_arm_score_change_30` → `unknown variable`（真死）
    - `star_arm_revenue_score` / `_recommendations_score` / `_pref_earnings_score` →
      `批次异常：ProxyError('Unable to connect to proxy', RemoteDisconnected(...))`（瞬断）
    - `mdl26_sma_arm_country_rank` / `mdl26_arm_score_change_90` → `CANCELLED`（连带取消）

    ⇒ **重跑这 5 条，5 条全 PASS**，其中 `mdl26_sma_arm_country_rank` 是整轮最强的腿（S1.22/F0.94）。
    如果按"没结果 = 没信号"处理，就会把最好的引擎扔进垃圾桶。
    **规矩：侦察报告里凡是没有数值的腿，先去 `recon.jsonl` 读 `message`，区分 `unknown variable`（弃）与
    网络/取消（重跑）。重跑成本 5 腿 30 条 = 0.6% 额度。**

144. **★★ `hump` / `ts_target_tvr_*` 的第 2 个参数是关键字属性，写成位置参数会被算成"两个输入"（2026-12-10 探针）**

    AMR/TOP600 上的实测（`references/op_availability.json`）：

    | 算子 | 实测结果 |
    |---|---|
    | `hump(rank(close), 0.01)` | ❌ `Invalid number of inputs : 2, should be exactly 1 input(s)`（位置参数不算参数） |
    | `ts_target_tvr_hump(rank(close), 0.1)` | ❌ `Required attribute "target_tvr" must have a value` |
    | `hump_decay` / `ts_target_tvr` / `ts_decay_exp_window` / `jump_decay` | ❌ `unknown operator`（不可用） |
    | `ts_decay_linear` | ✅ OK |

    ⇒ 正确写法是 `hump(x, hump=0.01)`、`ts_target_tvr_hump(x, target_tvr=0.1)`。
    结合经验 141：这两个算子只在 **TO > 12.5%** 时才有意义（把 TO 拽回阈值以下），
    TO 已经低于 12.5% 的锚族上用它 = 白烧额度。

145. **★★★ `rank(ts_backfill(f, W))` 是 AMR 百分位排名类字段的**信号杀手**：吃掉 1/3 的 Sharpe 和 1/3 的收益（2026-12-10 定量）**

    同一批腿只换骨架形式（AMR/TOP600/d1/INDUSTRY/decay 0），结果单调恶化：

    | 腿 | `{f}` 裸用 | `rank(ts_backfill(f,5))` | `rank(ts_backfill(f,60))` |
    |---|---|---|---|
    | `mdl26_sma_arm_country_rank` | **S1.22 · Ret7.73% · TO13.1%** | S0.87 · Ret5.52% | S0.82 · Ret5.20% |
    | `mdl26_arm_arm_global_rank` | **S1.13 · Ret7.52% · TO12.3%** | S0.83 · Ret5.58% | S0.76 · Ret5.10% |
    | `star_arm_pref_earnings_score` | **S0.87 · Ret5.81% · TO12.2%** | S0.57 · Ret3.81% | S0.56 · Ret3.69% |

    **机制**：这些字段本身就是 **0~1 的横截面百分位排名**，所以

    1. `rank()` 对它们是**近乎幂等**的（只改变权重分布，不改变排序）；
    2. `ts_backfill(f, W)` 用 W 天前的旧值填充缺失 —— 而排名类字段的缺失恰恰是"信息真空"，
       填旧值等于把信号冻成陈旧值。**Ret 直接掉 33%**（7.73% → 5.20%），TO 掉 4 倍，
       Ret/TO 反而从 0.59 升到 1.58 —— 但经验 141 说 TO 已低于 12.5%，分母锁死，
       所以 TO 的改善**一分钱 F 都没换来**，只剩 S 的暴跌。

    ⇒ **规则：横截面排名类字段（名字里带 `rank` / `percentile` / `score` 且值域 0~1）
    一律裸用或只加横截面算子（`group_zscore` / `group_rank`），绝不加 `ts_backfill`。**
    这与"时序字段必须 backfill 去 NaN"的旧习惯（经验 130 的 VECTOR 同理）正好相反，
    铺量前必须按字段类型分流。

    **配套教训**：`gen_matrix` 的本地复杂度闸门会把这个区别压平（`A_raw` = `{A}` 只有阶数 0，
    和 `A_rk` = `rank({A})` 都算"合法"），所以**不能靠闸门替你选形式** ——
    一份 plan 里必须显式并列 `{A}` / `rank({A})` / `group_zscore({A},{G})` 三种骨架，
    让平台告诉你哪个形式对这批字段有效。2026-12-10 第一版 `amr_armgl_anchor` 就是漏了裸字段骨架，
    开了 10 批（约 100 条）才发现主干全在被 `ts_backfill` 削弱的分支上，被迫停机重写。

146. **★★★ AMR 上第一个 F 过线的配方：`0.80 * ARM区域排名 + 0.20 * rank(-市净率)`（2026-12-10，126 条实验）**

    ```
    0.80 * star_arm_region_rank_decimal + 0.20 * rank(-1 * market_to_book_ratio_last_year)
    → S 1.33 · F 1.12 · TO 12.2% · Ret 8.87% · DD 19.5%   (AMR/TOP600/d1/INDUSTRY/trunc0.08/decay0/nanOFF)
    ```

    **F 已经过平台线 1.0，唯一缺口是 S 差 0.25 到 1.58。** 同批复现过的搭档：

    | 表达式 | S | F | TO | Ret |
    |---|---:|---:|---:|---:|
    | `0.8*ARMR + 0.2*rank(-PB_last_year)` | 1.33 | **1.12** | 12.2% | 8.87% |
    | `0.8*ARMR + 0.2*rank(-PB_prev_quarter)` | 1.28 | **1.05** | 12.2% | 8.44% |
    | `0.8*SMAUSA + 0.2*rank(-PB_last_year)` | 1.25 | 0.99 | 13.2% | 8.25% |
    | `0.8*ARMG + 0.2*rank(-PB_prev_quarter)` | 1.18 | 0.95 | 12.3% | 8.18% |
    | `ARMR` 裸腿（无价值腿） | 1.14 | 0.89 | 12.3% | 7.65% |

    **两条可复用的定量事实：**

    1. **两腿分散化贡献 +17% 的 S**（ARMR 1.14 → 1.33），且 Ret 同步上升（7.65% → 8.87%），
       不是"用收益换稳定"。⇒ 继续加第三、四条**低相关**腿是抬 S 的正确方向。
    2. **`rank(A) - rank(B)` 这类截面差值形式在这族上全崩**（`B_diff` 26 条 maxF 仅 0.16、maxS 0.45）。
       ARM 各子分之间是**互补信息**不是**竞争信息**，相减等于把共同的质量因子抵消掉、只留噪声。
       要求差异请用「加权和 + 残差正交」，不要用减法。

    **混合比的边界**：ARM 权重 0.85/0.80/0.70/0.65 四档实测，0.80 最优；0.65 起 Ret 开始被价值腿
    的低换手拖平。⇒ 这是"锚腿主导 + 对冲腿点缀"的典型形态，锚腿权重别低于 0.6。

147. **★★★★ `QUICK` 模式的 Sharpe 被系统性高估约 35%，用它判断"过线"是自欺（2026-12-10 实测对照）**

    同一条表达式、同一套 settings，只改 `simulationMode`：

    | alpha | 表达式 | QUICK S/F | **FULL S/F** | FULL TO | FULL Ret | FULL DD |
    |---|---|---|---|---|---|---|
    | `leEW6Aax` | `0.72*mdl26_arm_arm_global_rank + 0.18*rank(-PB_y) + 0.10*rank(ARE7)` | 1.59 / 1.31 | **1.18 / 0.96** | 12.3% | 8.24% | 20.3% |
    | `A1eGJXvW` | 同上 + `group_zscore(...,industry)` | 1.60 / 1.26 | **1.16 / 0.90** | 12.5% | 7.59% | 19.2% |

    ⇒ **QUICK 的 S 高 34~38%，F 高 35~45%。** 所以：

    - `sim_drain` / `simulate_batch` 带 `--quick` 的排名**只能用来做相对比较**（哪族更好），
      **不能用来判断"这条过了平台线"**。任何要提交的候选，必须 FULL 复算后重新读 `is.checks`。
    - 历史结论要打折看：2026-12-10 之前所有 QUICK 轮的"最好 S 1.5x / F 1.0x"，
      换算成 FULL 大约只有 S 1.1x / F 0.7x。
    - 判定流程固定成三步：**QUICK 选族 → FULL 复算少数候选 → 读 `GET /alphas/{id}` 的 `is.checks`**。
      FULL 一条 90~170 秒、扣 1 次额度，所以 QUICK 阶段的任务是把候选从上千条压到十几条。

148. **★★★★ 真正的瓶颈是 `DD > Ret`（"PnL 形态不可接受"），而不是 S/F —— 基准是账户里那条 ACTIVE alpha**

    账户里唯一全绿的那条 `Wj3V3pwx`（ACTIVE）可以当模板读：

    ```
    rank(0.3*rank(ts_backfill(-1*market_to_sales_ratio_last_quarter,10))
       + 0.3*rank(ts_backfill(cashflow_factor_score_change_1q,10))
       + 0.3*rank(ts_backfill(global_percentile_rank_score,10))
       + 0.1*rank(-1*ts_delta(close,10)/close))
    ```
    FULL：**S 2.09 · F 1.92 · TO 14.0% · Ret 11.78% · DD 7.99% · margin 0.001684 · long234/short236**
    → `LOW_SHARPE / LOW_FITNESS / CONCENTRATED_WEIGHT / LOW_SUB_UNIVERSE_SHARPE / IS_LADDER_SHARPE` **全 PASS**。

    对照同批 ARM 派生的 `leEW6Aax`：S 1.18、**Ret 8.24% 但 DD 20.3%** → `DD/Ret = 2.46`，
    而模板 `DD/Ret = 0.68`。这是两个量级的结构差异，根源是**组合值的分布**：

    - 模板：**每一条腿都先 `rank(...)`/`rank(ts_backfill(...))` 压成 [0,1]，外层再 `rank()` 一次**
      → 组合值呈均匀分布，个股权重均匀，DD 小、`CONCENTRATED_WEIGHT` 自然 PASS。
    - 我们的 ARM 版：**锚腿裸用**（`0.72*字段`）→ 字段量纲不受控，个股权重被少数极值主导，
      `CONCENTRATED_WEIGHT` 常年 0.5~0.99（limit 0.1），DD 翻 2.5 倍。

    ⇒ **纠正经验 145 的适用范围**：`ts_backfill` 杀信号这件事只在"裸腿单腿 + QUICK"里成立；
    一旦做多腿组合，**必须回到 `rank(ts_backfill(f,10))` 全包裹 + 外层 `rank()`** 的模板形态，
    因为那边的目标已经从"单腿 Sharpe"变成"权重分布可控 + DD 可控"。
    判据一句话：**先看 `DD/Ret` 是否 <1，再看 S/F。**

149. **★★★★★ 可复制的落地流程：模板换腿 → FULL 24 条 → 出 8 条全绿 → 当天提交（2026-12-10，`ZYgEqg11` → ACTIVE）**

    **这是 AMR 上目前唯一一条被验证过的增产流水线，照跑即可。**

    **第 0 步（前提）**：`DD/Ret < 1`。否则直接命中 "PnL 形态不可接受"，S/F 再高也没用。

    **第 1 步**：抄死模板，只留三个可换槽位。

    ```
    rank(0.3*rank(ts_backfill(L1,10)) + 0.3*rank(ts_backfill(L2,10))
       + 0.3*rank(ts_backfill(L3,10)) + 0.1*rank(-1*ts_delta(close,10)/close))
    ```
    槽位语义：`L1` = 价值、`L2` = 变化/修正、`L3` = 综合排名分、尾巴 = PV 反转（固定 0.1，
    它同时是 `REVERSION_COMPONENT` 的来源和 PROD 的对冲项，**别删**）。

    **第 2 步**：每个槽位只放"单腿侦察 PASS 且不在 ACTIVE 池"的腿，组合数控制在 20~40。
    2026-12-10 用的是 2 × 3 × 4 = 24。

    **第 3 步**：**直接跑 FULL**，别用 QUICK 筛（FULL 一条 90~170 秒、扣 1 次额度，
    24 条并发 6 只要 2.6 分钟，比 QUICK 筛一轮再 FULL 复核更省）。
    `run_many(payloads, batch_size=6, concurrency=6)`，跑完逐条 `GET /alphas/{id}` 读 `is`。

    **第 4 步**：筛三条硬条件——`is.sharpe ≥ 1.58`、`is.fitness ≥ 1.0`、`DD/Ret < 1`，
    再要求 `is.checks` 里**没有 FAIL**。2026-12-10 的 24 条里 **8 条同时满足**：

    | alpha | 第三腿 | S | F | TO | Ret | DD | DD/Ret |
    |---|---|---:|---:|---:|---:|---:|---:|
    | **`ZYgEqg11`**（已提交 ACTIVE） | SMAUSA+APCE7 | **2.02** | 1.27 | 28.0% | 11.15% | 9.55% | 0.86 |
    | `Wj3AnRjd` | SMAUSA+APCE7(PBQ) | 1.94 | 1.19 | 28.1% | 10.52% | 8.80% | 0.84 |
    | `wp3aO3JY` | SMAUSA+ARE7 | 1.93 | **1.37** | 22.3% | 11.28% | 12.38% | 1.10 |
    | `vRZNxZor` / `58rp3r1n` | ARMG / ARMR + APCE7 | 1.92 | 1.20 | 28.0% | 10.9% | 10.0% | 0.91 |
    | `rK92E9r3` / `gJX8wXLl` | ARMG / ARMR + ARE7 | 1.89~1.90 | 1.35~1.36 | 22% | 11.3% | 12.9% | 1.12 |

    **第 5 步**：`python scripts/submit_try.py <ids...>` 按 Sharpe 降序试提交。
    **被 403 拦（PROD_CORRELATION>0.7）不消耗每日额度**，所以"造 8 条、逐条试"是允许的；
    命中 ACTIVE 即停。2026-12-10 第一条 `ZYgEqg11` 就直接 ACTIVE，**没有 403**。

    **第 6 步（关键副作用）**：剩下 7 条**不能明天直接交** —— 同模板同 PV 腿，
    `SELF_CORRELATION` 大概率 >0.7。要交第二条必须先把结构岔开：换 PV 腿口径
    （`ts_delta(close,20)` / `close` 换 `vwap`）、外层 `rank()` 换 `group_rank(...,subindustry)`
    或 `ts_mean` 平滑改换手档、换权重档（0.35/0.25/0.30/0.10）。
    ⇒ **每交一条，剩余候选的"可交性"就掉一档；规划时应当按"每天 1 条 + 每天新开一个槽位组合"来排产。**

    **本案的实证收益**：`S2.02 / F1.27 / TO28.0% / Ret11.15% / DD9.55% / margin0.000796 /
    long266 short263`，`LOW_SUB_UNIVERSE_SHARPE 1.11 vs 1.07`、`IS_LADDER_SHARPE 2.27 vs 2.02`
    全部有安全余量 —— 这条比之前的 `Wj3V3pwx`（S2.09）在 F 上更强、在换手上差一档但仍在区间内。

150. **★★★★ 「结构岔开」只有一维是安全的：换权重档能活，动 PV 窗口和动外层分组都会整族死（2026-12-10 晚，48 条 FULL）**

    经验 149 第 6 步要求"交第二条前必须把结构岔开"，但没说**岔哪一维**。用同一模板
    （`rank(0.3*rank(ts_backfill(L1,10)) + 0.3*(L2) + 0.3*(L3) + 0.1*PV)`）各开一族
    48 条 FULL，结论是**三选一，只有一种活**：

    | 结构改动 | 结果 | 最好成绩 |
    |---|---|---|
    | **权重换档 0.35/0.25/0.30/0.10**（`S3_w35`） | **5 条全绿** | `E5NGb6vG` **S1.97 · F1.31 · TO25.2% · Ret11.18% · DD9.18% · DD/Ret 0.82** |
    | PV 腿换 `ts_delta(close,20)`（`S1_pvr20`） | **0 条全绿** | 最好 S1.77/F1.04，但 **`IS_LADDER_SHARPE` 整族 FAIL** |
    | 外层换 `group_rank(...,subindustry)`（`S2_grp`） | **灾难性** | S 0.91~1.29 · F 0.37~0.72，`LOW_SHARPE + LOW_FITNESS + LOW_SUB + LADDER` 四项全挂 |

    **两条机制，都可直接迁移到别的模板：**

    1. **PV 反转腿的窗口是 10 天，不是可调参数。** 换 20 天后 Ret 几乎不动（10.4% → 10.1%）、
       DD 也不动，但 ladder 整族 FAIL —— 因为 `IS_LADDER_SHARPE` 要求各子区间表现一致，
       长窗口反转的入场时点在子区间之间漂移太大。⇒ **要改换手就改权重或改第二槽，别动这条腿的窗口。**
    2. **`group_rank(...,subindustry)` 不能当外层。** 它把组合值在**子行业内重排**，
       等于抹掉跨行业的相对强弱，而这个模板的信息主要就来自跨行业质量分位 —— S 直接砍半。
       注意区分：`group_zscore(...,industry)` 当外层是**可以**的（`A1eGJXvW` FULL S1.16 验证过，
       只是不够线），**`group_rank` 和 `group_zscore` 在这里不等价**，前者会重排、后者只平移。

    ⇒ **元规则：岔开结构之前先问"这一维承载的是信息还是噪声"。**
    权重/平滑档只改资金分配 → 信息不变，安全；
    改窗口/改分组粒度改的是**信号来源本身** → 要么 ladder 崩、要么信息被抹掉。
    所以排产的正确顺序是：**先扫权重档（安全但自相关降得少），再换第三槽腿（自相关降得多），
    最后才考虑动 PV 腿（高风险）。**

151. **★★★★★ 降 `SELF_CORRELATION` 的第一杠杆是「换价值腿」，不是换引擎、更不是调参（2026-12-10 晚，108 条 FULL）**

    同一模板，只把价值腿从 PB 换掉，其余（新引擎槽 + ARM 排名 + 10 日 PV + 权重档）不动：

    | 价值腿 | FULL 结果 | 与 ACTIVE 的本地相关 |
    |---|---|---|
    | `PBY`（市净率，原配） | 4 条全绿，F 最高 1.44 | **0.72~0.77**（全部超 0.7） |
    | `EY2` = `earnings_to_price_yield_smartest_year2` | S1.95 / **F1.68** / DD·Ret 0.66 | **0.54~0.56** |
    | `MSCU` = `-market_to_sales_ratio_current` | S1.83 / F1.61 / DD·Ret 0.64 | **0.58** |

    108 条 FULL 里 **57 条零 FAIL 且 DD/Ret<1**，最低估算相关 **0.540**。
    ⇒ **价值腿贡献了模板里最大的共同 PnL 分量**；换修正腿（AIR2/A10C/GP1/ET1）只能把相关从 ~1.0 压到 0.72，
    换价值腿才能压到 0.54。**规划第二条以后的提交时，优先扫价值腿口径，再扫引擎腿。**

    **配套侦察表（3 轮 72 腿，通过线 S≥0.71）**：
    - 冷门数据集：`A10C` 现金流预测惊喜 1.09、`AFC` 预测变化 0.71、`AIR2` 资产减值风险 0.71；
      **model28 违约风险 6 腿全废（S≤0.63）、analyst15 行业聚合 6 腿全废（S≤0.10）** —— 别再扫这两族。
    - 预测惊喜家族 18 腿只有 `GP1` 0.90、`ET1` 0.72 过关；FCF/资本支出/下调家数全废。
    - 替代价值 15 腿 8 条过关：`MSLY` 1.18、`MSPY` 1.09、`MBPY` 1.07、`EY2` 1.02、`PRS2` 0.97 …
      **股息率投影与债务/EV 全废**（S≤0.20）。

    **两条负面结论**：
    1. `truncation` 在 `rank(...)` 外层模板里是**无效参数**（0.04 / 0.08 / 0.12 三档的 S/F/TO/DD 完全相同），
       因为外层 rank 已经把权重分布归一化。**不要再扫 truncation 当杠杆。**
    2. 零 PB / 零 ARM 的 60 条新引擎互配**全挂**（最好 S1.60/F1.19，卡 `LOW_SUB_UNIVERSE_SHARPE` 0.67 vs 0.85），
       中性化换成 SUBINDUSTRY/MARKET/SECTOR、decay 0/4、截断三档都救不回来。
       ⇒ 模板必须保留一条**广覆盖的价值腿**来撑小盘表现。

    完整候选清单与表达式：`references/candidates_2026-12-10_lowcorr.md`。
    **本地相关只是代理**（平台≈本地+0.011），真正的 `PROD_CORRELATION` 仍只能在提交时由平台判定。

152. **「纯技术面形态与基本面正交」是伪命题：K线形态本质是反转族，与 PV 腿同源（2026-12-10，24 腿 ×3 骨架 ×2 decay）**
    为降 `PROD_CORRELATION` 去扫了两个从未用过的数据集，验证「异源」假设：

    | 数据集 | 腿数 | 结果 | 结论 |
    |---|---|---|---|
    | `model50` StarMine 国家中性化综合评分（修正/分歧/盈利质量/EV/FCF/成长/稳定性/下行风险/外部融资） | 10 | 全 S0.43~0.46、TO 恒 0.26 | **全废** —— 10 条分数几乎相同，说明这个数据集的字段在该口径下共线，没有独立信息 |
    | `continuation_score`/`pattern_scores` K线形态相似度 | 14 | 最好 `CS_DSCH`（下降通道）S0.77 但 TO 37%；楔形/缺口 S0.53~0.58 但 TO 仅 4% | **不能当异源分散腿** |

    关键在形态腿的**方向表**：看涨矩形 S−0.58、V 型底 S−0.45、向上缺口 S−0.18（全是负），
    而下降通道 S+0.77、向下缺口 S+0.53（全是正）—— 也就是说**「越像看涨形态，未来收益越差；越像下跌形态，未来收益越好」**，
    这正是**反转**的定义，和已用的 10 日 PV 反转腿（`rank(-1*ts_delta(close,10)/close)`）经济同源。
    ⇒ **形态相似度不是新信息源，是反转的另一种度量。** 想找与基本面真正正交的腿，不要往图形/技术指标里找
    （它们几乎都在度量动量或反转），要找**新的横截面信息源**（另类数据、不同的分析师口径、新的文本/情绪字段）。

    **元规则**：`alphaCount=0` + 「数据集名字看起来冷门」≠ 异源。判异源要看**经济机制**是否不同，
    而不是看数据集是不是新扫的。侦察时先看方向表（正号集中在哪类形态），一眼就能识别它属于哪个因子族。

153. **★★★★★ 外层 `signed_power(rank(...),2)` 是免费增益：同一批腿 S1.80→2.07、F1.54→1.79（2026-12-10，24 条 FULL）**
    固定三组已验证腿集（EY2/GP1/SMAUSA、EY2/ET1/SMAUSA、MSCU/AIR2/SMAUSA），只换**组合流形**，
    8 种结构各 3 条 FULL，11/19 全绿。以下表格是**按平台真实表达式重新归因后**的结论
    （第一版按 `zip(cands,results)` 归因全错，见下面的踩坑记录）：

    | 结构 | 全绿 | 最好 | 判定 |
    |---|---|---|---|
    | **S6spow 外层 `signed_power(rank(...),2)`** | **3/3** | **S2.07 / F1.79 / TO15.6% / DD·Ret 0.48**（`pwxNaaO3` EY2_GP1） | **★ 最优**，比线性基准 S/F 各高 13%/16% |
    | S7win 内层 `winsorize(std=3)` | 3/3 | S1.95 / F1.68（`QPOG00d5`） | 次优，与线性持平 |
    | S4gzO 外层 `group_zscore(industry)` | 2/2 | S1.86 / F1.59（`wp3ao3j5` MSCU_AIR2） | **活的** —— 修正经验 150 的过度推广：只有 `group_rank(subindustry)` 会重排致死，`group_zscore(industry)` 只平移，可以用 |
    | S0 线性基准 | 2/2 | S1.83 / F1.61 | 对照组（另 1 条被平台判重复，读数失真） |
    | S3gzL 腿级行业 z-score | 1/2 | S1.72 / F1.52（`LLEGKKe1`） | 一般 |
    | **S1geo 几何合成 `rank(power(a,.35)*…)`** | **0/2** | S1.49 / F1.18 | **死** |
    | **S2sm5 内层 5 日平均** | **0/2** | S1.53 / F1.29，TO 掉到 7% | **死** |
    | **S5hump `hump(x,hump=0.01)`** | **0/2** | S0.76 / F0.40，TO 1.3% | **死**（重复失真，见下） |

    **机制**：`signed_power(x,2)` 作用在**外层 rank 之后的均匀分布**上，是一个凹/凸可调的权重重整形器——
    它把截面分数拉向两端、加大头部与尾部的分离度，等价于**隐式提高高信念票的权重**，
    而 DD·Ret 从 0.66 降到 0.48 说明它没有引入极端持仓。因为只改权重分布、不改信号来源，
    **est 相关没有恶化**（S6spow 的 `LLEGKKe1` est 0.533，是当轮最低）。
    ⇒ 这是**继权重档之后第二类安全的岔开维**：先扫权重档（经验 150），再扫外层权重整形
    （`signed_power` / `winsorize`），最后才动腿。**几何合成（乘性）不适合这一类模板，别再用。**

    **⚠️ 踩坑 #1：并发结果乱序导致表达式与 alpha_id 错配（严重，几乎酿成错误结论）。**
    `BrainSession.run_many` 并发返回的结果顺序**与输入 `cands` 顺序不一致**。
    本轮用 `zip(cands, results)` 配对，导致 19 条里 **18 条表达式被张冠李戴**，
    第一版结论把 S6spow 的 S2.07 安给了 S1geo、把 S4gzO 判成"死"，全错。
    ⇒ **判据：每次 `run_many` 之后，必须用返回的 `alpha_id` 回查 `GET /alphas/{id}` 的 `regular.code`，
    与本地记录的表达式逐条比对**；不一致就以平台为准覆盖。参考 `tmp/d1210b/relabel.py`。
    这条对**任何**经过 `run_many` 的批量结论都适用 —— 之前的轮次若走过该路径，结论都要复核。

    **⚠️ 踩坑 #2：重复表达式返回失真读数。** 与已存在 alpha 完全相同的表达式，
    平台返回 `status=WARNING/SIMULATING`、`TO 1.3%` 的占位结果，而不是重跑。
    本轮 S5hump 的 S0.76、上一轮 S0 对照的 S0.76 都源于此。
    ⇒ 判据：`TO < 0.02` 或 `status` 非 `UNSUBMITTED/SUCCESS` 的结果先怀疑重复/占位，别参与归因。

154. **★★★★★ `signed_power(rank(inner),p)` 的指数 p 是降相关的连续杠杆：p 2→4 让 est 0.534→0.496、F 1.76→1.85（2026-12-10，20 条 FULL）**
    沿经验 153 的最优结构扫指数 p∈{1.5,2,2.5,3,4} × 3 腿集 + PV 权重 + winsorize 叠加，
    **20/20 全绿**，且规律单调：

    | 结构 | S | F | TO | DD/Ret | est corr |
    |---|---:|---:|---:|---:|---:|
    | **`SP4__ET1` `signed_power(rank(...),4)`** | **2.08** | **1.85** | 16.1% | **0.38** | **0.496** ★ |
    | `SP3__ET1` (p=3) | 2.07 | 1.83 | 15.6% | 0.41 | 0.515 |
    | `SP4__GP1` (p=4) | 2.00 | 1.69 | 16.6% | 0.42 | 0.515 |
    | `SP2.5__ET1` (p=2.5) | 2.04 | 1.80 | 15.3% | 0.47 | 0.525 |
    | `SP2__ET1` (p=2) | 2.00 | 1.76 | 15.1% | 0.56 | 0.534 |
    | `SP1.5__ET1` (p=1.5) | 1.93 | 1.68 | 15.0% | 0.69 | 0.540 |

    **机制**：`signed_power(x,p)` 在 p>1 时是**凸函数**，把 rank 后的均匀分布往两端推，
    p 越大越接近"只重仓头尾、不碰中间"。这同时做了两件好事：
    ① **DD/Ret 单调下降**（0.69→0.38）—— 中间票本来就是噪声，剔掉它们减少了回撤；
    ② **与 ACTIVE 的相关单调下降**（0.540→0.496）—— 别人都在做"温和加权"，
    极端化权重后 PnL 形态自然岔开。⇒ **这是目前唯一一个同时抬 F、降 DD、降相关的免费杠杆。**
    **上限已探到（追加两轮 20 条 FULL，17 全绿，0 错配）**：

    1. **外层 p 的极限是 12**：`blJQA7Rq`（ET1, p=12）est **0.404** / S1.96 / F1.71 / TO19.5%；
       p≥15 触发 `IS_LADDER_SHARPE` FAIL（子区间一致性被打散），别再往上加。
       `xAVNWg2l`（p=10）est 0.420、`E5NGLJ8r`（p=8）est 0.439 / F1.80。
    2. **腿与 p 有交互**：ET1 腿在 p=4~12 全程 S≥1.96/F≥1.71，是"高 p 专用腿"；
       GP1 腿 p≥8 后掉到 S1.70/F1.35（失效）。⇒ **p 每加一档都要换回 ET1 腿复核。**
    3. **内层整形是第二条正交路径**：`signed_power(rank(f),p)` 作用在**每条腿内部**再线性合成，
       `SPIN8__ET1` `LLEG3OZL` est **0.389**（全场最低），但 F 只有 1.35、TO 22.1%；
       且内层 p 越大 F **越低**（SPIN2 F1.62 → SPIN8 F1.35），与外层趋势相反。
       ⇒ 内层牺牲质量换相关，适合当 `SELF_CORRELATION` 撞墙时的备份，不做首选。
    4. **价值腿第三口径**：`EY12`（12个月盈利收益率）配高 p 有效（SP8__EY12 est 0.454 / S2.01 / F1.75）；
       MSLY 高 p 挂 ladder、低 p 相关 0.667，**不可用**。`CONCENTRATED_WEIGHT` 在 p=12 仍 PASS。

    **排产更新**：`est corr` 从 0.540 降到 **0.389**，`PROD_CORRELATION ≤0.7` 余量极充足。
    候选清单 `references/candidates_2026-12-10_spow.md`（**37 条总表**，头部 18 条指标表），
    提交队列按「est 低且 F 高」：`xAVNWg2l`(0.420/F1.76) → `E5NGLJ8r`(0.439/F1.80) →
    `blJQA7Rq`(0.404/F1.71) → `kqvPG33z`(0.496/F1.85)；撞 SELF 再换
    `LLEG3OZL`(内层0.389) / `N1Lb81Kg`(EY12 0.454) 这两个结构最岔开的备份。

    **校验实践**：本轮在脚本里内置了「用 alpha_id 回查 `regular.code` 覆盖本地表达式」的钩子，
    结果 **0/20 错配**（对比经验 153 第一版的 18/19 错配）。
    ⇒ **以后所有 `run_many` 脚本必须内置这个回查**，不要靠 `zip(cands,results)`——
    模板见 `tmp/d1210b/full_spow.py` 中 `real = (brain.alpha(aid).get('regular') or {}).get('code')` 那段。


155. **★★ 零额度正交挖掘：先榨历史候选池，再谈烧额度（2026-12-10）**：用户要求「尽可能少消耗积分」时，
    正确顺序不是「少跑几条」，而是「先用 GET 把已有资产榨干」。具体：`simulation_cache.jsonl` 只有 expr→id
    映射无指标，真正的指标散在各 `full_*.json`；合并去重得 110 条全绿，用 `pnl_series`（GET，**零仿真额度**）
    算互相关矩阵。实测 41 条安全池（est<=0.56）里互相关 <0.60 的**只有 4 条正交**——
    「110 条候选」实际只是 4 个独立赌注。⇒ 报给用户时应说正交数，不是候选数。方法见
    `references/candidates_2026-12-10_ortho.md`，脚本思路见 `tmp/d1210b/offline_pool.py`。

156. **批次传染 + AMR 算子可用性清单（2026-12-10，代价 0 额度但浪费一轮）**：
    `run_many` 的多仿真批次里**只要 1 条算子 ERROR，整批 4 条一起 CANCELLED**（额度不扣，但白等）。
    ⇒ 任何新算子进批量前，必须 `op_probe.py --only <op>` 单条确认。AMR/TOP600 实测：
    ✅可用 `ts_arg_max` / `ts_arg_min` / `ts_regression` / `vector_neut` / `ts_av_diff` / `hump` /
    `ts_decay_linear` / `ts_target_tvr_decay` / `ts_target_tvr_hump`；
    ❌不可用（unknown operator）`ts_skewness` / `ts_kurtosis`(未定) / `clamp` / `ts_entropy` /
    `regression_neut` / `group_normalize` / `hump_decay` / `jump_decay` / `ts_decay_exp_window` / `ts_target_tvr`。
    注意 KNOWN_GOOD 内核本身返回 `WARNING`（reversion component）**但仍有 alpha_id，属正常**。
    新方言 `ts_arg_max` 高点位置能出全绿（est0.487）但与老队列相关 0.75~0.89，进不了正交集——
    **换方言 ≠ 降相关**，它只保证「没试过」，不保证「正交」。


157. **★ 60d 高点位置是少数能过闸门的新内层（2026-12-10）**：在已验证三腿内核上把 PV 腿
    `-1*ts_delta(close,10)/close` 换成 `rank(ts_arg_max(close,60))`，套 `signed_power(rank(inner),p)`：
    p=12 拿到 FULL S1.92/F1.84/D-R0.39/**est0.384**，打破此前 0.389 地板。规律：est 随 p↑ 单调降。
    对比：20d 高点位置全触发 IS_LADDER_SHARPE（太短）；ts_av_diff 价值腿 S<1.5；
    ARM/惊喜权重重分配虽 S2.0 但 IS_LADDER_SHARPE FAIL。⇒ 换内层腿时优先试「时序位置类」而非
    「权重重分配/残差类」，且窗口要够长（60d 行、20d 不行）。


158. **位置类内层模板族 + p 扫描是稳定的低相关发动机（2026-12-10，60 条验证）**：在三腿内核上
    把 PV 腿换成「高点/低点位置」类信号（ts_arg_max/min 的变体），配 signed_power(rank(inner),p)，
    28/60 全绿，est 地板降到 0.370。**成功的 9 种位置模板**：am40/am60/am90、smooth(ts_mean 位置5d)、
    span(argmax-argmin)、multiscale(am60+am20)、amlo60(low 高点)、dual60、am60pv(保留 PV)。
    **失败**：am120(窗口>90 失效)、argmax(high/volume)、纯 argmin、armwt/surpwt 权重重分配(全 ladder FAIL)。
    规律：窗口 40~90 最佳，>120 失效；p 每档 +2 约降 est 0.015~0.02，p=14 是最优档（再高触发 ladder FAIL）。


159. **★ 换价值/预测腿挖不出独立赌注，根因是 IS_LADDER_SHARPE（2026-12-11，35 条负面）**：
    从 12003 AMR 字段筛出 3788 个未用过的价值/预测字段，选 9 个语义不同源字段
    （tbv/fcf/cps/ebi/grm/roe/prr/chg3/chg1）替换内核的 L1 价值腿或 L2 预测腿。
    结果：仅 2/35 全绿，对现有赌注相关 BET 0.617/0.633（仍>=0.6），独立赌注 0。
    **关键诊断**：A组换价值腿全军覆没（S1.0~1.3, LOW_SHARPE）——
    `earnings_to_price_yield_smartest_year2` 是不可替代核心；B组换预测腿 S 保住 1.7~1.9
    但 30/35 挂在 IS_LADDER_SHARPE。⇒ 相关锁定的真正瓶颈是全时段稳健闸门，不是字段同源。
    结论：想增加独立赌注数量，继续换字段是死路；应换**引擎腿 L3**（ARM 之外）或整个骨架，
    且新结构必须能过 IS_LADDER_SHARPE（历史只有 ARM 引擎+位置腿骨架稳定过闸）。


160. **★★★★ 换整个骨架也走不通：AMR 新数据集原子腿全弱信号（2026-12-11，58 条负面）**：
    用户要求「换整个骨架重新挖」。按经验98/121先做原子腿 RAW 扫描（不直接组合）：
    7 个未开垦数据集（multifactor_return_pred/insider_agg_matrix/fundamental44/model37信用/
    multi_source_model/ai_equity_alpha/finnews_nlp）29 字段 × 正负向 = 58 条 FULL。
    **36 条有读数最高 |S| 仅 0.87，全部 LOW_SHARPE+LOW_FITNESS**，16 条字段不可见/挂起。
    按铁律「原子腿全灭不组合」，换数据集这条路封死。
    **AMR 三条独立赌注路径全证伪**：换价值/预测腿(ladder FAIL)、换内层(同赌注)、换数据集(弱信号)。
    可靠 Alpha 源唯一：`earnings_to_price_yield_smartest_year2`+ARM+位置腿。
    另：新架构师跑批务必设 `BrainSession(poll_cap=240)`，默认 900s 会让单个挂死 sim 拖 35 分钟；
    且结果要在脚本内增量存盘，否则全批会因 1 条挂起而全丢。


161. **★★★★ 换区域可破独立赌注枯竭：USA 供应链关系族 + ts_target_tvr_decay（2026-12-11，103 条）**：
    AMR 三条路证伪后跨区到 USA/TOP3000（注意：preflight 实时查，USA 无主题倍率，只有 AMR 有 PASS）。
    按经验98单因子筛查（单方向即可，经验98纠正：负 S 取 -1 不用跑双向）：49 条覆盖 7 个新数据族。
    发现供应链关系族（pv13_custretsig_retsig / rel_num_comp）S0.6~0.9 但 **TO 仅 0.9~1.1%**。
    直接组合 S→1.95 但 TO→97%（S 与 TO 不可兼得）。**翻盘靠降换手**：
    `ts_target_tvr_decay(rank(-1*rank(ts_backfill(pv13_custretsig_retsig,60))+rank(ts_backfill(rel_num_comp,60))), target_tvr=0.2)`
    → `gJXbmVjv` S1.59/F1.02/TO20.6%/SubU1.1/2Y1.78 全硬检查 PASS，是 AMR 之外第一条可提交候选。
    **三点通用教训**：(1) 低换手弱信号族不要因单腿 S<1 放弃，降换手算子能把它变可提交；
    (2) `ts_target_tvr_decay`/`hump` 在 USA 可用（现场验证，经验136）；
    (3) 精扫重复表达式会返回相同占位读数(TO≈0.006)，不可当真——换参数要确认表达式真的变了。


162. **★★★ 本地 est 只代理 SELF，不代理 PROD——PROD 系统性高 0.30（2026-12-11 首次拿到真值）**：
    同一条 `KPv77E8x`，本地 pnl 相关系数 est=0.370，提交后真实
    `SELF_CORRELATION=0.358`（几乎完全吻合），但 `PROD_CORRELATION=0.6694`（高出 0.30）。
    ⇒ ① `pnl_series` 互相关是 SELF 的**可靠代理**，可以放心用它排提交队列；
    ② 它对 PROD **完全不可用**，且偏低——实测 AMR 价值/ARM 族的 PROD 地板就在 **0.65~0.67**，
    离 0.7 门槛只剩 0.03 余量。也就是说 AMR 这条骨架**再挤也只能再出极少数几条**。
    ③ 报候选时不能说「est 0.37 所以很安全」，只能说「SELF 安全，PROD 未知，实测族地板 0.67」。

163. **★★ 「换数据源降 PROD」是错的——USA 供应链族 PROD=0.8932（2026-12-11 代价 1 次 403）**：
    `gJXbmVjv`（USA/TOP3000，`pv13_custretsig_retsig` 客户收益信号 + `rel_num_comp`
    供应链关系数，与 AMR 价值族**零字段重叠**）提交判定：`SELF_CORRELATION=0.7438`、
    `PROD_CORRELATION=0.8932`，双 FAIL。而 AMR 那条是 0.358/0.6694。
    ⇒ **经济赌注相同的人可能用的是完全不同的字段**，冷门数据集恰恰是人群规避竞争后的聚集地。
    跨区域/跨数据集**不能**作为「更正交」的先验，必须实测。经验 161 的 USA 成果因此降级为
    「能造出过线 IS 的 alpha，但过不了相关性闸」。

164. **提交判定书要 57 次 POST；PASS 反而 8 次内落地（2026-12-11 实测）**：
    `submit_verified` 实测：FAIL 路径约 **57 次 POST × 1s** 才吐 403（body 含
    SELF/PROD 真值）；PASS 路径 8 次 POST 内 `dateSubmitted` 就写入，靠
    `status_check_every=8` 的 GET 立刻收工。⇒ 试提交预算按 `max_posts≈80, max_wait≈200s`
    设即可，不需要 900s 长等（本轮先用 900s 白等了一分半）。被拦 alpha 保持
    UNSUBMITTED + dateSubmitted=None，**不占每日提交额度**。


165. **★★★ 弱原子腿组合能造出强 alpha——经验98 的「单腿 S<1 不组合」需要修正（2026-12-11）**：
    AMR 新族单腿最高仅 |S|=0.87，但 3 条内部人腿（0.87/0.53/0.29）+ 5 日均值 =>
    **S1.73 / F1.12**；再加 4 条分析师腿（0.46/0.44/0.30/0.22）=> **S1.88 / F1.79**，
    全检查 PASS 并提交 ACTIVE（`QPObY3NW`，PROD 0.6275）。
    ⇒ 判据从「单腿 S≥1 才能组合」改为：**单腿看的是「方向是否成立 + 与其他腿是否低相关」**，
    不是「单独能不能过线」。4~7 条互不相关的弱腿，合成 S 常见落点是
    `sqrt(ΣS_i²)×1.2~1.4`，远高于单腿。经验98 只在「同族腿高度相关」时成立。

166. **★★★ CONCENTRATED_WEIGHT 的根因几乎总是「覆盖稀疏」，看 longCount/shortCount（2026-12-11）**：
    纯内部人组合 `D_ins_smooth` 的 `CONCENTRATED_WEIGHT=0.5`（限 0.1），
    根因是 `longCount=50 / shortCount=48`——`avg_buy_shares` 等内部人字段只覆盖约 98/600 只票，
    权重被迫压在少数名字上。**修法：混入一条覆盖广的腿**（这里是 `analyst_quantile5_60d_pred`，
    把票数从 98 拉到 367），再把 `ts_backfill` 从 10 拉长到 250。
    加腿后 CONCENTRATED_WEIGHT 与 LOW_2Y_SHARPE **同时自动转 PASS**——这两个闸常常是同一个病。
    拉长 backfill **不会**削弱信号（与经验145 相反，因为这里字段是「股数」不是分位数）。

167. **★★ IS_LADDER_SHARPE 的门槛随 S 浮动，且「加一条时间行为不同的腿」是唯一有效的抬升手段**：
    实测同一骨架：S1.58 → limit1.58（ladder1.32 FAIL）；S1.69 → limit1.88（ladder1.69 FAIL）；
    S1.79 → limit1.58（ladder1.58 边界 FAIL）；S1.88 → limit1.88（ladder1.88 **PASS**）。
    ⇒ 门槛不是固定 1.58，**抬 S 的同时门槛也在抬**，所以「单纯放大信号」没用。
    真正有效的是**加入时间行为不同的腿**：加 `analyst_earnings_revision_score` 一条，
    ladder 从 1.58 直接跳到 1.88 并转 PASS。换中性化（SUBINDUSTRY→INDUSTRY/MARKET）
    反而更差（ladder 掉到 0.82 / 1.00）。truncation 0.05/0.12 **完全无影响**（读数一模一样）。

168. **★★ `hump` 在 AMR 会摧毁信号，与 USA 结论相反（2026-12-11）**：
    同一表达式套 `hump(x, hump=0.05)`：AMR 上 S 从 1.79 掉到 **0.13**、TO 压到 0.9%；
    而 USA 供应链族套 `hump` 却把 S 从 1.95 的换手灾难救回到 1.59。
    ⇒ 降换手算子**绝不可跨区/跨骨架复用**，必须现场验证（经验136 的强化）。
    AMR 上有效的降换手手段是 `ts_mean` 平滑（5~7 日最佳：sm3 抬 S 但抬换手，sm7 降换手掉 ladder）
    和 `ts_decay_linear`（dl10 换手 9.2%，但 ladder 只到 1.54）。

169. **★★ PROD 的新地板 0.6275，来源是「换经济赌注」而非「换数据源」（2026-12-11 三条实测）**：
    | 骨架 | 经济赌注 | PROD |
    |---|---|---|
    | EP yield + ARM + 位置 | 价值 + 分析师修正 | 0.6694 |
    | USA 客户收益 + 供应链关系 | 供应链（不同数据源） | **0.8932** |
    | 内部人 + 分析师预测 | 内部人交易 | **0.6275** |
    ⇒ 只有**换赌注本身**能降 PROD；换数据源实现同一个赌注会更高（0.89）。
    内部人交易族是 AMR 已知最正交的赌注，PROD 0.6275 是本仓库新低。

170. **★★ PROD_CORRELATION 的本质是「生产池拥挤度」，与 PnL 形状无关（2026-12-11 实测确立）**：
    本地日收益相关和 PROD 完全脱钩。`9q8jMA6r`（insider_feats 热门比率）对 3 条 ACTIVE + 正交集
    的本地相关只有 **0.05~0.28**，`POOL_ORTHOGONAL=-0.26`，PROD 却 **0.9139**。
    ⇒ 报「本地相关很低所以应该有希望」是错的，必须只说「需提交判定」。
    能预测 PROD 的只有**字段的全站 userCount 与信号通用度**：同族冷门长窗字段把 0.9139 → **0.7027**。
    有效降 PROD 的唯一手段是**换经济赌注（跨族复合）**：价值+ARM+PV 0.669、内部人股数+分析师 **0.6275**。
    详见 `references/prod_crowding_2026-12-11.md`。

171. **★ 通用风险因子腿是 PROD 的引爆点（2026-12-11）**：纯图表形态族 `signed_power(pat10,2)` PROD 过关，
    加一条 `rank(ts_mean(volume,5)/ts_mean(volume,60))` 权重仅 **0.08**，IS 立刻全绿（S1.64/F1.00）
    但 PROD 跳到 **0.8033**（0.12 权重时 0.7968）。⇒ 冷门族 + 任何通用腿 = 立刻变拥挤。
    配料必须**也是冷门族**（信用 model28、因子导数 model16、形态 continuation_score）。

172. **★★ 图表形态族（pattern_scores / continuation_score）用法（2026-12-11）**：
    两族共 1064 字段，**coverage 1.00、userCount ≤52**，是已知最不拥挤又能过的信号源。
    ① 符号必须按看涨/看跌分类：看涨相似度高 → 未来收益**负**（`-1*`），看跌相似度高 → **正**（`+1`）。
       「全部取负」会让多空抵消，实测 S 从 1.58 崩到 **0.04**。
    ② 天花板：`signed_power(10腿, 2)` + bull 权重 0.65 → **S1.64 / F0.98 / TO28% / Ret9.9%**。
       设置杠杆全部无效：truncation 0.04/0.12、decay 1 的**读数完全不变**；
       SECTOR/INDUSTRY/STATISTICAL/COUNTRY/NONE 中性化全部更差（S 1.16~1.39）。
    ③ 要 F≥1.0 只能掺量能腿，但那样 PROD 0.80 ⇒ **fitness 与 PROD 在此族形成结构性夹逼**。

173. **★★ `pnl_series` 返回的是累计 PnL，必须差分才能算相关（2026-12-11 踩坑）**：
    直接对累计序列算相关，任何两条 alpha 都会得到 **0.98~1.00** 的假相关（都在单调上行）。
    正确做法：`d = np.diff(values)` 后按日期对齐再算。差分后同一批候选与 ACTIVE 的真实相关是 0.05~0.28。
    误用会导致「所有候选都高度同源」的错误结论（本轮差点据此放弃整个方向）。

174. **CONCENTRATED_WEIGHT 的量化机制（2026-12-11）**：实测该值 ≈ **28~33 / 总持仓票数**，
    limit 0.1 ⇒ 需要 **≥300 只票**才 PASS。
    证据：66 只 → 0.5；98 只 → 0.286；169/168 只 → PASS；192/191 只 → PASS。
    ⇒ 覆盖稀疏的族（insider_agg_matrix 最多 205 只、判 PnL 集中在少数票）**无法单独过这道闸**，
    除非换 coverage≈1.0 的数据集（pattern_scores / model28 / model16 / risk88 / mfm_model_output）。

175. **★★ 同一次多仿真 POST 里 settings 必须完全一致，否则被静默吞掉（2026-12-11 定案）**：
    `run_many` 把 payload 合进一个 multi-sim 请求时，`decay` / `truncation` 这类 settings
    只认第一份，后面 payload 的差异**静默失效**。
    这就是历史记录里「truncation 0.04/0.12 读数完全不变」「decay 0/1 完全不变」的**真正原因——
    不是平台忽略参数，是我们的批次把参数吞了**。
    单独 POST `decay=5` 立刻生效（TO 28.0% → 19.1%）。
    ⇒ **凡是要改 settings 的候选，必须每条单独 POST**；`run_many` 只用于 settings 完全相同的批量。

176. **★★ 表达式算子上限 64，同构复合最多 7~8 腿（2026-12-11）**：
    10 腿 `rank(Σ w·ts_mean(rank(ts_backfill(f,250)),5))` 再加东西就报
    `Expression with 65 operators exceeds limit of 64`；把同一个主体在 `trade_when` 里写三遍
    → **143 operators** 直接 ERROR。
    ⇒ 复合腿数 ≤8（QPObY3NW 正好 7 腿）；做「条件门/状态机」先把主体收成一两个短表达式。

177. **★ `ts_backfill` 不支持 event 类输入（2026-12-11）**：
    `ai_equity_alpha` 的 `alpha_score` / `expected_excess_return_forecast` /
    `accounting_forensics_factor`、以及盈余惊喜类字段会报
    `Operator ts_backfill does not support event inputs`（快照里 type 显示 MATRIX/VECTOR 也照样报）。
    事件族改用 **`ts_sum(f, N)`**（对 event 是窗口内事件累计，对普通字段也合法）。
    注意：事件族用 ts_sum 后 TO 会塌到 1.8%，见下条。

178. **★★★ 图表形态族判定为死路：8 种救法全部失败（2026-12-11 晚）**：
    基线 `signed_power(pat10_bull65,2)` = S1.64 / **F0.98** / TO28.0% / Ret9.9%，PROD 过关。
    只差 fitness 0.02（等价 Ret +5%），实测：
    ① `decay` 5/10/20 → S1.43/1.26/1.05，F **0.96/0.91/0.74**（单调更差）；
    ② 外层 `ts_mean(pat,3/5)` → F **0.91/0.88**（同上）；
    ③ 换 `_120`/`h40w` 长窗字段 → **S 0.53、TO 反而仍是 28.6%**（信号在快字段里，长窗=无信号）；
    ④ 只换猛牛腿 S1.00 / 只换熊腿 S1.27（一半毁一半留）；
    ⑤ 掺盈余质量 0.12 → F0.92；掺盈余惊喜 0.12 → F0.91；
    ⑥ 掺 ML 预期收益预测 0.12 → F0.98（与基线打平，净贡献 0）；
    ⑦ 只有掺量能扩张 0.08 能到 F1.00，但 **PROD 0.8033**。
    ⇒ **fitness 与 PROD 的结构性夹逼二次确认，此族不再投入**。
    详见 `references/cold_families_2026-12-11.md`。

179. **★★ 冷门族普查第二批：冷 ≠ 有信号（2026-12-11 晚，约 39 条 FULL）**：
    | 族 | S | Ret | TO | F | 判定 |
    |---|---|---|---|---|---|
    | model28 结构信用（PD / 全球排名 / 行业排名 / 违约距离） | +0.10 / −0.09 / 0.00 / +0.16 | ~1% | 4% | ≤0.06 | **完全无信号（方向翻转也没信号）** |
    | model16 因子导数（估值/现金流/盈利确定性/分析师修正） | 0.16~0.19 | 1.0~1.1% | 10.6% | 0.04~0.06 | 无信号 |
    | model31 盈余质量 6 腿（EQ rank / 应计 / ROE / 资产周转 / 负债 / 营业利润率） | **0.86** | 5.5% | **3.2%** | 0.57 | 有信号但 F 被 TO 下限锁死 |
    | model50 基本面综合 6 腿（估值/质量/股息/杠杆/资本开支/外部融资） | 0.30 | 1.9% | 7.4% | 0.12 | 无信号 |
    | ai_equity_alpha 盈余惊喜 3 腿（ts_sum 聚合） | **0.90** | 5.1% | **1.8%** | 0.58 | 有信号但 TO 更低⇒F 更死 |
    ⇒ **规律：冷族的 S 最多到 0.9，而它们的 TO 天生低于 12.5% 下限。**
    想让它们能用必须掺日频腿，而能掺的日频腿全是通用风险因子 ⇒ PROD 立刻爆。
    **判冷族值不值得跑：S<0.5 直接弃；S0.8~1.0 但 TO<5% 也弃**（F 永远拿不到）。

180. **★ TO 12.5% 下限让「低换手」变成负资产（2026-12-11）**：
    `F = S·√(Ret/max(TO,0.125))` —— TO 3.2% 与 12.5% 对 F 完全等价，
    而低 TO 通常意味着信号弱（Ret 也没起来）。实测 model31：Ret5.5%/TO3.2% → F0.57，
    若不看下限会误以为「Ret/TO=1.72，fitness 应该爆表」。
    ⇒ 评估候选先看 `TO` 是否掉到 12.5% 以下，掉了就说明这条腿没有日频信息，换腿而不是调参。

181. **★★★ 算子预算普查：最小充分，不是越少越好（2026-12-11，零额度，1000 条）**：
    用户要求「尽可能少用算子」，先用 `GET /alphas`（**列表自带 `regular.operatorCount`，零成本**）普查。
    过 IS 三关率按平台算子数分箱：

    | 平台算子 | ≤15 | 16–20 | 21–25 | 31–40 | 41+ |
    |---|---|---|---|---|---|
    | 过线率 | 8.5% | 19.6% | 29.3% | **68.6%** | **5.9%** |
    | TO 中位 | 6.8% | 8.0% | 8.0% | 12.6% | **26.6%** |
    | Eff 中位 | 0.57 | 0.61 | 0.66 | 0.61 | **0.36** |

    - **41+ 崩塌的真因是换手翻倍**（TO 26.6% vs 12.6%），不是玄学过拟合；`Eff=(F/S)²=Ret/max(TO,.125)` 从 0.61 掉到 0.36。
    - **≤15 不是最优**：Eff 不差，但 S 中位只有 1.22 —— 少算子的候选不缺效率，缺的是**绝对收益**。
    - 甜点 = **平台 31–40** = **本地 `stage_check` 16–20** ⇒ 目标区间立法；硬顶 22。
    - 本地→平台换算（不同结构会浮动，别当公式用）：本地 13→24、19→31.5、20→32、21–22→**36~51**、26→54.5。
      ⇒ **写表达式时按本地 ≤20 自查**，跑完用列表里的 `operatorCount` 校准。
    - 三个 ACTIVE 的实测：`ZYgEqg11` 9 op / S2.02、`KPv77E8x` 11 op / S1.93、
      `QPObY3NW` 36 op / S1.88 —— **S 与算子数反向**，但 7 腿把 TO 压到 11.1% 才换来 F1.79。
      ⇒ 算子要"够压换手 + 够装正交腿"，不是越少越好。
    - 落地：`stage_check.py` 新增 `--max-ops`（默认 22，超过报错）与 `--op-soft`（默认 19，超过提示），
      报告行变成 `算子=22（≈平台 36~51）`。减法清单见硬性声明 ⑥。
    完整数据：`references/op_budget_2026-12-11.md`。

182. **★★★ 最省额度的挖矿路径是「扫库存」，不是新仿真（2026-12-11）**：
    同一趟普查（零仿真额度）发现：账户未提交 999 条里，
    **过 S/F/TO 三关 194 条，其中 IS checks 无 FAIL 的「真全绿」61 条**；
    其余 133 条挂在 `IS_LADDER_SHARPE`×101 / `LOW_2Y_SHARPE`×32 / `CONCENTRATED_WEIGHT`×9。
    61 条全绿里最扎眼的是 `mdl31` 价格/营收族 `signed_power(rank(rank(...)))`：
    S 1.58–1.90 / F 1.39–1.82 / **TO 3.3%–7.7%** / AMR·TOP600·d1 ——
    它们只差 `SELF_CORRELATION` 与 `PROD_CORRELATION` 两道闸，而查这两道闸
    （列表 GET + `pnl_series` 差分算相关）**不耗仿真额度**。
    ⇒ **开新一批之前先跑 `python scripts/inventory.py --full-green --json inv.json`**，
    按 TO 从低到高、或按 S 从高到低挑，先做本地相关预筛，再决定要不要烧额度。
    注意 `GET /alphas` 单查询硬顶 1000 条（超出报 `Cannot display more than the first 1,000 alphas`）。

183. **★★★ 主主题 ×3.0 的开关就是「单数据集」，PV 字段的代价是双重的（2026-12-12 深夜，含一次自我纠错）**：
    轮次中途我曾把它写成"数据集个数 ≤2"，**那是错的**，一小时后自查推翻。错因与查法都值得记：
    - 错因：看到 `M3_armR`（含 `mdl26_*` 字段）仍拿 ×3.6，就推断"两个数据集也允许"。
    - 真相：`GET /data-fields/{id}` 查归属发现，那批"无前缀"字段
      （`price_to_smartest_estimate_ratio_year2_revenue`、`global_percentile_score`、
      `count_analyst_upward_revision_year_earnings_14d`、`expected_surprise_quarter_earnings`）
      **全部属于 `model26`（Analyst Revisions）**。`mdl26_` 只是同一数据集内另一种命名前缀。
      ⇒ `M3_armR` 自始至终只用 1 个数据集，§21 原结论"单数据集 → 3.0"一直是对的。
    - 正确规则：**恰好 1 个数据集 → 主主题 3.0；≥2 个 → 2.0**。
      MODEL Pyramid ×1.6 只要用 model 系数据集就吃得到 ⇒ 单数据集合计 **×3.6（当前天花板）**。
    - **PV 字段的代价是双重的**：用 `close`/`open`/`volume`/`vwap` 会
      ① 让数据集数变成 2 → 主主题掉 2.0；② 触发 PV Pyramid ×1.4 **顶掉** MODEL 1.6。
      净效果 ×2.4，比 ×3.6 少三分之一。反转/动量腿要用 model26 内部价量变量
      （`mdl26_price_change_30`、`mdl26_low_price_52`、`mdl26_chng_rltv_t_sp_600_30`）。
    完整对照表见 `references/ledger.md` §22.1。

184. **★★★ 字段前缀完全不代表数据集归属，选字段前必须查 `dataset`（2026-12-12）**：
    实测反例：`mdl26_sma_forward_pe_mean_fy1`、`mdl26_ep_industry_percentile_fy1`、
    `mdl26_ep_yield_smartestimate_fy1` 三个字段**挂着 `mdl26_` 前缀却不属于 model26**，
    换成它们后主题倍率立刻从 **×3.6 掉到 ×2.6**（数据集变 2 个）。
    查法：`from wq_api import data_field; data_field(brain, fid)["dataset"]["id"]`。
    ⇒ **凡是靠"单数据集"吃 ×3.0 的方案，落地前必须逐个字段验归属**，不能看前缀拍板。

185. **★★★ `truncation` 在 AMR/TOP600 上被平台完全忽略（2026-12-12）**：
    同一表达式分别设 0.04 / 0.06 / 0.08 / 0.10，四条 alpha（id 各不相同）的
    S/F/TO/Ret/DD **逐位完全相同**（S2.41 / F1.90 / TO18.9% / Ret11.7% / DD4.5%，
    对应 `rK99l8Rj` / `kqvv09Nz` / `blast` / `ZYggnNa1`）。
    ⇒ 不要再用 truncation 当旋钮烧额度；要调仓位分布就调表达式本身。

186. **★★★ fitness 的算术决定了优化方向：地板生效与否，手段完全相反（2026-12-12）**：
    `F = S · √(|Ret| / max(TO, 0.125))`，平台换手下限锁 12.5%。
    - **TO < 12.5%（地板生效）**：`F ≈ S·√(Ret/0.125)` ≈ `S×0.95`（Ret≈11%）
      ⇒ 只能靠 **S**。model31 价值族卡死在这里（S1.62 ⇒ F1.53，且 DD11.6%>Ret11.2%）。
    - **TO > 12.5%（地板不生效）**：`F = S·√(Ret/TO)` ⇒ **压 TO 直接提 F**。
      分析师预期族 TO14–19% 落在这段。
    - 现成例子（同一族，只动执行参数）：`W40_d3` 把 TO 13.9%→12.4%，一过 12.5%
      地板立刻生效，F 从 1.97 跳到 1.99；再换 INDUSTRY 中性化得 `W40_ind` **F2.01**。
      `slowA` 把估值腿 backfill 拉到 120 天，TO13.9% 但 S 升到 2.21 → **F2.00**。
    ⇒ **先算 TO 站在地板哪一侧，再决定是"提 S"还是"压 TO"**，别一上来就调参数。

187. **★★ `decay` 与 `signed_power` 的收益都是"族相关"的，禁止跨族外推（2026-12-12）**：
    - `decay`：model31 价值族上 decay 4 只把 TO 3.8%→3.1% 而 S 不变；
      分析师预期族上 decay 1→6 是**等比压缩**（TO19%→11%，Ret11.7%→10.0%，S2.41→2.03），
      **F 反而从 1.90 降到 1.82**。
    - `signed_power`：model31 上抬 Ret 不降 S（P4 F1.53 > P1 F1.39）；
      分析师预期族上 **Ret 恒 11.4% 不动，S 单调下滑**（P3 2.31→P4 2.23→P6 2.06→P8 1.92）。
    - 但 p 集中确实能提 F 到 2.12（`7833jM6Z`），代价是 **挂 `LOW_2Y_SHARPE`**
      ⇒ 对"能提交"而言 p 集中是净负，慎用。
    ⇒ 换族必须重测这两项，引用旧结论会白烧额度。

188. **★★★ 新数据集字段会被 `LOW_DURATION` 整族拦住 —— 用同数据集"老兄弟"替换（2026-12-12，本轮最大转折）**：
    分析师预期族那四个最强腿，**全是 model26 于 2025-11 新增的字段，年龄仅 406 天**（阈值 500 天）。
    这让 `W40_ind`(F2.01)、`slowA`(F2.00) 这类本来 preflight 漂亮的候选全部 `NO-GO`：
    `count_analyst_upward_revision_year_earnings_14d 上线约 406 天 < 500 天，提交时 LOW_DURATION 必拒`。
    这也解释了经验 182 里那批"F≈2.0 却一直躺着"的库存——**不是没价值，是过不了时长闸**。
    出路（已验证可行）：**model26 内部另有 386 个 ≥500 天字段**（1837d / 1686d 两批），
    按角色一一替换，既保单数据集 ×3.6 又过时长闸：

    | 角色 | 406 天新字段 | ≥500 天老替身（括号=alphaCount） |
    |---|---|---|
    | 估值 | `price_to_smartest_estimate_ratio_year2_revenue` | `mdl26_forward_pe_mean_fy2`(8) / `mdl26_median_historical_f12m_pe`(3) |
    | 惊喜 | `expected_surprise_quarter_earnings` | `mdl26_prsprise_pct_f12m_earnings`(5) / `mdl26_prsprise_f12m_earnings` |
    | 修正 | `count_analyst_upward_revision_year_earnings_14d` | `mdl26_nnlyst_rvsng_p_fq1_rnngs_30`(2) ← **唯一有强度的老腿** |
    | 排名 | `global_percentile_score` | `mdl26_arm_arm_country_rank`(134) / `mdl26_arm_arm_global_rank`(35) |

    替换后强度会掉（S2.41→2.12），但配合 INDUSTRY 中性化 + 五腿可以补回来：
    **`I_5` YP887JMw：S2.12 / F2.04 / TO12.4% / Ret11.6% / DD8.1% / ×3.6 / preflight GO /
    与 55 条 ACTIVE 最大 PnL 相关仅 +0.551** —— 这是本轮唯一"质量+倍率+可提交"三者齐备的候选。

189. **★★★ 营收惊喜是 analyst 族唯一有效的正交维度，且只能当"边际调味腿"（2026-12-13，r13/r14 实测）**：
    把 `mdl26_prsprise_pct_f12m_revenue` 以 0.08 权重并入五腿结构 →
    S 2.12→**2.16**、Ret 11.6%→**12.0%**、F 2.04→**2.11**（`LLEz88w9`，×3.6，零 FAIL）。
    但权重响应是**单调递减**，不存在最优点只有"越小越好"：
    0.08→F2.11 / 0.12→2.07 / 0.16→2.00 / 0.20→1.89。
    ⇒ 营收端提供的是**弱但正交**的信息，占 5–10% 是调味，加重即稀释。
    - 时窗排序：`fy1`(F2.08) > `f12m`(2.07) > `fy2`(2.05) **>>** `fq1`(1.74)。
      季度口径噪声过大，年度口径才稳。
    - **EBITDA 惊喜（1.87）无效**；**营收修正人数（1.92）不如营收惊喜度**。
      ⇒ 这一端要的是"预期差幅度"，不是"修正人数"——与盈利端恰好相反
      （盈利端最强腿是人数 `nnlyst_rvsng_p_fq1_rnngs_30`）。
    完整批次见 `references/ledger.md` §24。

190. **★★ 净修正广度（上调 − 下调）反而劣于单边上调 —— 与教科书相反（2026-12-13）**：
    理论（Kessler 修正动量）认为净修正更纯，实测全部劣于基线：
    - 净修正替换单边上调：S1.93 / F1.73
    - 单边上调 + 净修正六腿：S2.07 / F1.81
    - 基线（纯单边上调）：S2.12 / F2.04
    推测原因：AMR 上调/下调人数与后续收益**非线性**——剧烈下调常对应超跌反弹（本身是买入信号），
    做差恰好把这类有效信息对消。
    ⇒ **不要照搬"净修正更干净"的直觉**，先在目标区域实测再决定。

191. **★★★ 分析师分歧度是稀释因子；"低分歧+上修=共识改善"在 AMR 上不成立（2026-12-13）**：
    `mdl26_stdv_stm_nlysts_fq1_rnngs`（分析师估计标准差）**全账户拥挤度仅 ac=3**，
    属于"几乎无人开采"的字段，但三种用法全部劣化：
    - 第六条加法腿：S1.88 / F1.63
    - 硬乘法门控 `rank(core)*rank(-sdv)`：**S1.12 / F0.77**，三条 FAIL 全挂（本轮最差）
    - 软门控 `rank(core)*(0.5+rank(-sdv))`：S1.68 / F1.35
    ⇒ **低拥挤度 ≠ 有效**。零拥挤字段里噪声占比同样高，不能因为有空间就当作有信号。
    分歧度在 AMR 上夹带了"覆盖不足/小盘/困境"等负面暴露，与景气信号方向相反。

192. **★★★ `ts_rank` 是"不损 Sharpe、只损 fitness"的算子，靠 decay 无法无损补偿（2026-12-13）**：
    五腿截面 `rank(x)` 全换 `ts_rank(x,250)`：**S 2.11（几乎不降）**，但 TO 12.4%→**18.9%**，
    F 2.04→1.60。三种补偿全部失败：
    | 尝试 | TO | S | F |
    |---|---|---|---|
    | decay 0 | 18.9% | 2.11 | 1.60 |
    | decay 3 | 13.2% | 1.84 | 1.56 |
    | decay 6 | 10.4% | 1.59 | 1.29 |
    | 窗口 500 | 17.4% | 2.13 | 1.69 |
    ⇒ decay 在 model 族上一律**等比压缩 S 与 TO**，F 必然下降；拉长窗口只微降 TO。
    根因是 `ts_rank` 的分位序列每日滑动，换手是算子固有的。
    **只要 fitness 含 `max(TO,0.125)` 地板、且 TO 已在地板附近，`ts_rank` 在 AMR/TOP600 上不可用。**
    残留价值：将来若在 TO 远高于 12.5% 的场景（如高频高换手族），它的 S 增益可重新利用。

193. **★★ `group_rank` 叠在 neutralization 上是双重中性化，丢信号且恶化回撤（2026-12-13）**：
    - `group_rank(...,industry)`：S1.51 / TO10.5% / **DD12.6%**（DD>Ret 直接出局）
    - `group_rank(...,sector)`：S1.50 / DD13.6%
    - 只对估值两腿用 group_rank：S1.75 / DD11.1%
    ⇒ group_rank 把 TO 压到 10% 以下（信号变黏）、Ret 同步缩水、回撤反而恶化。
    **已设 `neutralization=INDUSTRY` 时不要再套 group_rank**，两者做的事重叠。

194. **★★★ `signed_power` 施加在**低权重腿**上是近乎免费的 fitness 提升，且可累加（2026-12-13，r17 实测 14 条）**：
    六腿结构上逐腿扫描，把单腿包成 `signed_power(rank(ts_backfill(x,10)), 2)`：
    - 权重 0.14 的 ARM 腿平方：F 2.12→2.13，**DD 8.2%→7.8%**
    - 权重 0.14 的 PEH 腿平方：F 2.12→**2.16**
    - **两条同时平方：F 2.12→2.18，DD→7.4%**（`GrXzzlrO`，S2.21 / margin0.1975%）
    - 权重 0.23 的最强腿 UP 平方：F 2.12→**2.05**（反例）
    - 任何腿开方（p=0.5）：F 一律下降（ARM 2.07 / PEH 2.10 / 两者 2.06）
    机理：`rank` 值域 [0,1]，p>1 把分布压向 0，只剩接近 1 的极端分位有实际权重，
    等价于**"弱腿只在极端信号时发言，中间区域当噪声丢掉"**。
    ⇒ **选腿干什么之前先看权重排序：低权重腿压缩、高权重腿保持线性**。
    注意与经验 187 区分：187 讲的是 `signed_power(rank(core), p)` 作用于**整体加总**
    （分析师族上只降 S），本条是作用于**单腿内部**，两种操作结论相反。

195. **★★ 聚合形状的改进效率远高于语义扩展与权重微调（2026-12-13，方法层面）**：
    同一天同一账户的对照：
    - r13–r16 共 62 条，扫语义大类（增长/评级/分歧度/营收/EBITDA）+ 权重：
      F 从 2.04 提到 2.12（**+0.08**，耗时 4 批）
    - r17 共 14 条，只扫"哪条腿做非线性压缩"：F 从 2.12 提到 **2.18**（**+0.06**，耗时 1 批）
    ⇒ 表达式空间里**结构维度（聚合方式）比内容维度（字段选择）性价比更高**，
    因为结构改动不改变信号来源、不引入新数据风险（年龄/归属/拥挤度全都不用重查），
    却直接改变信号的分布形状。挖到"语义饱和"时应该换结构维度，而不是继续加字段。

196. **★★★ 平台侧 `CANCELLED` 与批量的关系：单批 ≤4 条、并发 ≤2 才稳（2026-12-13）**：
    同一天同一账户的对照实验：
    - 13 条 × 并发 4 → 10 条 `CANCELLED`（77%）
    - 10 条 × 并发 2 → 8 条 `CANCELLED`（80%），此时 HTTP 仅 17/分钟，远未到 30/分钟闸门
      ⇒ **与并发数和请求频率都无关，是平台侧调度取消**
    - 3–4 条 × 并发 2 → **连续 6 批零失败**
    ⇒ 单批控制在 3–4 条。虽然慢（约 2 分钟/批），但零浪费；成片取消后重跑反而更费额度。
    另：`hump` 在本平台只接受 1 个位置参数（写 `hump(x, 0.01)` 报
    `Invalid number of inputs : 2`），且单参数版把 TO 压到 1.6%、S 掉到 1.07 —— 完全不可用。

197. **★★★ 压缩归因修正：`signed_power` 的收益取决于「信号类型」，不是权重高低（2026-12-13，推翻经验 194 的初判）**：
    经验 194 当时根据"弱腿受益、强腿受害"归因给权重，**r18d 证明这个归因错了**。
    把权重最高（0.26）的估值腿 `PE_fy2` 也平方后，指标远超所有压缩弱腿的变体：
    - PEH²+CR²（压两条 0.14 腿）: F2.18
    - **PE²+PEH²+CR²（连 0.26 腿也压）: F2.26 / DD6.2%**
    - 对照 UP²（0.23 的人数腿）: F2.05
    ⇒ 同样是最重的腿，**估值腿压缩极好、人数腿压缩极差**。真正的分界：

    | 类型 | 例子 | 压缩 | 原因 |
    |---|---|---|---|
    | 估值·连续右偏 | `forward_pe`、`median_historical_pe` | **有益** | 长尾在贵端，中段"估值平平"无信息，压掉即去噪 |
    | 排名·有界 | `arm_country_rank` | 温和有益（p=2 最优） | 极端排名才是信号，中段较噪 |
    | 惊喜度·已标准化 | `prsprise_pct_*` | 中性偏负 | 已标准化的百分比偏离，压缩只丢信息 |
    | 离散计数·有界 | `nnlyst_rvsng_p_*` | **有害** | 中等人数上调本身就是有效共识，压掉即丢信号 |

198. **★★★ 各腿压缩指数有各自最优值，且上限由换手地板决定（2026-12-13，r19/r21 定标）**：
    逐腿扫 p 得到的定标表：
    - `PE_fy2`（估值）: **p=3 最优**（F2.30）；p=4→2.29、p=5→2.27
    - `PE_hist`（估值）: **p=3 最优**（F2.30）；p=2→2.18、p=2.5→2.18
    - `ARM_country_rank`（排名）: **p=2 最优**（F2.18）；p=3→2.16、p=1.5→2.20
    - 惊喜度/计数类: 不压缩
    **上限来源是换手**：p 越大信号越集中于少数股票，TO 单调上升。
    PE 指数 2→12.3%、3→**12.5%**、4→12.7%、5→12.8%。`max(TO,0.125)` 地板在 12.5%，
    **p=3 恰好压在地板线上，是当前结构的最优点**。越过即被分母惩罚。
    最优组合 `PE³+PEH³+CR^1.5` = **S2.30 / F2.31 / TO12.5% / Ret12.7% / DD6.8%**
    （`MPdznql6`，×3.6，零 FAIL，preflight GO，相关仅 +0.534）。

199. **★★ 换手地板是这一族的真实天花板，再往上必须换手段（2026-12-13，全过程总结）**：
    本轮 r13→r21 约 75 条仿真的收益归属：
    - 换语义（增长/评级/分歧度/EBITDA/`ts_rank`/`group_rank`）：F 2.04→2.12，**+0.08**
    - 换聚合形状（逐腿非线性 + 指数定标）：F 2.12→**2.31**，**+0.19**
    - 净效果 F +13.2%、DD 8.2%→6.8%（相对 -17%），而**字段、权重、执行参数基本未动**
    ⇒ 表达式空间里"结构维度"的价值是"内容维度"的两倍以上（同额度下）。
    但结构维度也已被换手地板封住：TO 12.5% 是硬顶，`decay` 压 TO 会等比压 S（§24 已证），
    `hump` 直接把信号毁掉（TO1.6% / S1.07）。**下一步要么换数据集、要么换区域，
    要么等 model26 那批 2025-11 新字段满 500 天（2027-03）解锁更强的语义。**

---

200. **PROD_CORRELATION 撞的是「平台全库生产 alpha」，与本地自算的自相关无关。**
    `MPdznql6` 本地对账户 55 条 ACTIVE 的最大 PnL 相关只有 **+0.534**，提交时却判
    `PROD_CORRELATION = 0.7271（limit 0.7）` 被拦。⇒ **本地 PnL 自相关不能用来预测 PROD。**
    唯一可信做法是 `GET /alphas/{id}/correlations/prod` 读真值：返回**直方图**，
    顶层 `max` 字段即提交判定值，首次响应只有 schema 骨架，需按 `Retry-After` 轮询 6–10 次
    （单条约 60–90 秒）。**严禁用提交去探测 PROD**——即使 403 不消耗额度，也违反本 skill 的提交纪律
    （本轮已踩一次，虽未耗额度）。

201. **同族参数微调压不动 PROD：实测差异只有 0.005。**
    同为分析师估值族的四条结构差异变体（压主信号腿 `leEG95ol` / 压惊喜度腿 `LLEz2d3m` /
    营收腿开方 `88VJ2e2m` / 基座 `MPdznql6`）PROD 分别为
    **0.7296 / 0.7246 / 0.7274 / 0.7271**，全部 > 0.7。
    ⇒ 这族在平台上已被大量生产 alpha 覆盖，**调参是死路，想降 PROD 只能引入正交数据维度。**

202. **★ model26 内部价量变量是唯一「降 PROD 且不破 ×3.6」的手段。**
    PV 数据集字段（`close`/`open`/`volume`/`vwap`）的代价是双重的：数据集数变 2 → 主主题掉 2.0，
    且 PV Pyramid 1.4 顶掉 MODEL 1.6，净 ×2.4。但 model26 **内部**自带价量变量，
    用它们做反转腿，数据集数不变 ⇒ **×3.6 完全保住**。实测（基座 = 6 腿分析师估值，权重 ×0.90）：
    - 加 `0.10*rank(-1*ts_backfill(mdl26_chng_rltv_t_cntry_bnchmrk_30,10))` → PROD **0.6784**
      ，同时 S 2.30→**2.40**、Ret 12.7%→**13.8%**、DD 6.8%→**6.6%**（质量与正交性双赢）
    - 加 `0.10*rank(-1*ts_mean(ts_backfill(mdl26_price_change_30,10),5))` → PROD **0.6591**
      （S 2.18 / F 2.12）
    - 加 52 周低点 `mdl26_low_price_52` → PROD 0.7071（**仍超线**，绝对价格口径无效）
    - 加绝对动量反转 `mdl26_price_change_30` 单腿 → PROD 0.6740 左右但 S 掉到 2.24
    ⇒ **反转腿要取「相对基准超额涨幅」口径，不要取绝对价格口径**；两条可用字段年龄
    1686/1837 天，可提交。

203. **价量反转腿会把换手推高 3–5 个点，需与 F 权衡。**
    `R_rb10` TO 从 12.5% 升到 **16.0%**（越 12.5% 地板 → F 从 2.31 降到 2.23，尽管 S 升了 0.10）。
    平滑版 `ts_mean(...,5)` 把 TO 压在 13.5%，代价是 S 掉到 2.18。
    ⇒ 加反转腿时**优先选平滑口径**，把 TO 控制在 13–14%；若目标是刷高 S（价值因子），
    则保留单腿 30 日口径、接受 TO 16%。

---

204. **★★★ 提交要交「当期 QF 最优」，不是「手上第一条过线的」（2026-12-13，硬性声明 ⑦）**：
    提交额度 1 条/天，所以真问题永远是「池里哪一条最值这一刀」。定义
    **`QF = Fitness × Σ主题倍率`**（倍率放大对组合的贡献且**带时限**，必须进分子），
    排序键严格逐级：`QF↓ → F↓ → Margin↓ → DD/Ret↑ → 算子数↑`。
    反例（本账户实测）：按「F 最高」选，先交 `MPdznql6`（F2.31）→ `PROD 0.7271` 被拦；
    正确顺序是先用 `pick_best.py --prod` 排序 + 筛 PROD，才轮到 `wp3Px8Kd`（PROD 0.6591）。
    **`PROD_CORRELATION` 是资格不是指标**：为了低 PROD 去交一条 QF 明显更低的，是拿额度换不撞线。
    入池资格六项（F≥2.0 / Margin≥10‱ / DD≤Ret / 零 FAIL / 字段≥500 天 / 主题 PASS）
    任一不满足就出局；**池内无合格者 ⇒ 当天不交**，继续挖。

205. **★★ 配额口径必须用 `dateSubmitted` 的 EST 日期，不能用本地时区（2026-12-13 修正代码）**：
    `submit_one.py` 旧版按 `Asia/Shanghai` 计数，导致「北京 13:00 重置」这个日界失效，
    实测它把**已经恢复的当日额度误报成"明天才有"**——2026-12-13 13:44 北京（ET 00:44）时，
    前一条 `vRZ6qQ9Q` 的 `dateSubmitted = 2026-12-12T23:54-05:00` 属于 **12-12**，
    所以 12-13 的额度在北京 13:00 就已恢复。错口径直接浪费 1 次提交机会。
    ⇒ 一律 `datetime.now(America/New_York).strftime('%Y-%m-%d')` 与 `dateSubmitted[:10]` 比对。

206. **★ PROD 真值必须落盘复用，否则会被反复推荐（`.prod_corr_cache.json`）**：
    `pick_best.py --prod` 读到真值即写缓存，`submit_one.py` 在 `PROD_CORRELATION` FAIL 时也写。
    效果：已确认 `PROD ≥ 0.7` 的候选在后续排序里直接判「不入池」，
    不会再被当成第一名推出去浪费一次提交尝试（`MPdznql6` / `leEG95ol` / `88VJ2e2m` /
    `LLEz2d3m` / `3q15rMQe` 已入缓存）。缓存文件已加 `.gitignore`（逐机数据，不入库）。

207. **★★★ PROD 池包含自己的 ACTIVE alpha：交掉一条 = 同族其余全部作废（2026-12-13 实测）**：
    这是本轮最重要的机制发现，也是「同族只算一条」真正的底层原因。
    以分析师估值族为例，`vRZ6qQ9Q` 于 12-12 23:54 EST 上线前后，同族 PROD 真值：

    | alpha | 上线前 | 上线后 | 变化 |
    |---|---|---|---|
    | `MPdznql6` | 0.7271 | **0.9390** | +0.21 |
    | `leEG95ol` | 0.7296 | **0.8979** | +0.17 |
    | `wp3Px8Kd` | 0.6591（唯一 <0.7） | **0.9684** | **+0.31，由 PASS 变 FAIL** |

    跨族对照证明这不是端点噪声：`2r99pwjY`（老 model26 四腿族）同期仍为 **0.6598**。
    ⇒ **`PROD_CORRELATION` 的池子包含自己已上线的 alpha**，而族内两两相关本就 0.90–0.97，
    所以交一条相当于亲手把整族推过 0.7。

    **三条操作后果**：
    1. **同族只有一次机会，而且比 `SELF_CORRELATION` 更狠** —— SELF 撞线还有
       「Sharpe 高 10% 可豁免」的口子，PROD 没有。别再指望「同族换个指数再交一条」。
    2. **PROD 单调不降**（生产池只增不减）⇒ **PASS 值绝不可缓存复用**，几小时后就能翻成 FAIL。
       `pick_best.py` 因此只缓存 ≥0.7 的 FAIL，PASS 一律重测。
    3. **要开新名额只能跨族**，靠结构差异（数据来源 / 经济逻辑）而不是参数差异。
       本轮实测仍 <0.7 的只有 `2r99pwjY`（0.6598，但 F1.62 低于质量线）——
       这正是硬性声明 7.4「无合格候选当天不交」的真实触发场景。

208. **★★★ PROD 真值在 QUICK 阶段就能读，免费筛必须前移到 FULL 之前（2026-12-14 实测，改流程）**：
    对 18 条**只有 QUICK 记录、从未 FULL、全部 UNSUBMITTED** 的 alpha 逐条
    `GET /alphas/{id}/correlations/prod`，**18/18 全部返回有效 `max`**（无 PENDING、无 404），
    区间 0.7369–0.9059。⇒ 读 PROD **不要求**先 FULL，也不要求有 `PROD_CORRELATION` 检查项。

    **正确的排空顺序因此是三级漏斗，而不是「全量 FULL 再筛」**：
    ```
    QUICK 铺量（便宜） → 对所有过闸者 GET /correlations/prod（零额度） → 只对 PROD<0.7 者烧 FULL（贵）
    ```
    本轮违反此序，先对 3 条做 FULL 才发现 PROD 0.77–0.90，白烧 3 条 FULL。
    原则 70 / 1816 / 1927 说「提交前必跑预筛」，本文进一步明确：**预筛的最佳时点是 QUICK 之后、
    FULL 之前**，不是提交之前。`pick_best.py --prod` 已可直接吃 QUICK 的 alpha_id，无需改造。

209. **★★ 铺量前必须按「数据集构成」预判主题，不能等 QUICK 跑完再回头查（2026-12-14 重踩原则 77）**：
    QUICK 不输出 `MATCHES_THEMES`（原则 77 已证 400 条命中 0），所以 QUICK 阶段跑
    `pick_best.py --prod` 会打印「主题未 PASS → ×1.0」，**这是假阴性，不是「该族拿不到倍率」**。
    本轮的代价：1142 条 QUICK 全部在「倍率未知」前提下分诊，直到 FULL 才确认全部命中 Σ3.6。

    **铺量前 30 秒的开门检查（零额度）**：
    1. 记下 `preflight.py --themes` 的当前主主题倍率（本轮 12-14 已从 ×2.0 上调到 **×3.0**）；
    2. 按 §22 规则算计划变体的 Σ 倍率：**单数据集命中 = ×3.0，跨数据集 = ×2.0**，再叠加金字塔；
    3. 把「预期 Σ 倍率」写进 plan 的注释。**若预期 Σ<1 就不要铺量**——等于瞎子选族。

210. **★★ 后置 wrapper 存在恒等变换，会白烧额度：`winsorize(rank(x), std=4)` 作用在已 rank 的腿上是 no-op**：
    本批 19 条质量线候选出现**成对指标完全相同**，定位为 `W4 = winsorize(rank({OUT}), std=4)`——
    `{OUT}` 已是 `rank` 时输出本就均匀分布，winsorize 不截断，等于同一表达式跑两遍。
    量化：1142 条读数只有 **934 个唯一签名**，冗余 208 条（**18%**）。

    **生成期的自检规则（人工可执行，`gen_matrix` 尚未自动化，待补）**：
    - wrapper 内若出现 `rank` / `group_rank` / `zscore`，而 `{OUT}` 的最外层已是同类算子 ⇒ 判为可疑；
    - wrapper 若只做 rank 域内的单调变换（winsorize / clamp / rank 再套 rank）⇒ 判为 no-op；
    - 铺量前对变体文件做一次「表达式字符串去重 + 最外层算子比对」，冗余 >10% 就先修 plan。

    另：本批 299 条过闸候选 **wrapper 分布 W0=299、W1–W4=0** ⇒ 强腿上加后置 wrapper 不仅无益，
    还整体跌破闸门。「同骨架换 wrapper 扩名额」在本批被完全证伪。

211. **★★ `alphaCount = 0` 不等于有信号：资产负债表存量族是市值代理（2026-12-14 `fundamental23` 证伪）**：
    `fundamental23` 有 500 字段、`median_alpha = 0`、cov 0.72、mult 1.80，是全池最「干净」的族，
    因此被当作打破 PROD 饱和的首选。48 条单腿侦察（24 字段 × 双向，覆盖 `intfvm` / `annfv1a` /
    `blsm` 三种报表口径）结果：**最高 Sharpe 0.370**，中位 −0.02，**50% 为负**；
    TO 仅 1.8–2.9% 而 **DD 28–48%**。

    机制：`rank(资产负债表存量)` == `rank(规模)`，本质是**市值代理**，不是 alpha；存量字段几乎不动，
    所以换来极低换手 + 极差 PnL 形状。⇒ **该族只能做中性化条件，不能做收益腿。**

    **推广规则**：`alphaCount` 低只能说明「没人试过」，不能说明「有信号」。判一个冷门族值不值得侦察，
    先看字段的**时间变异性**——存量（balance sheet 时点值）/ 描述性字段（排名、标记、计数）
    做 `rank` 基本等于选规模或选风格，必须走差分（`ts_delta`）或比率（A/B）才有机会。

212. **★★★ `X-Ratelimit-Remaining` 不是线性预算，不能拿它做排空计划（2026-12-14 实测 1016 条）**：
    当天读数序列：起始 `5000` → 167 条 QUICK 后 `4488`（−512）→ 360 条后 `4258`（−230）
    → 278 条后 **回到 `5000`**（不是重置，`reset in` 一直在 18 小时量级）→ 210 条后 `3966`（−34）。
    同一条 alpha 的成本在不同时刻差 10 倍以上，且读数会**回补**。

    ⇒ 额度是**滚动桶**，不是日预算；按"还剩 X 条"规划必然失准。真正卡人的是**吞吐**：
    ```
    并发 3 + 每批 10 → 约 13 条/分钟
    并发 4 + 每批 10 → 约 19 条/分钟（HTTP 82–85 次/分钟，已超平台 30/分钟闸门，但仿真未 429）
    单并发          → 约 0.4 条/分钟（多仿真状态轮询是主要请求开销）
    ```
    **排空计划一律按分钟算**：想跑 1000 条就预留 ~55 分钟（并发 4），不是"看还剩多少条"。
    另：`--skip-static-check` 时打印的 `剩余额度=None` 属正常（GET 不回该头，只有仿真 POST 才回）。

213. **★★★ 读 `/correlations/prod` 的"未就绪"是 `200 + 空 body + Retry-After`，不是 404/429（2026-12-14 踩坑）**：
    平台在 PROD 相关性还没回算完时返回 **HTTP 200、`Content-Length: 0`、`Retry-After: 1.0`**。
    `r.json()` 直接抛 `Expecting value: line 1 column 1 (char 0)`，非常容易被当成「该 alpha 没有 PROD」。

    本轮代价：`prod_read.py` 用「6 次 × 8 秒」短轮询读 36 条，**只有 8 条拿到真值，28 条被误判为 NONE**；
    而其中 `KPvAA1Vk` 单发一次就返回 `max=0.7811`。⇒ **短轮询 = 系统性假阴性。**

    正确姿势（`prod_batch.py` 已按此实现）：
    - **整轮全扫**：每轮对全部待读 alpha 各发 1 次，收集已就绪者，而不是逐条读到底；
      这样服务端的整轮回算能并行推进。每轮间隔 25–30s，连跑 8–10 轮（沿用 `pick_best.PROD_SLEEP=20`）。
    - 判就绪的条件是 **body 非空且顶层有 `max`**，不是"HTTP 200"。
    - 端点会整体进入回算排队，**曾出现 9 分钟无响应**（见 1821/3200）；本轮 10 轮 × 25s 仍只 1/19 就绪。
      这种情况不要反复重试同一条，改为**次日首件事补读**，先把结论按「PROD 待补」记进账本。

214. **★★ 并发 4 时会出现 `alpha_id` 复用，必须做去重计数（2026-12-14 实测 8 对）**：
    Wave D 的 201 条读数里只有 **192 个唯一 `alpha_id`**，其中 8 对是「同一 alpha_id 对应两条不同表达式」。
    疑似多仿真子任务的响应顺序与提交顺序错位（Wave A/B/C 在同样并发下未出现，属偶发）。
    **收尾检查**：`len(set(alpha_id)) == len(rows)`。

215. **★★★ `alpha_id` 不复用 ≠ 对齐正确：进账本前必须用平台 `regular.code` 反查（2026-12-14 差点记错结论）**：
    Wave D 的 24 条高位读数（S≥0.95）逐条 `GET /alphas/{id}` 回核后发现：
    **只有 7 条与声称的表达式一致，17 条错位**。例：
    ```
    声称 D3MARK_roe_de4 (roe 修正动量) 的 2r9g8d3P，平台真身是
      rank(0.5*rank(ts_backfill(anl10_cpsfy1_pred_surps_v1_5021,60))
           + 0.5*rank(ts_backfill(ts_delta(ts_backfill(anl10_salfy1_smart_ests_v0_5971,60),120)/cap,60)))
    声称 D3SECT_prr_de4 的 LLEvVWa2，真身是「cps 惊喜 + Δebt」的 blend
    声称 D1MARK_P2sal_de4 的 E5Nj5ONG，真身是 group_rank(P0cps, cap十分位)
    ```
    指标与 alpha_id 本身是自洽的（所以事后统计看不出问题），**只有"名字"是错的**。
    本轮险情：差点把「blend 强（S 1.19 / F 0.89）」记成「roe 修正动量强」，
    而 Wave E 的 120 条独立复测证明 **纯 roe 修正动量只有 S 0.09–0.42**。

    **强制规则**：任何要进 ledger 的数字，提交前必须跑一次「alpha_id → `regular.code` + `settings`」
    反查，并用**平台上的表达式**（不是变体名）回去匹配变体表（`verify_align.py` 已实现）。
    证据列里写明"已回核"。**变体名只是猜测，平台代码才是事实。**

216. **★★★ 第一道闸是 `checks` 不是 PROD，而 `metrics.checks` 在 QUICK 响应里免费给出（2026-12-14 决定性纠错）**：
    本轮 1171 条 `analyst10` QUICK 读数，我全程只盯 `PROD < 0.7`，**从没读过同一条响应里的 `metrics.checks`**。
    按真实闸门重筛的结果：
    ```
    通过全部硬件闸门        0 条 / 1171
    Sharpe 最大值           1.24（= LOW_SHARPE limit 1.58 差 0.34）
    Sharpe 中位数           0.33
    S >= 1.0                52 条   S >= 1.30   0 条
    ```
    ⇒ **`analyst10` 全族结构上不可提交，与 PROD 无关。** 那 20 分钟排队补读的 PROD 是在给一个
    从来不是绑定约束的闸门做无用功（连「唯一活口 `P1cps × SECTOR` PROD 0.673」也一样 S 1.11 / F 0.71，两条硬检查全 FAIL）。

    平台真实闸门（`GET /alphas/{id}` 与 `metrics.checks` 双向确认）：
    ```
    LOW_SHARPE         >= 1.58      <- 真正的绑定约束
    LOW_FITNESS        >= 1.0
    LOW_TURNOVER       >  0.01
    HIGH_TURNOVER      <  0.70
    LOW_2Y_SHARPE      >= 1.58     （部分批次出现）
    LOW_SUB_UNIVERSE_SHARPE         （自指，见原则 218）
    仅在提交后出现：IS_LADDER_SHARPE / POOL_ORTHOGONAL / MATCHES_COMPETITION
                    / MATCHES_PYRAMID / MATCHES_THEMES / OSMOSIS_ALLOCATION
    ```

    **强制流程（顺序不可颠倒）**：
    1. 每批 QUICK 落盘后**第一件事**读 `metrics.checks`，按 `LOW_SHARPE`/`LOW_FITNESS` 筛；
    2. 只有通过第一步的才值得去读 PROD；
    3. 第一步零通过的批次，**一条 PROD 都不用读**，直接记 CLOSED。
    `simulate_batch.py` 的输出行里就有 `metrics.checks`，零额外成本。参考实现
    `.workbuddy/tmp/d1214b/rescreen.py`（按闸门重筛全部波次并输出 Sharpe 分布）。

217. **★★ `LOW_SHARPE = 1.58` / `LOW_FITNESS = 1.0` 是全局常数，换 region / universe 不会降**：
    用最中性的 `rank(ts_delta(close, 5))`（无论信号好坏都只关心 limit）扫了四个区域：
    ```
    AMR/TOP600/D1    S=-1.00  -> LOW_SHARPE limit 1.58, LOW_FITNESS limit 1.0
    USA/TOP3000/D1   S=-1.60  -> 1.58 / 1.0
    GLB/TOP3000/D1   S=-0.54  -> 1.58 / 1.0
    EUR/TOP2500/D1   S=-1.50  -> 1.58 / 1.0
    ```
    对**负 Sharpe 的废腿**也返回 1.58 ⇒ 与 alpha 质量无关的静态常数（`reg_threshold.py` 可复现）。
    另：universe 不是随便填的，填错直接 400：
    ```
    AMR:  TOP3000 / TOP1000 / TOP200 均 not available
    ASI:  TOP1200 not available
    CHN:  TOP3000 not available
    ```
    ⇒ 「换区域」只能换来**新的新颖性池**（绕开 PROD 饱和），**不能降低 S 门槛**。
    把一个 S 1.2 的族搬到别的区域，它依然是 S 1.2。**换 region 前先用现有数据判断该族能否到 1.58。**

218. **★★ `LOW_SUB_UNIVERSE_SHARPE` 的 limit 是自指的（≈ `0.532 × 自身 Sharpe`），不能当绝对门槛**：
    ```
    0.59/1.11 = 0.532   0.66/1.24 = 0.532   0.63/1.19 = 0.529
    0.98/1.84 = 0.533   1.08/2.03 = 0.532
    ```
    limit 随 alpha 自己的 Sharpe 线性缩放 ⇒ 它是「子universe 与全universe 的一致性」检查
    （本质看集中度风险），**不携带任何绝对质量信息**。
    常见误用：拿 `LOW_SUB_UNIVERSE_SHARPE PASS` 当「这条有 alpha」的正面证据——
    只要 Sharpe 够低，limit 也会一起变低，废腿同样 PASS（本轮 `2r9g8d3P` S 1.19 就 PASS 了 0.63）。
    **筛质量只能看 `LOW_SHARPE` / `LOW_FITNESS` 这两个绝对值检查。**

219. **★★★ `IS_LADDER_SHARPE` 的免费倍增器是 SECTOR 中性化（2026-12-15 model 类混腿实测）**：
    同一表达式只换 `neutralization`：
    ```
    INDUSTRY  0.5*y1 + 0.5*s1          S 1.60 / ladder 1.39   （比 0.78）
    SECTOR    0.5*y1 + 0.5*s1          S 1.57 / ladder 2.28   （比 1.45）
    INDUSTRY  0.4*y1 + 0.3*s1 + 0.3*s2 S 1.67 / ladder 1.30
    SECTOR    0.4*y1 + 0.3*e12+ 0.3*s1 S 1.69 / ladder 2.24
    ```
    ⇒ 「S≥1.58 但 `IS_LADDER_SHARPE` FAIL」时，**第一动作是换 SECTOR 中性化**，
    不是调权重/加腿。代价：`LOW_SUB_UNIVERSE_SHARPE` 比值从 1.3 掉到 1.0–1.1
    （limit 自指 0.53×S，仍 PASS）。
    机理：ladder 是跨子区间的一致性检查，SECTOR 剥掉行业共同暴露后年际稳定性大幅提升。

220. **★★★ PROD 不是族级常数，是「结构 × 权重」的响应面（2026-12-15 实测，6 轮把 0.7752 压到 0.6723）**：
    同一族内单腿 PROD 相差 0.35（eps surprise 0.8777 vs 营收 surprise fy2 0.5312）；
    **同一结构不同权重 PROD 能在 0.673–0.768 间摆动**。
    做法：① 每条单腿都免费读一次 PROD（`GET /alphas/{id}/correlations/prod`，零额度）；
    ② 用低 PROD 腿替换高 PROD 腿；③ 压高 PROD 腿权重；④ 每轮改完立刻复读 PROD。
    实测配方：`0.4*y2 + 0.3*e2 + 0.3*r1` → PROD 0.6723（S 1.60 / F 1.51 / ladder 2.11）。

221. **★★ 实时 `/data-sets` 才是数据集全集，本地快照会漏 60%（2026-12-15 实测）**：
    快照 `fields_amr_top600_delay1.json` 里 model 类只有 25 个数据集，实时有 **61 个**；
    且 `/data-fields` 的 **`limit` 上限是 50**（传 100 直接 400
    `Invalid query: pagination limit too high.`）。
    做法：`GET /data-sets?region=..&universe=..&delay=1&instrumentType=EQUITY` 分页枚举全量，
    再逐 dataset 补 `/data-fields`（limit=50，`offset += len(page)`）。
    ⚠️ 另一条并行的硬事实：**`shortinterest6` 与 `model238` 是同一份数据**
    （5 对同构字段模拟后拿到**同一个 `alpha_id`**，`regular.code` 都是 `mdl238_*` 版本）
    ⇒ 同源封装的两个数据集只测一个。

222. **★★★ `model25`（Earnings Quality）是 model 类最强骨架：`mdl25_is_9v/cap` 单腿 S 1.49 / F 1.33（2026-12-15 实测）**：
    82 条单腿 QUICK 里 `mdl25_is_9v /cap`（EBITDA yield）是全 model 族最高单腿——只差 0.09 就过
    `LOW_SHARPE 1.58`，F 1.33 已过线，`LOW_SUB_UNIVERSE_SHARPE` 0.88/0.79、ladder 2.06 全 PASS。
    其余单腿：`is_42v`(NI yield) 1.21、`is_41v`(EBIT yield) 1.19、`is_61v` 1.18、`is_5v`(Revenue yield) 1.14、
    `ro_6v`(A/R turnover，反向) −0.92、`rd_11v` 0.88。
    **四腿骨架（`M25A`）**：
    ```
    0.50*rank(ts_backfill(mdl25_is_9v,10)/cap)   # EBITDA yield
    +0.25*rank(ts_backfill(mdl25_is_52v,10))     # NI 1Qtr Diff %
    +0.15*rank(ts_backfill(mdl25_rp_51v,10))     # Pretax Margin
    +0.10*rank(ts_backfill(mdl25_is_5v,10)/cap)  # Revenue yield（SubU 缓冲腿）
    ```
    同族三波（40+40+35 条）把它推到 S 1.78 / F 1.68（SUBINDUSTRY 提 S，SECTOR 同式 S 1.57）。
    ⚠️ `--max-same-op` / `--max-complexity` 给小会把长表达式变体**静默丢弃**（本轮 82 条只落地 73）；
    多腿表达式一律给 `--max-same-op 12 --max-complexity 40`。

223. **★★★★ 破 F 2.0 要靠「三层叠加」：model25 骨架 × StarMine 预期三腿 × 正交腿（2026-12-15 实测）**：
    每加一层都有明确台阶（全部 SECTOR / decay 0 / AMR TOP600 D1）：
    | 结构 | S | F |
    |---|---:|---:|
    | 纯 `M25A` 四腿 | 1.75–1.78 | 1.65–1.68 |
    | `0.35 M25A + 0.65 A3`（§33 的 `y2+e12+r1`） | 1.83 | 1.93 |
    | `0.35 M25A + 0.45 A3 + 0.10 SI_GC + 0.10 IRATE` | **2.02** | **2.22** |
    | …+ `0.05 ARM60`（model26 修正动量） | 2.09 | 2.24 |
    | …+ `0.05 ARM60 + 0.05 ARM7` | **2.20** | 2.12 |
    正交腿池：`star_hold_global_change_rank` / `star_hold_region_change_rank`（Smart Holdings 变动 rank）、
    `star_ccr_implied_rating`（CCR 隐含评级）、`mdl26_arm_score_change_60/90/7`、
    `mdl26_sma_arm_score_change_30`、`star_arm_score_change_1m`。
    **`mdl26_arm_score_change_30` 不存在**（只有 `sma_` 前缀那条），别再照名字类推。
    **ARM 腿性价比最高：5% 权重换 +0.03~0.12 S、F 稳在 2.2+**。
    `SUBINDUSTRY` 在这套多腿混合上是**负作用**（S 1.78→1.91 但 F 1.65）；`INDUSTRY` 版 S 更高、
    DD 显著更低（6.9 vs 10.7），代价 F 低 0.15。

224. **★★★ PROD 端点会「全局熄火」再「逐条就绪」；轮询必须 append-only（2026-12-15 实测 30 分钟）**：
    - 12:14–12:40 期间对**任何** alpha（含 ACTIVE）都是 `200 + 空 body + Retry-After 1.0`（0.3s 返回）；
      **不是你的候选有问题**，别再反复重跑仿真验证。
    - 12:31 起**按创建时间逐条就绪**（约 10–20 分钟后）：本轮 5 条真值 0.6337 / 0.6856 / 0.682 / 0.6971 / 0.675。
    - **多个 poller 进程用 read-modify-write 写同一个 `prod_poll.json` 会互相覆盖丢结果** →
      改 `prod_found.jsonl` **append-only**（一条一行，启动回读），单进程，45–60s 一轮，
      一轮每 id 1 次即可（24–30 id ≈ 30 次/分钟，不触 60/分钟闸门）。
    - 提交前必须拿到 PROD 真值；**没读到 ≠ 可交**。

225. **★★ 抬 S 的代价是 turnover：`fitness` 会被 TO 反杀（2026-12-15 实测 12 条 D8）**：
    同一骨架（M25A/A3/SIGC/IRATE + ARM 各腿）扫出来的 S→TO 关系：
    ```
    S 2.02 → TO 12.8%   F 2.22
    S 2.09 → TO 13.6%   F 2.26   ← 帕累托前沿
    S 2.14 → TO 14.8–16.5% F 2.22
    S 2.20 → TO 17.6%   F 2.12
    S 2.25 → TO 19.3%   F 2.07
    S 2.30 → TO 23.3%   F 1.94
    S 2.32 → TO 19.2%   F 1.99（INDUSTRY，DD 7.15）
    ```
    ⇒ **要 S≥2.2 且 F≥2.2，得压 turnover 而不是加腿**：快变腿（`mdl26_arm_score_change_7`、
    `star_arm_score_change_1m`）换慢变腿（`arm_score_change_60/90`、`sma_arm_score_change_30`），
    `SIGC` 换 `SIRC`，或把 SIGC/IRATE 权重退回 10%。
    本族帕累托前沿（全闸 PASS、verify ✅）：`N1JXxAwL` 2.09/2.26 · `RRlJj3ke` 2.09/2.24 ·
    `rKN1pA3J` 2.15/2.22 · `akQr6x2x` 2.14/2.22 · `vRpKKA9w` 2.02/2.22（**PROD 0.675**）·
    `xA2KqNYN` 2.32/1.99（S 最高，DD 7.15）。

226. **★★★★ 本地闸门是「保守预判」不是平台真值：410 天字段能提交、PROD 0.7 是字面硬线 —— 别把预判当定论（2026-12-16 决定性纠错）**：
    本轮先按本地闸门报出「可提交候选 = 0」，用户要求真提交后第一条即 ACTIVE，暴露两处系统性误判：

    | 本地预判 | 平台实测 | 后果 |
    |---|---|---|
    | `market_to_sales_ratio_current` / `market_to_book_ratio_prev_year` 约 410 天 < 500 ⇒「提交必 `LOW_DURATION`」 | `3qkbNoNZ` 用这两个字段**提交成功 ACTIVE**（S 1.88 / F 1.68 / PROD 0.6997 / checks 全绿），未触发 `LOW_DURATION` | 把本来能交的候选提前划掉，误报「0 条可提交」 |
    | PROD 真实门槛 ≈0.74、判定书 0.7 非字面线（§9.1、原则 92） | `1YlbqaZQ` PROD **0.7089 被拒**、`3qkbNoNZ` **0.6997 通过** ⇒ 本账户当日 0.7 就是字面硬阈值 | 按 ≈0.74 放行会白费提交 |

    **流程教训比单个数字重要**：`dateCreated` 年龄是**保守代理**，`preflight` 的年龄闸门、`F≥2.0` 质量线都是**本地自设护栏**；
    平台只认真实提交。而 **被 `PROD_CORRELATION` / `LOW_DURATION` 403 拒绝不消耗每日额度**（只花时间），所以：

    - 本地闸门判 0 或候选稀缺时，**不要直接下「无候选」结论**：把「PROD<0.7 且检查零 FAIL」的条目**逐条真实提交试一次**，
      让平台给判定，命中 ACTIVE 立即停。`--no-quality` 降级需用户当轮授权。
    - 试之前先零额度读 `/correlations/prod` 排序（端点 `max` = 判定真值），从最可能成功者开始；PROD≥0.7 直接跳过。
    - 报「0 条可提交」时必须注明「按本地闸门的预判」，并附一份「值得真试」清单，不能把预判包装成定论。
    - 年龄反例不止这一条：EUR 的 `oth335_combined_all_region_hedge`（418 天）也在 ACTIVE `1YWxwRmK` 中使用成功。
      50 天字段确实必拒（原则 37），**410–420 天是灰区，只能靠真提交判定**，禁止仅凭 `dateCreated < 500` 判死刑。
    - PROD 的历史 ≈0.74 记录（0.7354/0.7409 PASS）保留，但**不得作为放宽依据**；一律按 0.7 保守执行。


