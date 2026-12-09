"""gen_matrix 的切片 / 预算抽样行为：并为多会话并行排空提供保障。

重点验证两件事：
1. `--shard i/n` 是**互不重叠且并集等于全池**的轮转切片（不是连续切片）；
2. 每一片都覆盖到全部骨架 —— 连续切片会让第 1 片全是首个骨架，多样性塌掉。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from gen_matrix import expand, filter_and_dedupe  # noqa: E402

PLAN = {
    "atoms": {"A": "f_a", "B": "f_b", "C": "f_c"},
    "slot_pools": {"X": ["A", "B", "C"]},
    "skeletons": {
        "S1": "rank(ts_backfill({X},60))",
        "S2": "group_rank(ts_backfill({X},60), industry)",
    },
    "axes": {},
    "settings_axes": {"decay": [0, 4]},
}


def _kept() -> list[dict]:
    kept, _ = filter_and_dedupe(expand(PLAN), max_complexity=8.0, max_same_op=2)
    return kept


def _shard(pool: list[dict], shard: str) -> list[dict]:
    """与 gen_matrix.main 中的轮转切片保持一致。"""
    idx_s, n_s = shard.split("/")
    idx, n = int(idx_s), int(n_s)
    return pool[idx - 1 :: n]


def test_shards_are_disjoint_and_cover_pool():
    pool = _kept()
    n = 3
    parts = [_shard(pool, f"{i + 1}/{n}") for i in range(n)]
    keys = [json.dumps([v["expression"], v["settings"]], sort_keys=True) for v in pool]
    seen: list[str] = []
    for part in parts:
        seen.extend(json.dumps([v["expression"], v["settings"]], sort_keys=True) for v in part)
    assert sorted(seen) == sorted(keys), "切片并集必须等于全池，且不能重叠"
    assert all(len(p) > 0 for p in parts)


def test_each_shard_covers_all_skeletons():
    pool = _kept()
    for shard in ("1/2", "2/2"):
        names = " ".join(v["name"] for v in _shard(pool, shard))
        for skel in PLAN["skeletons"]:
            assert skel in names, f"{shard} 片缺少骨架 {skel}（退化成连续切片了）"
