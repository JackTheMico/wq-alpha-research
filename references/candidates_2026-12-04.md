# Alpha 候选台账 — 2026-12-04

状态：**全部已模拟通过，均未提交**（用户指令：只挖不交）。
数据来源：EUR 零 alphaCount 字段池（`alphaCount = 0` 不占每日 5000 次仿真额度）。

---

## 一、可提交候选（FAIL = 0）

| # | alpha | S | F | TO | DD | margin | 宇宙 / 中性化 / decay | 主题乘数 | 备注 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | **`blxwoxMN`** | 1.83 | 1.34 | 4.1% | 6.3% | 0.0033 | TOPCS1600 / INDUSTRY / d0 | **2.3x** | ★ 唯一 CLUSTER_TEST 也 PASS |
| 2 | `xAlZPg1W` | 1.90 | 1.40 | 4.0% | 7.3% | 0.0034 | TOP2500 / INDUSTRY / d0 | 1.3x | |
| 3 | `qM5RPq0j` | 1.92 | 1.29 | 3.9% | 5.0% | 0.0029 | TOP2500 / SUBINDUSTRY / d0 | 1.3x | Sharpe 最高 |
| 4 | `GrQRMJWQ` | 1.82 | 1.23 | 2.9% | 6.1% | 0.0039 | TOP2500 / SUBINDUSTRY / d0 | 1.3x | ts_zscore 窗口 500 |
| 5 | `N1KZgKqo` | 1.69 | 1.10 | 3.8% | 4.4% | 0.0028 | TOPCS1600 / SUBINDUSTRY / d0 | 2.3x | |
| 6 | `d59GE9mK` | 1.66 | 1.16 | 2.9% | 6.7% | **0.0043** | TOPCS1600 / INDUSTRY / d20 | 2.3x | margin 最高 |
| 7 | `MPgrKVAM` | 1.65 | 1.05 | 3.7% | 4.2% | 0.0028 | TOPCS1600 / SUBINDUSTRY / d0 | 2.3x | |
| 8 | `omPd3qnm` | 1.62 | 1.14 | 4.1% | 5.9% | 0.0030 | TOPCS1600 / INDUSTRY / d0 | 2.3x | |

表达式模板（单行）：

```text
group_rank(ts_zscore(<FIELD>, <WINDOW>), <GROUP>)
```

- `<FIELD>` ∈ {`anl4_fs_detail_estimates_advanced_af_nd_netprofit_mean`,
  `..._netprofit_median`, `..._netprofita_mean`, `..._netprofita_median`}
- `<WINDOW>` ∈ {250, 500}
- `<GROUP>` ∈ {`industry`, `subindustry`}

### 重要关联性警告
这 8 条本质是**同一信号的不同切法**（分析师净利润预期修正），彼此相关性约 0.8。
实际提交只能选 1–2 条，否则会因 SELF_CORRELATION 互相拖累。
**首选 `blxwoxMN`**（全绿 + 3.3x 乘数）。

### 平台真值核实（2026-12-04 22:40，直读 `GET /alphas/{id}`）

| alpha | 配置（核实） | code | S / F / TO / DD / margin | CLUSTER_TEST | CONCENTRATED_WEIGHT | MATCHES_THEMES |
|---|---|---|---|---|---|---|
| `blxwoxMN` | EUR/TOPCS1600/d1/INDUSTRY/decay0 | `..._netprofit_mean` zs250 industry | 1.83 / 1.34 / 4.06% / 6.32% / 0.00329 | **PASS** 1.61 | PASS | **PASS** |
| `omPd3qnm` | EUR/TOPCS1600/d1/INDUSTRY/decay0 | `..._netprofita_mean` zs250 industry | 1.62 / 1.14 / 4.07% / 5.89% / 0.00302 | WARNING 1.43 | PASS | **PASS** |
| `qM5RPq0j` | EUR/TOP2500/d1/SUBINDUSTRY/decay0 | `..._netprofit_mean` zs250 subindustry | 1.92 / 1.29 / 3.91% / 5.01% / 0.00288 | **PASS** 1.62 | PASS | WARNING |

**主题乘数修正**：TOPCS1600 实测为 `EUR/D1 TOPCS1600 Theme ×3.0` × `EUR/D1/PV Pyramid Theme ×1.1`
= **3.3 倍**（此前记录的 2.3x 偏低）。TOP2500 只命中部分主题，乘数较低。
⇒ **正式提交一律放 TOPCS1600**。


---

## 二、关键认知修正（本轮推翻的旧结论）

| 旧认知 | 实际 |
|---|---|
| 「零字段必撞 `LOW_2Y_SHARPE` 必死」 | **错**。`LOW_2Y_SHARPE` 是派生项，WARNING 不拦提交 |
| 「低换手必然绕开 2Y 墙」 | **也错**，方向反了 |
| 「EUR 零字段池已榨干、GBR/USA 不可用」 | **待重验**。全部旧扫描都跑在 `nanHandling=ON` 上（见下节） |

### ★ `nanHandling` 是 Sharpe 的隐藏开关（2026-12-05 定位）

同表达式、同 region/universe/neutralization/decay/delay，仅 `nanHandling` 不同：

| alpha | nanHandling | S | F |
|---|---|---|---|
| `blxwoxMN`（12-04 04:36 创建） | **OFF** | **1.83** | 1.34 |
| `9qGNXkeo`（12-04 10:07 同代码重跑） | **ON** | 1.19 | 0.67 |

根因：`scripts/wq_api.py` 的 `DEFAULT_SETTINGS["nanHandling"] = "ON"`，
`simulate_batch.py` 不显式传 `--nan-handling OFF` 就全走 ON。
**⇒ 12-04 的全部扫描（w9/w9r/w10/w11/w12/w13/w1415/w16）系统性低估约 0.5–0.6 Sharpe。**
**今后所有挖掘扫描必须加 `--nan-handling OFF`。**

493 条模拟记录的三方交叉，规则**零例外**：

| `LOW_SHARPE` | `LOW_SUB_UNIVERSE_SHARPE` | `LOW_2Y_SHARPE` | 条数 |
|---|---|---|---|
| PASS | PASS | **WARNING** | 18 / 18 |
| WARNING | PASS | **WARNING** | 64 / 64 |
| PASS | FAIL | FAIL | 36 / 36 |
| FAIL | PASS | FAIL | 132 / 132 |

即：只要 `LOW_SHARPE` 不 FAIL 且 `LOW_SUB_UNIVERSE_SHARPE` PASS，
`LOW_2Y_SHARPE` 必然降级为 WARNING。真正的杀手是 **SubUniverse**，
而 SubU 可以通过中性化 / 宇宙 / 窗口调好。

`LOW_2Y_SHARPE` 与 `IS_LADDER_SHARPE` 互斥出现（442 + 51 = 493，无重叠）。

---

## 三、已确证的死路（勿重复）

| 路径 | 结果 |
|---|---|
| 预期修正广度 `analyst_count_raising − lowering`（14 组配对） | 最好 S 0.61 |
| AI Equity Alpha Forecasts 122 个评分字段 | 全 event 类型，`ts_zscore` 直接报错 |
| 形态相似度多空价差 | 大面积负 Sharpe，单字段天花板 `downward_scallop_similarity_maximum` S 1.05 |
| `actual_*` 族 | event 类型不可用 |
| `estimate_count_*` 覆盖度变化 | event 类型不可用 |
| 全量 655 零字段 × TOP2500 | 无一单字段过 1.58 |

全量扫描还查明：**267 / 655 是 event 类型**（含全部 `anl45_*`、`actual_*`、
`estimate_count_*`），实际可用约 240 个，其中唯一能过门槛的引擎就是 anl4 净利润预期修正族。

---

## 四、坑位备忘

- **字段 × 宇宙必须成对搜索**：`netprofita_mean` 在 TOPCS1600 是 S 1.62，TOP2500 只有 0.97；
  `netprofit_mean` 则相反（TOP2500 1.92 / TOPCS1600 1.69）。
- `hump` 只接受单参数。
- `--concurrency 2` 会让整批 CANCELLED；被取消的模拟不扣额度但要重跑。
- 平台 HTTP 闸门约 30 次/分钟；相关性接口对候选一律返回空，`SELF_CORRELATION` 只能是
  PENDING，只能在提交时才知道真值。
- 改 settings 时不能带 `startDate` / `endDate` / `instrumentType`，会静默失败。
