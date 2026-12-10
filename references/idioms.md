# 表达式方言库 —— 原创性从哪里来

> 这是 `wq-alpha-research` 的**生成端**手册。`SKILL.md` 负责「怎么跑、怎么判、怎么交」，
> 本文件负责「跑什么」。
>
> 一句话结论：**过去所有撞墙的根因不是字段不够冷，而是表达式只有一个方言。**
> 参见 §14 与 2026-12-10 实测：一个 plan 展开 9000 条，方言熵只有 0.3 bit。

---

## 0. 为什么"换权重"造不出新 alpha

把一条表达式压成结构指纹（`scripts/expr_structure.py`）后很清楚：

```
rank(0.40*rank(ts_backfill(A,10)) + 0.30*rank(ts_backfill(B,10)) + 0.30*rank(ts_backfill(C,10)))
rank(0.45*rank(ts_backfill(A,30)) + 0.25*rank(ts_backfill(B,30)) + 0.30*rank(ts_backfill(C,30)))
rank(0.35*rank(ts_rank(A,60))     + 0.30*rank(ts_rank(B,60))     + 0.35*rank(ts_rank(C,60)))
```

`amr_m31_retboost.plan.json` 的 14 个骨架、2772 条变体，指纹几乎完全一致：

| 指纹分量 | 值 |
|---|---|
| 算子集合 | `{rank, ts_backfill, ts_rank / ts_zscore / ts_delta}` |
| 形状 | depth 3–4，无 `trade_when` |
| 字段集合 | 3 个字段，7 个原子腿里换 |

⇒ 它们是**同一个 alpha 的 2772 个参数点**。彼此 SELF 相关 0.9+，
与市面上的 rank-blend 价值 alpha PROD 相关 0.75+。跑完 2772 条，天花板卡在 F1.52，
一条都交不上去——这不是运气，是结构决定的。

**换权重、换窗口、换 decay、换中性化，都不改变指纹。** 能改变指纹的只有两件事：

1. **换算子**（`rank` → `ts_regression` / `trade_when` / `ts_corr` / `ts_skewness`）；
2. **换结构**（把线性 blend 换成分组、残差、条件门控、比值、二阶差分）。

`gen_matrix.py` 的 `wrappers` 层就是为第 1 件事准备的机械放大；
下面的 A–L 方言是第 2 件事的词表。

---

## 1. 十二个方言

标 ⚠️ 的算子在本仓库的历史探针里曾报 `unknown operator`
（2026-08-13，USA TOP3000，见 `references/empirical-log.md`）。
**用之前先跑 `scripts/op_probe.py`**，不要凭文档假设可用（§3）。

### A. `RES` 残差正交化 —— 先把已知因子减掉

```
group_zscore({X}, {G}) - group_zscore({CROWDED}, {G})
regression_neut({X}, group_zscore({CROWDED}, {G}))       # ⚠️
```

**逻辑**：`{CROWDED}` 是被市场挖烂的那个因子（对本 skill = 市销率 / 现金流质量），
把它从 X 里投影出去，剩下的是 X 的独创部分。

**攻击**：`PROD_CORRELATION` / `SELF_CORRELATION`（直接从源头减掉共线成分）。
这是经验 128「掺 PV 腿降 PROD」的**显式版本**——掺 PV 腿是借外力，
RES 是直接把拥挤维删掉。

**坑**：X 与 CROWDED 若同族（都是价值），残差会退化成噪声，S 常掉到 0.3 以下。
**X 必须来自另一个数据集**，否则这一刀砍掉的是全部信号。

### B. `TSDR` 时序自残差 —— 相对自己的历史

```
ts_zscore({X}, {W})
ts_regression({X}, ts_mean({X}, {W}), {W})            # 残差项的显式写法
ts_delta({X}, {W}) / (ts_std_dev({X}, {W}) + 0.001)   # 手写等价，最稳
```

**逻辑**：「这只票现在比它自己历史上便宜多少」，而不是「它比别的票便宜多少」。

**攻击**：所有水平型价值 alpha 的相关性。跨截面排序（rank）与跨时序偏离（ts_zscore）
的日收益序列天然低相关。

**坑**：慢变量（年度字段）的 `ts_zscore` 会长期为常数 → TO 掉到 1% 以下，
fitness 直接失败。慢变量用带 `ts_backfill` 的 delta 版本。

### C. `GATE` 条件门控 —— 只在某种状态下持仓

```
trade_when({COND}, {X}, -1)
```

`{COND}` 三个已验证可用的写法：

| 条件 | 含义 | 效果 |
|---|---|---|
| `ts_delta(volume,5) > 0` | 放量日才换仓 | TO 大降，保留信号 |
| `ts_rank(volume,20) > 0.6` | 高量能日才换仓 | 同上，更激进 |
| `ts_std_dev(returns,20) > ts_mean(ts_std_dev(returns,60),20)` | 波动放大时才动 | 避开横盘噪声 |

**逻辑**：`trade_when(cond, alpha, -1)` 在 cond 为假时**保持上一持仓**。

**攻击**：与任何「每天全仓换」的截面 alpha 的日收益相关都显著降低——
因为它改变的是**持仓时点**，不是排序。

**坑**：
- 第三参数写 `0` 是「清仓」，会把 TO 打到 1% 地板以下，反而 FAIL；
  写 `-1` 才是「保持」。
- 不要和 `hump` / `ts_decay_linear` 叠——已经平滑过再门控，信号会被磨平（经验：`hump(alpha,0.01)` 把 S1.64 打到 0.08）。
- `trade_when` 属三阶，复杂度权重 2.0，`--max-complexity` 要给到 12 以上。

### D. `SPRD` 比值 / 价差 —— 相对而非绝对

```
rank({A}) - rank({B})
{A} / ({B} + 0.0001)
```

**逻辑**：A 与 B 是**同一经济角色、不同口径**的两个观测
（市销率 vs 市净率、CF 变化 vs CF 水平、两套分析师的盈余预期）。
它们的差就是「口径分歧」，天然剔除了共同的市场/行业/风格因子。

**攻击**：一切单腿 alpha 的 PROD——因为共同因子在相减时消掉了。

**坑**：`A/B` 必须加极小常数或先 `ts_backfill`，否则分母为 0 会产出 NaN 大面积覆盖，
`LOW_ROBUST_UNIVERSE_SHARPE` 会挂。

### E. `SHAPE` 时序形状 —— 不看水平，看形状

```
ts_arg_max({X}, {W})            # 峰值发生在多久前 → 新近度
ts_skewness({X}, {W})           # ⚠️ 偏度
ts_kurtosis({X}, {W})           # ⚠️ 峰度
days_from_last_change({X})      # ⚠️ 距上次变化的天数 → 信息新鲜度
-1 * ts_std_dev({X}, {W})       # 信号自身不稳定 → 打折
```

**逻辑**：描述的是**分布与时间形状**，不是数值高低。

**攻击**：原创性最高的一档。全仓库 `days_from_last_change` / `ts_skewness` 使用次数接近 0，
说明这个方言几乎没人碰过 —— 这正是「冷门」该有的样子（不是字段冷，是**方言冷**）。

**坑**：`ts_arg_max` 返回的是天数（整数阶跃），在同一天内大量并列 → 截面 rank 后
排名不稳，TO 会明显升高，需要配 `decay` 3–5。`days_from_last_change` 对高频更新的
价量字段几乎恒为 1，只对**季度/年度基本面字段**有意义。

### F. `BUCK` 换一种分组维度

```
group_neutralize({X}, bucket(rank(cap), range="0.1,1,0.1"))
group_rank({X}, bucket(rank(ts_mean(volume,20)), range="0.1,1,0.1"))
group_zscore({X}, bucket(rank(ts_std_dev(returns,60)), range="0.2,1,0.2"))
```

**逻辑**：行业/子行业是**最拥挤**的中性化维度，所有人在同一个分组里做截面。
按市值、流动性、波动分桶，等于换了一套截面几何。

**攻击**：SELF + PROD。同一个信号在不同分组维度下的残差是不同的向量。

**坑**：`bucket(..., range="0.1,1,0.1")` 会**剔除最小 10% 市值**（第 0 桶是 NaN）。
TOP600 这种小宇宙剔 10% 只剩 540 只，`LOW_SUB_UNIVERSE_SHARPE` 容易挂；
小宇宙用 `range="0.2,1,0.2"`（只剔 20% 以下？注意语义是 `start,end,step`，
实际桶边界，先 `bucket(rank(cap), range="0.2,1,0.2")` 在本地核对桶数）。

### G. `ACC` 二阶差分 —— 变化的变化

```
ts_delta(ts_delta({X}, {W}), {W})
ts_mean({X}, {Ws}) - ts_mean({X}, {Wl})
ts_av_diff({X}, {W})                  # ⚠️ 与长期均值的偏离
```

**逻辑**：加速 / 拐点，而不是水平。

**攻击**：AMR 价值族的**换手太低**（TO 4.3%，远低于 fitness 地板 12.5%）。
二阶差分是唯一能在不换字段的前提下把 TO 抬进 10–20% 区间、同时保持 S 的结构。

**坑**：二阶差分放大噪声，`decay` 必须配 2–5；裸跑 `LOW_ROBUST_UNIVERSE_SHARPE`
风险高。

### H. `XINT` 条件交互 —— A 的逻辑只在 B 的状态下生效

```
{COND} * rank({X})
if_else(rank({B}) > 0.7, {X}, 0)
```

**逻辑**：让价值信号只在「便宜且被关注」的票上表达（B = 分析师覆盖 / 成交量 / 财报密度）。

**攻击**：线性 blend 之外的一切。`A*B` 是乘性截面，`rank(A)+rank(B)` 是加性，
两者的一阶相关可能很高但尾部行为完全不同。

**坑**：`{COND}` 若是连续值，先 `rank` 再乘，否则量纲会吃掉 X。

### I. `TAIL` 尾部整形 —— 改分布不改排序

```
signed_power({X}, 0.5)     # 压尾部
winsorize({X}, std=4)
```

**逻辑**：不改变横截面顺序，只改变权重分配。

**攻击**：`Margin` 与 `turnover`。经验：`signed_power(x, 0.5)` 常同时抬 F 降 TO。

**坑**：输入必须已归一到大致 [-1,1]（先 `rank` 或 `zscore`），否则 `signed_power`
会把量纲扭曲成单调但极端的分布。

### J. `EVT` 事件计数 —— 数发生了几次

```
ts_percentage({X}, {W}, percentage=0.1)   # ⚠️ 落在下 10% 分位的天数占比
ts_count_nans({X}, {W})                   # ⚠️ 缺失天数
last_diff_value({X}, {W})                 # ⚠️ 距上次不同值
```

**逻辑**：离散/计数型信号。

**攻击**：与所有连续值信号几乎零相关。这是「原创性」性价比最高的一档——
几乎没人用，且语义干净（"这只票过去 60 天里有几天处在极端便宜区间"）。

**坑**：⚠️ 全都没在本仓库验证过可用性，先 `op_probe.py`。

### K. `VALID` 信号-收益耦合 —— 信号在这只票上真的管用吗

```
ts_corr({X}, returns, {W})
ts_corr(ts_delta({X}, {W}), returns, {W})
```

**逻辑**：不度量信号值，度量**信号的历史有效性**。

**攻击**：一切「值」类 alpha。它本质上是把 alpha 变成「alpha 的元信号」，
是二阶结构里最少人用的一支。

**坑**：`ts_corr` 对 NaN 极敏感，X 必须先 `ts_backfill`。窗口 <20 时相关系数噪声大，
建议 60–250。复杂度权重高，`--max-complexity` 给 10+。

### L. `MIX` 跨数据集混腿 —— 安全阀，不是原创性来源

```
rank({w1}*rank({F_fund}) + {w2}*rank({P_pv}))
```

**逻辑**：价值腿 + 价量反转腿。经验 128 实测唯一能把 PROD 从 0.71 压到 0.6855 的手段。

**定位**：**这是安全阀，不是原创性来源。** 它的指纹仍然是 `rank(rank+rank)`。
一个 plan 里 MIX 类骨架最多占 30%，否则整批又退回单一方言。

---

## 2. 方言 × 攻击目标对照表

| 方言 | 压 PROD | 压 SELF | 抬 TO | 抬 F | 抬 S | 原创度 | 可用性 |
|---|:--:|:--:|:--:|:--:|:--:|:--:|---|
| A `RES` | ●●● | ●● | ○ | ○ | ● | ●● | 部分 ⚠️ |
| B `TSDR` | ●● | ●● | ●● | ●● | ● | ●● | 安全 |
| C `GATE` | ●●● | ●●● | 降 | ● | ● | ●●● | 安全 |
| D `SPRD` | ●●● | ●● | ○ | ● | ● | ●● | 安全 |
| E `SHAPE` | ●●● | ●●● | ●● | ○ | ○ | ●●● | 部分 ⚠️ |
| F `BUCK` | ●● | ●●● | ● | ○ | ● | ●● | 安全 |
| G `ACC` | ● | ● | ●●● | ●● | ○ | ●● | 安全 |
| H `XINT` | ●● | ●● | ○ | ● | ● | ●●● | 安全 |
| I `TAIL` | ○ | ○ | 降 | ●● | ● | ● | 安全 |
| J `EVT` | ●●● | ●●● | ●● | ○ | ○ | ●●● | ⚠️ 未验证 |
| K `VALID` | ●●● | ●●● | ●●● | ○ | ○ | ●●● | 安全 |
| L `MIX` | ●●● | ○ | ● | ●● | ● | ○ | 已验证 |

●=有效，○=无直接影响。**加粗的结论**：C / E / J / K 是四个「压相关 + 高原创」双优方言，
但 E / J 的算子需要先探测。

---

## 3. 算子可用性：别信文档，跑探针

2026-08-13 的一次逐条探针（USA TOP3000）发现大面积 `unknown operator`：
`regression_neut`、`group_normalize`、`vec_count`、`ts_ir`、`ts_percentage`、
`ts_decay_exp_window`、`ts_entropy`、`inverse`、`group_median`、`vec_avg(标量)`。

同一次探针里 `ts_ir` / `group_median` 在别处又被用过——说明**可用性取决于
region / universe / 账号等级 / 时期**，不能用一次结论覆盖所有场景。

⇒ 规矩是：**本 region 第一次用某个方言前，先探一次**：

```bash
python scripts/op_probe.py --region AMR --universe TOP600 --idioms E,J,A,K
```

它给每个算子跑一条最小合法表达式（1 次额度 = 0.02% 日额度），
把 `PASS / unknown operator / 语法错 / 数据不支持` 记到
`references/op_availability.json`，之后所有 plan 直接查这份缓存。

---

## 4. 一个 plan 的结构预算（硬指标）

写 plan 时对着这张表检查，全绿才算合格：

| 指标 | 门槛 | 怎么测 |
|---|---|---|
| 族数（families） | ≥ 3 | `gen_matrix --diversity-report` |
| 方言数（不同算子集合的骨架） | ≥ 4 | 同上，看「最稀缺的结构标签」 |
| 方言熵 | ≥ 2.0 bit | 同上 |
| 平均两两相似度 | ≤ 0.75 | 同上 |
| 单一族占比 | ≤ 40% | 同上 |
| wrappers 数 | ≥ 3 | plan 里自己数 |
| novelty（vs `alpha_db`） | ≥ 0.35 | `novelty_audit.py` |
| MIX 类骨架占比 | ≤ 30% | 同上，看结构标签 |

**反例**：`amr_m31_retboost` 的 14 个骨架 = 1 个族 = 1 种方言，熵 0.3 bit，
平均相似度 0.9+。它跑满 2382 条，53 条"平台可提交"，但一批全被 PROD 拦下。
这不是运气差，是这张表全红。

---

## 5. 生成流程（把方言变成额度）

```bash
# ① 探针：本 region 哪些方言算子可用（0.5% 额度）
python scripts/op_probe.py --region AMR --universe TOP600 --idioms A,C,E,J,K

# ② 写 plan：atoms（原子腿，先过 recon_legs 侦察）+ skeletons（跨 ≥4 方言）
#     + wrappers（≥3 个后置变换）+ families（≥3 族）
#   参考 plans/amr_idioms.plan.json

# ③ 看规模与多样性（零额度）
python scripts/gen_matrix.py --plan plans/amr_idioms.plan.json --budget 1200 \
    --diversity-report --dry-run

# ④ 原创性审计（零额度）—— 这一步是新的强制动作
python scripts/gen_matrix.py --plan plans/amr_idioms.plan.json --budget 1200 \
    --out .workbuddy/tmp/v.json
python scripts/novelty_audit.py --variants .workbuddy/tmp/v.json --min-novelty 0.35 \
    --write-filtered .workbuddy/tmp/v.novel.json --drop-reskin

# ⑤ 铺量
python scripts/sim_drain.py --plan plans/amr_idioms.plan.json --floor 100 \
    --concurrency 8 --round-cap 700 --quick --workdir <本次工作目录>
```

④ 是 2026-12-10 新增的强制环节：**novelty < 0.2 的一批不要烧额度**，
回去改 wrappers 或换方言，比跑完再看指标便宜 5000 倍。

> 注意：本机 `/tmp` 是每次调用独立的私有 tmpfs 且只有 10MB，
> 中间产物一律写工作区内的 `.workbuddy/tmp/`。
