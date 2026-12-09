# plans/ —— 可复用的变体矩阵计划

一份 plan 展开后就是几千条变体，是「把当天 5000 次仿真额度跑满」的燃料。
这里放**已经验证过结构合法、且与当前主题对齐**的 plan，供 `sim_drain.py --plan-dir plans` 直接调用。

| plan | 展开条数 | 家族 | 说明 |
|---|---:|---|---|
| `amr_m31_quality.plan.json` | 5628 | model31 盈余质量（AMR/TOP600/d1） | 24 个零拥挤原子腿 × 20 骨架 × W/G/decay 轴。广度扫描用 |
| `amr_m31_refine.plan.json` | 8424 | 同上，四腿加权混合 | 围绕已落地骨架（MS+CF+AU+BPS）做权重/口径/窗口精修 |

约定：

- 文件名必须以 `.plan.json` 结尾，`sim_drain.py --plan-dir plans` 才能自动发现；
- 展开规模用 `gen_matrix.py --plan <f> --dry-run` 先确认，**单份 ≥ 3000 条**才有排空价值；
- `rationale` 必须覆盖所有非价量字段，否则静态检查会把整批拦下；
- 主题变了就换 plan，不要改旧 plan —— 旧 plan 是历史留档。
