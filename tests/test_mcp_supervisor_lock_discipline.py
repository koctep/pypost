"""Lock-discipline probes for ``McpProcessSupervisor`` L1 ``_lock`` (PYPOST-1647 S1-S6).

A probe runs ``lock.acquire(timeout=0.5)`` on a helper thread (joined with ``join(2.0)``)
from inside a fake's blocking call or a callback, records whether it acquired, and releases.
Every probe must acquire: no kill escalation (FR-S1, FR-S5) and no restart-failure callback
or reader join (FR-S6) runs while the calling thread holds ``sup._lock``. Red at HEAD
``87f3c970``; green after Step 4. S6 (Step 4 fix loop) pins that one failing deferred reap
neither skips the other kills nor leaves state readers waiting.
Design: ``ai-tasks/PYPOST-1647/20-architecture.md``.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from typing import Any, Callable, Iterator

import pytest

from pypost.core.mcp_process_supervisor import (
    McpProcessSupervisor,
    _WorkerRecord,
    _WorkerSpawnSpec,
)
from pypost.models.settings import (
    McpHeartbeatPolicy,
    McpResourceLimitsPolicy,
    McpWorkerRestartPolicy,
)

pytestmark = pytest.mark.timeout(30)

LOGGER = "pypost.core.mcp_process_supervisor"
PID = 4242
FAULT_PID = 5252
PROBE_TIMEOUT_S = 0.5
JOIN_S = 2.0


class LockProbe:
    """Bounded acquire of ``lock`` from another thread; one ``(site, acquired)`` per call."""

    def __init__(self, lock: Any) -> None:
        self._lock = lock
        self.results: list[tuple[str, bool]] = []

    def __call__(self, site: str) -> None:
        got: list[bool] = []

        def run() -> None:
            ok = self._lock.acquire(timeout=PROBE_TIMEOUT_S)
            if ok:
                self._lock.release()
            got.append(ok)

        thread = threading.Thread(target=run, name=f"lock-probe-{site}", daemon=True)
        thread.start()
        thread.join(JOIN_S)
        self.results.append((site, got == [True]))

    @property
    def sites(self) -> list[str]:
        return [site for site, _ in self.results]

    def held_at(self) -> list[str]:
        """Sites where another thread could not take the lock (it was held)."""
        return [site for site, ok in self.results if not ok]


class FakeProcess:
    """Fake child process; escalation calls are journaled and probe ``sup._lock``."""

    def __init__(
        self, journal: list[tuple[Any, ...]], probe: LockProbe, iid: str, pid: int
    ) -> None:
        self._journal = journal
        self._probe = probe
        self._iid = iid
        self.pid = pid
        self.alive = True
        self.exitcode: int | None = None

    def is_alive(self) -> bool:
        return self.alive

    def terminate(self) -> None:
        self._journal.append((self._iid, "terminate"))
        self._probe(f"{self._iid}.terminate")  # on_terminate="ignore": stays alive

    def join(self, timeout: float | None = None) -> None:
        self._journal.append((self._iid, "join", timeout))
        self._probe(f"{self._iid}.join")

    def kill(self) -> None:
        self._journal.append((self._iid, "kill"))
        self._probe(f"{self._iid}.kill")
        self.alive = False
        self.exitcode = -9


class FakeConn:
    def send(self, msg: Any) -> None:
        pass

    def close(self) -> None:
        pass


class FakeReaderThread:
    """Alive fake IPC reader; ``_stop_reader`` joins it, the join probes ``sup._lock``."""

    def __init__(self, probe: LockProbe) -> None:
        self._probe = probe

    def is_alive(self) -> bool:
        return True

    def join(self, timeout: float | None = None) -> None:
        self._probe("reader.join")


class FailingSpawnProcess:
    def __init__(self, **_: Any) -> None:
        self.pid = None
        self.exitcode = None

    def start(self) -> None:
        raise OSError("spawn boom")

    def is_alive(self) -> bool:
        return False


class FakeCtx:
    """``multiprocessing`` context double whose ``Process.start`` raises (FR-S6 path)."""

    def Pipe(self, duplex: bool = True) -> tuple[FakeConn, FakeConn]:  # noqa: N802
        return FakeConn(), FakeConn()

    def Process(self, **kw: Any) -> FailingSpawnProcess:  # noqa: N802
        return FailingSpawnProcess(**kw)


class TickBudget(threading.Event):
    """``_monitor_stop`` double: ``wait`` returns ``False`` ``ticks`` times, then ``True``."""

    def __init__(self, ticks: int) -> None:
        super().__init__()
        self.remaining = ticks

    def wait(self, timeout: float | None = None) -> bool:
        if self.remaining <= 0:
            return True
        self.remaining -= 1
        return False


class Rss:
    """Scripted ``rss_sampler``: value or exception per pid."""

    def __init__(self) -> None:
        self.values: dict[int, deque[Any]] = {}

    def __call__(self, pid: int) -> float | None:
        queue = self.values.get(pid)
        if not queue:
            return None
        value = queue.popleft()
        if isinstance(value, BaseException):
            raise value
        return float(value)


class Harness:
    def __init__(self, sup: McpProcessSupervisor, rss: Rss) -> None:
        self.sup = sup
        self.rss = rss
        self.journal: list[tuple[Any, ...]] = []
        self.probe = LockProbe(sup._lock)

    def callback_probe(self, kind: str) -> Callable[..., None]:
        def callback(iid: str, *args: Any) -> None:
            self.journal.append((kind, iid, *args))
            self.probe(f"callback.{kind}")

        return callback

    def worker(self, iid: str, pid: int = PID, **fields: Any) -> _WorkerRecord:
        process = FakeProcess(self.journal, self.probe, iid, pid)
        fields.setdefault("state", "running")
        fields.setdefault("started_at", time.monotonic())
        record = _WorkerRecord(iid, process, FakeConn(), **fields)
        with self.sup._lock:
            self.sup._workers[iid] = record
        return record

    def tick(self) -> None:
        self.sup._monitor_stop = TickBudget(1)
        self.sup._monitor_loop()


@pytest.fixture
def make_harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., Harness]]:
    built: list[McpProcessSupervisor] = []

    def factory(
        *,
        hard_mb: float = 0.0,
        heartbeat: bool = False,
        max_retries: int = 3,
    ) -> Harness:
        rss = Rss()
        holder: list[Harness] = []
        sup = McpProcessSupervisor(
            on_unexpected_exit=lambda *a: holder[0].callback_probe("unexpected")(*a),
            on_worker_restarting=lambda *a: holder[0].callback_probe("restarting")(*a),
            restart_policy=McpWorkerRestartPolicy(
                enabled=True, max_retries=max_retries, initial_backoff_s=0.25
            ),
            resource_limits=McpResourceLimitsPolicy(
                hard_memory_limit_mb=hard_mb, memory_sample_interval_s=1.0
            ),
            heartbeat_policy=McpHeartbeatPolicy(
                enabled=heartbeat, interval_s=1.0, timeout_s=2.0
            ),
            rss_sampler=rss,
        )
        built.append(sup)
        sup._monitor_stop.set()
        sup._monitor_thread.join(JOIN_S)
        assert not sup._monitor_thread.is_alive()
        monkeypatch.setattr(sup, "_attempt_restart", lambda record: None)
        holder.append(Harness(sup, rss))
        return holder[0]

    yield factory

    for sup in built:
        sup._monitor_stop.set()
        sup._monitor_thread.join(JOIN_S)


ESCALATION = [
    ("w1", "terminate"),
    ("w1", "join", 0.2),
    ("w1", "kill"),
    ("w1", "join", 0.2),
]
ESCALATION_SITES = ["w1.terminate", "w1.join", "w1.kill", "w1.join"]


def test_s1_hard_memory_kill_runs_after_lock_release(
    make_harness: Callable[..., Harness],
) -> None:
    """S1 (FR-S1): OOM escalation ``terminate`` / ``join`` / ``kill`` with L1 free."""
    h = make_harness(hard_mb=200.0)
    h.rss.values[PID] = deque([250.0])
    rec = h.worker("w1")

    h.tick()

    assert h.probe.sites[:4] == ESCALATION_SITES
    assert h.probe.held_at() == [], "kill escalation ran while sup._lock was held"
    assert h.journal == [*ESCALATION, ("unexpected", "w1", -9)]
    assert rec.state == "failed"
    assert rec.last_error == "memory_limit_exceeded"


def test_s2_heartbeat_timeout_kill_runs_after_lock_release(
    make_harness: Callable[..., Harness],
) -> None:
    """S2 (FR-S1, FR-S3): heartbeat-timeout escalation with L1 free; exitcode after kill."""
    h = make_harness(heartbeat=True)
    t = time.monotonic()
    rec = h.worker(
        "w1",
        pending_heartbeat_nonce="n0",
        pending_heartbeat_sent_at=t - 10.0,
        last_heartbeat_sent_at=t - 10.0,
    )

    h.tick()

    assert h.probe.sites[:4] == ESCALATION_SITES
    assert h.probe.held_at() == [], "kill escalation ran while sup._lock was held"
    assert h.journal == [*ESCALATION, ("restarting", "w1", 1, 0.25, -9)]
    assert rec.state == "starting"
    assert rec.restarting is True


def test_s3_decided_kill_survives_a_later_tick_exception(
    make_harness: Callable[..., Harness],
) -> None:
    """S3 (FR-S5): ``w1`` condemned, then ``w2``'s sampler raises; ``w1`` is still killed."""
    h = make_harness(hard_mb=200.0)
    h.rss.values[PID] = deque([250.0])
    h.rss.values[FAULT_PID] = deque([RuntimeError("sampler boom")])
    h.worker("w1")
    h.worker("w2", pid=FAULT_PID)

    with pytest.raises(RuntimeError, match="sampler boom"):
        h.tick()

    assert ("w1", "terminate") in h.journal
    assert h.probe.results[0] == ("w1.terminate", True), (
        "w1 terminate ran while sup._lock was held"
    )
    assert ("w1", "kill") in h.journal
    assert [i for i in h.journal if i[0] in ("unexpected", "restarting")] == []
    assert h.sup._lock.acquire(timeout=PROBE_TIMEOUT_S)
    h.sup._lock.release()


def _restart_record(h: Harness, retry_count: int) -> _WorkerRecord:
    spec = _WorkerSpawnSpec(
        host="127.0.0.1",
        port=18080,
        tools=[],
        variables={},
        hidden_keys=set(),
        overridable_keys=set(),
    )
    rec = h.worker("w1", state="starting", restarting=True, retry_count=retry_count, spec=spec)
    rec.reader_thread = FakeReaderThread(h.probe)  # type: ignore[assignment]
    h.sup._ctx = FakeCtx()  # type: ignore[assignment]
    h.sup._monitor_stop = threading.Event()  # monitor stopped; restart path must see "unset"
    return rec


@pytest.mark.parametrize(
    ("retry_count", "callback"),
    [(0, ("restarting", "w1", 1, 0.25, None)), (3, ("unexpected", "w1", None))],
    ids=["scheduled", "exhausted"],
)
def test_s4_restart_start_failure_runs_reader_stop_and_callbacks_after_release(
    make_harness: Callable[..., Harness],
    caplog: pytest.LogCaptureFixture,
    retry_count: int,
    callback: tuple[Any, ...],
) -> None:
    """S4 (FR-S6): ``Process.start`` raises in ``_attempt_restart``; no callback under L1."""
    h = make_harness()
    rec = _restart_record(h, retry_count)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        McpProcessSupervisor._attempt_restart(h.sup, rec)

    assert any(
        r.getMessage()
        == "mcp_worker_restart_process_start_failed instance_id=w1 error=spawn boom"
        for r in caplog.records
    )
    assert h.journal == [callback]
    assert h.probe.sites == ["reader.join", f"callback.{callback[0]}"]
    assert h.probe.held_at() == [], "restart-failure handling ran while sup._lock was held"
    assert rec.reader_thread is None


def test_s5_restart_failure_callback_cannot_deadlock_with_registry_lock(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """S5 (FR-S6): ABBA repro. Callback needs ``l2``; ``l2`` holder needs L1.

    The holder waits 0.5 s for L1 and the callback 1.0 s for ``l2``, so at HEAD the holder
    always gives up first (releasing ``l2``): ``holder_l1`` is the deterministic red.
    """
    h = make_harness()
    rec = _restart_record(h, 0)
    l2 = threading.RLock()
    l2_held, entered, done = threading.Event(), threading.Event(), threading.Event()
    results: dict[str, bool] = {}

    def callback(iid: str, *args: Any) -> None:
        entered.set()
        got = l2.acquire(timeout=1.0)
        if got:
            l2.release()
        results["callback_l2"] = got

    def holder() -> None:
        with l2:
            l2_held.set()
            if entered.wait(JOIN_S):
                got = h.sup._lock.acquire(timeout=PROBE_TIMEOUT_S)
                if got:
                    h.sup._lock.release()
                results["holder_l1"] = got
        done.set()

    h.sup._on_worker_restarting = callback
    helper = threading.Thread(target=holder, name="l2-holder", daemon=True)
    helper.start()
    restart: threading.Thread | None = None
    try:
        assert l2_held.wait(JOIN_S)
        restart = threading.Thread(
            target=McpProcessSupervisor._attempt_restart,
            args=(h.sup, rec),
            name="mcp-restart-w1",
            daemon=True,
        )
        with caplog.at_level(logging.ERROR, logger=LOGGER):
            restart.start()
            restart.join(5.0)
        assert not restart.is_alive(), "restart thread did not finish"
        assert entered.is_set()
        assert results.get("holder_l1") is True, (
            "l2 holder could not take sup._lock: callback runs under L1 (ABBA)"
        )
        assert results.get("callback_l2") is True
    finally:
        entered.set()
        helper.join(5.0)
        if restart is not None:
            restart.join(5.0)
    assert done.is_set()
    assert "mcp_worker_restart_process_start_failed" in caplog.text


# ------------------------------------------------------- S6: fault in one deferred reap


class ExitcodeFaultProcess(FakeProcess):
    """Fake process whose ``exitcode`` read raises once it is dead (a fault after the kill)."""

    @property  # type: ignore[override]
    def exitcode(self) -> int | None:
        if not self.alive:
            raise RuntimeError("exitcode boom")
        return None

    @exitcode.setter
    def exitcode(self, value: int | None) -> None:
        pass


def test_s6_fault_in_one_reap_still_kills_the_rest_and_releases_readers(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """S6 (FR-S5, PYPOST-1647 Step 4 fix loop): ``w1``'s reap raises after its kill.

    ``w2``, queued after it in the same tick, is still killed; the fault is logged and
    contained; no ``reaped`` event stays cleared, so supervisor readers return in bounded time.
    """
    h = make_harness(hard_mb=200.0)
    h.rss.values[PID] = deque([250.0])
    h.rss.values[FAULT_PID] = deque([250.0])
    w1 = h.worker("w1", PID)
    w1.process = ExitcodeFaultProcess(h.journal, h.probe, "w1", PID)
    w2 = h.worker("w2", FAULT_PID)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        h.tick()

    assert ("w2", "kill") in h.journal, "a fault in w1's reap lost the kill of w2"
    assert ("unexpected", "w2", -9) in h.journal
    assert any(
        r.levelno == logging.ERROR
        and r.getMessage() == f"mcp_worker_condemned_reap_error pid={PID}"
        for r in caplog.records
    )
    assert w1.reaped.is_set() and w2.reaped.is_set()
    seen: dict[str, Any] = {}

    def read() -> None:
        seen["w1"] = h.sup.state("w1")
        seen["w2"] = h.sup.is_alive("w2")

    reader = threading.Thread(target=read, name="reaped-reader", daemon=True)
    reader.start()
    reader.join(1.0)
    assert not reader.is_alive(), "a supervisor reader is still waiting for a reap"
    assert seen == {"w1": "failed", "w2": False}
