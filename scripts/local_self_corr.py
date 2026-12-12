# -*- coding: utf-8 -*-
"""通用本地 SELF 预筛：对全部 AMR ACTIVE 算日收益最大相关（平台 ≈ 本地 + 0.086）。

⚠️ 标定是 **+0.086**（SKILL 原则 46，EUR/TOPCS1600 实测：本地 0.658→平台 0.7408、
本地 0.586→平台 0.6754）。旧版本这里写 +0.011，低估 5.5 倍，按它选点必被拒。
⇒ 安全线是本地 **est ≤ 0.614**（平台 0.7 − 0.086）。

用法：python scripts/local_self_corr.py <results.json> <out.json> [min_sharpe]
"""
import json
import sys

sys.path.insert(0, "/home/jackwy/codes/wqb/wq-alpha-research/scripts")
from wq_api import BrainSession  # noqa: E402

src = sys.argv[1]
dst = sys.argv[2]
thr = float(sys.argv[3]) if len(sys.argv) > 3 else 1.9

res = json.load(open(src, encoding="utf-8"))
cands = []
for r in res:
    m = r.get("metrics") or {}
    if not m.get("sharpe") or m["sharpe"] < thr or not r.get("alpha_id"):
        continue
    ck = {c["name"]: c for c in (m.get("checks") or [])}
    if any(c.get("result") in ("FAIL", "ERROR") for c in ck.values()):
        continue
    cands.append(r)
print("候选 %d 条（S>=%.2f 且零 FAIL）" % (len(cands), thr))

b = BrainSession(credential_file="/home/jackwy/codes/wqb/wq-alpha-research/credential.txt")
b.authenticate()
actives = [a.get("id") for a in b.alphas(status="ACTIVE", page_size=100)
           if (a.get("settings") or {}).get("region") == "AMR"]
print("AMR ACTIVE 参照集:", actives)

_cache = {}


def daily_ret(aid):
    if aid in _cache:
        return _cache[aid]
    out, prev = {}, None
    for date, val in b.pnl_series(aid):
        if prev is not None and val is not None:
            out[date] = val - prev
        prev = val
    _cache[aid] = out
    return out


def corr(a, bb):
    keys = sorted(set(a) & set(bb))
    n = len(keys)
    if n < 60:
        return None
    ma = sum(a[k] for k in keys) / n
    mb = sum(bb[k] for k in keys) / n
    num = sum((a[k] - ma) * (bb[k] - mb) for k in keys)
    da = sum((a[k] - ma) ** 2 for k in keys) ** 0.5
    db = sum((bb[k] - mb) ** 2 for k in keys) ** 0.5
    return num / (da * db) if da and db else None


for aid in actives:
    daily_ret(aid)

out = []
print("\n%-16s %-10s %5s %5s %6s %6s %s" % ("name", "aid", "S", "F", "TO", "est", "top"))
for r in cands:
    mine = daily_ret(r["alpha_id"])
    by = {aid: corr(mine, daily_ret(aid)) for aid in actives}
    by = {k: v for k, v in by.items() if v is not None}
    if not by:
        continue
    top = max(by.items(), key=lambda kv: kv[1])
    m = r["metrics"]
    row = {"name": r["name"], "aid": r["alpha_id"], "S": m["sharpe"],
           "F": m.get("fitness"), "TO": m.get("turnover"), "Ret": m.get("returns"),
           "max": top[1], "est": top[1] + 0.086, "by": by,
           "expression": r["expression"],
           "settings": (r.get("payload") or {}).get("settings")}
    out.append(row)
    print("%-16s %-10s %5.2f %5.2f %5.1f%% %6.3f  %s %.3f" % (
        r["name"][:16], r["alpha_id"], m["sharpe"], m.get("fitness") or 0,
        (m.get("turnover") or 0) * 100, row["est"], top[0], top[1]))

out.sort(key=lambda x: x["max"])
json.dump(out, open(dst, "w"), indent=1, ensure_ascii=False)
print("\n按相关性升序（est<=0.614 视为安全，= 平台 0.7 − 0.086）：")
for x in out:
    flag = "OK " if x["est"] <= 0.614 else "RISK"
    print("  %s %-16s S%.2f F%.2f TO%.1f%% est%.3f" % (
        flag, x["name"], x["S"], x["F"] or 0, (x["TO"] or 0) * 100, x["est"]))
