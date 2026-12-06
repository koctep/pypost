"""Step 3 failing repro tests for PYPOST-1523: zombie thread tracking and reaper registry."""

from __future__ import annotations

from collections.abc import Callable
import logging
from pathlib import Path
import threading
import time
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from pypost.core.cancellation import adaptive_thread_join

pytestmark = pytest.mark.timeout(30)


class _BlockingWaitWorker:
    """Duck-typed SupportsWait worker blocked on a threading.Event."""

    def __init__(self, release_event: threading.Event, name: str = "wait-worker") -> None:
        self._release_event = release_event
        self._name = name

    def objectName(self) -> str:
        return self._name

    def isRunning(self) -> bool:
        return not self._release_event.is_set()

    def wait(self, msecs: int = 0) -> bool:
        timeout = None if msecs <= 0 else msecs / 1000.0
        return self._release_event.wait(timeout=timeout)


def _start_blocked_thread(
    release_event: threading.Event,
    *,
    name: str,
) -> threading.Thread:
    started = threading.Event()

    def _run() -> None:
        started.set()
        release_event.wait(timeout=10.0)

    thread = threading.Thread(target=_run, name=name, daemon=True)
    thread.start()
    assert started.wait(timeout=2.0)
    return thread


def _poll_until(
    predicate: Callable[[], bool],
    *,
    timeout: float = 2.0,
    interval: float = 0.01,
) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return bool(predicate())


@pytest.mark.timeout(10)
def test_adaptive_thread_join_registers_timed_out_worker_and_respects_opt_out() -> None:
    from pypost.core.zombie_thread_registry import get_zombie_thread_registry

    registry = get_zombie_thread_registry()
    registry.clear()

    release_tracked = threading.Event()
    release_untracked = threading.Event()
    tracked_thread = _start_blocked_thread(release_tracked, name="tracked-zombie")
    untracked_thread = _start_blocked_thread(release_untracked, name="untracked-zombie")

    try:
        joined = adaptive_thread_join(tracked_thread, timeout=0.02, thread_name="tracked-zombie")
        assert joined is False
        assert registry.count == 1

        snapshots = registry.snapshot()
        assert len(snapshots) == 1
        assert snapshots[0].name == "tracked-zombie"
        assert snapshots[0].alive is True

        opt_out_joined = adaptive_thread_join(
            untracked_thread,
            timeout=0.02,
            thread_name="untracked-zombie",
            track_on_timeout=False,
        )
        assert opt_out_joined is False
        assert registry.count == 1
    finally:
        release_tracked.set()
        release_untracked.set()
        tracked_thread.join(timeout=2.0)
        untracked_thread.join(timeout=2.0)
        registry.clear()


@pytest.mark.timeout(10)
def test_zombie_registry_duplicate_registration_is_idempotent() -> None:
    from pypost.core.zombie_thread_registry import ZombieThreadRegistry

    registry = ZombieThreadRegistry(reap_interval=5.0, warning_interval=30.0)
    release_event = threading.Event()
    worker = _BlockingWaitWorker(release_event, name="dup-worker")

    try:
        assert registry.register(worker, name="dup-worker") is True
        assert registry.register(worker, name="dup-worker") is False
        assert registry.count == 1
    finally:
        release_event.set()
        registry.shutdown(timeout=0.5)


@pytest.mark.timeout(10)
def test_periodic_reaper_reaps_finished_worker_and_logs_info(
    caplog: pytest.LogCaptureFixture,
) -> None:
    from pypost.core.zombie_thread_registry import ZombieThreadRegistry

    registry = ZombieThreadRegistry(reap_interval=0.02, warning_interval=10.0)
    release_event = threading.Event()
    thread = _start_blocked_thread(release_event, name="reapable-worker")

    try:
        with caplog.at_level(logging.INFO, logger="pypost.core.zombie_thread_registry"):
            assert registry.register(thread, name="reapable-worker") is True
            assert registry.count == 1

            release_event.set()
            assert _poll_until(lambda: registry.count == 0, timeout=2.0)

        assert any(
            record.levelno == logging.INFO and "reapable-worker" in record.getMessage()
            for record in caplog.records
        )
    finally:
        release_event.set()
        thread.join(timeout=2.0)
        registry.shutdown(timeout=0.5)


@pytest.mark.timeout(10)
def test_periodic_reaper_rate_limits_warning_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    from pypost.core.zombie_thread_registry import ZombieThreadRegistry

    registry = ZombieThreadRegistry(reap_interval=5.0, warning_interval=0.05)
    release_event = threading.Event()
    worker = _BlockingWaitWorker(release_event, name="lingering-worker")

    try:
        with caplog.at_level(logging.WARNING, logger="pypost.core.zombie_thread_registry"):
            registry.register(worker, name="lingering-worker")
            assert _poll_until(
                lambda: (
                    registry.reap_once(),
                    any(
                        record.levelno == logging.WARNING
                        and "lingering-worker" in record.getMessage()
                        for record in caplog.records
                    ),
                )[1],
                timeout=1.0,
                interval=0.02,
            )
            # Subsequent immediate sweeps within warning_interval must not spam warnings
            for _ in range(5):
                registry.reap_once()

        warnings = [
            record
            for record in caplog.records
            if record.levelno == logging.WARNING and "lingering-worker" in record.getMessage()
        ]
        assert len(warnings) == 1
    finally:
        release_event.set()
        registry.shutdown(timeout=0.5)


@pytest.mark.timeout(10)
def test_concurrent_register_reap_and_snapshot_thread_safety() -> None:
    from pypost.core.zombie_thread_registry import ZombieThreadRegistry

    registry = ZombieThreadRegistry(reap_interval=0.02, warning_interval=10.0)
    release_event = threading.Event()
    workers = [_BlockingWaitWorker(release_event, name=f"worker-{idx}") for idx in range(12)]
    errors: list[Exception] = []

    def _worker_task(idx: int) -> None:
        try:
            registry.register(workers[idx], name=f"worker-{idx}")
            registry.snapshot()
            registry.reap_once()
        except Exception as exc:  # pragma: no cover - captured for assertion
            errors.append(exc)

    threads = [threading.Thread(target=_worker_task, args=(i,), daemon=True) for i in range(12)]
    try:
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=2.0)

        assert errors == []
        assert registry.count == 12
    finally:
        release_event.set()
        registry.reap_once()
        registry.shutdown(timeout=0.5)


@pytest.mark.timeout(10)
def test_shutdown_reaps_finishing_workers_and_bounds_stuck_workers(
    caplog: pytest.LogCaptureFixture,
) -> None:
    from pypost.core.zombie_thread_registry import ZombieThreadRegistry

    registry = ZombieThreadRegistry(reap_interval=0.05, warning_interval=10.0)
    finishing_event = threading.Event()
    stuck_event = threading.Event()
    finishing_thread = _start_blocked_thread(finishing_event, name="finishing-worker")
    stuck_worker = _BlockingWaitWorker(stuck_event, name="stuck-worker")

    try:
        registry.register(finishing_thread, name="finishing-worker")
        registry.register(stuck_worker, name="stuck-worker")

        timer = threading.Timer(0.03, finishing_event.set)
        timer.daemon = True
        timer.start()

        with caplog.at_level(logging.WARNING, logger="pypost.core.zombie_thread_registry"):
            report = registry.shutdown(timeout=0.15)

        timer.join(timeout=1.0)
        assert report.reaped_count == 1
        assert report.remaining_count == 1
        assert report.remaining_names == ("stuck-worker",)
        assert report.elapsed_seconds < 1.0
        assert any(
            record.levelno == logging.WARNING and "stuck-worker" in record.getMessage()
            for record in caplog.records
        )
    finally:
        finishing_event.set()
        stuck_event.set()
        finishing_thread.join(timeout=2.0)
        registry.clear()


@pytest.mark.timeout(10)
def test_main_and_daemon_exit_hooks_shutdown_zombie_registry(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import pypost.daemon as daemon_module
    import pypost.main as main_module
    from pypost.core.zombie_thread_registry import ZombieShutdownReport, get_zombie_thread_registry

    registry = get_zombie_thread_registry()
    shutdown_calls: list[float] = []

    def _fake_shutdown(timeout: float = 2.0) -> ZombieShutdownReport:
        shutdown_calls.append(timeout)
        return ZombieShutdownReport(
            reaped_count=0,
            remaining_count=0,
            remaining_names=(),
            elapsed_seconds=0.0,
        )

    monkeypatch.setattr(registry, "shutdown", _fake_shutdown)

    # 1. Verify pypost.main exit hook
    fake_app = MagicMock()
    fake_app.exec.return_value = 0
    fake_composed = SimpleNamespace(
        window=MagicMock(),
        mcp_registry=MagicMock(),
        metrics=MagicMock(),
    )
    fake_attach_host = MagicMock()
    monkeypatch.setattr(main_module, "QApplication", MagicMock(return_value=fake_app))
    monkeypatch.setattr(main_module, "compose_app", MagicMock(return_value=fake_composed))
    monkeypatch.setattr(
        "pypost.agent.attach_ipc.AgentUiAttachHost",
        MagicMock(return_value=fake_attach_host),
    )
    monkeypatch.setattr(main_module.sys, "exit", MagicMock())

    main_module.main([])
    assert len(shutdown_calls) == 1

    # 2. Verify pypost.daemon exit hook
    fake_qcore_app = MagicMock()
    fake_qcore_app.exec.return_value = 0
    fake_runtime = MagicMock()
    fake_runtime.exit_code = 0
    monkeypatch.setattr(
        daemon_module,
        "resolve_daemon_paths",
        MagicMock(
            return_value=SimpleNamespace(collections_dir=tmp_path, environments_dir=tmp_path)
        ),
    )
    monkeypatch.setattr(daemon_module, "validate_daemon_paths", MagicMock())
    monkeypatch.setattr(
        daemon_module.QCoreApplication,
        "instance",
        MagicMock(return_value=fake_qcore_app),
    )
    monkeypatch.setattr(daemon_module, "DaemonRuntime", MagicMock(return_value=fake_runtime))
    monkeypatch.setattr(daemon_module, "QTimer", MagicMock())
    monkeypatch.setattr(daemon_module.signal, "signal", MagicMock(return_value=None))

    assert daemon_module.main([]) == 0
    assert len(shutdown_calls) == 2
