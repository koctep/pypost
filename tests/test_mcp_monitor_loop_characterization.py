"""Characterization suite for ``McpProcessSupervisor._monitor_loop`` (PYPOST-1723).

Pins every monitor transition at the observable level (record state, callbacks, kill calls
and their order, IPC sends, exact log lines) so PYPOST-1647 / PYPOST-1724 can refactor the
loop safely. Design: ``ai-tasks/PYPOST-1723/20-architecture.md`` (cases CH-01..CH-44).

Seams (NFR-2): constructor arguments, ``_workers`` / ``_lock`` / ``_WorkerRecord``,
``_monitor_stop`` (replaced by :class:`TickBudget` to run N ticks synchronously),
``_monitor_thread`` and ``_attempt_restart`` (instance attribute recorder). No clock patch:
timestamps are relative to ``time.monotonic()`` and the probe worker reads each tick's
``now`` from ``last_rss_sample_at`` (NFR-3).
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field, fields
from typing import Any, Callable, Iterator

import pytest

from pypost.core.mcp_process_supervisor import McpProcessSupervisor, _WorkerRecord
from pypost.models.settings import (
    McpHeartbeatPolicy,
    McpResourceLimitsPolicy,
    McpWorkerRestartPolicy,
)

pytestmark = pytest.mark.timeout(30)

LOGGER = "pypost.core.mcp_process_supervisor"
WAIT_S = 5.0
JOIN_S = 2.0
PID = 4242
PROBE_PID = 1
FAULT_PID = 5252

KNOWN_DEFECT_FR14 = (
    "Known defect (FR-14), pinned as-is: an exception raised inside a tick ends the monitor "
    "thread. Tracked by PYPOST-1735; its fix flips this test."
)


# --------------------------------------------------------------------------- fakes


class Journal:
    """Thread-safe event list shared by every fake and recorder (cross-collaborator order)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: list[tuple[Any, ...]] = []

    def add(self, *item: Any) -> None:
        with self._lock:
            self._items.append(tuple(item))

    @property
    def items(self) -> list[tuple[Any, ...]]:
        with self._lock:
            return list(self._items)

    def callbacks(self) -> list[tuple[Any, ...]]:
        return [i for i in self.items if i[0] in ("cb_unexpected", "cb_restarting")]


class FakeProcess:
    """Fake ``multiprocessing.Process``; ``terminate`` / ``join`` / ``kill`` are journaled."""

    def __init__(
        self,
        journal: Journal,
        iid: str,
        *,
        pid: int | None = PID,
        alive: bool = True,
        exitcode: int | None = None,
        on_terminate: str = "die",
        raise_on: dict[str, BaseException] | None = None,
    ) -> None:
        self._journal = journal
        self._iid = iid
        self._pid = pid
        self.alive = alive
        self.exitcode = exitcode
        self.on_terminate = on_terminate
        self.raise_on = dict(raise_on or {})

    @property
    def pid(self) -> int | None:
        if "pid" in self.raise_on:
            raise self.raise_on["pid"]
        return self._pid

    def is_alive(self) -> bool:
        if "is_alive" in self.raise_on:
            raise self.raise_on["is_alive"]
        return self.alive

    def terminate(self) -> None:
        self._journal.add(self._iid, "terminate")
        if self.on_terminate == "raise":
            raise OSError("terminate failed")
        if self.on_terminate == "die":
            self.alive = False
            self.exitcode = -15

    def join(self, timeout: float | None = None) -> None:
        self._journal.add(self._iid, "join", timeout)

    def kill(self) -> None:
        self._journal.add(self._iid, "kill")
        self.alive = False
        self.exitcode = -9


class FakeConn:
    """Fake parent end of the IPC pipe."""

    def __init__(
        self,
        journal: Journal,
        iid: str,
        *,
        send_error: BaseException | None = None,
        close_error: BaseException | None = None,
    ) -> None:
        self._journal = journal
        self._iid = iid
        self.send_error = send_error
        self.close_error = close_error
        self.sent: list[dict[str, Any]] = []

    def send(self, msg: dict[str, Any]) -> None:
        self.sent.append(msg)
        if self.send_error is not None:
            raise self.send_error

    def close(self) -> None:
        self._journal.add(self._iid, "close")
        if self.close_error is not None:
            raise self.close_error


class FakeReaderThread:
    """Fake IPC reader thread; ``join`` is journaled."""

    def __init__(self, journal: Journal, iid: str, *, alive: bool = True) -> None:
        self._journal = journal
        self._iid = iid
        self.alive = alive

    def is_alive(self) -> bool:
        return self.alive

    def join(self, timeout: float | None = None) -> None:
        self._journal.add(self._iid, "reader_join", timeout)


RssValue = Any  # float | None | BaseException | Callable[[], float | None]


class RssScript:
    """Scripted ``rss_sampler``: per-pid queue, then per-pid handler, default ``None``."""

    def __init__(self) -> None:
        self.calls: list[int] = []
        self.queues: dict[int, deque[RssValue]] = {}
        self.handlers: dict[int, Callable[[], float | None]] = {}

    def script(self, pid: int, *values: RssValue) -> None:
        self.queues.setdefault(pid, deque()).extend(values)

    def __call__(self, pid: int) -> float | None:
        self.calls.append(pid)
        queue = self.queues.get(pid)
        if queue:
            value = queue.popleft()
        elif pid in self.handlers:
            value = self.handlers[pid]
        else:
            return None
        if isinstance(value, BaseException):
            raise value
        if callable(value):
            return value()
        return value


class RestartRecorder:
    """Replaces ``sup._attempt_restart``; records the record, thread name and daemon flag."""

    def __init__(self, journal: Journal) -> None:
        self._journal = journal
        self.records: list[_WorkerRecord] = []
        self.threads: list[threading.Thread] = []
        self.event = threading.Event()

    def __call__(self, record: _WorkerRecord) -> None:
        self._journal.add(record.instance_id, "attempt_restart")
        self.records.append(record)
        self.threads.append(threading.current_thread())
        self.event.set()


class Callbacks:
    """``on_unexpected_exit`` / ``on_worker_restarting`` recorders with per-id events."""

    def __init__(self, journal: Journal) -> None:
        self._journal = journal
        self.raise_for: set[str] = set()
        self._events: dict[tuple[str, str], threading.Event] = {}
        self._events_lock = threading.Lock()

    def event(self, kind: str, iid: str) -> threading.Event:
        with self._events_lock:
            return self._events.setdefault((kind, iid), threading.Event())

    def on_unexpected(self, iid: str, exitcode: int | None) -> None:
        self._journal.add("cb_unexpected", iid, exitcode)
        self.event("unexpected", iid).set()
        if iid in self.raise_for:
            raise RuntimeError(f"unexpected callback boom {iid}")

    def on_restarting(
        self, iid: str, attempt: int, delay_s: float, exitcode: int | None
    ) -> None:
        self._journal.add("cb_restarting", iid, attempt, delay_s, exitcode)
        self.event("restarting", iid).set()
        if iid in self.raise_for:
            raise RuntimeError(f"restarting callback boom {iid}")


class TickBudget(threading.Event):
    """``_monitor_stop`` replacement: ``wait`` returns ``False`` n times, then ``True``."""

    def __init__(self, ticks: int) -> None:
        super().__init__()
        assert 0 <= ticks <= 20
        self.remaining = ticks
        self.timeouts: list[float | None] = []

    def wait(self, timeout: float | None = None) -> bool:
        self.timeouts.append(timeout)
        if self.is_set() or self.remaining <= 0:
            return True
        self.remaining -= 1
        return False


# --------------------------------------------------------------------------- harness


@dataclass
class Harness:
    sup: McpProcessSupervisor
    journal: Journal
    rss: RssScript
    restarts: RestartRecorder
    cb: Callbacks
    monitor_thread: threading.Thread
    budgets: list[TickBudget] = field(default_factory=list)


def restart_policy(**kw: Any) -> McpWorkerRestartPolicy:
    base: dict[str, Any] = dict(
        enabled=True,
        max_retries=3,
        initial_backoff_s=0.25,
        backoff_multiplier=2.0,
        max_backoff_s=8.0,
        healthy_reset_window_s=30.0,
    )
    base.update(kw)
    return McpWorkerRestartPolicy(**base)


def limits(**kw: Any) -> McpResourceLimitsPolicy:
    base: dict[str, Any] = dict(
        soft_memory_limit_mb=0.0, hard_memory_limit_mb=0.0, memory_sample_interval_s=1.0
    )
    base.update(kw)
    return McpResourceLimitsPolicy(**base)


def heartbeat(enabled: bool = True) -> McpHeartbeatPolicy:
    return McpHeartbeatPolicy(enabled=enabled, interval_s=1.0, timeout_s=2.0)


@pytest.fixture
def make_harness(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> Iterator[Callable[..., Harness]]:
    """Build a supervisor; ``threaded=False`` stops the real monitor thread (sync mode)."""
    caplog.set_level(logging.INFO, logger=LOGGER)
    built: list[Harness] = []

    def factory(
        *,
        threaded: bool = False,
        callbacks: bool = True,
        restart: McpWorkerRestartPolicy | None = None,
        resource: McpResourceLimitsPolicy | None = None,
        hb: McpHeartbeatPolicy | None = None,
    ) -> Harness:
        journal = Journal()
        rss = RssScript()
        cb = Callbacks(journal)
        sup = McpProcessSupervisor(
            on_unexpected_exit=cb.on_unexpected if callbacks else None,
            on_worker_restarting=cb.on_restarting if callbacks else None,
            restart_policy=restart if restart is not None else restart_policy(),
            resource_limits=resource if resource is not None else limits(),
            heartbeat_policy=hb if hb is not None else heartbeat(enabled=False),
            rss_sampler=rss,
        )
        restarts = RestartRecorder(journal)
        monkeypatch.setattr(sup, "_attempt_restart", restarts)
        h = Harness(sup, journal, rss, restarts, cb, sup._monitor_thread)
        built.append(h)
        if not threaded:
            sup._monitor_stop.set()
            h.monitor_thread.join(timeout=JOIN_S)
            assert not h.monitor_thread.is_alive()
        return h

    yield factory

    for h in built:
        h.sup._monitor_stop.set()
        h.monitor_thread.join(timeout=JOIN_S)
        join_restart_threads(h)


def join_restart_threads(h: Harness) -> None:
    for t in threading.enumerate():
        if t.name.startswith("mcp-restart-"):
            t.join(timeout=JOIN_S)
    for t in h.restarts.threads:
        t.join(timeout=JOIN_S)


def run_ticks(h: Harness, n: int) -> TickBudget:
    budget = TickBudget(n)
    h.budgets.append(budget)
    h.sup._monitor_stop = budget
    h.sup._monitor_loop()
    return budget


def add_worker(
    h: Harness,
    iid: str,
    *,
    pid: int | None = PID,
    alive: bool = True,
    exitcode: int | None = None,
    on_terminate: str = "die",
    raise_on: dict[str, BaseException] | None = None,
    send_error: BaseException | None = None,
    close_error: BaseException | None = None,
    reader: bool | None = None,
    no_process: bool = False,
    insert: bool = True,
    **record_fields: Any,
) -> _WorkerRecord:
    """Build a ``_WorkerRecord`` with fakes; insert it under ``sup._lock`` unless told not to."""
    process: Any = None
    if not no_process:
        process = FakeProcess(
            h.journal,
            iid,
            pid=pid,
            alive=alive,
            exitcode=exitcode,
            on_terminate=on_terminate,
            raise_on=raise_on,
        )
    conn: Any = FakeConn(h.journal, iid, send_error=send_error, close_error=close_error)
    rec = _WorkerRecord(iid, process, conn, **record_fields)
    if reader is not None:
        fake_reader: Any = FakeReaderThread(h.journal, iid, alive=reader)
        rec.reader_thread = fake_reader
    if insert:
        with h.sup._lock:
            h.sup._workers[iid] = rec
    return rec


def running(h: Harness, iid: str = "w1", **kw: Any) -> _WorkerRecord:
    kw.setdefault("state", "running")
    kw.setdefault("started_at", time.monotonic())
    return add_worker(h, iid, **kw)


def crashed(h: Harness, iid: str = "w1", exitcode: int | None = 1, **kw: Any) -> _WorkerRecord:
    return running(h, iid, alive=False, exitcode=exitcode, **kw)


def due_restart(h: Harness, iid: str, **kw: Any) -> _WorkerRecord:
    kw.setdefault("state", "starting")
    return add_worker(
        h, iid, restarting=True, next_retry_deadline=time.monotonic() - 1.0, **kw
    )


class NowProbe:
    """Probe worker ``a-probe`` (inserted first): exposes each tick's ``now`` to a hook."""

    def __init__(
        self,
        h: Harness,
        hook: Callable[[float], None] | None = None,
        hook_tick: int = 1,
    ) -> None:
        self.nows: list[float] = []
        self._hook = hook
        self._hook_tick = hook_tick
        self.rec = running(h, "a-probe", pid=PROBE_PID)
        h.rss.handlers[PROBE_PID] = self._sample

    def _sample(self) -> None:
        now = self.rec.last_rss_sample_at
        self.nows.append(now)
        self.rec.last_rss_sample_at = 0.0  # re-arm: sample again next tick
        if self._hook is not None and len(self.nows) == self._hook_tick:
            self._hook(now)
        return None


def exact(now: float, width: float) -> float:
    """``now - width`` with the exactness guard the boundary cases rely on."""
    value = now - width
    assert now - value == width
    return value


def lines(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [(r.levelname, r.getMessage()) for r in caplog.records if r.name == LOGGER]


def records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == LOGGER]


def lock_acquirable(lock: Any) -> bool:
    result: list[bool] = []

    def probe() -> None:
        got = lock.acquire(timeout=1.0)
        result.append(got)
        if got:
            lock.release()

    t = threading.Thread(target=probe, name="lock-probe", daemon=True)
    t.start()
    t.join(timeout=JOIN_S)
    return result == [True]


def snapshot(rec: _WorkerRecord, skip: tuple[str, ...] = ()) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for f in fields(rec):
        if f.name in skip:
            continue
        value = getattr(rec, f.name)
        out[f.name] = value.is_set() if isinstance(value, threading.Event) else value
    return out


def restart_line(iid: str, attempt: int, delay: str, exitcode: Any, hb: bool = False) -> str:
    text = (
        f"mcp_worker_restart_scheduled instance_id={iid} attempt={attempt} max_retries=3 "
        f"delay_s={delay} exitcode={exitcode}"
    )
    return text + (" reason=heartbeat_timeout" if hb else "")


def exhausted_line(iid: str, attempts: int, exitcode: Any, max_retries: int = 3) -> str:
    return (
        f"mcp_worker_restart_exhausted instance_id={iid} attempts={attempts} "
        f"max_retries={max_retries} exitcode={exitcode}"
    )


def unexpected_line(iid: str, exitcode: Any, prior: str, pid: Any = PID) -> str:
    return (
        f"mcp_worker_unexpected_exit instance_id={iid} pid={pid} exitcode={exitcode} "
        f"prior_state={prior}"
    )


# --------------------------------------------------------------------------- FR-1 loop


@pytest.mark.timeout(10)
def test_thread_identity_and_stop(make_harness: Callable[..., Harness]) -> None:
    """CH-01."""
    h = make_harness(threaded=True)
    t = h.monitor_thread
    assert t.name == "mcp-process-supervisor"
    assert t.daemon is True
    assert t.is_alive()
    h.sup._monitor_stop.set()
    t.join(timeout=JOIN_S)
    assert not t.is_alive()


def test_tick_waits_50ms_and_stop_ends_after_current_tick(
    make_harness: Callable[..., Harness],
) -> None:
    """CH-02."""
    h = make_harness()
    probe = NowProbe(h)
    budget = run_ticks(h, 3)
    assert budget.timeouts == [0.05] * 4
    assert len(probe.nows) == 3
    assert probe.nows[0] < probe.nows[1] < probe.nows[2]

    h2 = make_harness()
    budget2 = TickBudget(5)
    probe2 = NowProbe(h2, hook=lambda _now: budget2.set())
    h2.sup._monitor_stop = budget2
    h2.sup._monitor_loop()
    assert len(probe2.nows) == 1
    assert budget2.timeouts == [0.05, 0.05]


def test_empty_table_has_no_effect(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-03."""
    h = make_harness()
    run_ticks(h, 3)
    assert h.journal.items == []
    assert h.restarts.records == []
    assert h.rss.calls == []
    assert lines(caplog) == []


# --------------------------------------------------------------------------- FR-2 reset


def test_counter_reset_after_healthy_window(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-04."""
    h = make_harness()
    rec = running(h, started_at=time.monotonic() - 100.0, retry_count=2)
    run_ticks(h, 1)
    assert rec.retry_count == 0
    assert rec.state == "running"
    assert rec.next_retry_deadline is None
    assert rec.restarting is False
    got = lines(caplog)
    assert len(got) == 1
    assert got[0][0] == "INFO"
    assert re.fullmatch(
        r"mcp_worker_restart_counter_reset instance_id=w1 pid=4242 "
        r"uptime_s=\d+\.\d{2} previous_retry_count=2",
        got[0][1],
    )
    assert h.journal.items == []


@pytest.mark.parametrize(
    "case",
    ["retry_zero", "uptime_below_window", "state_starting", "started_at_none"],
)
def test_counter_reset_not_applied(
    case: str, make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-05."""
    h = make_harness()
    old = time.monotonic() - 100.0
    kw: dict[str, Any] = {
        "retry_zero": dict(started_at=old, retry_count=0),
        "uptime_below_window": dict(started_at=time.monotonic() - 1.0, retry_count=2),
        "state_starting": dict(state="starting", started_at=old, retry_count=2),
        "started_at_none": dict(started_at=None, retry_count=2),
    }[case]
    expected_retry = kw["retry_count"]
    rec = running(h, **kw)
    run_ticks(h, 1)
    assert rec.retry_count == expected_retry
    assert lines(caplog) == []


def test_counter_reset_logs_pid_none_without_process(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-06."""
    h = make_harness()
    rec = running(h, no_process=True, started_at=time.monotonic() - 100.0, retry_count=1)
    run_ticks(h, 1)
    assert rec.retry_count == 0
    got = lines(caplog)
    assert len(got) == 1
    assert re.fullmatch(
        r"mcp_worker_restart_counter_reset instance_id=w1 pid=None "
        r"uptime_s=\d+\.\d{2} previous_retry_count=1",
        got[0][1],
    )


def test_counter_reset_window_boundary_is_inclusive(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-07 (also FR-12 insertion order: the probe runs before ``w1``)."""
    h = make_harness()
    holder: dict[str, _WorkerRecord] = {}

    def hook(now: float) -> None:
        holder["w1"].started_at = exact(now, 30.0)

    NowProbe(h, hook=hook)
    holder["w1"] = running(h, started_at=time.monotonic(), retry_count=1)
    run_ticks(h, 1)
    assert holder["w1"].retry_count == 0
    assert lines(caplog) == [
        (
            "INFO",
            "mcp_worker_restart_counter_reset instance_id=w1 pid=4242 uptime_s=30.00 "
            "previous_retry_count=1",
        )
    ]


# --------------------------------------------------------------------------- FR-3 due restart


def test_due_restart_launches_once(make_harness: Callable[..., Harness]) -> None:
    """CH-08."""
    h = make_harness()
    rec = due_restart(h, "w1")
    run_ticks(h, 3)
    assert rec.next_retry_deadline is None
    assert h.restarts.event.wait(timeout=WAIT_S)
    join_restart_threads(h)
    assert h.restarts.records == [rec]
    assert h.restarts.records[0] is rec
    thread = h.restarts.threads[0]
    assert thread.name == "mcp-restart-w1"
    assert thread.daemon is True
    assert h.journal.items == [("w1", "attempt_restart")]


def test_cancelled_restart_keeps_deadline(make_harness: Callable[..., Harness]) -> None:
    """CH-09."""
    h = make_harness()
    rec = due_restart(h, "w1")
    rec.cancel_event.set()
    deadline = rec.next_retry_deadline
    run_ticks(h, 3)
    join_restart_threads(h)
    assert rec.next_retry_deadline == deadline
    assert h.restarts.records == []
    assert h.journal.items == []


def test_restart_deadline_boundary_is_inclusive(make_harness: Callable[..., Harness]) -> None:
    """CH-10."""
    h = make_harness()
    holder: dict[str, _WorkerRecord] = {}

    def hook(now: float) -> None:
        holder["w1"].next_retry_deadline = now

    NowProbe(h, hook=hook, hook_tick=4)
    future = time.monotonic() + 100.0
    holder["w1"] = add_worker(h, "w1", restarting=True, next_retry_deadline=future)
    run_ticks(h, 3)
    join_restart_threads(h)
    assert h.restarts.records == []
    assert holder["w1"].next_retry_deadline == future
    run_ticks(h, 1)
    assert h.restarts.event.wait(timeout=WAIT_S)
    join_restart_threads(h)
    assert h.restarts.records == [holder["w1"]]
    assert holder["w1"].next_retry_deadline is None


def test_scheduled_restart_launches_in_a_later_tick(
    make_harness: Callable[..., Harness],
) -> None:
    """CH-11."""
    h = make_harness()
    rec = crashed(h)
    run_ticks(h, 1)
    join_restart_threads(h)
    assert rec.restarting is True
    assert rec.next_retry_deadline is not None
    assert h.restarts.records == []
    rec.next_retry_deadline = time.monotonic() - 1.0
    run_ticks(h, 1)
    assert h.restarts.event.wait(timeout=WAIT_S)
    join_restart_threads(h)
    assert h.restarts.records == [rec]
    assert rec.next_retry_deadline is None


# --------------------------------------------------------------------------- FR-4 exit starting


def test_exit_while_starting_fails_and_wakes_starter(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-12."""
    h = make_harness()
    rec = add_worker(h, "w1", state="starting", alive=False, exitcode=3)
    run_ticks(h, 3)
    join_restart_threads(h)
    assert rec.state == "failed"
    assert rec.last_error == "worker exited during start (exitcode=3)"
    assert rec.started_event.is_set()
    assert rec.retry_count == 0
    assert rec.restarting is False
    assert lines(caplog) == [("ERROR", unexpected_line("w1", 3, "starting"))]
    assert h.journal.items == []
    assert not rec.reader_stop.is_set()
    assert h.restarts.records == []


def test_restarting_dead_worker_is_not_reaped(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-13."""
    h = make_harness()
    future = time.monotonic() + 100.0
    rec = add_worker(
        h, "w1", state="starting", alive=False, exitcode=1, restarting=True,
        next_retry_deadline=future,
    )
    before = snapshot(rec)
    run_ticks(h, 3)
    assert snapshot(rec) == before
    assert lines(caplog) == []
    assert h.journal.items == []


# --------------------------------------------------------------------------- FR-5 exit running


def test_exit_while_running_schedules_restart(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-14."""
    h = make_harness(
        resource=limits(soft_memory_limit_mb=100.0, hard_memory_limit_mb=200.0),
        hb=heartbeat(enabled=True),
    )
    rec = crashed(h, retry_count=1, last_error="old", reader=True)
    rec.cancel_event.set()
    rec.started_event.set()
    t0 = time.monotonic()
    run_ticks(h, 1)
    t1 = time.monotonic()
    assert rec.retry_count == 2
    assert rec.next_retry_deadline is not None
    assert t0 + 0.5 <= rec.next_retry_deadline <= t1 + 0.5
    assert rec.restarting is True
    assert rec.state == "starting"
    assert not rec.cancel_event.is_set()
    assert not rec.started_event.is_set()
    assert rec.last_error == "old"
    assert rec.reader_stop.is_set()
    assert rec.reader_thread is None
    assert lines(caplog) == [("INFO", restart_line("w1", 2, "0.50", 1))]
    assert h.journal.items == [
        ("w1", "close"),
        ("w1", "reader_join", 1.0),
        ("cb_restarting", "w1", 2, 0.5, 1),
    ]
    assert h.rss.calls == []
    assert rec.parent_conn.sent == []


def test_exit_while_running_exhausted_fails(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-15."""
    h = make_harness()
    rec = crashed(h, retry_count=3, next_retry_deadline=123.0)
    run_ticks(h, 1)
    assert rec.state == "failed"
    assert rec.last_error == "unexpected worker exit (exitcode=1)"
    assert rec.retry_count == 3
    assert rec.restarting is False
    assert rec.next_retry_deadline == 123.0
    assert not rec.cancel_event.is_set()
    assert rec.reader_stop.is_set()
    assert lines(caplog) == [("ERROR", exhausted_line("w1", 3, 1))]
    assert h.journal.items == [("w1", "close"), ("cb_unexpected", "w1", 1)]


def test_exit_while_running_zero_retries_logs_attempts_zero(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-16."""
    h = make_harness(restart=restart_policy(max_retries=0))
    rec = crashed(h)
    run_ticks(h, 1)
    assert rec.state == "failed"
    assert lines(caplog) == [("ERROR", exhausted_line("w1", 0, 1, max_retries=0))]
    assert h.journal.callbacks() == [("cb_unexpected", "w1", 1)]


@pytest.mark.parametrize("exitcode", [1, None])
def test_exit_while_running_restart_disabled(
    exitcode: int | None,
    make_harness: Callable[..., Harness],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """CH-17 (``retry_count == max_retries`` so the ``enabled and`` guard is observable)."""
    h = make_harness(restart=restart_policy(enabled=False))
    rec = crashed(h, exitcode=exitcode, retry_count=3)
    run_ticks(h, 1)
    assert rec.state == "failed"
    assert rec.last_error == f"unexpected worker exit (exitcode={exitcode})"
    assert rec.retry_count == 3
    assert lines(caplog) == [("ERROR", unexpected_line("w1", exitcode, "running"))]
    assert h.journal.items == [("w1", "close"), ("cb_unexpected", "w1", exitcode)]


# --------------------------------------------------------------------------- FR-6 RSS sampling


def test_rss_sampled_on_interval(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-18."""
    h = make_harness(resource=limits(soft_memory_limit_mb=100.0, hard_memory_limit_mb=200.0))
    h.rss.script(PID, 50.0)
    rec = running(h)
    t0 = time.monotonic()
    run_ticks(h, 1)
    t1 = time.monotonic()
    assert h.rss.calls == [PID]
    assert rec.rss_mb == 50.0
    assert t0 <= rec.last_rss_sample_at <= t1
    run_ticks(h, 1)
    assert h.rss.calls == [PID]
    rec.last_rss_sample_at = 0.0
    h.rss.script(PID, None)
    run_ticks(h, 1)
    assert h.rss.calls == [PID, PID]
    assert rec.rss_mb is None
    assert lines(caplog) == []
    assert h.journal.items == []


@pytest.mark.parametrize("case", ["pid_none", "restarting", "starting"])
def test_rss_not_sampled(case: str, make_harness: Callable[..., Harness]) -> None:
    """CH-19."""
    h = make_harness()
    kw: dict[str, Any] = {
        "pid_none": dict(pid=None),
        "restarting": dict(restarting=True),
        "starting": dict(state="starting"),
    }[case]
    running(h, **kw)
    run_ticks(h, 2)
    assert h.rss.calls == []


def test_rss_sample_interval_boundary_is_inclusive(
    make_harness: Callable[..., Harness],
) -> None:
    """CH-20."""
    h = make_harness()
    holder: dict[str, _WorkerRecord] = {}

    def hook(now: float) -> None:
        holder["w1"].last_rss_sample_at = exact(now, 1.0)

    NowProbe(h, hook=hook)
    holder["w1"] = running(h, last_rss_sample_at=time.monotonic())
    run_ticks(h, 1)
    assert h.rss.calls == [PROBE_PID, PID]


# --------------------------------------------------------------------------- FR-7 soft limit


def test_soft_limit_warns_once_and_rearms(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-21."""
    h = make_harness(resource=limits(soft_memory_limit_mb=100.0))
    rec = running(h)
    warn = "mcp_worker_memory_warning instance_id=w1 pid=4242 rss_mb={} soft_limit_mb=100.0"
    expected: list[tuple[str, str]] = []
    for rss, warned, new_line in [
        (150.0, True, "150.0"),
        (150.0, True, None),
        (50.0, False, None),
        (100.0, True, "100.0"),
    ]:
        rec.last_rss_sample_at = 0.0
        h.rss.script(PID, rss)
        run_ticks(h, 1)
        if new_line is not None:
            expected.append(("WARNING", warn.format(new_line)))
        assert rec.soft_limit_warned is warned
        assert lines(caplog) == expected
    assert rec.state == "running"
    assert h.journal.items == []


def test_soft_limit_zero_disables_warning(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-22."""
    h = make_harness()
    h.rss.script(PID, 1e6)
    rec = running(h)
    run_ticks(h, 1)
    assert rec.rss_mb == 1e6
    assert rec.soft_limit_warned is False
    assert lines(caplog) == []
    assert h.journal.items == []


# --------------------------------------------------------------------------- FR-8 hard limit


def hard_harness(make_harness: Callable[..., Harness]) -> Harness:
    return make_harness(
        resource=limits(soft_memory_limit_mb=100.0, hard_memory_limit_mb=200.0)
    )


def hard_lines(rss: str) -> list[tuple[str, str]]:
    return [
        (
            "WARNING",
            f"mcp_worker_memory_warning instance_id=w1 pid=4242 rss_mb={rss} "
            "soft_limit_mb=100.0",
        ),
        (
            "ERROR",
            f"mcp_worker_memory_exceeded instance_id=w1 pid=4242 rss_mb={rss} "
            "hard_limit_mb=200.0",
        ),
    ]


@pytest.mark.parametrize("rss", [250.0, 200.0])
def test_hard_limit_kills_with_terminate(
    rss: float, make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-23."""
    h = hard_harness(make_harness)
    h.rss.script(PID, rss)
    rec = running(h, next_retry_deadline=123.0)
    run_ticks(h, 3)
    join_restart_threads(h)
    assert lines(caplog) == hard_lines(f"{rss:.1f}")
    assert rec.state == "failed"
    assert rec.last_error == "memory_limit_exceeded"
    assert rec.restarting is False
    assert rec.cancel_event.is_set()
    assert rec.next_retry_deadline is None
    assert rec.reader_stop.is_set()
    assert h.journal.items == [
        ("w1", "terminate"),
        ("w1", "join", 0.2),
        ("w1", "close"),
        ("cb_unexpected", "w1", -15),
    ]
    assert h.restarts.records == []


def test_hard_limit_escalates_to_kill(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-24."""
    h = hard_harness(make_harness)
    h.rss.script(PID, 250.0)
    rec = running(h, on_terminate="ignore")
    run_ticks(h, 1)
    assert rec.state == "failed"
    assert lines(caplog) == hard_lines("250.0")
    assert h.journal.items == [
        ("w1", "terminate"),
        ("w1", "join", 0.2),
        ("w1", "kill"),
        ("w1", "join", 0.2),
        ("w1", "close"),
        ("cb_unexpected", "w1", -9),
    ]


def test_hard_limit_on_already_dead_process(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-25."""
    h = hard_harness(make_harness)
    rec = running(h)

    def die_then_report() -> float:
        rec.process.alive = False
        rec.process.exitcode = 0
        return 250.0

    h.rss.script(PID, die_then_report)
    run_ticks(h, 1)
    assert rec.state == "failed"
    assert lines(caplog) == hard_lines("250.0")
    assert h.journal.items == [("w1", "close"), ("cb_unexpected", "w1", 0)]


def test_hard_limit_kill_error_is_swallowed(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-26."""
    h = hard_harness(make_harness)
    h.rss.script(PID, 250.0)
    rec = running(h, on_terminate="raise")
    run_ticks(h, 1)
    assert rec.state == "failed"
    assert lines(caplog) == hard_lines("250.0")
    assert h.journal.items == [
        ("w1", "terminate"),
        ("w1", "close"),
        ("cb_unexpected", "w1", None),
    ]


# --------------------------------------------------------------------------- FR-9 heartbeat send


def test_heartbeat_sent_with_single_pending_nonce(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-27."""
    h = make_harness(hb=heartbeat(enabled=True))
    rec = running(h)
    t0 = time.monotonic()
    run_ticks(h, 1)
    t1 = time.monotonic()
    sent = rec.parent_conn.sent
    assert len(sent) == 1
    nonce = sent[0]["nonce"]
    assert sent == [{"v": 1, "type": "HEARTBEAT", "nonce": nonce}]
    assert re.fullmatch(r"[0-9a-f]{16}", nonce)
    assert rec.pending_heartbeat_nonce == nonce
    assert rec.pending_heartbeat_sent_at == rec.last_heartbeat_sent_at
    assert t0 <= rec.last_heartbeat_sent_at <= t1
    run_ticks(h, 1)
    assert len(rec.parent_conn.sent) == 1
    assert rec.pending_heartbeat_nonce == nonce
    assert lines(caplog) == []


def test_heartbeat_interval_gate(make_harness: Callable[..., Harness]) -> None:
    """CH-28."""
    h = make_harness(hb=heartbeat(enabled=True))
    holder: dict[str, _WorkerRecord] = {}

    def hook(now: float) -> None:
        holder["w1"].last_heartbeat_sent_at = exact(now, 1.0)

    NowProbe(h, hook=hook, hook_tick=3)
    holder["w1"] = running(h, last_heartbeat_sent_at=time.monotonic())
    run_ticks(h, 2)
    assert holder["w1"].parent_conn.sent == []
    assert holder["w1"].pending_heartbeat_nonce is None
    run_ticks(h, 1)
    assert len(holder["w1"].parent_conn.sent) == 1
    assert holder["w1"].pending_heartbeat_nonce is not None


@pytest.mark.parametrize(
    "error",
    [BrokenPipeError("pipe"), OSError("os"), EOFError("eof"), ValueError("closed")],
    ids=["BrokenPipeError", "OSError", "EOFError", "ValueError"],
)
def test_heartbeat_send_errors_are_swallowed(
    error: BaseException,
    make_harness: Callable[..., Harness],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """CH-29."""
    h = make_harness(hb=heartbeat(enabled=True))
    rec = running(h, send_error=error)
    budget = run_ticks(h, 2)
    assert budget.remaining == 0
    assert len(rec.parent_conn.sent) == 1
    assert rec.pending_heartbeat_nonce == rec.parent_conn.sent[0]["nonce"]
    assert rec.state == "running"
    assert lines(caplog) == []


def test_heartbeat_disabled_never_sends_or_times_out(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-30."""
    h = make_harness(hb=heartbeat(enabled=False))
    rec = running(
        h, pending_heartbeat_nonce="n0", pending_heartbeat_sent_at=time.monotonic() - 100.0
    )
    run_ticks(h, 2)
    assert rec.parent_conn.sent == []
    assert rec.pending_heartbeat_nonce == "n0"
    assert rec.state == "running"
    assert lines(caplog) == []
    assert h.journal.items == []


# --------------------------------------------------------------------------- FR-10 timeout


def stale(h: Harness, **kw: Any) -> _WorkerRecord:
    t = time.monotonic()
    return running(
        h,
        pending_heartbeat_nonce="n0",
        pending_heartbeat_sent_at=t - 10.0,
        last_heartbeat_sent_at=t - 10.0,
        **kw,
    )


HB_TIMEOUT_LINE = "mcp_worker_heartbeat_timeout instance_id=w1 pid=4242 timeout_s=2.00"


def test_heartbeat_timeout_schedules_restart(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-31."""
    h = make_harness(hb=heartbeat(enabled=True))
    rec = stale(h)
    rec.cancel_event.set()
    rec.started_event.set()
    t0 = time.monotonic()
    run_ticks(h, 1)
    t1 = time.monotonic()
    assert lines(caplog) == [
        ("ERROR", HB_TIMEOUT_LINE),
        ("INFO", restart_line("w1", 1, "0.25", -15, hb=True)),
    ]
    assert rec.pending_heartbeat_nonce is None
    assert rec.pending_heartbeat_sent_at == 0.0
    assert rec.last_error == "heartbeat timeout (2.0s)"
    assert rec.retry_count == 1
    assert rec.restarting is True
    assert rec.state == "starting"
    assert rec.next_retry_deadline is not None
    assert t0 + 0.25 <= rec.next_retry_deadline <= t1 + 0.25
    assert not rec.cancel_event.is_set()
    assert not rec.started_event.is_set()
    assert rec.parent_conn.sent == []
    assert h.journal.items == [
        ("w1", "terminate"),
        ("w1", "join", 0.2),
        ("w1", "close"),
        ("cb_restarting", "w1", 1, 0.25, -15),
    ]


def test_heartbeat_timeout_exhausted_fails(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-32."""
    h = make_harness(hb=heartbeat(enabled=True))
    rec = stale(h, retry_count=3, on_terminate="ignore", next_retry_deadline=123.0)
    run_ticks(h, 1)
    assert lines(caplog) == [
        ("ERROR", HB_TIMEOUT_LINE),
        ("ERROR", exhausted_line("w1", 3, -9)),
    ]
    assert rec.state == "failed"
    assert rec.restarting is False
    assert rec.cancel_event.is_set()
    assert rec.next_retry_deadline is None
    assert rec.last_error == "heartbeat timeout (2.0s)"
    assert h.journal.items == [
        ("w1", "terminate"),
        ("w1", "join", 0.2),
        ("w1", "kill"),
        ("w1", "join", 0.2),
        ("w1", "close"),
        ("cb_unexpected", "w1", -9),
    ]


def test_heartbeat_timeout_restart_disabled_fails_quietly(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-33 (``retry_count == max_retries`` so the exhausted guard is observable)."""
    h = make_harness(restart=restart_policy(enabled=False), hb=heartbeat(enabled=True))
    rec = stale(h, retry_count=3)
    run_ticks(h, 1)
    assert lines(caplog) == [("ERROR", HB_TIMEOUT_LINE)]
    assert rec.state == "failed"
    assert rec.cancel_event.is_set()
    assert h.journal.items == [
        ("w1", "terminate"),
        ("w1", "join", 0.2),
        ("w1", "close"),
        ("cb_unexpected", "w1", -15),
    ]


def test_heartbeat_timeout_boundary_is_strict(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-34."""
    h = make_harness(hb=heartbeat(enabled=True))
    holder: dict[str, _WorkerRecord] = {}

    def hook(now: float) -> None:
        holder["w1"].pending_heartbeat_sent_at = exact(now, 2.0)

    NowProbe(h, hook=hook)
    t = time.monotonic()
    holder["w1"] = running(
        h, pending_heartbeat_nonce="n0", pending_heartbeat_sent_at=t, last_heartbeat_sent_at=t
    )
    run_ticks(h, 1)
    rec = holder["w1"]
    assert lines(caplog) == []
    assert rec.pending_heartbeat_nonce == "n0"
    assert rec.parent_conn.sent == []
    assert rec.state == "running"
    assert h.journal.items == []


def test_memory_check_runs_before_heartbeat_in_same_tick(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-44 (check order 4 → 5: the hard-limit kill wins over a due heartbeat timeout)."""
    h = make_harness(
        resource=limits(hard_memory_limit_mb=200.0), hb=heartbeat(enabled=True)
    )
    h.rss.script(PID, 250.0)
    rec = stale(h)
    run_ticks(h, 1)
    join_restart_threads(h)
    assert lines(caplog) == [
        (
            "ERROR",
            "mcp_worker_memory_exceeded instance_id=w1 pid=4242 rss_mb=250.0 "
            "hard_limit_mb=200.0",
        )
    ]
    assert rec.state == "failed"
    assert rec.last_error == "memory_limit_exceeded"
    assert rec.restarting is False
    assert rec.retry_count == 0
    assert rec.pending_heartbeat_nonce == "n0"
    assert h.journal.items == [
        ("w1", "terminate"),
        ("w1", "join", 0.2),
        ("w1", "close"),
        ("cb_unexpected", "w1", -15),
    ]
    assert h.restarts.records == []


# --------------------------------------------------------------------------- FR-11 fan-out


def three_events(h: Harness) -> tuple[_WorkerRecord, _WorkerRecord, _WorkerRecord]:
    w1 = crashed(h, "w1")
    w2 = crashed(h, "w2", retry_count=3)
    w3 = due_restart(h, "w3")
    return w1, w2, w3


def test_fan_out_order_after_the_lock(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-35 (1-tick budget; also FR-12 insertion order)."""
    h = make_harness()
    three_events(h)
    run_ticks(h, 1)
    assert h.restarts.event.wait(timeout=WAIT_S)
    join_restart_threads(h)
    assert h.journal.items == [
        ("w1", "close"),
        ("w2", "close"),
        ("cb_restarting", "w1", 1, 0.25, 1),
        ("cb_unexpected", "w2", 1),
        ("w3", "attempt_restart"),
    ]
    assert lines(caplog) == [
        ("INFO", restart_line("w1", 1, "0.25", 1)),
        ("ERROR", exhausted_line("w2", 3, 1)),
    ]


def test_none_callbacks_are_skipped(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-36."""
    h = make_harness(callbacks=False)
    w1, w2, w3 = three_events(h)
    run_ticks(h, 1)
    assert h.restarts.event.wait(timeout=WAIT_S)
    join_restart_threads(h)
    assert (w1.state, w1.restarting) == ("starting", True)
    assert w2.state == "failed"
    assert h.restarts.records == [w3]
    assert h.journal.items == [("w1", "close"), ("w2", "close"), ("w3", "attempt_restart")]
    assert lines(caplog) == [
        ("INFO", restart_line("w1", 1, "0.25", 1)),
        ("ERROR", exhausted_line("w2", 3, 1)),
    ]


def test_callback_errors_are_logged_and_fan_out_continues(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-37 (``initial_backoff_s=8.0`` keeps r1 / r2 from relaunching inside the budget)."""
    h = make_harness(restart=restart_policy(initial_backoff_s=8.0))
    h.cb.raise_for.update({"r1", "r2", "u1", "u2"})
    crashed(h, "r1")
    crashed(h, "r2")
    crashed(h, "u1", retry_count=3)
    crashed(h, "u2", retry_count=3)
    w5 = due_restart(h, "w5")
    budget = run_ticks(h, 3)
    assert budget.remaining == 0
    assert h.restarts.event.wait(timeout=WAIT_S)
    join_restart_threads(h)
    assert h.restarts.records == [w5]
    assert h.journal.items == [
        ("r1", "close"),
        ("r2", "close"),
        ("u1", "close"),
        ("u2", "close"),
        ("cb_restarting", "r1", 1, 8.0, 1),
        ("cb_restarting", "r2", 1, 8.0, 1),
        ("cb_unexpected", "u1", 1),
        ("cb_unexpected", "u2", 1),
        ("w5", "attempt_restart"),
    ]
    assert lines(caplog) == [
        ("INFO", restart_line("r1", 1, "8.00", 1)),
        ("INFO", restart_line("r2", 1, "8.00", 1)),
        ("ERROR", exhausted_line("u1", 3, 1)),
        ("ERROR", exhausted_line("u2", 3, 1)),
        ("ERROR", "mcp_supervisor_restarting_callback_error instance_id=r1"),
        ("ERROR", "mcp_supervisor_restarting_callback_error instance_id=r2"),
        ("ERROR", "mcp_supervisor_unexpected_exit_callback_error instance_id=u1"),
        ("ERROR", "mcp_supervisor_unexpected_exit_callback_error instance_id=u2"),
    ]
    errors = [r for r in records(caplog) if "callback_error" in r.getMessage()]
    assert len(errors) == 4
    for r in errors:
        assert r.exc_info is not None
        assert r.exc_info[0] is RuntimeError


@pytest.mark.parametrize("case", ["no_reader", "close_error", "live_reader", "dead_reader"])
def test_stop_reader_effects(case: str, make_harness: Callable[..., Harness]) -> None:
    """CH-38."""
    h = make_harness()
    kw: dict[str, Any] = {
        "no_reader": {},
        "close_error": dict(close_error=OSError("close failed")),
        "live_reader": dict(reader=True),
        "dead_reader": dict(reader=False),
    }[case]
    rec = crashed(h, retry_count=3, **kw)
    run_ticks(h, 1)
    expected: list[tuple[Any, ...]] = [("w1", "close")]
    if case == "live_reader":
        expected.append(("w1", "reader_join", 1.0))
    expected.append(("cb_unexpected", "w1", 1))
    assert h.journal.items == expected
    assert rec.reader_stop.is_set()
    assert rec.reader_thread is None


# --------------------------------------------------------------------------- FR-12 independence


def test_workers_are_independent(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-39."""
    h = make_harness()
    w1 = crashed(h, "w1", retry_count=3)
    w2 = running(h, "w2", pid=4343)
    w3 = add_worker(h, "w3", pid=4444, state="starting")
    rss_fields = ("last_rss_sample_at", "rss_mb")
    before2, before3 = snapshot(w2, rss_fields), snapshot(w3)
    run_ticks(h, 1)
    assert w1.state == "failed"
    assert snapshot(w2, rss_fields) == before2
    assert snapshot(w3) == before3
    assert h.rss.calls == [4343]
    assert h.journal.items == [("w1", "close"), ("cb_unexpected", "w1", 1)]
    assert lines(caplog) == [("ERROR", exhausted_line("w1", 3, 1))]


# --------------------------------------------------------------------------- threaded


@pytest.mark.timeout(20)
def test_threaded_crash_restart_round_trip(make_harness: Callable[..., Harness]) -> None:
    """CH-40."""
    h = make_harness(threaded=True, restart=restart_policy(initial_backoff_s=0.05))
    rec = crashed(h)
    assert h.cb.event("restarting", "w1").wait(timeout=WAIT_S)
    assert h.restarts.event.wait(timeout=WAIT_S)
    join_restart_threads(h)
    assert h.journal.callbacks() == [("cb_restarting", "w1", 1, 0.05, 1)]
    assert h.restarts.records == [rec]
    thread = h.restarts.threads[0]
    assert thread.name == "mcp-restart-w1"
    assert thread.daemon is True
    assert h.monitor_thread.is_alive()


@pytest.mark.timeout(20)
def test_threaded_callback_error_does_not_stop_watchdog(
    make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-41."""
    h = make_harness(threaded=True, restart=restart_policy(enabled=False))
    h.cb.raise_for.add("w1")
    crashed(h, "w1")
    assert h.cb.event("unexpected", "w1").wait(timeout=WAIT_S)
    crashed(h, "w2")
    assert h.cb.event("unexpected", "w2").wait(timeout=WAIT_S)
    assert h.monitor_thread.is_alive()
    errors = [
        r for r in records(caplog)
        if r.getMessage() == "mcp_supervisor_unexpected_exit_callback_error instance_id=w1"
    ]
    assert len(errors) == 1
    assert errors[0].levelname == "ERROR"
    assert errors[0].exc_info is not None
    assert errors[0].exc_info[0] is RuntimeError
    assert h.journal.callbacks() == [
        ("cb_unexpected", "w1", 1),
        ("cb_unexpected", "w2", 1),
    ]


@pytest.mark.timeout(20)
def test_threaded_uncaught_tick_exception_kills_monitor(
    make_harness: Callable[..., Harness],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """CH-42.

    Known defect (FR-14), pinned as-is: an exception raised inside a tick ends the monitor
    thread. Tracked by PYPOST-1735; its fix flips this test.
    """
    captured: list[Any] = []
    hooked = threading.Event()

    def capture(args: Any) -> None:
        captured.append(args)
        hooked.set()

    monkeypatch.setattr(threading, "excepthook", capture)
    h = make_harness(threaded=True, restart=restart_policy(enabled=False))
    h.rss.script(FAULT_PID, RuntimeError("sampler boom"))
    # One lock hold: all three records are seen by the same tick.
    with h.sup._lock:
        w0 = due_restart(h, "w0", insert=False)
        w1 = crashed(h, "w1", insert=False)
        w2 = running(h, "w2", pid=FAULT_PID, insert=False)
        h.sup._workers.update({"w0": w0, "w1": w1, "w2": w2})
    assert hooked.wait(timeout=WAIT_S), KNOWN_DEFECT_FR14
    h.monitor_thread.join(timeout=JOIN_S)
    assert not h.monitor_thread.is_alive()
    assert len(captured) == 1
    assert captured[0].thread.name == "mcp-process-supervisor"
    assert captured[0].exc_type is RuntimeError
    assert lines(caplog) == [("ERROR", unexpected_line("w1", 1, "running"))]
    assert h.journal.callbacks() == []
    assert w1.state == "failed"
    assert ("w1", "close") not in h.journal.items
    assert lock_acquirable(h.sup._lock)
    join_restart_threads(h)
    assert w0.next_retry_deadline is None
    assert h.restarts.records == []


@pytest.mark.parametrize("source", ["sampler", "is_alive", "pid", "send"])
def test_uncaught_tick_exception_sources(
    source: str, make_harness: Callable[..., Harness], caplog: pytest.LogCaptureFixture
) -> None:
    """CH-43.

    Known defect (FR-14), pinned as-is: an exception raised inside a tick escapes
    ``_monitor_loop``. Tracked by PYPOST-1735; its fix flips this test.
    """
    h = make_harness(restart=restart_policy(enabled=False), hb=heartbeat(enabled=True))
    w0 = due_restart(h, "w0")
    w1 = crashed(h, "w1")
    boom = RuntimeError(f"{source} boom")
    kw: dict[str, Any] = {
        "sampler": {},
        "is_alive": dict(raise_on={"is_alive": boom}),
        "pid": dict(raise_on={"pid": boom}),
        "send": dict(send_error=boom),
    }[source]
    if source == "sampler":
        h.rss.script(FAULT_PID, boom)
    running(h, "w2", pid=FAULT_PID, **kw)
    h.sup._monitor_stop = TickBudget(1)
    with pytest.raises(RuntimeError, match=f"{source} boom"):
        h.sup._monitor_loop()
    assert h.journal.callbacks() == []
    assert w1.state == "failed"
    assert ("w1", "close") not in h.journal.items
    assert lock_acquirable(h.sup._lock)
    join_restart_threads(h)
    assert w0.next_retry_deadline is None
    assert h.restarts.records == []
    assert lines(caplog) == [("ERROR", unexpected_line("w1", 1, "running"))]


# --------------------------------------------------------------------------- PYPOST-1724 adds


@pytest.mark.parametrize(
    ("case", "expected"),
    [
        ("memory", (False, "failed")),
        ("heartbeat", (False, "starting")),
        ("exit", (True, "starting")),
    ],
)
def test_reaped_cleared_during_lock_phase_only_for_condemned(
    case: str, expected: tuple[bool, str], make_harness: Callable[..., Harness]
) -> None:
    """CH-45 (PYPOST-1724 FR-13): checks 4 / 5 clear ``reaped`` under the lock; check 3 not.

    A probe worker inserted after ``w1`` samples ``w1`` from the sampler callback, i.e. in the
    same tick and under ``_lock``, after ``w1``'s checks ran.
    """
    if case == "memory":
        h = hard_harness(make_harness)
        h.rss.script(PID, 250.0)
        w1 = running(h)
    elif case == "heartbeat":
        h = make_harness(hb=heartbeat(enabled=True))
        w1 = stale(h)
    else:
        h = make_harness()
        w1 = crashed(h)
    seen: list[tuple[bool, str]] = []
    NowProbe(h, hook=lambda _now: seen.append((w1.reaped.is_set(), w1.state)))
    run_ticks(h, 1)
    assert seen == [expected]
    assert w1.reaped.is_set()
    assert (("w1", "terminate") in h.journal.items) is (case != "exit")


class LockProbeLogHandler(logging.Handler):
    """Journals ``("log", level, message, lock_held)`` for each supervisor line (CH-46)."""

    def __init__(self, h: Harness) -> None:
        super().__init__(level=logging.DEBUG)
        self._h = h

    def emit(self, record: logging.LogRecord) -> None:
        if record.name == LOGGER:
            held = not lock_acquirable(self._h.sup._lock)
            self._h.journal.add("log", record.levelname, record.getMessage(), held)


@pytest.mark.parametrize("case", ["hb_scheduled", "hb_exhausted", "exit_scheduled"])
def test_log_timing_vs_kill_and_fan_out(case: str, make_harness: Callable[..., Harness]) -> None:
    """CH-46 (PYPOST-1724 FR-13): check-3 line immediate under the lock; check-5 deferred.

    The deferred check-5 line is logged after the kill and after the lock is released, but
    before the reader close and the callback; the check-3 line is logged while ``_lock`` is
    held, before any fan-out effect.
    """
    hb_line = ("log", "ERROR", HB_TIMEOUT_LINE, True)
    if case == "exit_scheduled":
        h = make_harness()
        crashed(h)
        expected = [
            ("log", "INFO", restart_line("w1", 1, "0.25", 1), True),
            ("w1", "close"),
            ("cb_restarting", "w1", 1, 0.25, 1),
        ]
    elif case == "hb_scheduled":
        h = make_harness(hb=heartbeat(enabled=True))
        stale(h)
        expected = [
            hb_line,
            ("w1", "terminate"),
            ("w1", "join", 0.2),
            ("log", "INFO", restart_line("w1", 1, "0.25", -15, hb=True), False),
            ("w1", "close"),
            ("cb_restarting", "w1", 1, 0.25, -15),
        ]
    else:
        h = make_harness(hb=heartbeat(enabled=True))
        stale(h, retry_count=3, on_terminate="ignore")
        expected = [
            hb_line,
            ("w1", "terminate"),
            ("w1", "join", 0.2),
            ("w1", "kill"),
            ("w1", "join", 0.2),
            ("log", "ERROR", exhausted_line("w1", 3, -9), False),
            ("w1", "close"),
            ("cb_unexpected", "w1", -9),
        ]
    handler = LockProbeLogHandler(h)
    module_logger = logging.getLogger(LOGGER)
    module_logger.addHandler(handler)
    try:
        run_ticks(h, 1)
    finally:
        module_logger.removeHandler(handler)
    assert h.journal.items == expected
