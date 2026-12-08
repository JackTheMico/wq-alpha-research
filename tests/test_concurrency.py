"""并发与吞吐相关的单测（零网络、零额度）。

覆盖三处最容易写错、且写错就会「悄悄变慢 8 倍」的地方：
1. `wait_many` 的代表性轮询（请求量必须是 O(轮数 + 批内条数)，不能是 O(轮数 × 条数)）；
2. `run_many` 的并发批次（必须真的并行，且返回顺序与入参一致）；
3. `fetch_alphas` 的并发拉取与失败隔离。
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from wq_api import BrainSession, SimulationResult, build_payload  # noqa: E402


def _result(sid: str, done: bool) -> SimulationResult:
    return SimulationResult(
        simulation_id=sid,
        status="COMPLETE" if done else "SIMULATING",
        alpha_id=f"A{sid}" if done else None,
        progress=1.0 if done else 0.2,
    )


# ---------------------------------------------------------------- wait_many
class TestWaitMany:
    def test_representative_polling_cuts_requests(self):
        """10 个 child 同时起跑、同时终态：全量轮询要 ~10×轮数，代表性轮询应 ≈ 轮数+9。

        关键是「子仿真按**墙钟**推进，与有没有人去 GET 无关」——所以用时间模拟完成度，
        而不是「被问了几次才算完」（后者会造出一个不存在的串行世界）。
        """
        brain = BrainSession(username="u", password="p")
        calls: list[str] = []
        lock = threading.Lock()
        t0 = time.monotonic()

        def fake_poll_once(sid, *, verbose=False):
            with lock:
                calls.append(sid)
            time.sleep(0.01)  # 每次 GET 的往返成本
            done = (time.monotonic() - t0) > 0.06  # 全部 child 一起到终态
            return _result(sid, done=done), done, 0.005

        brain._poll_once = fake_poll_once  # type: ignore[method-assign]
        ids = [f"s{i}" for i in range(10)]

        out = brain.wait_many(ids)

        assert set(out) == set(ids), "每个 child 都必须有结果"
        assert all(out[i].alpha_id == f"A{i}" for i in ids)
        # 全量轮询 ≈ 6 轮 × 10 = 60 次；代表性轮询 ≈ 6 次（代表条）+ 9 次（扇出）
        assert len(calls) < 25, f"请求数过高：{len(calls)}"
        assert calls[0] == "s0", "第一轮应只盯代表条"
        assert calls.count("s0") >= 3, "代表条应被反复轮询而非每轮换人"

    def test_single_id_delegates_to_wait(self):
        brain = BrainSession(username="u", password="p")
        seen: list[str] = []

        def fake_wait(sim_id, *, verbose=False):
            seen.append(sim_id)
            return _result(sim_id, True)

        brain.wait = fake_wait  # type: ignore[method-assign]
        out = brain.wait_many(["only"])
        assert seen == ["only"] and out["only"].alpha_id == "Aonly"

    def test_empty_returns_empty(self):
        brain = BrainSession(username="u", password="p")
        assert brain.wait_many([]) == {}


# ---------------------------------------------------------------- run_many
class TestRunManyConcurrency:
    def _payloads(self, n: int) -> list[dict]:
        return [build_payload(f"rank(close)", decay=i) for i in range(n)]

    def test_batches_run_in_parallel(self):
        brain = BrainSession(username="u", password="p")
        brain.permissions = ["MULTI_SIMULATION"]
        active = {"now": 0, "max": 0}
        lock = threading.Lock()

        def fake_chunk(chunk, *, verbose=False):
            with lock:
                active["now"] += 1
                active["max"] = max(active["max"], active["now"])
            time.sleep(0.15)
            with lock:
                active["now"] -= 1
            return [
                SimulationResult("s", "COMPLETE", alpha_id=f"a{i}", payload=p)
                for i, p in enumerate(chunk)
            ]

        brain._run_chunk = fake_chunk  # type: ignore[method-assign]
        payloads = self._payloads(40)  # 4 批 × 10

        t0 = time.time()
        results = brain.run_many(payloads, batch_size=10, concurrency=4)
        elapsed = time.time() - t0

        assert active["max"] >= 3, f"批次没有并行，最大在飞={active['max']}"
        assert elapsed < 0.15 * 4 * 0.75, f"串行耗时 {elapsed:.2f}s，说明没并发"
        assert len(results) == 40
        # 顺序必须与入参一致（decay 是入参顺序的指纹）
        assert [r.payload["settings"]["decay"] for r in results] == list(range(40))

    def test_concurrency_one_is_serial(self):
        brain = BrainSession(username="u", password="p")
        brain.permissions = ["MULTI_SIMULATION"]
        active = {"now": 0, "max": 0}
        lock = threading.Lock()

        def fake_chunk(chunk, *, verbose=False):
            with lock:
                active["now"] += 1
                active["max"] = max(active["max"], active["now"])
            time.sleep(0.05)
            with lock:
                active["now"] -= 1
            return [SimulationResult("s", "COMPLETE", alpha_id="a", payload=p) for p in chunk]

        brain._run_chunk = fake_chunk  # type: ignore[method-assign]
        brain.run_many(self._payloads(20), batch_size=10, concurrency=1)
        assert active["max"] == 1, "concurrency=1 必须是纯串行（排障模式）"

    def test_failing_chunk_does_not_kill_the_round(self):
        brain = BrainSession(username="u", password="p")
        brain.permissions = ["MULTI_SIMULATION"]
        done = {"n": 0}
        lock = threading.Lock()

        def fake_chunk(chunk, *, verbose=False):
            with lock:
                done["n"] += 1
                first = done["n"] == 1
            if first:
                raise RuntimeError("boom")
            return [SimulationResult("s", "COMPLETE", alpha_id="ok", payload=p) for p in chunk]

        brain._run_chunk = fake_chunk  # type: ignore[method-assign]
        results = brain.run_many(self._payloads(20), batch_size=10, concurrency=2)

        assert len(results) == 20
        statuses = [r.status for r in results]
        assert statuses.count("ERROR") == 10, "失败批要逐条标 ERROR 而不是整轮报错"
        assert statuses.count("COMPLETE") == 10


# ---------------------------------------------------------------- fetch_alphas
class TestFetchAlphas:
    def test_parallel_and_error_isolated(self):
        brain = BrainSession(username="u", password="p")
        active = {"now": 0, "max": 0}
        lock = threading.Lock()

        def fake_alpha(aid):
            with lock:
                active["now"] += 1
                active["max"] = max(active["max"], active["now"])
            time.sleep(0.05)
            with lock:
                active["now"] -= 1
            if aid == "bad":
                raise RuntimeError("404")
            return {"id": aid, "is": {"sharpe": 1.0}}

        brain.alpha = fake_alpha  # type: ignore[method-assign]
        out = brain.fetch_alphas(["a", "b", "bad", "c"], concurrency=4)

        assert active["max"] >= 3, "指标拉取必须并发"
        assert out["a"]["is"]["sharpe"] == 1.0
        assert "_error" in out["bad"], "单条失败要就地标记，不能中断整批"
        assert len(out) == 4


# ---------------------------------------------------------------- 取消重跑
class TestCancelledRetry:
    def test_cancelled_children_are_rerun_once(self):
        """平台 CANCELLED 的子仿真额度已扣但没产出 —— 必须单独重跑，否则每轮白烧 16%。"""
        brain = BrainSession(username="u", password="p")
        brain.permissions = ["MULTI_SIMULATION"]  # 未拉权限时默认空，会走单条分支
        chunk = [build_payload(f"rank(close + {i})") for i in range(4)]
        rerun: list[dict] = []

        def fake_simulate_multi(payloads):
            return "parent"

        def fake_wait(sid, *, verbose=False):
            return SimulationResult("parent", "COMPLETE", children=["c0", "c1", "c2", "c3"])

        # c1 被平台取消，其余正常
        def fake_wait_many(ids, *, verbose=False):
            out = {}
            for i, sid in enumerate(ids):
                out[sid] = (
                    SimulationResult(sid, "CANCELLED")
                    if i == 1
                    else SimulationResult(sid, "COMPLETE", alpha_id=f"A{i}")
                )
            return out

        def fake_run(payload, *, verbose=False):
            rerun.append(payload)
            return SimulationResult("s", "COMPLETE", alpha_id="ARETRY", payload=payload)

        brain.simulate_multi = fake_simulate_multi  # type: ignore[method-assign]
        brain.wait = fake_wait                      # type: ignore[method-assign]
        brain.wait_many = fake_wait_many            # type: ignore[method-assign]
        brain.run = fake_run                        # type: ignore[method-assign]

        out = brain._run_chunk(chunk)

        assert len(rerun) == 1, f"只该重跑被取消的那 1 条，实际 {len(rerun)}"
        assert out[1].alpha_id == "ARETRY", "被取消的那条要拿到重跑结果"
        assert [r.alpha_id for r in out if r.alpha_id] == ["A0", "ARETRY", "A2", "A3"]
