#!/usr/bin/env python3
"""筛单数据集 alpha 候选：字段数多 + 覆盖高 + 拥挤低 + 带主题标记。

用法：
    dataset_rank.py amr_datasets.json            # 默认按 fieldCount 排序
    dataset_rank.py amr_datasets.json --min-cov 0.9
数据来源：GET /data-sets?region=AMR&delay=1&universe=TOP600&instrumentType=EQUITY
（每项含 id / fieldCount / coverage / userCount / alphaCount / valueScore / themes）
"""
import json
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "amr_datasets_all.json"
MIN_COV = 0.0
if "--min-cov" in sys.argv:
    MIN_COV = float(sys.argv[sys.argv.index("--min-cov") + 1])

D = [x for x in json.load(open(path, encoding="utf-8")) if x.get("id")]
if MIN_COV:
    D = [x for x in D if (x.get("coverage") or 0) >= MIN_COV]

print("=== 有 themes 标记的数据集（主题推荐档）===")
themed = [x for x in D if x.get("themes")]
print("数量:", len(themed))
for x in sorted(themed, key=lambda x: -(x.get("fieldCount") or 0))[:30]:
    th = x["themes"]
    names = ",".join([t.get("name", str(t)) if isinstance(t, dict) else str(t) for t in th])
    print("%-22s fields=%-5s cov=%-6s users=%-5s alphas=%-5s val=%-4s %-18s %s" % (
        x["id"], x.get("fieldCount"), x.get("coverage"), x.get("userCount"),
        x.get("alphaCount"), x.get("valueScore"), names[:18], (x.get("name") or "")[:34]))

print()
print("=== 按 fieldCount 排序 top 40（单数据集可组合空间）===")
rows = sorted(D, key=lambda x: -(x.get("fieldCount") or 0))
print("%-22s %-6s %-6s %-5s %-6s %-4s %s" % ("id", "fields", "cov", "users", "alphas", "val", "name"))
for x in rows[:40]:
    print("%-22s %-6s %-6s %-5s %-6s %-4s %s" % (
        x["id"], x.get("fieldCount"), x.get("coverage"), x.get("userCount"),
        x.get("alphaCount"), x.get("valueScore"), (x.get("name") or "")[:40]))
