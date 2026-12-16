"""Execution-ID and instance-ID propagation tests across MCP IPC, supervisor, and worker.

Covers all 9 named test functions across the 8 scenarios specified in
``ai-tasks/PYPOST-1744/20-architecture.md``:

1. ``MSG_V = 1`` optional ``execution_id`` envelope + ``message_execution_id`` extractor
   and Qt-free module import boundary.
2. ``spawn_worker`` minting and end-to-end ``START`` / ``STARTED`` / ``STOP`` / ``EXITED``
   correlation across supervisor logs, worker logs, and IPC envelopes.
3. ``_attempt_restart`` minting a fresh distinct 16-hex ``execution_id``.
4. Runtime ``update_tools`` (inherited + minted), ``update_variables``, and
   ``_send_heartbeat_probe`` correlation across IPC and logs.
5. Monitor-loop immediate and deferred (``exit_slot.log``) log correlation when bound vs
   unbound, with accurate ``exitcode`` formatting.
6. Forced ``mcp_worker_start_failed`` (Epic AC-3) logging ``instance_id`` and
   ``execution_id`` with isolated ERROR capture.
7. Forced ``mcp_worker_update_tools_failed`` (Epic AC-3) logging ``instance_id`` and
   ``execution_id`` with isolated ERROR capture.
8. Bidirectional ``ACTIVITY_RECORDED`` execution context propagation into supervisor
   ``on_activity`` callback.
9. ``_WorkerSession._uvicorn_args`` 5-tuple (unbound) vs 7-tuple (bound) compatibility.
"""

from __future__ import annotations

import ast
import inspect
import logging
import os
import re
import threading
import time
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from pypost.core import mcp_worker_ipc
from pypost.core import mcp_worker_process as wp
from pypost.core.execution_context import execution_context, get_execution_id
from pypost.core.mcp_activity_log import McpActivityEntry
from pypost.core.mcp_process_supervisor import McpProcessSupervisor, _WorkerRecord
from pypost.models.settings import (
    McpHeartbeatPolicy,
    McpResourceLimitsPolicy,
    McpWorkerRestartPolicy,
)

pytestmark = pytest.mark.timeout(30)

SUPERVISOR_LOGGER = "pypost.core.mcp_process_supervisor"
WORKER_LOGGER = "pypost.core.mcp_worker_process"
HEX16_RE = re.compile(r"^[0-9a-f]{16}$")
WAIT_TIMEOUT_S = 5.0


# ------------------------------------------------------------------ log isolation


class _IsolatedLogCaptureHandler(logging.Handler):
    """In-memory handler that captures formatted records without propagating to root."""

    def __init__(self, level: int) -> None:
        super().__init__(level)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        record.message = record.getMessage()
        self.records.append(record)


@contextmanager
def _capture_isolated_logs(
    logger_name: str,
    *,
    level: int = logging.ERROR,
) -> Iterator[list[logging.LogRecord]]:
    """Capture logs on one logger with propagation disabled to avoid CI pytest.log drift."""
    target_logger = logging.getLogger(logger_name)
    handler = _IsolatedLogCaptureHandler(level)
    previous_propagate = target_logger.propagate
    previous_level = target_logger.level
    target_logger.addHandler(handler)
    target_logger.propagate = False
    if previous_level == logging.NOTSET or previous_level > level:
        target_logger.setLevel(level)
    try:
        yield handler.records
    finally:
        target_logger.removeHandler(handler)
        target_logger.propagate = previous_propagate
        target_logger.setLevel(previous_level)


def _log_messages(records: list[logging.LogRecord]) -> list[str]:
    return [r.getMessage() for r in records]


# ------------------------------------------------------------ in-process IPC fakes


class _InProcessPipe:
    """Thread-safe duplex pipe with condition-backed bounded ``poll`` and message spies."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._p_to_c: deque[dict[str, Any]] = deque()
        self._c_to_p: deque[dict[str, Any]] = deque()
        self._closed = False
        self.parent_sent: list[dict[str, Any]] = []
        self.worker_sent: list[dict[str, Any]] = []

    def send(self, from_parent: bool, message: dict[str, Any]) -> None:
        with self._cond:
            if self._closed:
                raise BrokenPipeError("in-process pipe closed")
            copy = dict(message)
            if from_parent:
                self.parent_sent.append(copy)
                self._p_to_c.append(copy)
            else:
                self.worker_sent.append(copy)
                self._c_to_p.append(copy)
            self._cond.notify_all()

    def poll(self, for_parent: bool, timeout: float = 0.0) -> bool:
        queue = self._c_to_p if for_parent else self._p_to_c
        deadline = time.monotonic() + max(0.0, float(timeout))
        with self._cond:
            while not queue and not self._closed:
                remaining = deadline - time.monotonic()
                if remaining <= 0.0:
                    return False
                self._cond.wait(timeout=remaining)
            if queue:
                return True
            if self._closed:
                raise EOFError("in-process pipe closed")
            return False

    def recv(self, for_parent: bool) -> dict[str, Any]:
        queue = self._c_to_p if for_parent else self._p_to_c
        with self._cond:
            if queue:
                return queue.popleft()
            if self._closed:
                raise EOFError("in-process pipe closed")
            raise EOFError("in-process pipe empty")

    def close(self) -> None:
        with self._cond:
            self._closed = True
            self._cond.notify_all()


class _PipeEndpoint:
    """One side of an ``_InProcessPipe``."""

    def __init__(
        self,
        pipe: _InProcessPipe,
        *,
        is_parent: bool,
        close_is_noop: bool = False,
    ) -> None:
        self._pipe = pipe
        self._is_parent = is_parent
        self._close_is_noop = close_is_noop

    def dup_for_child(self) -> _PipeEndpoint:
        """Create the child-owned handle whose ``close`` closes the channel."""
        return _PipeEndpoint(self._pipe, is_parent=False, close_is_noop=False)

    def send(self, message: dict[str, Any]) -> None:
        self._pipe.send(self._is_parent, message)

    def poll(self, timeout: float = 0.0) -> bool:
        return self._pipe.poll(self._is_parent, timeout)

    def recv(self) -> dict[str, Any]:
        return self._pipe.recv(self._is_parent)

    def close(self) -> None:
        if not self._close_is_noop:
            self._pipe.close()


class _InProcessWorkerProcess:
    """Fake ``multiprocessing.Process`` running ``worker_main`` on a daemon thread."""

    def __init__(
        self,
        *,
        pid: int,
        target: Callable[..., Any],
        args: tuple[Any, ...],
        name: str,
    ) -> None:
        self.pid = pid
        self.name = name
        self.exitcode: int | None = None
        self._target = target
        self._raw_child_handle = args[0]
        self._child_conn = self._raw_child_handle.dup_for_child()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        def _runner() -> None:
            try:
                self._target(self._child_conn)
            finally:
                if self.exitcode is None:
                    self.exitcode = 0

        self._thread = threading.Thread(
            target=_runner,
            name=self.name,
            daemon=True,
        )
        self._thread.start()

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def join(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            bounded = WAIT_TIMEOUT_S if timeout is None else min(timeout, WAIT_TIMEOUT_S)
            self._thread.join(timeout=bounded)

    def terminate(self) -> None:
        self.exitcode = -15
        self._child_conn.close()

    def kill(self) -> None:
        self.exitcode = -9
        self._child_conn.close()


class _InProcessContext:
    """Drop-in replacement for ``multiprocessing.get_context('spawn')``."""

    def __init__(self) -> None:
        self._next_pid = 20001
        self.pipes: list[_InProcessPipe] = []
        self.processes: list[_InProcessWorkerProcess] = []

    def Pipe(self, duplex: bool = True) -> tuple[_PipeEndpoint, _PipeEndpoint]:
        assert duplex is True
        pipe = _InProcessPipe()
        self.pipes.append(pipe)
        parent_conn = _PipeEndpoint(pipe, is_parent=True, close_is_noop=False)
        # Supervisor closes its parent copy of child_conn right after process.start().
        child_handle = _PipeEndpoint(pipe, is_parent=False, close_is_noop=True)
        return parent_conn, child_handle

    def Process(
        self,
        *,
        target: Callable[..., Any],
        args: tuple[Any, ...],
        name: str = "fake-worker",
        daemon: bool = False,
    ) -> _InProcessWorkerProcess:
        del daemon
        pid = self._next_pid
        self._next_pid += 1
        proc = _InProcessWorkerProcess(pid=pid, target=target, args=args, name=name)
        self.processes.append(proc)
        return proc

    def cleanup(self) -> None:
        for pipe in self.pipes:
            pipe.close()
        for proc in self.processes:
            proc.join(timeout=WAIT_TIMEOUT_S)


class _FakeUvicornServer:
    """Fake uvicorn server whose ``should_exit = True`` unblocks the serve thread."""

    def __init__(self) -> None:
        self._exit_event = threading.Event()
        self._should_exit = False

    @property
    def should_exit(self) -> bool:
        return self._should_exit

    @should_exit.setter
    def should_exit(self, value: bool) -> None:
        self._should_exit = bool(value)
        if self._should_exit:
            self._exit_event.set()


def _make_fake_run_uvicorn(
    calls: list[tuple[Any, ...]] | None = None,
) -> Callable[..., None]:
    """Build a socket-free ``_run_uvicorn`` fake that records identity and emits STARTED."""

    def _fake_run_uvicorn(
        impl: Any,
        host: str,
        port: int,
        stop_flag: dict[str, Any],
        send_ipc: Callable[[dict[str, Any]], None],
        instance_id: str | None = None,
        execution_id: str | None = None,
    ) -> None:
        del impl
        if calls is not None:
            calls.append((instance_id, execution_id))
        server = _FakeUvicornServer()
        stop_flag["server"] = server
        payload: dict[str, Any] = {"pid": os.getpid(), "host": host, "port": port}
        if execution_id is not None:
            payload["execution_id"] = execution_id
        send_ipc(mcp_worker_ipc.make_message("STARTED", **payload))
        server._exit_event.wait(timeout=WAIT_TIMEOUT_S)

    return _fake_run_uvicorn


def _stop_monitor_thread_and_rearm(sup: McpProcessSupervisor) -> None:
    """Stop the background monitor loop cleanly while leaving ``_monitor_stop`` unset."""
    sup._monitor_stop.set()
    sup._monitor_thread.join(timeout=WAIT_TIMEOUT_S)
    assert not sup._monitor_thread.is_alive()
    sup._monitor_stop = threading.Event()


# ----------------------------------------------------------- monitor test fakes


class _MonitorFakeProcess:
    """Minimal fake process for synchronous ``_monitor_tick`` tests."""

    def __init__(
        self,
        *,
        pid: int = 4242,
        alive: bool = True,
        exitcode: int | None = None,
    ) -> None:
        self.pid = pid
        self.alive = alive
        self.exitcode = exitcode

    def is_alive(self) -> bool:
        return self.alive

    def terminate(self) -> None:
        self.alive = False
        self.exitcode = -15

    def join(self, timeout: float | None = None) -> None:
        del timeout

    def kill(self) -> None:
        self.alive = False
        self.exitcode = -9


class _MonitorFakeConn:
    """Minimal fake connection for synchronous ``_monitor_tick`` tests."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    def send(self, msg: dict[str, Any]) -> None:
        self.sent.append(msg)

    def close(self) -> None:
        return None


class _ScriptedWorkerConn:
    """Synchronous scripted connection for running ``worker_main`` in the test thread."""

    def __init__(self, incoming: list[dict[str, Any]]) -> None:
        self._incoming = deque(incoming)
        self.sent: list[dict[str, Any]] = []
        self.closed = False

    def poll(self, timeout: float = 0.0) -> bool:
        del timeout
        if not self._incoming:
            raise EOFError("script exhausted")
        return True

    def recv(self) -> dict[str, Any]:
        return self._incoming.popleft()

    def send(self, payload: dict[str, Any]) -> None:
        self.sent.append(dict(payload))

    def close(self) -> None:
        self.closed = True


def _module_imports_pyside6(module: Any) -> bool:
    source_file = inspect.getsourcefile(module)
    assert source_file is not None
    tree = ast.parse(Path(source_file).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "PySide6" or alias.name.startswith("PySide6."):
                    return True
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module == "PySide6" or node.module.startswith("PySide6."):
                return True
    return False


# ------------------------------------------------------------------------ tests


def test_ipc_make_message_optional_execution_id_and_extractor() -> None:
    """Scenario 1: MSG_V=1 envelope omits blank/None execution_id and exports extractor."""
    assert mcp_worker_ipc.MSG_V == 1
    assert mcp_worker_ipc.SUPPORTED_MSG_VERSIONS == frozenset({1})

    assert mcp_worker_ipc.make_message("START") == {"v": 1, "type": "START"}
    assert mcp_worker_ipc.make_message("START", v=2) == {"v": 2, "type": "START"}
    assert mcp_worker_ipc.make_message("START", execution_id=None) == {
        "v": 1,
        "type": "START",
    }
    assert mcp_worker_ipc.make_message("START", execution_id="   ") == {
        "v": 1,
        "type": "START",
    }
    assert mcp_worker_ipc.make_message(
        "START",
        execution_id="  0123456789abcdef  ",
        host="127.0.0.1",
    ) == {
        "v": 1,
        "type": "START",
        "execution_id": "0123456789abcdef",
        "host": "127.0.0.1",
    }

    extract = mcp_worker_ipc.message_execution_id
    assert extract({"v": 1, "type": "START", "execution_id": "  0123456789abcdef  "}) == (
        "0123456789abcdef"
    )
    assert extract({"v": 1, "type": "START"}) is None
    assert extract({"v": 1, "type": "START", "execution_id": None}) is None
    assert extract({"v": 1, "type": "START", "execution_id": "   "}) is None
    assert extract({"v": 1, "type": "START", "execution_id": 12345}) is None
    assert extract({"v": 1, "type": "START", "execution_id": ["abc"]}) is None

    assert not _module_imports_pyside6(mcp_worker_ipc)
    assert not _module_imports_pyside6(wp)


def test_spawn_worker_mints_and_propagates_execution_id_and_instance_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scenario 2: spawn_worker mints 16-hex execution_id and propagates end-to-end."""
    fake_ctx = _InProcessContext()
    uvicorn_calls: list[tuple[Any, ...]] = []
    monkeypatch.setattr(wp, "_run_uvicorn", _make_fake_run_uvicorn(uvicorn_calls))

    sup = McpProcessSupervisor(heartbeat_policy=McpHeartbeatPolicy(enabled=False))
    _stop_monitor_thread_and_rearm(sup)
    sup._ctx = fake_ctx  # type: ignore[assignment]

    try:
        with (
            _capture_isolated_logs(SUPERVISOR_LOGGER, level=logging.DEBUG) as sup_records,
            _capture_isolated_logs(WORKER_LOGGER, level=logging.DEBUG) as wrk_records,
        ):
            sup.spawn_worker(
                "srv-1",
                host="127.0.0.1",
                port=9001,
                tools=[],
                variables={},
                hidden_keys=set(),
                overridable_keys=set(),
                start_timeout=WAIT_TIMEOUT_S,
            )
            record = sup._workers["srv-1"]
            eid = record.execution_id
            assert isinstance(eid, str) and HEX16_RE.fullmatch(eid)

            pipe = fake_ctx.pipes[0]
            start_msgs = [m for m in pipe.parent_sent if m.get("type") == "START"]
            assert len(start_msgs) == 1
            assert start_msgs[0].get("instance_id") == "srv-1"
            assert start_msgs[0].get("execution_id") == eid

            started_msgs = [m for m in pipe.worker_sent if m.get("type") == "STARTED"]
            assert len(started_msgs) == 1
            assert started_msgs[0].get("execution_id") == eid
            assert uvicorn_calls == [("srv-1", eid)]

            assert sup.stop_worker("srv-1", timeout=WAIT_TIMEOUT_S) is True

            stop_msgs = [m for m in pipe.parent_sent if m.get("type") == "STOP"]
            assert len(stop_msgs) == 1
            assert stop_msgs[0].get("execution_id") == eid

            exited_msgs = [m for m in pipe.worker_sent if m.get("type") == "EXITED"]
            assert len(exited_msgs) == 1
            assert exited_msgs[0].get("execution_id") == eid

        sup_msgs = _log_messages(sup_records)
        wrk_msgs = _log_messages(wrk_records)

        assert any(
            "mcp_worker_spawned" in m
            and "instance_id=srv-1" in m
            and f"execution_id={eid}" in m
            for m in sup_msgs
        )
        assert any(
            "mcp_worker_started" in m
            and "instance_id=srv-1" in m
            and f"execution_id={eid}" in m
            for m in sup_msgs
        )
        assert any(
            "mcp_worker_stop_requested" in m
            and "instance_id=srv-1" in m
            and f"execution_id={eid}" in m
            for m in sup_msgs
        )
        assert any(
            "mcp_worker_stop_finished" in m
            and "instance_id=srv-1" in m
            and f"execution_id={eid}" in m
            for m in sup_msgs
        )
        assert any(
            "mcp_worker_template_service_initialized server_type=local "
            f"instance_id=srv-1 execution_id={eid}" in m
            for m in wrk_msgs
        )
    finally:
        sup.shutdown()
        fake_ctx.cleanup()


def test_attempt_restart_mints_distinct_execution_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scenario 3: _attempt_restart mints fresh eid_2 != eid_1 and correlates restart logs."""
    fake_ctx = _InProcessContext()
    monkeypatch.setattr(wp, "_run_uvicorn", _make_fake_run_uvicorn())

    sup = McpProcessSupervisor(heartbeat_policy=McpHeartbeatPolicy(enabled=False))
    _stop_monitor_thread_and_rearm(sup)
    sup._ctx = fake_ctx  # type: ignore[assignment]

    try:
        with (
            _capture_isolated_logs(SUPERVISOR_LOGGER, level=logging.DEBUG) as sup_records,
            _capture_isolated_logs(WORKER_LOGGER, level=logging.DEBUG),
        ):
            sup.spawn_worker(
                "srv-r1",
                host="127.0.0.1",
                port=9002,
                tools=[],
                variables={},
                hidden_keys=set(),
                overridable_keys=set(),
                start_timeout=WAIT_TIMEOUT_S,
            )
            record = sup._workers["srv-r1"]
            eid_1 = record.execution_id
            assert isinstance(eid_1, str) and HEX16_RE.fullmatch(eid_1)

            # Simulate worker generation 1 exiting and scheduling a restart.
            fake_ctx.pipes[0].close()
            fake_ctx.processes[0].join(timeout=WAIT_TIMEOUT_S)
            sup._stop_reader(record)
            with sup._lock:
                record.restarting = True
                record.retry_count = 1
                record.state = "starting"
                record.started_event.clear()
                record.cancel_event.clear()

            sup_records.clear()
            sup._attempt_restart(record)

            eid_2 = record.execution_id
            assert isinstance(eid_2, str) and HEX16_RE.fullmatch(eid_2)
            assert eid_2 != eid_1

            restart_pipe = fake_ctx.pipes[1]
            start_msgs = [m for m in restart_pipe.parent_sent if m.get("type") == "START"]
            assert len(start_msgs) == 1
            assert start_msgs[0].get("instance_id") == "srv-r1"
            assert start_msgs[0].get("execution_id") == eid_2

            started_msgs = [m for m in restart_pipe.worker_sent if m.get("type") == "STARTED"]
            assert len(started_msgs) == 1
            assert started_msgs[0].get("execution_id") == eid_2

        restart_logs = _log_messages(sup_records)
        assert any(
            "mcp_worker_spawned" in m
            and "instance_id=srv-r1" in m
            and f"execution_id={eid_2}" in m
            for m in restart_logs
        )
        assert any(
            "mcp_worker_started" in m
            and "instance_id=srv-r1" in m
            and f"execution_id={eid_2}" in m
            for m in restart_logs
        )
        assert any(
            "mcp_worker_restarted" in m
            and "instance_id=srv-r1" in m
            and f"execution_id={eid_2}" in m
            for m in restart_logs
        )
    finally:
        sup.shutdown()
        fake_ctx.cleanup()


def test_runtime_updates_and_heartbeat_propagate_execution_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scenario 4: update_tools, update_variables, and heartbeat propagate execution_id."""
    fake_ctx = _InProcessContext()
    monkeypatch.setattr(wp, "_run_uvicorn", _make_fake_run_uvicorn())

    sup = McpProcessSupervisor(heartbeat_policy=McpHeartbeatPolicy(enabled=False))
    _stop_monitor_thread_and_rearm(sup)
    sup._ctx = fake_ctx  # type: ignore[assignment]

    applied_cond = threading.Condition()
    applied_msgs: list[dict[str, Any]] = []
    orig_apply = sup._apply_ipc_message

    def _recording_apply(iid: str, msg: Any) -> None:
        orig_apply(iid, msg)
        with applied_cond:
            if isinstance(msg, dict):
                applied_msgs.append(dict(msg))
            applied_cond.notify_all()

    monkeypatch.setattr(sup, "_apply_ipc_message", _recording_apply)

    def _wait_applied_count(
        predicate: Callable[[dict[str, Any]], bool],
        expected: int,
    ) -> list[dict[str, Any]]:
        deadline = time.monotonic() + WAIT_TIMEOUT_S
        with applied_cond:
            while True:
                matches = [m for m in applied_msgs if predicate(m)]
                if len(matches) >= expected:
                    return matches
                remaining = deadline - time.monotonic()
                assert remaining > 0.0, "Timed out waiting for supervisor IPC reply"
                applied_cond.wait(timeout=remaining)

    try:
        with (
            _capture_isolated_logs(SUPERVISOR_LOGGER, level=logging.DEBUG) as sup_records,
            _capture_isolated_logs(WORKER_LOGGER, level=logging.DEBUG) as wrk_records,
        ):
            sup.spawn_worker(
                "srv-ctrl",
                host="127.0.0.1",
                port=9003,
                tools=[],
                variables={},
                hidden_keys=set(),
                overridable_keys=set(),
                start_timeout=WAIT_TIMEOUT_S,
            )
            record = sup._workers["srv-ctrl"]
            pipe = fake_ctx.pipes[0]
            spawn_eid = record.execution_id

            # 1) update_tools inheriting an active execution_context.
            inherited_eid = "1122334455667788"
            with execution_context(inherited_eid):
                assert sup.update_tools("srv-ctrl", []) is True
            tools_acks = _wait_applied_count(
                lambda m: m.get("type") == "ACK" and m.get("correlating") == "UPDATE_TOOLS",
                expected=1,
            )
            update_tools_sent = [
                m for m in pipe.parent_sent if m.get("type") == "UPDATE_TOOLS"
            ]
            assert len(update_tools_sent) == 1
            assert update_tools_sent[0].get("execution_id") == inherited_eid
            assert tools_acks[0].get("execution_id") == inherited_eid

            # 2) update_tools minting a fresh execution_id when unbound.
            assert get_execution_id() is None
            assert sup.update_tools("srv-ctrl", []) is True
            tools_acks = _wait_applied_count(
                lambda m: m.get("type") == "ACK" and m.get("correlating") == "UPDATE_TOOLS",
                expected=2,
            )
            update_tools_sent = [
                m for m in pipe.parent_sent if m.get("type") == "UPDATE_TOOLS"
            ]
            minted_eid = update_tools_sent[1].get("execution_id")
            assert isinstance(minted_eid, str) and HEX16_RE.fullmatch(minted_eid)
            assert minted_eid != inherited_eid
            assert tools_acks[1].get("execution_id") == minted_eid

            # 3) update_variables under active execution_context.
            vars_eid = "aabbccddeeff0011"
            with execution_context(vars_eid):
                sup.update_variables(
                    "srv-ctrl",
                    {"API_HOST": "example.com"},
                    {"SECRET_KEY"},
                    set(),
                )
            var_acks = _wait_applied_count(
                lambda m: m.get("type") == "ACK"
                and m.get("correlating") == "UPDATE_VARIABLES",
                expected=1,
            )
            update_vars_sent = [
                m for m in pipe.parent_sent if m.get("type") == "UPDATE_VARIABLES"
            ]
            assert len(update_vars_sent) == 1
            assert update_vars_sent[0].get("execution_id") == vars_eid
            assert var_acks[0].get("execution_id") == vars_eid

            # 4) _send_heartbeat_probe -> HEARTBEAT_PONG carrying spawn_eid.
            assert isinstance(spawn_eid, str) and HEX16_RE.fullmatch(spawn_eid)
            sup._send_heartbeat_probe(record, time.monotonic())
            pongs = _wait_applied_count(
                lambda m: m.get("type") == "HEARTBEAT_PONG",
                expected=1,
            )
            hb_sent = [m for m in pipe.parent_sent if m.get("type") == "HEARTBEAT"]
            assert len(hb_sent) == 1
            assert hb_sent[0].get("execution_id") == spawn_eid
            assert pongs[0].get("execution_id") == spawn_eid

        sup_msgs = _log_messages(sup_records)
        wrk_msgs = _log_messages(wrk_records)

        assert any(
            "mcp_worker_update_tools_sent instance_id=srv-ctrl tool_count=0 "
            f"execution_id={inherited_eid}" in m
            for m in sup_msgs
        )
        assert any(
            "mcp_worker_update_tools_sent instance_id=srv-ctrl tool_count=0 "
            f"execution_id={minted_eid}" in m
            for m in sup_msgs
        )
        assert any(
            "mcp_worker_ipc_ack" in m
            and "correlating=UPDATE_TOOLS" in m
            and f"execution_id={inherited_eid}" in m
            for m in sup_msgs
        )
        assert any(
            "mcp_worker_ipc_ack" in m
            and "correlating=UPDATE_TOOLS" in m
            and f"execution_id={minted_eid}" in m
            for m in sup_msgs
        )
        assert any(
            "mcp_worker_variables_updated variable_count=1 hidden_count=1 "
            f"instance_id=srv-ctrl execution_id={vars_eid}" in m
            for m in wrk_msgs
        )
        assert any(
            "mcp_worker_ipc_ack" in m
            and "correlating=UPDATE_VARIABLES" in m
            and f"execution_id={vars_eid}" in m
            for m in sup_msgs
        )
        assert any(
            "mcp_worker_heartbeat_pong" in m
            and "instance_id=srv-ctrl" in m
            and f"execution_id={spawn_eid}" in m
            for m in sup_msgs
        )
    finally:
        sup.shutdown()
        fake_ctx.cleanup()


def test_monitor_loop_appends_execution_id_only_when_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scenario 5: monitor immediate & deferred logs append execution_id iff bound."""
    bound_eid = "fedcba9876543210"

    def _run_monitor_scenarios(eid: str | None) -> list[str]:
        sup = McpProcessSupervisor(
            restart_policy=McpWorkerRestartPolicy(
                enabled=True,
                max_retries=3,
                initial_backoff_s=0.25,
                backoff_multiplier=2.0,
                max_backoff_s=8.0,
                healthy_reset_window_s=30.0,
            ),
            resource_limits=McpResourceLimitsPolicy(
                soft_memory_limit_mb=100.0,
                hard_memory_limit_mb=200.0,
                memory_sample_interval_s=1.0,
            ),
            heartbeat_policy=McpHeartbeatPolicy(
                enabled=True,
                interval_s=1.0,
                timeout_s=2.0,
            ),
            rss_sampler=lambda pid: 250.0 if pid == 4204 else None,
        )
        _stop_monitor_thread_and_rearm(sup)
        monkeypatch.setattr(sup, "_attempt_restart", lambda _rec: None)

        now = time.monotonic()

        def _register(
            iid: str,
            *,
            pid: int,
            alive: bool = True,
            exitcode: int | None = None,
            **kwargs: Any,
        ) -> _WorkerRecord:
            rec = _WorkerRecord(
                iid,
                _MonitorFakeProcess(pid=pid, alive=alive, exitcode=exitcode),
                _MonitorFakeConn(),
                execution_id=eid,
                **kwargs,
            )
            with sup._lock:
                sup._workers[iid] = rec
            return rec

        try:
            with _capture_isolated_logs(SUPERVISOR_LOGGER, level=logging.INFO) as records:
                # 1) mcp_worker_restart_counter_reset
                _register(
                    "w-reset",
                    pid=4201,
                    state="running",
                    started_at=now - 60.0,
                    retry_count=2,
                    last_heartbeat_sent_at=now,
                )
                # 2) mcp_worker_unexpected_exit (prior_state=starting)
                _register(
                    "w-start-crash",
                    pid=4202,
                    alive=False,
                    exitcode=2,
                    state="starting",
                )
                # 3) mcp_worker_restart_scheduled (immediate, check 3)
                _register(
                    "w-crash-sched",
                    pid=4203,
                    alive=False,
                    exitcode=1,
                    state="running",
                    started_at=now,
                    retry_count=0,
                )
                # 4) mcp_worker_memory_warning + mcp_worker_memory_exceeded
                _register(
                    "w-mem",
                    pid=4204,
                    state="running",
                    started_at=now,
                    last_rss_sample_at=0.0,
                    last_heartbeat_sent_at=now,
                )
                # 5) mcp_worker_heartbeat_timeout + deferred mcp_worker_restart_scheduled
                _register(
                    "w-hb-sched",
                    pid=4205,
                    state="running",
                    started_at=now,
                    retry_count=0,
                    pending_heartbeat_nonce="nonce-sched",
                    pending_heartbeat_sent_at=now - 5.0,
                )
                # 6) mcp_worker_heartbeat_timeout + deferred mcp_worker_restart_exhausted
                _register(
                    "w-hb-exhaust",
                    pid=4206,
                    state="running",
                    started_at=now,
                    retry_count=3,
                    pending_heartbeat_nonce="nonce-exhaust",
                    pending_heartbeat_sent_at=now - 5.0,
                )
                sup._monitor_tick(now)
                return _log_messages(records)
        finally:
            with _capture_isolated_logs(SUPERVISOR_LOGGER, level=logging.INFO):
                sup.shutdown()

    bound_msgs = _run_monitor_scenarios(bound_eid)
    unbound_msgs = _run_monitor_scenarios(None)

    expected_checks = [
        ("mcp_worker_restart_counter_reset", "instance_id=w-reset"),
        ("mcp_worker_unexpected_exit", "instance_id=w-start-crash"),
        ("mcp_worker_restart_scheduled", "instance_id=w-crash-sched"),
        ("mcp_worker_memory_warning", "instance_id=w-mem"),
        ("mcp_worker_memory_exceeded", "instance_id=w-mem"),
        ("mcp_worker_heartbeat_timeout", "instance_id=w-hb-sched"),
        (
            "mcp_worker_restart_scheduled",
            "instance_id=w-hb-sched",
        ),
        (
            "mcp_worker_restart_exhausted",
            "instance_id=w-hb-exhaust",
        ),
    ]

    for event_prefix, instance_token in expected_checks:
        bound_match = [
            m for m in bound_msgs if event_prefix in m and instance_token in m
        ]
        assert len(bound_match) == 1, (
            f"Expected 1 bound log for {event_prefix} {instance_token}, got {bound_match!r}"
        )
        assert bound_match[0].endswith(f" execution_id={bound_eid}"), (
            f"Bound monitor log missing execution_id suffix: {bound_match[0]!r}"
        )

        unbound_match = [
            m for m in unbound_msgs if event_prefix in m and instance_token in m
        ]
        assert len(unbound_match) == 1, (
            f"Expected 1 unbound log for {event_prefix} {instance_token}, got {unbound_match!r}"
        )
        assert "execution_id=" not in unbound_match[0], (
            f"Unbound monitor log unexpectedly included execution_id: {unbound_match[0]!r}"
        )

    # Verify deferred exit_slot.log lines still format exitcode=-15 accurately.
    deferred_sched = [
        m
        for m in bound_msgs
        if "mcp_worker_restart_scheduled" in m and "instance_id=w-hb-sched" in m
    ][0]
    assert "exitcode=-15 reason=heartbeat_timeout" in deferred_sched
    deferred_exhaust = [
        m
        for m in bound_msgs
        if "mcp_worker_restart_exhausted" in m and "instance_id=w-hb-exhaust" in m
    ][0]
    assert "exitcode=-15" in deferred_exhaust

    assert "execution_id" in {f.name for f in fields(_WorkerRecord)}


def test_forced_mcp_worker_start_failed_logs_instance_id_and_execution_id() -> None:
    """Scenario 6 (Epic AC-3): _run_uvicorn logs instance_id and execution_id on start fail."""

    class _FailingImpl:
        def create_app(self) -> Any:
            raise RuntimeError("boom")

    failing_impl: Any = _FailingImpl()

    # Unbound (5-arg legacy call) must log instance_id=- execution_id=- and omit IPC key.
    sent_unbound: list[dict[str, Any]] = []
    with _capture_isolated_logs(WORKER_LOGGER, level=logging.ERROR) as unbound_records:
        wp._run_uvicorn(
            failing_impl,
            "127.0.0.1",
            0,
            {"stop": False, "server": None},
            sent_unbound.append,
        )

    assert len(unbound_records) == 1
    assert unbound_records[0].getMessage() == (
        "mcp_worker_start_failed instance_id=- execution_id=-"
    )
    assert len(sent_unbound) == 1
    assert sent_unbound[0]["type"] == "START_FAILED"
    assert "execution_id" not in sent_unbound[0]
    assert get_execution_id() is None

    # Bound (7-arg call) must log instance_id=<id> execution_id=<eid> and carry IPC key.
    bound_eid = "deadbeef01234567"
    sent_bound: list[dict[str, Any]] = []
    with _capture_isolated_logs(WORKER_LOGGER, level=logging.ERROR) as bound_records:
        wp._run_uvicorn(
            failing_impl,
            "127.0.0.1",
            0,
            {"stop": False, "server": None},
            sent_bound.append,
            "srv-fail",
            bound_eid,
        )

    assert len(bound_records) == 1
    assert bound_records[0].getMessage() == (
        f"mcp_worker_start_failed instance_id=srv-fail execution_id={bound_eid}"
    )
    assert len(sent_bound) == 1
    assert sent_bound[0]["type"] == "START_FAILED"
    assert sent_bound[0].get("execution_id") == bound_eid
    assert get_execution_id() is None


def test_forced_mcp_worker_update_tools_failed_logs_instance_id_and_execution_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scenario 7 (Epic AC-3): UPDATE_TOOLS failure logs instance_id + execution_id."""
    start_eid = "aaaa1111bbbb2222"
    update_eid = "cccc3333dddd4444"

    class _FailOnSecondRegisterImpl:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            del args, kwargs
            self._calls = 0

        def register_tools(self, tools: Any) -> None:
            del tools
            self._calls += 1
            if self._calls >= 2:
                raise ValueError("bad tool")

    monkeypatch.setattr(wp, "MCPServerImpl", _FailOnSecondRegisterImpl)
    monkeypatch.setattr(wp, "_run_uvicorn", lambda *args, **kwargs: None)

    conn = _ScriptedWorkerConn(
        [
            {
                "v": 1,
                "type": "START",
                "instance_id": "srv-upd",
                "execution_id": start_eid,
                "host": "127.0.0.1",
                "port": 9123,
                "name": "srv-upd",
                "tools": [],
                "variables": {},
                "hidden_keys": [],
                "overridable_keys": [],
            },
            {
                "v": 1,
                "type": "UPDATE_TOOLS",
                "execution_id": update_eid,
                "tools": [],
            },
            {
                "v": 1,
                "type": "STOP",
                "execution_id": start_eid,
            },
        ]
    )

    with _capture_isolated_logs(WORKER_LOGGER, level=logging.ERROR) as err_records:
        wp.worker_main(conn)

    err_msgs = _log_messages(err_records)
    assert err_msgs == [
        "mcp_worker_update_tools_failed "
        f"instance_id=srv-upd execution_id={update_eid} error=ValueError"
    ]

    worker_errors = [m for m in conn.sent if m.get("type") == "WORKER_ERROR"]
    assert len(worker_errors) == 1
    assert worker_errors[0].get("execution_id") == update_eid
    assert "update_tools failed: ValueError" in str(worker_errors[0].get("message"))
    assert get_execution_id() is None


def test_activity_recorded_propagates_execution_id_to_supervisor_callback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scenario 8a: ACTIVITY_RECORDED carries active execution_id into on_activity."""
    captured_logs: list[Any] = []

    class _CapturingImpl:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            del args
            captured_logs.append(kwargs["activity_log"])

    monkeypatch.setattr(wp, "MCPServerImpl", _CapturingImpl)

    sent: list[dict[str, Any]] = []
    with _capture_isolated_logs(WORKER_LOGGER, level=logging.DEBUG):
        wp._build_impl(
            {"v": 1, "type": "START", "instance_id": "srv-act", "name": "srv-act"},
            wp._SnapshotStore({}, set(), set()),
            sent.append,
        )
    assert len(captured_logs) == 1
    worker_activity_log = captured_logs[0]

    entry = McpActivityEntry(
        id="act-1",
        timestamp=datetime.now(timezone.utc),
        operation="call_tool",
        outcome="success",
        tool_name="ping",
    )
    call_eid = "0f1e2d3c4b5a6978"
    record_eid = "9988776655443322"

    # Worker side: bound execution_context attaches execution_id; unbound omits it.
    with execution_context(call_eid):
        worker_activity_log.append(entry)
    assert len(sent) == 1
    assert sent[0]["type"] == "ACTIVITY_RECORDED"
    assert sent[0].get("execution_id") == call_eid

    assert get_execution_id() is None
    worker_activity_log.append(entry)
    assert len(sent) == 2
    assert sent[1]["type"] == "ACTIVITY_RECORDED"
    assert "execution_id" not in sent[1]

    # Supervisor side: _apply_ipc_message binds optional_execution_context around on_activity.
    observed: list[tuple[str, str, str | None]] = []

    def _on_activity(iid: str, act_entry: McpActivityEntry) -> None:
        observed.append((iid, act_entry.id, get_execution_id()))

    sup = McpProcessSupervisor(
        on_activity=_on_activity,
        heartbeat_policy=McpHeartbeatPolicy(enabled=False),
    )
    _stop_monitor_thread_and_rearm(sup)

    try:
        rec_bound = _WorkerRecord(
            "srv-act",
            _MonitorFakeProcess(),
            _MonitorFakeConn(),
            execution_id=record_eid,
        )
        rec_unbound = _WorkerRecord(
            "srv-unb",
            _MonitorFakeProcess(),
            _MonitorFakeConn(),
            execution_id=None,
        )
        with sup._lock:
            sup._workers["srv-act"] = rec_bound
            sup._workers["srv-unb"] = rec_unbound

        with _capture_isolated_logs(SUPERVISOR_LOGGER, level=logging.DEBUG):
            # 1) Envelope execution_id takes precedence over record.execution_id.
            sup._apply_ipc_message("srv-act", sent[0])
            assert observed[-1] == ("srv-act", "act-1", call_eid)
            assert get_execution_id() is None

            # 2) Envelope without execution_id falls back to record.execution_id.
            sup._apply_ipc_message("srv-act", sent[1])
            assert observed[-1] == ("srv-act", "act-1", record_eid)
            assert get_execution_id() is None

            # 3) Both envelope and record.execution_id are None -> remains unbound.
            sup._apply_ipc_message("srv-unb", sent[1])
            assert observed[-1] == ("srv-unb", "act-1", None)
            assert get_execution_id() is None
    finally:
        sup.shutdown()


def test_uvicorn_args_keeps_5_tuple_when_unbound_and_7_tuple_when_bound() -> None:
    """Scenario 8b: _WorkerSession._uvicorn_args returns 5-tuple unbound, 7-tuple bound."""
    session = wp._WorkerSession(conn=object())
    dummy_impl: Any = object()

    args_unbound = session._uvicorn_args(dummy_impl, "127.0.0.1", 8080)
    assert len(args_unbound) == 5
    assert args_unbound == (dummy_impl, "127.0.0.1", 8080, session.stop_flag, session.send)

    session.instance_id = "srv-7"
    session.execution_id = "0123456789abcdef"
    args_both = session._uvicorn_args(dummy_impl, "127.0.0.1", 8080)
    assert len(args_both) == 7
    assert args_both == (
        dummy_impl,
        "127.0.0.1",
        8080,
        session.stop_flag,
        session.send,
        "srv-7",
        "0123456789abcdef",
    )

    session.instance_id = "srv-7"
    session.execution_id = None
    args_iid_only = session._uvicorn_args(dummy_impl, "127.0.0.1", 8080)
    assert len(args_iid_only) == 7
    assert args_iid_only[5:] == ("srv-7", None)

    session.instance_id = None
    session.execution_id = "0123456789abcdef"
    args_eid_only = session._uvicorn_args(dummy_impl, "127.0.0.1", 8080)
    assert len(args_eid_only) == 7
    assert args_eid_only[5:] == (None, "0123456789abcdef")
