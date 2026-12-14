"""Lock-discipline probes for ``MCPServerRegistry`` L2 (PYPOST-1647 R1-R14).

Process mode runs with ``ProcessServerRunner`` monkeypatched to :class:`FakeRunner` and a
fake supervisor; thread mode uses :class:`FakeManager`. A probe runs
``_reconfiguration_lock.acquire(timeout=0.5)`` on a helper thread (``join(2.0)``) from inside
a runner / manager double or a ``status_changed`` / ``reconfiguration_finished`` slot and
records whether it acquired. R1-R8, R12, R13 are red at HEAD ``87f3c970``; R9-R11 are green
guards. R14 (Step 4 fix loop) pins that a liveness read waiting for a supervisor reap holds
no L2. Design: ``ai-tasks/PYPOST-1647/20-architecture.md`` § Step 3.
"""

from __future__ import annotations

import logging
import threading
from copy import deepcopy
from typing import Any, Callable, Iterator

import pytest
from PySide6.QtCore import Qt

import pypost.core.mcp_server_registry as registry_module
from pypost.core.mcp_instance_operations import InstanceOperationGate
from pypost.core.mcp_server_registry import MCPServerRegistry, _PendingReconfiguration
from pypost.models.settings import McpServerConfiguration

pytestmark = pytest.mark.timeout(30)

LOGGER = "pypost.core.mcp_server_registry"
PROBE_TIMEOUT_S = 0.5
JOIN_S = 2.0
PORT_A, PORT_B, PORT_C = 18101, 18102, 18103
TIMED_OUT = "mcp_registry_concurrent_teardown_timed_out"
# Plain-callable slots emitted off the GUI thread are queued by PySide (no event loop here),
# so every test slot is direct: it runs on the emitting thread, the FR-R2a / FR-R6 case.
DIRECT = Qt.ConnectionType.DirectConnection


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
        return [site for site, ok in self.results if not ok]


class Env:
    """Shared journal and knobs for the runner / manager doubles of one test."""

    def __init__(self) -> None:
        self.journal: list[tuple[Any, ...]] = []
        self.on_call: Callable[[str, Any], None] | None = None
        self.fail_start: set[str] = set()
        self.stop_result: dict[str, bool] = {}
        self.runners: list[Any] = []

    def call(self, method: str, double: Any) -> None:
        self.journal.append((method, double.label))
        if self.on_call is not None:
            self.on_call(method, double)

    def of(self, instance_id: str) -> list[tuple[Any, ...]]:
        """Journal entries (emits, runner calls) of one instance, in order."""
        return [item for item in self.journal if item[1] == instance_id]

    def emits(self, instance_id: str | None = None) -> list[tuple[Any, ...]]:
        return [
            item for item in self.journal
            if item[0] in ("emit", "finished") and instance_id in (None, item[1])
        ]


class FakeSupervisor:
    def last_error(self, worker_id: str) -> str | None:
        return None


def make_runner_class(env: Env) -> type:
    class FakeRunner:
        """``ProcessServerRunner`` double; label ``A`` or ``A:cand`` (generation suffix)."""

        def __init__(self, instance_id: str, supervisor: Any = None, **_: Any) -> None:
            self.worker_id = instance_id
            base = instance_id.split(":")[0]
            self.label = base if base == instance_id else f"{base}:cand"
            self.supervisor = supervisor or FakeSupervisor()
            self.running = False
            self._spec: Any = None
            env.runners.append(self)

        @property
        def start_snapshot(self) -> Any:
            return deepcopy(self._spec)

        def start(self, spec: Any) -> None:
            self._spec = deepcopy(spec)
            env.call("runner.start", self)
            if self.label in env.fail_start:
                raise RuntimeError("spawn boom")
            self.running = True

        def stop(self, timeout: float | None = None) -> bool:
            env.call("runner.stop", self)
            self.running = False
            return env.stop_result.get(self.label, True)

        def is_running(self) -> bool:
            return self.running

        def is_restarting(self) -> bool:
            return False

        def worker_is_alive(self) -> bool:
            return self.running

        @property
        def last_start_error(self) -> str | None:
            return None

        def mark_failed(self, message: str | None = None) -> None:
            env.journal.append(("mark_failed", self.label, message))
            self.running = False

    return FakeRunner


class FakeManager:
    """Thread-mode ``MCPServerManager`` double."""

    def __init__(self, env: Env, label: str, running: bool) -> None:
        self._env = env
        self.label = label
        self.running = running

    def stop_server(self) -> None:
        self._env.call("stop_server", self)
        self.running = False

    def start_server(self, *args: Any, **kw: Any) -> None:
        self._env.call("start_server", self)

    def start_proxy_server(self, **kw: Any) -> None:
        self._env.call("start_proxy_server", self)

    def set_variable_supplier(self, supplier: Any) -> None:
        pass

    set_hidden_keys_supplier = set_overridable_keys_supplier = set_variable_supplier

    def is_running(self) -> bool:
        return self.running


def proxy_config(instance_id: str, port: int) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=instance_id,
        port=port,
        server_type="proxy",
        upstream_url="http://127.0.0.1:9/mcp",
    )


def record_signals(registry: MCPServerRegistry, env: Env) -> None:
    registry.status_changed.connect(
        lambda iid, state, message: env.journal.append(("emit", iid, state, message)), DIRECT
    )
    registry.reconfiguration_finished.connect(
        lambda iid, ok: env.journal.append(("finished", iid, ok)), DIRECT
    )


def probe_signals(registry: MCPServerRegistry, probe: LockProbe) -> None:
    registry.status_changed.connect(
        lambda iid, state, message: probe(f"emit:{iid}:{state}"), DIRECT
    )
    registry.reconfiguration_finished.connect(
        lambda iid, ok: probe(f"finished:{iid}:{ok}"), DIRECT
    )


def run_thread(target: Callable[[], None], name: str) -> threading.Thread:
    thread = threading.Thread(target=target, name=name, daemon=True)
    thread.start()
    return thread


@pytest.fixture
def no_leaked_threads() -> Iterator[None]:
    before = set(threading.enumerate())
    yield
    for thread in set(threading.enumerate()) - before:
        thread.join(5.0)
    leaked = [t.name for t in set(threading.enumerate()) - before if t.is_alive()]
    assert leaked == []


@pytest.fixture
def proc(
    monkeypatch: pytest.MonkeyPatch, no_leaked_threads: None
) -> Iterator[tuple[MCPServerRegistry, Env]]:
    """Process-mode registry with instances ``A`` / ``B`` (stopped) and fake runners."""
    env = Env()
    monkeypatch.setattr(registry_module, "ProcessServerRunner", make_runner_class(env))
    registry = MCPServerRegistry(execution_mode="process")
    real = registry._process_supervisor
    assert real is not None
    real._monitor_stop.set()
    real._monitor_thread.join(JOIN_S)
    registry._process_supervisor = FakeSupervisor()  # type: ignore[assignment]
    registry.upsert(proxy_config("A", PORT_A))
    registry.upsert(proxy_config("B", PORT_B))
    record_signals(registry, env)
    yield registry, env


@pytest.fixture
def thread_mode(no_leaked_threads: None) -> Iterator[tuple[MCPServerRegistry, Env]]:
    env = Env()
    registry = MCPServerRegistry()
    record_signals(registry, env)
    yield registry, env


def started(registry: MCPServerRegistry, env: Env, *ids: str) -> None:
    for instance_id in ids:
        registry.start(instance_id)
        assert registry.status(instance_id).state == "running"
    env.journal.clear()


def probed(registry: MCPServerRegistry, env: Env) -> LockProbe:
    probe = LockProbe(registry._reconfiguration_lock)
    env.on_call = lambda method, double: probe(f"{method}:{double.label}")
    probe_signals(registry, probe)
    return probe


# ----------------------------------------------------------------- R1-R5: act after release


def test_r1_process_start_runs_runner_and_emits_after_release(
    proc: tuple[MCPServerRegistry, Env],
) -> None:
    """R1 (FR-R1): process ``start``: ``runner.start`` and both emits with L2 free."""
    registry, env = proc
    probe = probed(registry, env)

    registry.start("A")

    assert probe.sites == ["emit:A:starting", "runner.start:A", "emit:A:running"]
    assert probe.held_at() == [], "start ran a blocking call or emit under L2"


@pytest.mark.parametrize("reclaimed", [True, False], ids=["stopped", "cleanup-deadline"])
def test_r2_process_stop_runs_runner_and_emit_after_release(
    proc: tuple[MCPServerRegistry, Env], reclaimed: bool
) -> None:
    """R2 (FR-R1): process ``stop``, including the cleanup-deadline raise."""
    registry, env = proc
    started(registry, env, "A")
    env.stop_result["A"] = reclaimed
    probe = probed(registry, env)

    if reclaimed:
        registry.stop("A")
    else:
        with pytest.raises(RuntimeError, match="cleanup deadline exceeded"):
            registry.stop("A")

    state = "stopped" if reclaimed else "failed"
    assert registry.status("A").state == state
    assert ("A" in registry._process_cleanup) is (not reclaimed)
    assert probe.sites == ["runner.stop:A", f"emit:A:{state}"]
    assert probe.held_at() == [], "stop ran a blocking call or emit under L2"


@pytest.mark.parametrize("committed", [True, False], ids=["commit", "reject"])
def test_r3_process_reconfigure_acts_after_release(
    proc: tuple[MCPServerRegistry, Env],
    monkeypatch: pytest.MonkeyPatch,
    committed: bool,
) -> None:
    """R3 (FR-R1): port preflight, previous stop, candidate start, reclaim, both slots."""
    registry, env = proc
    started(registry, env, "A")
    probe = probed(registry, env)
    monkeypatch.setattr(
        MCPServerRegistry,
        "_validate_os_port",
        staticmethod(lambda host, port: probe("validate_os_port")),
    )
    if not committed:
        env.fail_start.add("A:cand")

    registry.reconfigure("A", proxy_config("A", PORT_C))

    if committed:
        expected = [
            "validate_os_port", "emit:A:starting", "runner.start:A:cand",
            "runner.stop:A", "emit:A:running", "finished:A:True",
        ]
    else:
        expected = [
            "validate_os_port", "emit:A:starting", "runner.start:A:cand",
            "runner.stop:A:cand", "emit:A:running", "finished:A:False",
        ]
    configuration = registry.configuration("A")
    assert configuration is not None
    assert configuration.port == (PORT_C if committed else PORT_A)
    assert registry.runner_for("A").label == ("A:cand" if committed else "A")  # type: ignore
    assert registry.status("A").state == "running"
    assert probe.sites == expected
    assert probe.held_at() == [], "reconfigure ran a blocking call or emit under L2"


def _pending(
    registry: MCPServerRegistry, env: Env, previous: McpServerConfiguration, running: bool
) -> tuple[FakeManager, FakeManager]:
    registry.upsert(previous)
    old = FakeManager(env, "previous", running=running)
    candidate = FakeManager(env, "candidate", running=False)
    registry._managers[previous.id] = old  # type: ignore[assignment]
    registry._pending_reconfigurations[previous.id] = _PendingReconfiguration(
        previous_configuration=previous,
        replacement=previous.model_copy(update={"port": PORT_C}),
        previous_manager=old,  # type: ignore[arg-type]
        candidate_manager=candidate,  # type: ignore[arg-type]
    )
    return old, candidate


MISSING_LOCAL = McpServerConfiguration(
    id="A", port=PORT_A, collection_id="missing", environment_id="missing"
)

R4_CASES: dict[str, tuple[str, McpServerConfiguration, bool, list[str]]] = {
    "complete": (
        "complete", proxy_config("A", PORT_A), True,
        ["stop_server:previous", "emit:A:running", "finished:A:True"],
    ),
    "rollback-previous-running": (
        "rollback", proxy_config("A", PORT_A), True,
        ["stop_server:candidate", "emit:A:running", "finished:A:False"],
    ),
    "rollback-missing-reference": (
        "rollback", MISSING_LOCAL, False,
        ["stop_server:candidate", "emit:A:failed", "finished:A:False"],
    ),
    "rollback-restart-previous": (
        "rollback", proxy_config("A", PORT_A), False,
        [
            "stop_server:candidate", "emit:A:starting",
            "start_proxy_server:previous", "finished:A:False",
        ],
    ),
    "remove": (
        "remove", proxy_config("A", PORT_A), True,
        ["stop_server:candidate", "emit:A:stopped", "stop_server:previous"],
    ),
}


@pytest.mark.parametrize("case", list(R4_CASES))
def test_r4_thread_mode_reconfiguration_paths_act_after_release(
    thread_mode: tuple[MCPServerRegistry, Env], case: str
) -> None:
    """R4 (FR-R1): complete, rollback (3 branches), remove: no stop / start / emit under L2."""
    registry, env = thread_mode
    action, previous, running, expected = R4_CASES[case]
    _, candidate = _pending(registry, env, previous, running)
    probe = probed(registry, env)

    if action == "complete":
        registry._complete_reconfiguration("A", candidate)  # type: ignore[arg-type]
    elif action == "rollback":
        registry._rollback_reconfiguration("A", candidate, "bind failed")  # type: ignore
    else:
        registry.remove("A")

    assert probe.sites == expected
    assert probe.held_at() == [], f"{case} ran a blocking call or emit under L2"


def test_r4_thread_mode_stop_emits_after_release(
    thread_mode: tuple[MCPServerRegistry, Env],
) -> None:
    """R4 (FR-R1): thread ``stop`` claim emits ``stopped`` outside L2."""
    registry, env = thread_mode
    registry.upsert(proxy_config("A", PORT_A))
    registry._managers["A"] = FakeManager(env, "previous", True)  # type: ignore[assignment]
    probe = probed(registry, env)

    registry.stop("A")

    assert probe.sites == ["emit:A:stopped", "stop_server:previous"]
    assert probe.held_at() == [], "thread stop emitted under L2"


RESTARTING_MSG = "Restarting after unexpected exit (attempt 1/3, delay 0.5s)"
FAILED_MSG = "A on port 18101: unexpected worker exit (exitcode=1)"

R5_CASES: dict[str, tuple[Callable[[MCPServerRegistry], None], tuple[str, str]]] = {
    "unexpected-exit": (
        lambda r: r._on_worker_unexpected_exit("A", 1), ("failed", FAILED_MSG)
    ),
    "restarting": (
        lambda r: r._on_worker_restarting("A", 1, 0.5, -9), ("starting", RESTARTING_MSG)
    ),
    "restarted": (lambda r: r._on_worker_restarted("A", 1), ("running", "")),
}


@pytest.mark.parametrize("case", list(R5_CASES))
def test_r5_worker_callback_emits_after_release(
    proc: tuple[MCPServerRegistry, Env], caplog: pytest.LogCaptureFixture, case: str
) -> None:
    """R5 (FR-R1): worker callbacks with no operation in progress emit outside L2."""
    registry, env = proc
    started(registry, env, "A")
    probe = probed(registry, env)
    deliver, (state, message) = R5_CASES[case]

    with caplog.at_level(logging.INFO, logger=LOGGER):
        deliver(registry)

    assert env.emits("A") == [("emit", "A", state, message)]
    if case == "unexpected-exit":
        assert any(
            r.levelno == logging.ERROR
            and r.getMessage().startswith("mcp_registry_unexpected_child_exit instance_id=A")
            for r in caplog.records
        )
    assert probe.sites == [f"emit:A:{state}"]
    assert probe.held_at() == [], "worker callback emitted under L2"


# ------------------------------------------------------- R6-R8, R12, R13: bounded returns


class Helpers:
    """Helper threads started from inside a held operation; bounded joins only."""

    def __init__(self) -> None:
        self.threads: list[threading.Thread] = []
        self.returned: dict[str, bool] = {}

    def run(self, name: str, target: Callable[[], None], join_s: float = 1.0) -> bool:
        thread = run_thread(target, name)
        self.threads.append(thread)
        thread.join(join_s)
        self.returned[name] = not thread.is_alive()
        return self.returned[name]

    def join_all(self) -> None:
        for thread in self.threads:
            thread.join(10.0)
        assert [t.name for t in self.threads if t.is_alive()] == []


def test_r6_worker_callbacks_do_not_wait_for_a_held_stop(
    proc: tuple[MCPServerRegistry, Env], caplog: pytest.LogCaptureFixture
) -> None:
    """R6 (FR-R5): callbacks for the held instance and another one return while held."""
    registry, env = proc
    started(registry, env, "A", "B")
    helpers = Helpers()

    def held_stop(method: str, runner: Any) -> None:
        if (method, runner.label) == ("runner.stop", "A"):
            helpers.run("same", lambda: registry._on_worker_unexpected_exit("A", 1))
            helpers.run("other", lambda: registry._on_worker_unexpected_exit("B", 1))

    env.on_call = held_stop
    try:
        with caplog.at_level(logging.ERROR, logger=LOGGER):
            registry.stop("A")
    finally:
        helpers.join_all()

    assert helpers.returned == {"same": True, "other": True}, (
        "worker callback blocked behind another operation's runner.stop (L2 held)"
    )
    assert env.emits("A") == [("emit", "A", "stopped", "")]
    assert ("mark_failed", "A", "unexpected worker exit (exitcode=1)") in env.journal
    assert registry.status("A").state == "stopped"
    assert env.emits("B") == [
        ("emit", "B", "failed", "B on port 18102: unexpected worker exit (exitcode=1)")
    ]
    assert "mcp_registry_unexpected_child_exit instance_id=B" in caplog.text


def test_r7_deferred_callback_applied_before_held_stop_raises(
    proc: tuple[MCPServerRegistry, Env], caplog: pytest.LogCaptureFixture
) -> None:
    """R7 (FR-R5): raise path: the deferred emit lands before the exception leaves."""
    registry, env = proc
    started(registry, env, "A")
    env.stop_result["A"] = False
    helpers = Helpers()

    def held_stop(method: str, runner: Any) -> None:
        if (method, runner.label) == ("runner.stop", "A"):
            helpers.run("same", lambda: registry._on_worker_unexpected_exit("A", 1))

    env.on_call = held_stop
    emits_at_raise: list[tuple[Any, ...]] = []
    try:
        with caplog.at_level(logging.ERROR, logger=LOGGER):
            with pytest.raises(RuntimeError, match="cleanup deadline exceeded"):
                try:
                    registry.stop("A")
                except RuntimeError:
                    emits_at_raise.extend(env.emits("A"))
                    raise
    finally:
        helpers.join_all()

    assert helpers.returned == {"same": True}, (
        "worker callback blocked behind the held runner.stop (L2 held)"
    )
    assert emits_at_raise == [
        ("emit", "A", "failed", "Worker cleanup deadline exceeded"),
        ("emit", "A", "failed", FAILED_MSG),
    ]
    assert "mcp_registry_unexpected_child_exit instance_id=A" in caplog.text


def test_r8_other_instance_start_does_not_wait_for_a_held_stop(
    proc: tuple[MCPServerRegistry, Env],
) -> None:
    """R8 (FR-R2): ``start(B)`` while ``stop(A)`` is held returns within the bound."""
    registry, env = proc
    started(registry, env, "A")
    helpers = Helpers()

    def held_stop(method: str, runner: Any) -> None:
        if (method, runner.label) == ("runner.stop", "A"):
            helpers.run("start-B", lambda: registry.start("B"))

    env.on_call = held_stop
    try:
        registry.stop("A")
    finally:
        helpers.join_all()

    assert helpers.returned == {"start-B": True}, "start(B) waited for stop(A) (L2 held)"
    assert registry.status("B").state == "running"
    assert registry.status("A").state == "stopped"


def test_r12_deferred_batch_drains_reentrantly_before_a_queued_operation(
    proc: tuple[MCPServerRegistry, Env], caplog: pytest.LogCaptureFixture
) -> None:
    """R12 (FR-R5, FR-R2a): op, effect 1, nested stop, effect 2, then the queued start."""
    registry, env = proc
    helpers = Helpers()
    queued, slot_threads = threading.Event(), []
    main = threading.get_ident()

    def held_start(method: str, runner: Any) -> None:
        if (method, runner.label) != ("runner.start", "A") or helpers.threads:
            return
        helpers.run("effect-1", lambda: registry._on_worker_restarting("A", 1, 0.5, -9))
        helpers.run("effect-2", lambda: registry._on_worker_unexpected_exit("A", 1))

        def queue_start() -> None:
            queued.set()
            registry.start("A")

        helpers.run("queued-B", queue_start, join_s=0.0)
        assert queued.wait(JOIN_S)

    def on_status(iid: str, state: str, message: str) -> None:
        if message == RESTARTING_MSG and not slot_threads:
            slot_threads.append(threading.get_ident())
            registry.stop("A")

    env.on_call = held_start
    registry.status_changed.connect(on_status, DIRECT)
    try:
        with caplog.at_level(logging.ERROR, logger=LOGGER):
            registry.start("A")
    finally:
        helpers.join_all()

    returned = {k: v for k, v in helpers.returned.items() if k != "queued-B"}
    assert returned == {"effect-1": True, "effect-2": True}, (
        "worker callback blocked behind the held start(A) (L2 held)"
    )
    assert env.journal == [
        ("emit", "A", "starting", ""),
        ("runner.start", "A"),
        ("emit", "A", "running", ""),
        ("emit", "A", "starting", RESTARTING_MSG),
        ("runner.stop", "A"),
        ("emit", "A", "stopped", ""),
        ("mark_failed", "A", "unexpected worker exit (exitcode=1)"),
        ("emit", "A", "starting", ""),
        ("runner.start", "A"),
        ("emit", "A", "running", ""),
    ]
    assert slot_threads == [main], "effect 1 was not applied on the draining thread"


def _daemon_slot(
    registry: MCPServerRegistry, stop_threads: list[int]
) -> Callable[[str, str, str], None]:
    def on_status(iid: str, state: str, message: str) -> None:
        if (iid, state) == ("A", "failed") and not stop_threads:
            stop_threads.append(threading.get_ident())
            registry.stop_all(timeout=1.0)

    return on_status


def test_r13a_drained_failure_slot_stop_all_stops_owner_inline(
    proc: tuple[MCPServerRegistry, Env], caplog: pytest.LogCaptureFixture
) -> None:
    """R13 (a) (K5): a drained ``failed`` reaches a daemon-like ``stop_all`` slot."""
    registry, env = proc
    helpers = Helpers()
    stop_threads: list[int] = []
    op_thread: list[int] = []

    def held_start(method: str, runner: Any) -> None:
        if (method, runner.label) == ("runner.start", "A") and not helpers.threads:
            helpers.run("callback", lambda: registry._on_worker_unexpected_exit("A", 1))

    def op() -> None:
        op_thread.append(threading.get_ident())
        registry.start("A")

    env.on_call = held_start
    registry.status_changed.connect(_daemon_slot(registry, stop_threads), DIRECT)
    with caplog.at_level(logging.INFO, logger=LOGGER):
        thread = run_thread(op, "op-start-A")
        try:
            thread.join(3.0)
            assert not thread.is_alive(), "start(A) did not return within 3 s"
        finally:
            thread.join(10.0)
            helpers.join_all()

    assert helpers.returned == {"callback": True}, (
        "worker callback blocked behind the held start(A) (L2 held)"
    )
    assert TIMED_OUT not in caplog.text, "stop_all waited on the instance its thread owns"
    assert env.of("A") == [
        ("emit", "A", "starting", ""),
        ("runner.start", "A"),
        ("emit", "A", "running", ""),
        ("mark_failed", "A", "unexpected worker exit (exitcode=1)"),
        ("emit", "A", "failed", FAILED_MSG),
        ("runner.stop", "A"),
        ("emit", "A", "stopped", ""),
    ]
    assert stop_threads == op_thread
    assert registry.status("A").state == "stopped"


def test_r13b_own_failed_emit_slot_stop_all_stops_owner_inline(
    proc: tuple[MCPServerRegistry, Env], caplog: pytest.LogCaptureFixture
) -> None:
    """R13 (b) (K5, deliberate FR-R4 change): stop lands inline, before ``start`` returns."""
    registry, env = proc
    env.fail_start.add("A")
    stop_threads: list[int] = []
    runner_stop_threads: list[int] = []
    journal_at_return: list[tuple[Any, ...]] = []

    def on_call(method: str, runner: Any) -> None:
        if method == "runner.stop":
            runner_stop_threads.append(threading.get_ident())

    def op() -> None:
        registry.start("A")
        journal_at_return.extend(env.of("A"))

    env.on_call = on_call
    registry.status_changed.connect(_daemon_slot(registry, stop_threads), DIRECT)
    with caplog.at_level(logging.INFO, logger=LOGGER):
        thread = run_thread(op, "op-start-A")
        try:
            thread.join(3.0)
            assert not thread.is_alive(), "start(A) did not return within 3 s"
        finally:
            thread.join(10.0)

    assert TIMED_OUT not in caplog.text, "stop_all waited on the instance its thread owns"
    assert runner_stop_threads == stop_threads, "stop(A) did not run inline on the owner"
    assert journal_at_return == [
        ("emit", "A", "starting", ""),
        ("runner.start", "A"),
        ("emit", "A", "failed", "A on port 18101: spawn boom"),
        ("runner.stop", "A"),
        ("emit", "A", "stopped", ""),
    ]
    assert registry.status("A").state == "stopped"


# ------------------------------------------------------------------ R9-R11: green guards


def test_r9_same_instance_operations_from_two_threads_serialize(
    proc: tuple[MCPServerRegistry, Env],
) -> None:
    """R9 (FR-R2) green guard: ``start(A)`` waits while ``stop(A)`` is held."""
    registry, env = proc
    started(registry, env, "A")
    entered, release, done = threading.Event(), threading.Event(), threading.Event()

    def held_stop(method: str, runner: Any) -> None:
        if (method, runner.label) == ("runner.stop", "A") and not entered.is_set():
            entered.set()
            release.wait(5.0)

    def second() -> None:
        registry.start("A")
        done.set()

    env.on_call = held_stop
    first = run_thread(lambda: registry.stop("A"), "op-stop-A")
    later: threading.Thread | None = None
    try:
        assert entered.wait(JOIN_S)
        later = run_thread(second, "op-start-A")
        assert not done.wait(0.3), "start(A) interleaved with the held stop(A)"
        release.set()
        assert done.wait(JOIN_S)
    finally:
        release.set()
        first.join(5.0)
        if later is not None:
            later.join(5.0)
    assert not first.is_alive()
    assert [e[2] for e in env.emits("A")] == ["stopped", "starting", "running"]


# FR-R2a end state of this script, measured at HEAD 87f3c970 (Step 3; see 25-failing-repro.md).
R10_HEAD_JOURNAL = [
    ("emit", "A", "starting", ""),
    ("runner.stop", "A"),
    ("emit", "A", "stopped", ""),
    ("runner.start", "A"),
    ("emit", "A", "running", ""),
]


def test_r10_same_thread_nested_stop_from_own_emit_is_reentrant(
    proc: tuple[MCPServerRegistry, Env],
) -> None:
    """R10 (FR-R2a) green guard: end state equals the HEAD measurement."""
    registry, env = proc
    nested: list[int] = []

    def on_status(iid: str, state: str, message: str) -> None:
        if (iid, state) == ("A", "starting") and not nested:
            nested.append(threading.get_ident())
            registry.stop("A")

    registry.status_changed.connect(on_status, DIRECT)
    op_thread: list[int] = []

    def op() -> None:
        op_thread.append(threading.get_ident())
        registry.start("A")

    thread = run_thread(op, "op-start-A")
    thread.join(JOIN_S)
    assert not thread.is_alive(), "nested same-thread stop deadlocked"
    assert nested == op_thread
    assert env.journal == R10_HEAD_JOURNAL
    assert registry.status("A") == registry_module.McpServerStatus("A", "running")
    assert len(env.runners) == 1
    assert registry.runner_for("A") is env.runners[0]
    assert env.runners[0].running is True
    assert "A" not in registry._process_cleanup


def test_r11_slots_may_read_status_and_start_another_instance(
    proc: tuple[MCPServerRegistry, Env],
) -> None:
    """R11 (FR-R6) green guard: slot calls ``status()`` and ``start(B)`` without deadlock."""
    registry, env = proc
    seen: list[str] = []

    def on_status(iid: str, state: str, message: str) -> None:
        if (iid, state) == ("A", "running") and not seen:
            seen.append(registry.status("A").state)
            registry.start("B")

    registry.status_changed.connect(on_status, DIRECT)
    thread = run_thread(lambda: registry.start("A"), "op-start-A")
    thread.join(JOIN_S)
    assert not thread.is_alive(), "slot re-entry deadlocked"
    assert seen == ["running"]
    assert registry.status("B").state == "running"


# ------------------------------------------- R14: liveness reads wait for a reap, L2 free


class _ReapedProcess:
    """Worker process double that a pending reap kills."""

    pid = 4343
    exitcode: int | None = None

    def __init__(self) -> None:
        self.alive = True

    def is_alive(self) -> bool:
        return self.alive


class _ReapOnWait(threading.Event):
    """``reaped`` double: its wait probes L2, then completes the pending reap."""

    def __init__(self, probe: LockProbe, process: _ReapedProcess) -> None:
        super().__init__()
        self._probe = probe
        self._process = process

    def wait(self, timeout: float | None = None) -> bool:
        self._probe("reaped.wait")
        self._process.alive = False
        self._process.exitcode = -9
        self.set()
        return super().wait(timeout)


@pytest.mark.parametrize("operation", ["start", "reconfigure"])
def test_r14_liveness_read_waits_for_reap_with_l2_free(
    proc: tuple[MCPServerRegistry, Env], monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    """R14 (FR-R1, fix loop): a liveness read that waits for a pending reap holds no L2.

    The current runner's ``is_running`` reads a real supervisor whose record has ``reaped``
    cleared (a kill decided, not yet reaped). ``_install_process_runner`` (start) and
    ``_active_process_runner`` (reconfigure) must read it with L2 released.
    """
    from pypost.core.mcp_process_supervisor import McpProcessSupervisor, _WorkerRecord

    registry, env = proc
    started(registry, env, "A")
    old = registry.runner_for("A")
    sup = McpProcessSupervisor()
    sup._monitor_stop.set()
    sup._monitor_thread.join(JOIN_S)
    probe = LockProbe(registry._reconfiguration_lock)
    process = _ReapedProcess()
    reaped = _ReapOnWait(probe, process)
    sup._workers["A"] = _WorkerRecord("A", process, None, state="failed", reaped=reaped)
    calls: list[int] = []

    def is_running() -> bool:
        calls.append(1)
        if operation == "reconfigure" and len(calls) == 1:
            return True  # _reconfigure's own was-active read: reach _active_process_runner
        return sup.is_alive("A") and sup.state("A") == "running"

    old.is_running = is_running  # type: ignore[method-assign]
    monkeypatch.setattr(
        MCPServerRegistry, "_validate_os_port", staticmethod(lambda host, port: None)
    )

    if operation == "start":
        registry.start("A")
        assert registry.runner_for("A") is not old
        assert registry.status("A").state == "running"
    else:
        registry.reconfigure("A", proxy_config("A", PORT_C))
        configuration = registry.configuration("A")
        assert configuration is not None and configuration.port == PORT_C
        assert registry.runner_for("A") is old

    assert reaped.is_set()
    assert probe.sites == ["reaped.wait"]
    assert probe.held_at() == [], f"{operation} waited for a reap while holding L2"


# ------------------------------------- Gate: deferral diagnostics and effect-error containment


def test_gate_defers_logs_and_contains_effect_error(caplog: pytest.LogCaptureFixture) -> None:
    """Step 6: a deferred worker event logs DEBUG after L2 is released; the drain logs once.

    A failing deferred effect logs ``mcp_registry_deferred_worker_event_error`` and the next
    effect in the batch still runs, in arrival order, on the owner's exit.
    """
    lock = threading.RLock()
    gate = InstanceOperationGate(lock)
    applied: list[str] = []
    lock_free_at_log: list[bool] = []

    def failing() -> None:
        applied.append("failing")
        raise RuntimeError("boom")

    class _LockState(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            if record.getMessage().startswith("mcp_registry_worker_event_deferred"):
                lock_free_at_log.append(not lock._is_owned())  # type: ignore[attr-defined]

    def defer(effect: Callable[[], None]) -> None:
        thread = threading.Thread(target=gate.run_or_defer, args=("A", effect))
        thread.start()
        thread.join(JOIN_S)
        assert not thread.is_alive(), "run_or_defer waited for the owner"

    probe_handler = _LockState(level=logging.DEBUG)
    logging.getLogger(LOGGER).addHandler(probe_handler)
    try:
        with caplog.at_level(logging.DEBUG, logger=LOGGER):
            with gate.operation("A"):
                defer(failing)
                defer(lambda: applied.append("second"))
                assert applied == []
    finally:
        logging.getLogger(LOGGER).removeHandler(probe_handler)

    assert applied == ["failing", "second"]
    assert gate.owned_by_current_thread() == frozenset()
    messages = [(r.levelno, r.getMessage()) for r in caplog.records if r.name == LOGGER]
    assert messages == [
        (logging.DEBUG, "mcp_registry_worker_event_deferred instance_id=A queued=1"),
        (logging.DEBUG, "mcp_registry_worker_event_deferred instance_id=A queued=2"),
        (logging.DEBUG, "mcp_registry_deferred_worker_events_applied instance_id=A count=2"),
        (logging.ERROR, "mcp_registry_deferred_worker_event_error instance_id=A"),
    ]
    assert lock_free_at_log == [True, True]


# ------------------------------- R15: a BaseException in a drained effect releases the gate


class _DrainAbort(BaseException):
    """A non-``Exception`` escape (like ``KeyboardInterrupt``) from a deferred effect."""


def test_r15_base_exception_in_drained_effect_releases_the_instance(
    proc: tuple[MCPServerRegistry, Env], monkeypatch: pytest.MonkeyPatch
) -> None:
    """R15 (Step 7 in-task fix): the drain's ``BaseException`` drops ownership.

    A worker callback deferred behind a held ``stop(A)`` raises a ``BaseException`` subclass
    when drained. It propagates out of ``stop`` on the draining thread, and a later
    ``start(A)`` from another thread does not wait forever on the instance gate.
    """
    registry, env = proc
    started(registry, env, "A")
    helpers = Helpers()

    def abort(worker_id: str, exitcode: int | None) -> None:
        raise _DrainAbort("drained effect aborted")

    monkeypatch.setattr(registry, "_handle_worker_unexpected_exit", abort)

    def held_stop(method: str, runner: Any) -> None:
        if (method, runner.label) == ("runner.stop", "A") and not helpers.threads:
            helpers.run("defer", lambda: registry._on_worker_unexpected_exit("A", 1))

    env.on_call = held_stop
    try:
        with pytest.raises(_DrainAbort, match="drained effect aborted"):
            registry.stop("A")
        assert helpers.returned == {"defer": True}
        assert registry.status("A").state == "stopped"
        assert helpers.run("start-A", lambda: registry.start("A")), (
            "start(A) waited on an instance abandoned by the drain"
        )
    finally:
        helpers.join_all()
    assert registry.status("A").state == "running"
    assert registry._operations.owned_by_current_thread() == frozenset()
