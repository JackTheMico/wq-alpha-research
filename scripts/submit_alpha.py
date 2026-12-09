# -*- coding: utf-8 -*-
"""提交：逐条 submit_verified，打印判定书；403 不消耗额度。

硬性前置：每日提交上限（默认 1）。检查今日（America/New_York 日期）已提交条数，
达到上限直接退出，不发送任何提交请求。
可用环境变量覆盖：WQ_DAILY_SUBMIT_LIMIT，或 --force-daily-limit 显式越界（需用户当次授权）。
"""
import sys, json, os
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, "/home/jackwy/codes/wqb/wq-alpha-research/scripts")
from wq_api import BrainSession, submit_verified  # noqa: E402

H = "/home/jackwy/codes/wqb/WQB-workspace/.workbuddy/tmp/d1204"
DAILY_LIMIT = int(os.environ.get("WQ_DAILY_SUBMIT_LIMIT", "1"))
ET = ZoneInfo("America/New_York")


def today_submissions(b):
    """返回 [(dateSubmitted, alpha_id, status), ...]，只含今日（ET）已提交的 alpha。"""
    today = datetime.now(ET).strftime("%Y-%m-%d")
    r = b.request("GET", "/users/self/alphas",
                  params={"limit": 100, "order": "-dateSubmitted"})
    out = []
    if r.status_code != 200:
        return today, out, "HTTP %s" % r.status_code
    for a in (r.json().get("results") or []):
        ds = a.get("dateSubmitted")
        if ds and ds[:10] == today:
            out.append((ds, a.get("id"), a.get("status")))
    return today, out, None


args = [a for a in sys.argv[1:] if not a.startswith("--")]
force = "--force-daily-limit" in sys.argv
IDS = args

b = BrainSession()
b.authenticate()

# ---- 每日上限闸门（在任何提交请求之前）----
today, done, err = today_submissions(b)
print("[gate] 今日(%s ET) 已提交 %d 条 / 上限 %d%s" % (
    today, len(done), DAILY_LIMIT, "" if not err else "  [读取失败 %s]" % err), flush=True)
for ds, aid, st in done:
    print("       %s  %s  %s" % (ds, aid, st), flush=True)

if err:
    print("[gate] 无法确认今日提交数 → 保守中止。", flush=True)
    sys.exit(2)
if len(done) >= DAILY_LIMIT and not force:
    print("[gate] 已到每日上限，拒绝提交。若用户当次明确授权越界，加 --force-daily-limit。", flush=True)
    sys.exit(3)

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
        break  # 成功即停，避免后续连带 self 判死；同时也就用掉了当日名额

json.dump(rows, open(os.path.join(H, "submit30_out.json"), "w"), indent=1, ensure_ascii=False)

# 提交后复核状态
for aid in IDS:
    r = b.request("GET", "/alphas/%s" % aid)
    if r.status_code == 200:
        d = r.json()
        print("[post] %s status=%s dateSubmitted=%s grade=%s" % (
            aid, d.get("status"), d.get("dateSubmitted"), d.get("grade")), flush=True)
print("\n完成")
