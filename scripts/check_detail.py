#!/usr/bin/env python3
"""打印 MATCHES_THEMES / POOL_ORTHOGONAL 等关键检查的完整明细。"""
import json

H = "/home/jackwy/codes/wqb/WQB-workspace/.workbuddy/tmp/d1204/"
d = json.load(open(H + "full_s41_results.json", encoding="utf-8"))
WANT = {"MATCHES_THEMES", "POOL_ORTHOGONAL", "LOW_SUB_UNIVERSE_SHARPE",
        "CONCENTRATED_WEIGHT", "IS_LADDER_SHARPE", "CLUSTER_TEST"}
for r in d:
    if r.get("alpha_id") not in ("wp3Ld77v", "88Vn0W0z"):
        continue
    m = r.get("metrics") or {}
    print("=" * 78)
    print(r["name"], r["alpha_id"], "S=%.2f" % (m.get("sharpe") or 0))
    print("expression:", r["expression"])
    print("settings:", json.dumps(r["payload"]["settings"], ensure_ascii=False))
    for c in (m.get("checks") or []):
        if c.get("name") not in WANT:
            continue
        print("  --", c.get("name"), "result=%s value=%s limit=%s" % (
            c.get("result"), c.get("value"), c.get("limit")))
        for k in ("message", "detail", "reason"):
            if c.get(k):
                print("       %s: %s" % (k, str(c[k])[:600]))
        extra = {k: v for k, v in c.items()
                 if k not in ("name", "result", "value", "limit", "message", "detail", "reason")}
        if extra:
            print("       extra:", json.dumps(extra, ensure_ascii=False)[:600])
