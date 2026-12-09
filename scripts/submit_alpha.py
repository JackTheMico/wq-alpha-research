# -*- coding: utf-8 -*-
"""S30 提交：逐条 submit_verified，打印判定书；403 不消耗额度。"""
import sys, json, os

sys.path.insert(0, "/home/jackwy/codes/wqb/wq-alpha-research/scripts")
from wq_api import BrainSession, submit_verified  # noqa: E402

H = "/home/jackwy/codes/wqb/WQB-workspace/.workbuddy/tmp/d1204"
IDS = sys.argv[1:]

b = BrainSession()
b.authenticate()

# 提交前状态与额度
for aid in IDS:
    r = b.request("GET", "/alphas/%s" % aid)
    if r.status_code == 200:
        d = r.json()
        print("[pre] %s status=%s dateSubmitted=%s S=%s F=%s" % (
            aid, d.get("status"), d.get("dateSubmitted"),
            (d.get("is") or {}).get("sharpe"), (d.get("is") or {}).get("fitness")), flush=True)

rows = []
for aid in IDS:
    print("=" * 60, flush=True)
    print(">>> %s" % aid, flush=True)
    try:
        res = submit_verified(b, aid, max_posts=120, max_wait=420.0, verbose=False)
    except Exception as e:
        print("   EXC %s" % repr(e)[:200], flush=True)
        res = "EXC"
    print("   %s" % res, flush=True)
    rows.append({"aid": aid, "res": str(res)})
    if str(res) == "ACTIVE":
        break  # 成功即停，避免后续连带 self 判死

json.dump(rows, open(os.path.join(H, "submit30_out.json"), "w"), indent=1, ensure_ascii=False)

# 提交后复核状态
for aid in IDS:
    r = b.request("GET", "/alphas/%s" % aid)
    if r.status_code == 200:
        d = r.json()
        print("[post] %s status=%s dateSubmitted=%s grade=%s" % (
            aid, d.get("status"), d.get("dateSubmitted"), d.get("grade")), flush=True)
print("\n完成")
