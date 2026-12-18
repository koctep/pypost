"""Process table and SIGTERM→SIGKILL reclamation for MCP workers (PYPOST-1439)."""

from __future__ import annotations

import logging
import multiprocessing
import os
import threading
import time
import uuid
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Callable, Literal, TypeVar

from pypost.core.execution_context import (
    execution_id_or_dash,
    execution_id_suffix,
    get_execution_id,
    new_execution_id,
    optional_execution_context,
)
from pypost.core.mcp_activity_log import McpActivityEntry
from pypost.core.mcp_worker_ipc import (
    McpProtocolVersionError,
    decode_activity_entry,
    encode_tools,
    make_message,
    message_execution_id,
    validate_message_version,
)
from pypost.core.mcp_worker_process import worker_main
from pypost.core.safe_traceback import safe_traceback
from pypost.models.settings import (
    McpHeartbeatPolicy,
    McpResourceLimitsPolicy,
    McpWorkerRestartPolicy,
)

logger = logging.getLogger(__name__)

WorkerState = Literal["starting", "running", "failed", "stopped"]
_T = TypeVar("_T")


class McpAdmissionError(ValueError):
    """Raised when an MCP worker spawn or restart request violates admission limits."""


def get_process_rss_mb(pid: int) -> float | None:
    """Sample resident memory in megabytes from /proc/{pid}/status on Linux."""
    try:
        with open(f"/proc/{pid}/status", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    parts = line.split()
                    if len(parts) >= 2:
                        return float(parts[1]) / 1024.0
    except (FileNotFoundError, ProcessLookupError, PermissionError, OSError, ValueError):
        return None
    return None


# Aligned with adaptive join / evaluation §4.1.
DEFAULT_STOP_BUDGET_S = 2.0

# Same family as PYPOST_MCP_TEST_ECHO_VARS — must be set for DEBUG_* IPC.
_ALLOW_DEBUG_IPC_ENV = "PYPOST_MCP_ALLOW_DEBUG_IPC"


@dataclass
class _WorkerSpawnSpec:
    host: str
    port: int
    tools: list[Any]
    variables: dict[str, str]
    hidden_keys: set[str]
    overridable_keys: set[str]
    name: str | None = None
    start_timeout: float = 15.0
    server_type: Literal["local", "proxy"] = "local"
    upstream_url: str | None = None
    upstream_transport: Literal["streamable_http", "sse"] = "streamable_http"
    headers: dict[str, str] = field(default_factory=dict)
    timeout: float = 30.0


def _set_event() -> threading.Event:
    """A new event that is already set (``_WorkerRecord.reaped``: no reap pending)."""
    event = threading.Event()
    event.set()
    return event


@dataclass
class _WorkerRecord:
    instance_id: str
    process: Any
    parent_conn: Any
    spec: _WorkerSpawnSpec | None = None
    state: WorkerState = "starting"
    last_error: str | None = None
    started_event: threading.Event = field(default_factory=threading.Event)
    reader_stop: threading.Event = field(default_factory=threading.Event)
    reader_thread: threading.Thread | None = None
    started_at: float | None = None
    retry_count: int = 0
    next_retry_deadline: float | None = None
    restarting: bool = False
    cancel_event: threading.Event = field(default_factory=threading.Event)
    last_rss_sample_at: float = 0.0
    soft_limit_warned: bool = False
    rss_mb: float | None = None
    last_heartbeat_sent_at: float = 0.0
    last_heartbeat_pong_at: float = 0.0
    pending_heartbeat_nonce: str | None = None
    pending_heartbeat_sent_at: float = 0.0
    # Cleared while a kill decided under the lock is still running after its release;
    # state readers wait for it, so they never see the decision before the reap (PYPOST-1647).
    reaped: threading.Event = field(default_factory=_set_event)
    execution_id: str | None = None


def _escalate_kill(process: Any) -> None:
    """Terminate, then kill, a condemned worker process unless already closed."""
    try:
        if process.is_alive():
            process.terminate()
            process.join(timeout=0.2)
            if process.is_alive():
                process.kill()
                process.join(timeout=0.2)
    except (OSError, ValueError):
        pass


@dataclass
class _ExitSlot:
    """Exitcode of a worker for the tick fan-out, filled after any kill escalation.

    ``log`` is a ``(level, format, args)`` line whose last argument, the exitcode, is
    appended once the slot is filled (PYPOST-1647 FR-S3).
    """

    value: int | None = None
    log: tuple[int, str, tuple[Any, ...]] | None = None


class _CondemnedProcesses:
    """Kill escalations decided under the supervisor lock, run after it is released.

    Enter it before the lock (``with condemned, lock:``) so ``__exit__`` runs once the lock
    is free, on a normal exit and on a raise (PYPOST-1647 FR-S1, FR-S5). It never suppresses
    an exception.
    """

    def __init__(self) -> None:
        self._queue: list[tuple[Any, _ExitSlot, threading.Event]] = []

    def __enter__(self) -> _CondemnedProcesses:
        return self

    def add(self, process: Any, reaped: threading.Event) -> _ExitSlot:
        """Queue ``process`` for escalation; return the slot that receives its exitcode.

        ``reaped`` is cleared now (under the lock) and set once the escalation is done.
        """
        reaped.clear()
        slot = _ExitSlot()
        self._queue.append((process, slot, reaped))
        return slot

    def __exit__(self, *exc_info: object) -> None:
        try:
            for process, slot, reaped in self._queue:
                _reap_condemned(process, slot, reaped)
        finally:
            # Never leave a reader waiting, whatever escaped above.
            for _process, _slot, reaped in self._queue:
                reaped.set()


def _reap_condemned(process: Any, slot: _ExitSlot, reaped: threading.Event) -> None:
    """Escalate one condemned process, fill its slot, log its line, then release readers.

    An error is logged and contained, so the remaining queued kills still run (FR-S5).
    """
    try:
        _escalate_kill(process)
        slot.value = process.exitcode
        if slot.log is not None:
            level, fmt, args = slot.log
            logger.log(level, fmt, *args, slot.value)
    # Last-resort boundary: continue reaping the queue after one failure.
    except Exception:
        logger.exception(
            "mcp_worker_condemned_reap_error pid=%s", getattr(process, "pid", None)
        )
    finally:
        reaped.set()


@dataclass
class _MonitorTick:
    """Decisions of one ``_monitor_loop`` tick: made under ``_lock``, acted on after it."""

    now: float
    condemned: _CondemnedProcesses
    unexpected: list[tuple[str, _ExitSlot]] = field(default_factory=list)
    restarting_events: list[tuple[str, int, float, _ExitSlot]] = field(default_factory=list)
    restart_attempts: list[_WorkerRecord] = field(default_factory=list)
    readers_to_stop: list[_WorkerRecord] = field(default_factory=list)


class McpProcessSupervisor:
    """Owns child PIDs, IPC pipes, and stop escalation for process-mode MCP."""

    def __init__(
        self,
        *,
        on_unexpected_exit: Callable[[str, int | None], None] | None = None,
        on_worker_restarting: Callable[[str, int, float, int | None], None] | None = None,
        on_worker_restarted: Callable[[str, int], None] | None = None,
        on_activity: Callable[[str, McpActivityEntry], None] | None = None,
        restart_policy: McpWorkerRestartPolicy | None = None,
        resource_limits: McpResourceLimitsPolicy | None = None,
        heartbeat_policy: McpHeartbeatPolicy | None = None,
        rss_sampler: Callable[[int], float | None] | None = None,
        stop_budget_s: float = DEFAULT_STOP_BUDGET_S,
    ) -> None:
        self._ctx = multiprocessing.get_context("spawn")
        self._workers: dict[str, _WorkerRecord] = {}
        self._lock = threading.RLock()
        self._on_unexpected_exit = on_unexpected_exit
        self._on_worker_restarting = on_worker_restarting
        self._on_worker_restarted = on_worker_restarted
        self._on_activity = on_activity
        self._restart_policy = (
            restart_policy.model_copy()
            if restart_policy is not None
            else McpWorkerRestartPolicy()
        )
        self._resource_limits = (
            resource_limits.model_copy()
            if resource_limits is not None
            else McpResourceLimitsPolicy()
        )
        self._heartbeat_policy = (
            heartbeat_policy.model_copy()
            if heartbeat_policy is not None
            else McpHeartbeatPolicy()
        )
        self._memory_sampler: Callable[[int], float | None] = (
            rss_sampler if rss_sampler is not None else get_process_rss_mb
        )
        self._stop_budget_s = stop_budget_s
        self._monitor_stop = threading.Event()
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            name="mcp-process-supervisor",
            daemon=True,
        )
        self._monitor_thread.start()

    @property
    def restart_policy(self) -> McpWorkerRestartPolicy:
        return self._restart_policy

    @property
    def resource_limits(self) -> McpResourceLimitsPolicy:
        return self._resource_limits

    @property
    def heartbeat_policy(self) -> McpHeartbeatPolicy:
        return self._heartbeat_policy

    def _check_admission(self, instance_id: str, is_restart: bool = False) -> None:
        policy = self._resource_limits
        with self._lock:
            # Active workers are those in starting/running states or currently restarting.
            # When checking admission for a restarting worker, exclude itself.
            other_active = [
                r for iid, r in self._workers.items()
                if iid != instance_id and (r.state in ("starting", "running") or r.restarting)
            ]
            active_count = len(other_active) + 1  # including the candidate worker

            if policy.max_process_workers > 0 and active_count > policy.max_process_workers:
                action = "restart" if is_restart else "spawn"
                reason = (
                    f"Cannot {action} worker '{instance_id}': "
                    f"active worker limit ({policy.max_process_workers}) reached"
                )
                if not is_restart:
                    logger.warning(
                        "mcp_worker_spawn_admission_rejected instance_id=%s reason=%s",
                        instance_id,
                        reason,
                    )
                raise McpAdmissionError(reason)

            if policy.max_total_rss_mb > 0.0:
                # Sum RSS of active workers (or default estimate if not sampled yet)
                current_rss = 0.0
                for r in other_active:
                    if r.rss_mb is not None:
                        current_rss += r.rss_mb
                    else:
                        current_rss += policy.default_worker_rss_estimate_mb
                projected_mb = current_rss + policy.default_worker_rss_estimate_mb
                if projected_mb > policy.max_total_rss_mb:
                    action = "restart" if is_restart else "spawn"
                    reason = (
                        f"Cannot {action} worker '{instance_id}': "
                        f"projected memory budget ({projected_mb:.1f} MB) "
                        f"exceeds maximum ({policy.max_total_rss_mb:.1f} MB)"
                    )
                    if not is_restart:
                        logger.warning(
                            "mcp_worker_spawn_admission_rejected instance_id=%s reason=%s",
                            instance_id,
                            reason,
                        )
                    raise McpAdmissionError(reason)

    def is_restarting(self, instance_id: str) -> bool:
        with self._lock:
            record = self._workers.get(instance_id)
            return bool(record is not None and record.restarting)

    def retry_count(self, instance_id: str) -> int:
        with self._lock:
            record = self._workers.get(instance_id)
            return 0 if record is None else record.retry_count

    def spawn_worker(
        self,
        instance_id: str,
        *,
        host: str,
        port: int,
        tools: list[Any],
        variables: dict[str, str],
        hidden_keys: set[str],
        overridable_keys: set[str],
        name: str | None = None,
        start_timeout: float = 15.0,
        server_type: Literal["local", "proxy"] = "local",
        upstream_url: str | None = None,
        upstream_transport: Literal["streamable_http", "sse"] = "streamable_http",
        headers: dict[str, str] | None = None,
        timeout: float = 30.0,
    ) -> None:
        """Spawn a headless worker and wait until STARTED or START_FAILED."""
        spec = _WorkerSpawnSpec(
            host=host,
            port=port,
            tools=deepcopy(list(tools)),
            variables=dict(variables),
            hidden_keys=set(hidden_keys),
            overridable_keys=set(overridable_keys),
            name=name,
            start_timeout=start_timeout,
            server_type=server_type,
            upstream_url=upstream_url,
            upstream_transport=upstream_transport,
            headers=dict(headers or {}),
            timeout=timeout,
        )
        with self._lock:
            existing = self._workers.get(instance_id)
            if existing is not None and existing.process.is_alive():
                raise RuntimeError(
                    f"MCP worker already running for instance {instance_id}"
                )
            self._check_admission(instance_id, is_restart=False)
            exec_id = new_execution_id()
            parent_conn, child_conn = self._ctx.Pipe(duplex=True)
            process = self._ctx.Process(
                target=worker_main,
                args=(child_conn,),
                name=f"mcp-worker-{instance_id}",
                daemon=False,
            )
            record = _WorkerRecord(
                instance_id=instance_id,
                process=process,
                parent_conn=parent_conn,
                spec=spec,
                execution_id=exec_id,
            )
            self._workers[instance_id] = record
            process.start()
            logger.info(
                "mcp_worker_spawned instance_id=%s pid=%s host=%s port=%d "
                "tool_count=%d execution_id=%s",
                instance_id,
                process.pid,
                host,
                port,
                len(tools),
                exec_id,
            )
            # Parent owns parent_conn; close child's end in parent after start.
            try:
                child_conn.close()
            except OSError:
                pass
            self._start_reader(record)

        start_msg = make_message(
            "START",
            execution_id=exec_id,
            instance_id=instance_id,
            host=host,
            port=port,
            name=name or instance_id,
            tools=encode_tools(tools),
            variables=dict(variables),
            hidden_keys=list(hidden_keys),
            overridable_keys=list(overridable_keys),
            server_type=server_type,
            upstream_url=upstream_url,
            upstream_transport=upstream_transport,
            headers=dict(headers or {}),
            timeout=timeout,
        )
        self._send(instance_id, start_msg)
        try:
            self._wait_started(instance_id, timeout=start_timeout)
        # Last-resort boundary: stop a failed launch before re-raising.
        except Exception:
            self.stop_worker(instance_id)
            raise

    def update_tools(self, instance_id: str, tools: list[Any]) -> bool:
        """Send UPDATE_TOOLS to a running worker; return False if unavailable."""
        with self._lock:
            record = self._workers.get(instance_id)
            if record is None:
                return False
            if record.spec is not None:
                record.spec.tools = deepcopy(list(tools))
            if record.restarting:
                return True
            if (
                record.state != "running"
                or not record.process.is_alive()
            ):
                return False
            conn = record.parent_conn
        exec_id = get_execution_id() or new_execution_id()
        try:
            payload = make_message(
                "UPDATE_TOOLS",
                execution_id=exec_id,
                tools=encode_tools(tools),
            )
            conn.send(payload)
            logger.debug(
                "mcp_worker_update_tools_sent instance_id=%s tool_count=%d "
                "execution_id=%s",
                instance_id,
                len(tools),
                exec_id,
            )
            return True
        except (BrokenPipeError, OSError, EOFError, ValueError, TypeError):
            logger.warning(
                "mcp_worker_update_tools_send_failed instance_id=%s "
                "execution_id=%s",
                instance_id,
                exec_id,
            )
            return False

    def update_variables(
        self,
        instance_id: str,
        variables: dict[str, str],
        hidden_keys: set[str],
        overridable_keys: set[str],
    ) -> None:
        with self._lock:
            record = self._workers.get(instance_id)
            if record is None:
                raise KeyError(f"Unknown MCP worker: {instance_id}")
            if record.spec is not None:
                record.spec.variables = dict(variables)
                record.spec.hidden_keys = set(hidden_keys)
                record.spec.overridable_keys = set(overridable_keys)
            if (
                record.restarting
                or record.state != "running"
                or not record.process.is_alive()
            ):
                return
            conn = record.parent_conn
        exec_id = get_execution_id() or new_execution_id()
        try:
            conn.send(
                make_message(
                    "UPDATE_VARIABLES",
                    execution_id=exec_id,
                    variables=dict(variables),
                    hidden_keys=list(hidden_keys),
                    overridable_keys=list(overridable_keys),
                )
            )
        except (BrokenPipeError, OSError, EOFError):
            logger.warning(
                "mcp_worker_update_variables_send_failed instance_id=%s "
                "execution_id=%s",
                instance_id,
                exec_id,
            )

    def send_debug_opcode(self, instance_id: str, opcode: str) -> None:
        """Send a test-only DEBUG_* opcode to the child.

        Rejected unless ``PYPOST_MCP_ALLOW_DEBUG_IPC=1`` is set in this process.
        """
        if opcode not in ("DEBUG_ABORT", "DEBUG_HANG"):
            raise ValueError(f"Unsupported debug opcode: {opcode}")
        if os.environ.get(_ALLOW_DEBUG_IPC_ENV) != "1":
            raise RuntimeError(
                f"{_ALLOW_DEBUG_IPC_ENV}=1 required to send {opcode}"
            )
        self._send(instance_id, make_message(opcode))  # type: ignore[arg-type]

    def is_alive(self, instance_id: str) -> bool:
        return self._read_reaped(
            instance_id, lambda record: record is not None and bool(record.process.is_alive())
        )

    def state(self, instance_id: str) -> WorkerState | None:
        return self._read_reaped(
            instance_id, lambda record: None if record is None else record.state
        )

    def last_error(self, instance_id: str) -> str | None:
        return self._read_reaped(
            instance_id, lambda record: None if record is None else record.last_error
        )

    def _read_reaped(
        self, instance_id: str, read: Callable[[_WorkerRecord | None], _T]
    ) -> _T:
        """Apply ``read`` under the lock once no kill decided for the record is pending.

        The monitor decides a kill under the lock and reaps after releasing it. As when the
        kill ran under the lock, a reader never sees that decision with the process still
        alive: it waits, without the lock, for the bounded escalation (PYPOST-1647).

        Must not run on the monitor thread between ``_CondemnedProcesses.add`` and its
        ``__exit__`` (for example from a memory sampler): it would wait for its own reap.
        Callers should not hold the registry lock either, so the wait never stalls it.
        """
        while True:
            with self._lock:
                record = self._workers.get(instance_id)
                if record is None or record.reaped.is_set():
                    return read(record)
                reaped = record.reaped
            reaped.wait()

    def stop_worker(
        self,
        instance_id: str,
        timeout: float | None = None,
    ) -> bool:
        """STOP → join → terminate → kill within the stop budget."""
        budget = self._stop_budget_s if timeout is None else timeout
        deadline = time.monotonic() + budget
        with self._lock:
            record = self._workers.get(instance_id)
            if record is None:
                return True
            exec_id = record.execution_id
            record.cancel_event.set()
            record.next_retry_deadline = None
            if record.restarting:
                logger.info(
                    "mcp_worker_restart_cancelled instance_id=%s attempt=%d "
                    "reason=operator_stop%s",
                    instance_id,
                    record.retry_count,
                    execution_id_suffix(exec_id),
                )
                record.restarting = False
            process = record.process
            parent_conn = record.parent_conn

        if process is not None and process.is_alive():
            logger.info(
                "mcp_worker_stop_requested instance_id=%s pid=%s budget_s=%.3f%s",
                instance_id,
                process.pid,
                budget,
                execution_id_suffix(exec_id),
            )
            try:
                parent_conn.send(make_message("STOP", execution_id=exec_id))
            except (BrokenPipeError, OSError, EOFError):
                pass

            remaining = max(0.0, deadline - time.monotonic())
            process.join(timeout=remaining)

            if process.is_alive():
                logger.warning(
                    "mcp_worker_terminate instance_id=%s pid=%s signal=SIGTERM%s",
                    instance_id,
                    process.pid,
                    execution_id_suffix(exec_id),
                )
                try:
                    process.terminate()
                except (OSError, ValueError):
                    pass
                remaining = max(0.0, deadline - time.monotonic())
                process.join(timeout=max(remaining, 0.05))

            if process.is_alive():
                logger.warning(
                    "mcp_worker_kill instance_id=%s pid=%s signal=SIGKILL%s",
                    instance_id,
                    process.pid,
                    execution_id_suffix(exec_id),
                )
                try:
                    process.kill()
                except (OSError, ValueError):
                    pass
                remaining = max(0.0, deadline - time.monotonic())
                process.join(timeout=max(remaining, 0.05))

        stopped_cleanly = process is None or not process.is_alive()
        logger.info(
            "mcp_worker_stop_finished instance_id=%s pid=%s alive=%s "
            "exitcode=%s%s",
            instance_id,
            process.pid if process is not None else None,
            process.is_alive() if process is not None else False,
            process.exitcode if process is not None else None,
            execution_id_suffix(exec_id),
        )

        with self._lock:
            if stopped_cleanly:
                record = self._workers.pop(instance_id, None)
            else:
                record.state = "failed"
                record.last_error = "worker stop deadline exceeded"
                return False
            if record is not None:
                record.state = "stopped"
        # Join reader / close Pipe outside the process-table lock so
        # _apply_ipc_message cannot deadlock waiting for the same lock.
        if record is not None:
            self._stop_reader(record)
        return stopped_cleanly

    def shutdown(self) -> None:
        self._monitor_stop.set()
        with self._lock:
            for record in self._workers.values():
                record.cancel_event.set()
                record.next_retry_deadline = None
                if record.restarting:
                    logger.info(
                        "mcp_worker_restart_cancelled instance_id=%s "
                        "attempt=%d reason=supervisor_shutdown%s",
                        record.instance_id,
                        record.retry_count,
                        execution_id_suffix(record.execution_id),
                    )
                    record.restarting = False
        ids = list(self._workers.keys())
        for instance_id in ids:
            try:
                self.stop_worker(instance_id)
            # Last-resort boundary: continue shutdown for remaining workers.
            except Exception:
                logger.exception(
                    "mcp_supervisor_shutdown_error instance_id=%s", instance_id
                )
        if (
            self._monitor_thread.is_alive()
            and threading.current_thread() != self._monitor_thread
        ):
            self._monitor_thread.join(timeout=1.0)

    def _send(self, instance_id: str, message: dict[str, Any]) -> None:
        with self._lock:
            record = self._workers.get(instance_id)
            if record is None:
                raise KeyError(f"Unknown MCP worker: {instance_id}")
            conn = record.parent_conn
        try:
            conn.send(message)
        except (BrokenPipeError, OSError, EOFError) as exc:
            raise RuntimeError(
                f"IPC send failed for MCP worker {instance_id}"
            ) from exc

    def _wait_started(self, instance_id: str, timeout: float) -> None:
        """Wait for STARTED/START_FAILED via the dedicated reader (no Pipe drain)."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                record = self._workers.get(instance_id)
                if record is None:
                    raise RuntimeError(f"MCP worker vanished: {instance_id}")
                if record.state == "running":
                    return
                if record.state == "failed":
                    raise RuntimeError(
                        record.last_error or f"MCP worker failed: {instance_id}"
                    )
                if not record.process.is_alive() and record.state == "starting":
                    exitcode = record.process.exitcode
                    record.state = "failed"
                    record.last_error = (
                        f"worker exited during start (exitcode={exitcode})"
                    )
                    raise RuntimeError(record.last_error)
                started_event = record.started_event
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            started_event.wait(timeout=min(0.1, remaining))
        raise TimeoutError(
            f"MCP worker {instance_id} did not report STARTED within {timeout}s"
        )

    def _start_reader(self, record: _WorkerRecord) -> None:
        """Start a dedicated demux thread that alone owns poll+recv on the Pipe."""
        thread = threading.Thread(
            target=self._reader_loop,
            args=(record.instance_id, record.parent_conn, record.reader_stop),
            name=f"mcp-ipc-reader-{record.instance_id}",
            daemon=True,
        )
        record.reader_thread = thread
        thread.start()

    def _stop_reader(self, record: _WorkerRecord) -> None:
        """Signal stop and join; must not run while holding ``_lock``."""
        record.reader_stop.set()
        # Closing the Pipe unblocks poll/recv so join cannot stall forever.
        try:
            record.parent_conn.close()
        # stop_worker and _fan_out_tick close outside the lock. A double close
        # can pass None to os.close and raise TypeError on the monitor thread.
        except (OSError, TypeError):
            pass
        thread = record.reader_thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.0)
        record.reader_thread = None

    def _reader_loop(
        self,
        instance_id: str,
        conn: Any,
        stop_event: threading.Event,
    ) -> None:
        """Single-threaded Pipe ownership: poll+recv never races another drain."""
        while not stop_event.is_set():
            try:
                if not conn.poll(0.1):
                    continue
                message = conn.recv()
            except (EOFError, OSError, BrokenPipeError):
                break
            # Last-resort boundary: report reader failure before exiting.
            except Exception:
                logger.exception(
                    "mcp_ipc_reader_error instance_id=%s", instance_id
                )
                break
            self._apply_ipc_message(instance_id, message)

    def _apply_ipc_message(self, instance_id: str, message: Any) -> None:
        if not isinstance(message, dict):
            return
        try:
            validate_message_version(message)
        except McpProtocolVersionError as exc:
            logger.error(
                "mcp_supervisor_ipc_version_rejected instance_id=%s received_v=%s "
                "supported=%s error=%s",
                instance_id,
                getattr(exc, "received_v", None),
                getattr(exc, "supported_versions", None),
                exc,
            )
            with self._lock:
                record = self._workers.get(instance_id)
                if record is None:
                    return
                if record.state == "starting":
                    record.state = "failed"
                    record.last_error = (
                        f"Incompatible IPC protocol version: {exc}"
                    )
                    record.started_event.set()
            return
        msg_eid = message_execution_id(message)
        msg_type = message.get("type")
        if msg_type == "ACTIVITY_RECORDED":
            with self._lock:
                record = self._workers.get(instance_id)
                has_worker = record is not None
                record_eid = record.execution_id if record is not None else None
                on_activity = self._on_activity
            if not has_worker or on_activity is None:
                return
            raw_entry = message.get("entry")
            if not isinstance(raw_entry, dict):
                return
            activity_eid = msg_eid or record_eid
            try:
                try:
                    entry = decode_activity_entry(raw_entry)
                except (TypeError, ValueError, OverflowError) as exc:
                    logger.warning(
                        "mcp_worker_activity_decode_failed instance_id=%s "
                        "error=%s execution_id=%s",
                        instance_id,
                        type(exc).__name__,
                        execution_id_or_dash(activity_eid),
                    )
                    return
                with optional_execution_context(activity_eid):
                    on_activity(instance_id, entry)
            # Last-resort boundary: keep reading after activity dispatch fails.
            except Exception as exc:
                logger.error(
                    "mcp_worker_activity_callback_failed instance_id=%s "
                    "execution_id=%s traceback=%s",
                    instance_id,
                    execution_id_or_dash(activity_eid),
                    safe_traceback(exc),
                )
            return
        with self._lock:
            record = self._workers.get(instance_id)
            if record is None:
                return
            resolved_eid = msg_eid or record.execution_id
            if msg_type == "STARTED":
                record.state = "running"
                record.started_at = time.monotonic()
                record.started_event.set()
                logger.info(
                    "mcp_worker_started instance_id=%s pid=%s execution_id=%s",
                    instance_id,
                    record.process.pid,
                    execution_id_or_dash(resolved_eid),
                )
            elif msg_type == "START_FAILED":
                record.state = "failed"
                record.last_error = str(
                    message.get("message") or "start failed"
                )
                record.started_event.set()
                logger.error(
                    "mcp_worker_start_failed instance_id=%s pid=%s error=%s "
                    "execution_id=%s",
                    instance_id,
                    record.process.pid,
                    record.last_error,
                    execution_id_or_dash(resolved_eid),
                )
            elif msg_type == "ACK":
                logger.debug(
                    "mcp_worker_ipc_ack instance_id=%s pid=%s correlating=%s "
                    "execution_id=%s",
                    instance_id,
                    record.process.pid,
                    message.get("correlating"),
                    execution_id_or_dash(resolved_eid),
                )
            elif msg_type == "WORKER_ERROR":
                logger.error(
                    "mcp_worker_ipc_error instance_id=%s pid=%s message=%s "
                    "execution_id=%s",
                    instance_id,
                    record.process.pid,
                    message.get("message"),
                    execution_id_or_dash(resolved_eid),
                )
            elif msg_type == "HEARTBEAT_PONG":
                received_nonce = message.get("nonce")
                if (
                    record.pending_heartbeat_nonce is not None
                    and received_nonce == record.pending_heartbeat_nonce
                ):
                    now_ts = time.monotonic()
                    latency_s = (
                        now_ts - record.pending_heartbeat_sent_at
                        if record.pending_heartbeat_sent_at > 0.0
                        else 0.0
                    )
                    record.pending_heartbeat_nonce = None
                    record.pending_heartbeat_sent_at = 0.0
                    record.last_heartbeat_pong_at = now_ts
                    logger.debug(
                        "mcp_worker_heartbeat_pong instance_id=%s pid=%s "
                        "latency_s=%.4f execution_id=%s",
                        instance_id,
                        record.process.pid if record.process else None,
                        latency_s,
                        execution_id_or_dash(resolved_eid),
                    )
                else:
                    logger.warning(
                        "mcp_worker_heartbeat_pong_mismatch instance_id=%s "
                        "expected=%s got=%s execution_id=%s",
                        instance_id,
                        record.pending_heartbeat_nonce,
                        received_nonce,
                        execution_id_or_dash(resolved_eid),
                    )

    def _monitor_loop(self) -> None:
        """Watch child liveness, reset windows, and backoff retries."""
        while not self._monitor_stop.wait(0.05):
            self._monitor_tick(time.monotonic())

    def _monitor_tick(self, now: float) -> None:
        """One watchdog pass: decide under ``_lock``, kill after its release, then fan out."""
        # Kills decided under the lock run in __exit__, after the lock is released.
        with _CondemnedProcesses() as condemned, self._lock:
            tick = _MonitorTick(now, condemned)
            for instance_id, record in list(self._workers.items()):
                self._inspect_worker(instance_id, record, tick)
        self._fan_out_tick(tick)

    def _inspect_worker(
        self, instance_id: str, record: _WorkerRecord, tick: _MonitorTick
    ) -> None:
        """Run checks 1-5 on one record, in order; each sees the earlier checks' writes.

        Runs under ``_lock``. There is no early return: every check re-reads the record.
        """
        self._reset_healthy_retry_counter(instance_id, record, tick.now)
        self._queue_due_restart(record, tick)
        self._check_unexpected_exit(instance_id, record, tick)
        self._check_memory(instance_id, record, tick)
        self._check_heartbeat(instance_id, record, tick)

    def _reset_healthy_retry_counter(
        self, instance_id: str, record: _WorkerRecord, now: float
    ) -> None:
        """Check 1: reset the retry counter of a worker running past the healthy window."""
        if not (
            record.state == "running"
            and record.started_at is not None
            and (now - record.started_at)
            >= self._restart_policy.healthy_reset_window_s
            and record.retry_count > 0
        ):
            return
        prev_count = record.retry_count
        uptime_s = now - record.started_at
        record.retry_count = 0
        pid = record.process.pid if record.process else None
        logger.info(
            "mcp_worker_restart_counter_reset instance_id=%s "
            "pid=%s uptime_s=%.2f previous_retry_count=%d%s",
            instance_id,
            pid,
            uptime_s,
            prev_count,
            execution_id_suffix(record.execution_id),
        )

    def _queue_due_restart(self, record: _WorkerRecord, tick: _MonitorTick) -> None:
        """Check 2: queue a restarting worker whose backoff deadline has elapsed."""
        if not (
            record.restarting
            and record.next_retry_deadline is not None
            and tick.now >= record.next_retry_deadline
            and not record.cancel_event.is_set()
        ):
            return
        record.next_retry_deadline = None
        tick.restart_attempts.append(record)

    def _check_unexpected_exit(
        self, instance_id: str, record: _WorkerRecord, tick: _MonitorTick
    ) -> None:
        """Check 3: handle a worker whose process exited while starting or running."""
        if not (
            record.state in ("starting", "running")
            and not record.restarting
            and record.process is not None
            and not record.process.is_alive()
        ):
            return
        exitcode = record.process.exitcode
        exit_slot = _ExitSlot(exitcode)
        if record.state == "starting":
            # Initial start failure (FR7)
            record.state = "failed"
            record.last_error = f"worker exited during start (exitcode={exitcode})"
            record.started_event.set()
            logger.error(
                "mcp_worker_unexpected_exit instance_id=%s "
                "pid=%s exitcode=%s prior_state=starting%s",
                instance_id,
                record.process.pid,
                exitcode,
                execution_id_suffix(record.execution_id),
            )
        elif record.state == "running":
            # Crashed from running state
            self._handle_running_exit(instance_id, record, exitcode, exit_slot, tick)

    def _handle_running_exit(
        self,
        instance_id: str,
        record: _WorkerRecord,
        exitcode: int | None,
        exit_slot: _ExitSlot,
        tick: _MonitorTick,
    ) -> None:
        """Check 3, running: schedule a restart and log it at once, or mark the worker failed."""
        if (
            not self._restart_policy.enabled
            or record.retry_count >= self._restart_policy.max_retries
        ):
            self._fail_running_exit(instance_id, record, exitcode, exit_slot, tick)
            return
        delay_s = self._schedule_restart(record, tick.now)
        logger.info(
            "mcp_worker_restart_scheduled "
            "instance_id=%s attempt=%d max_retries=%d "
            "delay_s=%.2f exitcode=%s%s",
            instance_id,
            record.retry_count,
            self._restart_policy.max_retries,
            delay_s,
            exitcode,
            execution_id_suffix(record.execution_id),
        )
        tick.restarting_events.append(
            (
                instance_id,
                record.retry_count,
                delay_s,
                exit_slot,
            )
        )
        tick.readers_to_stop.append(record)

    def _fail_running_exit(
        self,
        instance_id: str,
        record: _WorkerRecord,
        exitcode: int | None,
        exit_slot: _ExitSlot,
        tick: _MonitorTick,
    ) -> None:
        """Check 3, running, no restart: mark failed, log, queue the notification."""
        record.state = "failed"
        record.last_error = f"unexpected worker exit (exitcode={exitcode})"
        if (
            self._restart_policy.enabled
            and record.retry_count >= self._restart_policy.max_retries
        ):
            logger.error(
                "mcp_worker_restart_exhausted "
                "instance_id=%s attempts=%d "
                "max_retries=%d exitcode=%s%s",
                instance_id,
                record.retry_count,
                self._restart_policy.max_retries,
                exitcode,
                execution_id_suffix(record.execution_id),
            )
        else:
            logger.error(
                "mcp_worker_unexpected_exit "
                "instance_id=%s pid=%s exitcode=%s "
                "prior_state=running%s",
                instance_id,
                record.process.pid,
                exitcode,
                execution_id_suffix(record.execution_id),
            )
        tick.unexpected.append((instance_id, exit_slot))
        tick.readers_to_stop.append(record)

    def _schedule_restart(self, record: _WorkerRecord, now: float) -> float:
        """Write the restart schedule of ``record``; return the backoff delay.

        Only the record writes: logging and queueing stay with the callers, whose log
        timings differ (immediate for check 3, deferred for check 5).
        """
        record.retry_count += 1
        delay_s = self._restart_policy.backoff_for_attempt(record.retry_count)
        record.next_retry_deadline = now + delay_s
        record.restarting = True
        record.state = "starting"
        record.cancel_event.clear()
        record.started_event.clear()
        return delay_s

    @staticmethod
    def _running_and_alive(record: _WorkerRecord) -> bool:
        """Liveness guard of checks 4 and 5: ``process.is_alive()``, not ``self.is_alive``."""
        return (
            record.state == "running"
            and not record.restarting
            and record.process is not None
            and record.process.is_alive()
        )

    def _check_memory(
        self, instance_id: str, record: _WorkerRecord, tick: _MonitorTick
    ) -> None:
        """Check 4: sample RSS when due, then apply the soft and hard memory rules."""
        if not self._running_and_alive(record):
            return
        pid = record.process.pid
        if not (
            pid is not None
            and (tick.now - record.last_rss_sample_at)
            >= self._resource_limits.memory_sample_interval_s
        ):
            return
        record.last_rss_sample_at = tick.now
        rss = self._memory_sampler(pid)
        record.rss_mb = rss
        if rss is None:
            return
        self._update_soft_memory_warning(instance_id, record, pid, rss)
        self._enforce_hard_memory_limit(instance_id, record, pid, rss, tick)

    def _update_soft_memory_warning(
        self, instance_id: str, record: _WorkerRecord, pid: int, rss: float
    ) -> None:
        """Check 4, soft rule: warn once above the soft limit; re-arm below it."""
        if (
            self._resource_limits.soft_memory_limit_mb > 0.0
            and rss >= self._resource_limits.soft_memory_limit_mb
        ):
            if not record.soft_limit_warned:
                logger.warning(
                    "mcp_worker_memory_warning instance_id=%s pid=%d "
                    "rss_mb=%.1f soft_limit_mb=%.1f%s",
                    instance_id,
                    pid,
                    rss,
                    self._resource_limits.soft_memory_limit_mb,
                    execution_id_suffix(record.execution_id),
                )
                record.soft_limit_warned = True
        elif (
            self._resource_limits.soft_memory_limit_mb > 0.0
            and rss < self._resource_limits.soft_memory_limit_mb
        ):
            record.soft_limit_warned = False

    def _enforce_hard_memory_limit(
        self,
        instance_id: str,
        record: _WorkerRecord,
        pid: int,
        rss: float,
        tick: _MonitorTick,
    ) -> None:
        """Check 4, hard rule: mark the worker failed and condemn its process."""
        if not (
            self._resource_limits.hard_memory_limit_mb > 0.0
            and rss >= self._resource_limits.hard_memory_limit_mb
        ):
            return
        logger.error(
            "mcp_worker_memory_exceeded instance_id=%s pid=%d "
            "rss_mb=%.1f hard_limit_mb=%.1f%s",
            instance_id,
            pid,
            rss,
            self._resource_limits.hard_memory_limit_mb,
            execution_id_suffix(record.execution_id),
        )
        record.state = "failed"
        record.last_error = "memory_limit_exceeded"
        record.restarting = False
        record.cancel_event.set()
        record.next_retry_deadline = None
        exit_slot = tick.condemned.add(record.process, record.reaped)
        tick.readers_to_stop.append(record)
        tick.unexpected.append((instance_id, exit_slot))

    def _check_heartbeat(
        self, instance_id: str, record: _WorkerRecord, tick: _MonitorTick
    ) -> None:
        """Check 5: act on a timed-out HEARTBEAT, or send the next probe when due."""
        if not (self._heartbeat_policy.enabled and self._running_and_alive(record)):
            return
        if (
            record.pending_heartbeat_nonce is not None
            and (tick.now - record.pending_heartbeat_sent_at)
            > self._heartbeat_policy.timeout_s
        ):
            self._handle_heartbeat_timeout(instance_id, record, tick)
        elif (
            record.pending_heartbeat_nonce is None
            and (
                record.last_heartbeat_sent_at == 0.0
                or (tick.now - record.last_heartbeat_sent_at)
                >= self._heartbeat_policy.interval_s
            )
        ):
            self._send_heartbeat_probe(record, tick.now)

    def _handle_heartbeat_timeout(
        self, instance_id: str, record: _WorkerRecord, tick: _MonitorTick
    ) -> None:
        """Check 5, timeout: condemn the process, then schedule a restart or fail."""
        logger.error(
            "mcp_worker_heartbeat_timeout instance_id=%s pid=%s "
            "timeout_s=%.2f%s",
            instance_id,
            record.process.pid,
            self._heartbeat_policy.timeout_s,
            execution_id_suffix(record.execution_id),
        )
        exit_slot = tick.condemned.add(record.process, record.reaped)
        record.pending_heartbeat_nonce = None
        record.pending_heartbeat_sent_at = 0.0
        record.last_error = f"heartbeat timeout ({self._heartbeat_policy.timeout_s}s)"
        if (
            self._restart_policy.enabled
            and record.retry_count < self._restart_policy.max_retries
        ):
            delay_s = self._schedule_restart(record, tick.now)
            # Logged after the kill, with the exitcode appended (FR-S3).
            exit_slot.log = (
                logging.INFO,
                "mcp_worker_restart_scheduled instance_id=%s attempt=%d "
                "max_retries=%d delay_s=%.2f exitcode=%s "
                "reason=heartbeat_timeout"
                + execution_id_suffix(record.execution_id).replace("%", "%%"),
                (
                    instance_id,
                    record.retry_count,
                    self._restart_policy.max_retries,
                    delay_s,
                ),
            )
            tick.restarting_events.append(
                (
                    instance_id,
                    record.retry_count,
                    delay_s,
                    exit_slot,
                )
            )
            tick.readers_to_stop.append(record)
        else:
            self._fail_heartbeat_timeout(instance_id, record, exit_slot, tick)

    def _fail_heartbeat_timeout(
        self,
        instance_id: str,
        record: _WorkerRecord,
        exit_slot: _ExitSlot,
        tick: _MonitorTick,
    ) -> None:
        """Check 5, timeout without restart: mark failed; defer the exhausted line."""
        record.state = "failed"
        record.restarting = False
        record.cancel_event.set()
        record.next_retry_deadline = None
        if (
            self._restart_policy.enabled
            and record.retry_count >= self._restart_policy.max_retries
        ):
            exit_slot.log = (
                logging.ERROR,
                "mcp_worker_restart_exhausted instance_id=%s "
                "attempts=%d max_retries=%d exitcode=%s"
                + execution_id_suffix(record.execution_id).replace("%", "%%"),
                (
                    instance_id,
                    record.retry_count,
                    self._restart_policy.max_retries,
                ),
            )
        tick.unexpected.append((instance_id, exit_slot))
        tick.readers_to_stop.append(record)

    def _send_heartbeat_probe(self, record: _WorkerRecord, now: float) -> None:
        """Check 5, send: record a fresh nonce and send HEARTBEAT on the worker pipe.

        Sends on ``parent_conn`` directly (not ``_send``, which takes ``_lock``).
        """
        nonce = uuid.uuid4().hex[:16]
        record.pending_heartbeat_nonce = nonce
        record.pending_heartbeat_sent_at = now
        record.last_heartbeat_sent_at = now
        try:
            record.parent_conn.send(
                make_message(
                    "HEARTBEAT",
                    execution_id=record.execution_id,
                    nonce=nonce,
                )
            )
        except (BrokenPipeError, OSError, EOFError, ValueError):
            pass

    def _fan_out_tick(self, tick: _MonitorTick) -> None:
        """Act on a tick's decisions once ``_lock`` is released and the condemned kills ran."""
        # Stop dead readers outside the lock
        for rec in tick.readers_to_stop:
            self._stop_reader(rec)

        # Callbacks outside the lock
        self._notify_restarting(tick)
        self._notify_unexpected(tick)

        # Launch restart attempts asynchronously
        for rec in tick.restart_attempts:
            threading.Thread(
                target=self._attempt_restart,
                args=(rec,),
                name=f"mcp-restart-{rec.instance_id}",
                daemon=True,
            ).start()

    def _notify_restarting(self, tick: _MonitorTick) -> None:
        """Call ``on_worker_restarting`` per scheduled restart; log a callback error."""
        for instance_id, attempt, delay_s, exit_slot in tick.restarting_events:
            if self._on_worker_restarting is not None:
                try:
                    self._on_worker_restarting(
                        instance_id, attempt, delay_s, exit_slot.value
                    )
                # Last-resort boundary: keep notifying other workers.
                except Exception:
                    logger.exception(
                        "mcp_supervisor_restarting_callback_error "
                        "instance_id=%s",
                        instance_id,
                    )

    def _notify_unexpected(self, tick: _MonitorTick) -> None:
        """Call ``on_unexpected_exit`` per failed worker; log a callback error."""
        for instance_id, exit_slot in tick.unexpected:
            if self._on_unexpected_exit is not None:
                try:
                    self._on_unexpected_exit(instance_id, exit_slot.value)
                # Last-resort boundary: keep exit notifications running.
                except Exception:
                    logger.exception(
                        "mcp_supervisor_unexpected_exit_callback_error "
                        "instance_id=%s",
                        instance_id,
                    )

    def _attempt_restart(self, record: _WorkerRecord) -> None:
        instance_id = record.instance_id
        if record.cancel_event.is_set() or self._monitor_stop.is_set():
            return
        spec = record.spec
        if spec is None:
            return

        try:
            self._check_admission(instance_id, is_restart=True)
        except McpAdmissionError as err:
            logger.error(
                "mcp_worker_restart_admission_rejected instance_id=%s "
                "reason=%s%s",
                instance_id,
                err,
                execution_id_suffix(record.execution_id),
            )
            with self._lock:
                record.state = "failed"
                record.restarting = False
                record.last_error = str(err)
                record.next_retry_deadline = None
            if self._on_unexpected_exit is not None:
                try:
                    self._on_unexpected_exit(instance_id, None)
                # Last-resort boundary: isolate exit callback after rejection.
                except Exception:
                    logger.exception(
                        "mcp_supervisor_unexpected_exit_callback_error"
                    )
            return

        if not self._spawn_restart_process(record, spec):
            return

        restart_eid = record.execution_id
        start_msg = make_message(
            "START",
            execution_id=restart_eid,
            instance_id=instance_id,
            host=spec.host,
            port=spec.port,
            name=spec.name or instance_id,
            tools=encode_tools(spec.tools),
            variables=dict(spec.variables),
            hidden_keys=list(spec.hidden_keys),
            overridable_keys=list(spec.overridable_keys),
            server_type=spec.server_type,
            upstream_url=spec.upstream_url,
            upstream_transport=spec.upstream_transport,
            headers=dict(spec.headers),
            timeout=spec.timeout,
        )
        try:
            self._send(instance_id, start_msg)
        # Last-resort boundary: resolve restart state after send failure.
        except Exception as exc:
            logger.error(
                "mcp_worker_restart_start_send_failed instance_id=%s error=%s "
                "execution_id=%s",
                instance_id,
                exc,
                execution_id_or_dash(restart_eid),
                exc_info=True,
            )
            self._handle_restart_failure(record, str(exc), None)
            return

        deadline = time.monotonic() + spec.start_timeout
        success = False
        fail_reason: str | None = None
        exitcode: int | None = None

        while time.monotonic() < deadline:
            if record.cancel_event.is_set() or self._monitor_stop.is_set():
                return
            with self._lock:
                if record.state == "running":
                    success = True
                    break
                if record.state == "failed":
                    fail_reason = record.last_error or "start failed"
                    break
                if not record.process.is_alive():
                    exitcode = record.process.exitcode
                    fail_reason = (
                        f"worker exited during restart (exitcode={exitcode})"
                    )
                    break
            record.started_event.wait(timeout=0.05)

        if record.cancel_event.is_set() or self._monitor_stop.is_set():
            return

        if success:
            with self._lock:
                record.state = "running"
                record.restarting = False
                record.started_at = time.monotonic()
                record.next_retry_deadline = None
                record.last_error = None
                record.last_heartbeat_sent_at = 0.0
                record.last_heartbeat_pong_at = 0.0
                record.pending_heartbeat_nonce = None
                record.pending_heartbeat_sent_at = 0.0
                pid = record.process.pid
                attempt = record.retry_count
                restarted_eid = record.execution_id
            logger.info(
                "mcp_worker_restarted instance_id=%s pid=%s attempt=%d "
                "max_retries=%d execution_id=%s",
                instance_id,
                pid,
                attempt,
                self._restart_policy.max_retries,
                execution_id_or_dash(restarted_eid),
            )
            if self._on_worker_restarted is not None:
                try:
                    self._on_worker_restarted(instance_id, attempt)
                # Last-resort boundary: preserve restart after callback failure.
                except Exception:
                    logger.exception(
                        "mcp_supervisor_worker_restarted_callback_error "
                        "instance_id=%s",
                        instance_id,
                    )
        else:
            if fail_reason is None:
                fail_reason = f"restart timed out after {spec.start_timeout}s"
            self._handle_restart_failure(record, fail_reason, exitcode)

    def _spawn_restart_process(self, record: _WorkerRecord, spec: _WorkerSpawnSpec) -> bool:
        """Spawn the restart process under the lock; return whether the restart may go on.

        A ``process.start()`` failure is logged under the lock, but its restart-failure
        handling (reader stop and registry callbacks) runs after the lock is released
        (PYPOST-1647 FR-S6), so the supervisor never calls into the registry under its lock.
        """
        instance_id = record.instance_id
        with self._lock:
            if record.cancel_event.is_set() or self._monitor_stop.is_set():
                return False
            parent_conn, child_conn = self._ctx.Pipe(duplex=True)
            process = self._ctx.Process(
                target=worker_main,
                args=(child_conn,),
                name=f"mcp-worker-{instance_id}",
                daemon=False,
            )
            record.process = process
            record.parent_conn = parent_conn
            record.reader_stop = threading.Event()
            record.started_event.clear()
            try:
                process.start()
            # Last-resort boundary: resolve restart state after start failure.
            except Exception as exc:
                logger.error(
                    "mcp_worker_restart_process_start_failed instance_id=%s "
                    "error=%s%s",
                    instance_id,
                    exc,
                    execution_id_suffix(record.execution_id),
                    exc_info=True,
                )
                start_error = str(exc)
            else:
                restart_eid = new_execution_id()
                record.execution_id = restart_eid
                logger.info(
                    "mcp_worker_spawned instance_id=%s pid=%s host=%s port=%d "
                    "tool_count=%d execution_id=%s",
                    instance_id,
                    process.pid,
                    spec.host,
                    spec.port,
                    len(spec.tools),
                    restart_eid,
                )
                try:
                    child_conn.close()
                except OSError:
                    pass
                self._start_reader(record)
                return True
        self._handle_restart_failure(record, start_error, None)
        return False

    def _handle_restart_failure(
        self, record: _WorkerRecord, fail_reason: str, exitcode: int | None
    ) -> None:
        instance_id = record.instance_id
        scheduled: tuple[int, float] | None = None
        exhausted = False
        with self._lock:
            if record.cancel_event.is_set() or self._monitor_stop.is_set():
                return
            if record.retry_count < self._restart_policy.max_retries:
                record.retry_count += 1
                delay_s = self._restart_policy.backoff_for_attempt(
                    record.retry_count
                )
                record.next_retry_deadline = time.monotonic() + delay_s
                record.restarting = True
                record.state = "starting"
                record.started_event.clear()
                logger.info(
                    "mcp_worker_restart_scheduled instance_id=%s attempt=%d "
                    "max_retries=%d delay_s=%.2f exitcode=%s%s",
                    instance_id,
                    record.retry_count,
                    self._restart_policy.max_retries,
                    delay_s,
                    exitcode,
                    execution_id_suffix(record.execution_id),
                )
                scheduled = (record.retry_count, delay_s)
            else:
                record.restarting = False
                record.state = "failed"
                record.last_error = fail_reason
                logger.error(
                    "mcp_worker_restart_exhausted instance_id=%s attempts=%d "
                    "max_retries=%d exitcode=%s%s",
                    instance_id,
                    record.retry_count,
                    self._restart_policy.max_retries,
                    exitcode,
                    execution_id_suffix(record.execution_id),
                )
                exhausted = True

        self._stop_reader(record)

        if not exhausted and scheduled is not None:
            attempt, delay_s = scheduled
            if self._on_worker_restarting is not None:
                try:
                    self._on_worker_restarting(
                        instance_id, attempt, delay_s, exitcode
                    )
                # Last-resort boundary: protect scheduled retry from callbacks.
                except Exception:
                    logger.exception(
                        "mcp_supervisor_restarting_callback_error"
                    )
        elif exhausted:
            if self._on_unexpected_exit is not None:
                try:
                    self._on_unexpected_exit(instance_id, exitcode)
                # Last-resort boundary: isolate exit notification failures.
                except Exception:
                    logger.exception(
                        "mcp_supervisor_unexpected_exit_callback_error"
                    )
