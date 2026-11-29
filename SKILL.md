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

详见 §4.2「低拥挤字段优先策略」。

---

## ⚠️ 硬性声明 ③：提交需要显式授权，且每天最多 1 条

**未经用户在本轮对话中明确下达"提交"指令，禁止调用 `POST /alphas/{id}/submit`。**
"混出候选""跑仿真""看看能不能过线"都不构成提交授权；也**禁止用提交去探测 `PROD_CORRELATION`**（即便 403 不消耗配额）。

**每日提交配额（默认 1 条/天）**：

1. 每个 BRAIN 自然日（API 返回的 `dateSubmitted` 字段为 **EST / UTC-5**，`-05:00` 后缀）**最多提交 1 条 alpha**。
   - **BRAIN 日界 = EST 00:00 = 北京时间 13:00 重置**。北京时间 00:00–12:59 提交的 alpha，BRAIN 都算前一天。
   - **计数必须直接解析 `dateSubmitted` 的日期字符串**（即 EST 日期部分），禁止用本地时区 / `Asia/Shanghai` 做换算。
2. **例外**：当**可提交候选池达到两位数（≥ 10 条）**时，解除 1 条/天限制。
   「可提交」口径 = 同时满足 `brain.gate_report(a, strict=True)` 为 True、`IS_LADDER_SHARPE` / `LOW_2Y_SHARPE` PASS、且与已 ACTIVE alpha 的日收益相关 < 0.7 的 `UNSUBMITTED` alpha。
3. **计数口径**：提交前先按 `dateSubmitted` 的 EST 日期部分统计"今日已提交条数"，满额即停，不得跨日预支。
4. **交互要求**：每次提交前把候选清单（alpha_id / S / F / TO / 自相关）与"今日剩余额度"报给用户确认，提交后回报判定结果。

违反此条 = 越权操作，必须先回滚认知（说明已提交了什么）再继续。

---

## 0. 路由表（先看这里）

| 你要做什么 | 去哪 |
|---|---|
| **开工第一步：确认主题与倍率** | `python scripts/preflight.py --themes` → 本文件 §8.5 |
| **在主题内挖 ATOM / 选骨架 / 压相关** | 本文件 §8.5 |
| **判一条表达式的阶数、查跨阶污染** | `python scripts/stage_check.py "<expr>"` → 本文件 §13 |
| **该不该上三阶 / 该删哪一层** | 本文件 §13.4 |
| 查「这个族/字段试过没」 | `python scripts/redflag.py <关键词>`（账本 `references/ledger.md`） |
| 找社区模板 / 论坛方法 | `python scripts/kb.py search <关键词>` / `kb.py templates`（中文走子串、英文走 FTS；空格分隔即 AND，多写几个词能显著提准） |
| 扫新族、单腿排序、混腿 SOP | 本文件 §8.4 |
| 某条 IS 检查 FAIL 不懂含义 | `references/checks.md` |
| 写 API 调用 / 分页 / 轮询 | `references/api.md` |
| 套模板、要模板全文、一致性门槛代码 | `references/templates-core.md` |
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

### 8.2 提交优先级

0. **先过配额**：默认每天只能提交 1 条；只有可提交候选池 ≥ 10 条时才允许同一天提交多条（见文首硬性声明与 §7.7）。
1. 高 Fitness（≥ 1.5）且低 TO（< 15%）
2. 来自不同信号簇
3. 若 SELF_CORRELATION 冲突，保留高 Fitness 版本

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

### 8.5.4 相关性标定：平台 ≈ 本地日收益相关 + 0.086（旧记录 +0.015 是错的）

这是本次最贵的一课，代价是 1 次提交额度：

| 候选 | 本地 max corr | 平台 `SELF_CORRELATION` | 偏差 | 结果 |
|---|---:|---:|---:|---|
| `mLearjak6` | 0.658 | **0.7408 / 0.7** | +0.083 | ❌ 被拒 |
| `npaZdvR3` | 0.586 | **0.6754 / 0.7** | +0.089 | ✅ ACTIVE |

⇒ **标定值 +0.086（±0.003）。选点规则：本地 max corr ≤ 0.61。**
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
# 4. 骨架对照扫描：同字段 × 5–7 个骨架 × QUICK（EUR 约 2–4 分钟/条，GLB/TOP3000 约 8 分钟/条）
#    并发上限 2 条（5 条会报 Your simulation probably took too much resource）
# 5. 幸存骨架 × 字段横评：一次 6–8 条 QUICK，看 2Y 与 TO
# 6. 计算与 ACTIVE 的本地日收益相关（pnl_series + aligned_corr）；本地 ≤0.61 才进下一步
# 7. FULL 定稿（EUR 通常 1 条足够；GLB 必须 FULL 才能看子区），再逐条提交
python scripts/submit_one.py <alpha_id> --no-quality --do-submit
```

**成本纪律**：QUICK 只用来排序，绝不能提交（`Cannot submit QUICK mode alphas`）；
FULL 只用来定稿；提交只在用户显式授权后做（文首声明 ③）。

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
> 注意：判定书展示的 limit 恒为 0.7 但**不是字面硬阈值**，实测真实门槛在 0.735–0.743（≈0.74），
> 别把目标设成 <0.7；这几族裸版本已饱和，要用就按 §8.4 混正交族。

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
- [ ] 若套用模板：模板信号字段与用户给定字段**同一 dataset**（4.1.1 硬门槛）
- [ ] `checks` 里没有 `OLD_SIMULATION = FAIL`（否则先重模拟；实测存货重跑 9/9 全灭）
- [ ] `CONCENTRATED_WEIGHT` PASS（单股 < 10%），多空数量合理
- [ ] Drawdown < 15%

**Step 3 — 提交与确认**

- [ ] 已获取**所有** alpha（含 ACTIVE / UNSUBMITTED），而非只有本次模拟
- [ ] 新因子与已有 ACTIVE alpha **日收益**相关性 < 0.7（按日期交集对齐，不是累计 PnL）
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
37. **新 onboard 字段攒满 500 天之前只能看、不能交**：提交时 `LOW_DURATION = 可回测天数 / 500`，而这一项在 QUICK/FULL 的 `is.checks` 里**完全不出现**（2026-11-13 实测 analyst15 `ebg_sector_18mo_marketcap_percent`：仅 50 天历史，S 2.05 / F 2.22 / Margin 65.5‱ 全绿，提交仍被拒）。选字段时用快照 `dateCreated` 年龄先卡 `≥ 500 天`，`preflight` 也会用字段年龄提前阻断；追"最新上线"必须把这条算进去。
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


70. **PROD_CORRELATION 是族级判定，低 alphaCount 不能当免死金牌：价值/估值/model 综合分族默认 prod ≈ 0.83**（2026-11-25 EUR 提交实测）：`xAlqRmAN`（`0.5*rank(-mdl77_qvm_eur_composite)+0.5*rank(anl39_atanbvps)`）全闸门 GO、主题 ×3.3、两字段 alphaCount **8 / 12**、本地日相关仅 **0.312**，提交 9 次 POST 即 403 `PROD_CORRELATION 0.8294/0.7`。⇒ 本地日相关是 SELF 的 proxy，**与 PROD 无关**；model 综合分/价值估值族在全局生产池已拥挤，与 USA FCF/EV（§8.4.7，prod 0.81–0.88）同源。选池时若信号族属价值估值类，提交前就应预期 prod ≈ 0.83，把「非价值正交腿 ≥35%」当作前置条件而不是可选项；否则 preflight GO 也会白耗一次提交窗口（虽不消耗额度）。见 ledger §31。


71. **QUICK 的 CONCENTRATED_WEIGHT PASS 不能当真，三排序腿混腿必须 FULL 定稿才判 CW**（2026-11-25 EUR）：`0.5*rank(A)+0.5*rank(B)` 的 2 腿在 QUICK 与 FULL 都是 CW PASS；但加第三个排序腿（`2×rank + 1×ts_rank`）后，QUICK 仍 CW PASS，FULL 却全 FAIL——权重实际堆到少数股票，且常伴随 MATCHES_THEMES 掉成 WARNING（三腿混合可能破坏主题命中）。⇒ 混腿筛选时把「≤2 个排序腿」当硬约束，或用 FULL 直接判三腿；别在 QUICK 上看到全绿就推进。另：多腿混的 Fitness 天花板由 Returns 决定（`F=S×√(Ret/max(TO,0.125))`），低 Ret 族（7–9%）调 7 条权重/窗口全在 F 1.37–1.86，必须换更高 Ret 的腿而非调参。见 ledger §32。

72. **冷门字段（αCount=1、age≥1800、非价值族）能结构性化解 PROD_CORRELATION，但在 EUR 撞上 CW+SubU 双死锁**（2026-11-25）：`model26_smahistory_*` 以 35–45% 混入 FCF 取负主腿，Fitness 从 1.71 升到 2.39–2.80、最拥挤字段 αCount 仅 5、主题 ×3.3、IS_LADDER 2.16–2.20 PASS——PROD 拥挤首次被换族（而非调权重）化解。但 FULL 下全部 `CONCENTRATED_WEIGHT=FAIL` + `LOW_SUB_UNIVERSE_SHARPE=FAIL`。**根因对照组**：G7（`rank(F)+rank(ts_delta(F,63))`，同一字段两种变换）CW PASS/SubU 1.42/1.21 PASS；混腿（`rank(F)+rank(冷门腿)`，跨字段双 rank）CW FAIL/SubU/S 恒 0.42–0.49。⇒ ①CW FAIL 来自跨字段双 rank 把权重堆到少数股票（scale()/group_rank/调权重均无效）；②EUR SubU 门槛=0.53×S，冷门腿单腿 SubU 仅 0.57–0.70 拖累组合。选正交腿时须先看**单腿 SubU/S**，≥0.6 才可能过 EUR 子区闸门；冷门≠高子区稳健。见 ledger §34。


73. **加中等热度字段/常见模板救不了整数排名主腿的 CW，且会额外丢主题**（2026-11-25 EUR Jj86QWMO）：`mdl39_d1_val_mo_sector_rank`（1–100 整数排名）主腿的 CW FAIL 是并列权重问题，加 0.3–0.4 连续字段（eps/bvps/acfo/dvm）、降主腿权重到 0.5、套 ts_rank252/group_rank/ts_delta 模板共 11 条落库，**CW 11/11 全 FAIL、SubU/S ratio 0.31–0.49 全<0.53**，且 **EUR×2.0 主题全丢**（MATCHES_THEMES 掉成 ASI PP WARNING）。⇒ 整数主腿的 CW 死锁无法靠"加腿/调权/套模板"化解，只能换连续主腿（如 mdl77_qvm，原则69）。另：批量 MULTI_SIMULATION 卡 progress=0.15 时，单条 POST /simulations 可绕过落库，但平台队列仍可能卡 26 分钟。见 ledger §35。


74. **压 PROD_CORRELATION 有第二条独立路径：价值族 level 腿改成 ts_delta 变化量（2026-11-28 EUR 首个 ACTIVE）**：此前原则 70 得出"价值族 prod 恒 0.83，必须混非价值正交族 ≥35%"；但 `9qGv1g82`=`0.7*rank(ts_delta(-mdl77_rvm_pfcfmtt,63))+0.3*rank(anl39_atanbvps)` 把 FCF 主腿从 level 改成 63 日增量，仅配 30% anl39（仍带估值语义），提交 **prod 0.712/0.7 PASS、self 0.2178、ACTIVE**（同族 G7 的 level+delta 混腿 prod 0.7986 FAIL，`xAlqRmAN` 纯 QVM level prod 0.8294 FAIL）。降幅 0.087 远超调权重/换同族字段的 0.03。机理：level 是全局价值族拥挤源，ts_delta 把"估值高低"变成"估值变化动量"，脱离静态价值族结构——与 §8.4.3「正交腿 ts_rank 窗口越长 prod 越低」同源（慢变量/变化量脱钩高频结构）。⇒ 今后价值族 prod 卡线时，先试 ts_delta/ts_rank 把 level 转变化量，再考虑换非价值族。另：**全量存货清点法**——零仿真成本分页拉全部 alpha，按 region/universe/mode/status + is.checks 直读筛全绿存货，能捞回"被针对性否决但从未提交"的候选；API 分页 JSON 与 is.checks 都时 dict 时 list，主题判定只看 settings.region/universe 不看顶层 themes。

75. **本地日相关对 PROD_CORRELATION 无预测力，低 αCount 也不是护身符（2026-11-29 EUR analyst39）**：`N1KO59b7` 双 `ts_delta` 组合（EPS 上修 150 日 + 有形账面 126 日）本地对 6 条 ACTIVE 的 max 日相关仅 **0.330**，字段 αCount 29/69，按「+0.086」应约 0.42；提交 56 次 POST 后判定书 **`PROD_CORRELATION 0.7431 / 0.7` FAIL**，缺口 +0.41。⇒ 原则 74 的「level→delta 压 prod」只对 mdl77 FCF 那条路径成立，analyst39 双 delta 无效；盈利-估值语义只要还在，prod 就按全局池判定。另：同一骨架的 4 条 FULL 候选彼此日相关 0.923–0.998，**改交另一条不是有效下一步**，必须换真正正交族或重做结构。一条 403 仍不消耗当日额度，但会占掉当日唯一提交窗口。

76. **PROD_CORRELATION 的 `limit=0.7` 不是字面硬阈值，真实门槛 ≈0.74（2026-11-29 EUR 双案例）**：同一 analyst39 骨架，`N1KO59b7` 双 delta prod **0.7431 FAIL**，混入 25% `anl4_sadaf_fcf_mean` 的 `QPWQV88X` prod **0.7354 PASS ACTIVE**，两者仅差 0.0077。⇒ 判定书 checks 里 `PROD_CORRELATION limit=0.7` 恒定显示值，不能当作"必须 <0.7"的目标；0.735 已在安全区，避免为压到 <0.7 做多轮无效优化。另：alpha 转 ACTIVE 后 `is.checks` 会**移除** PROD/SELF_CORRELATION 项，真实值只在顶层 `is.prodCorrelation` / `is.selfCorrelation` 读取，复核时别再从 checks 找。
