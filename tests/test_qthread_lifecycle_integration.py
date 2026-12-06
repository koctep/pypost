"""Native PySide6 QThread integration and lifecycle test suite (PYPOST-1522).

Verifies real ``PySide6.QtCore.QThread`` lifecycle semantics, cooperative
cancellation, ``adaptive_thread_join``, cross-thread Qt signal delivery, and
production UI worker teardown without duck-typed thread doubles or ``time.sleep``.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import threading
from typing import Any

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import QApplication
import pytest

from pypost.core.cancellation import (
    AdaptiveJoinPolicy,
    CancellationToken,
    CancellationTokenSource,
    adaptive_thread_join,
)
from pypost.models.models import Collection, Environment
from pypost.ui.dialogs.import_collection_variables_dialog import (
    ImportCollectionVariablesDialog,
)
from pypost.ui.workers.collection_fetch_worker import CollectionFetchWorker
from pypost.ui.workers.manifest_discovery_worker import ManifestDiscoveryWorker
from tests.helpers.process_until import process_until
from tests.helpers.qt_widget_dispose import dispose_qt_root

pytestmark = pytest.mark.timeout(60)


class _EventGatedQThread(QThread):
    """Real QThread subclass synchronized with threading.Event barriers."""

    work_completed = Signal(str)
    work_failed = Signal(Exception)

    def __init__(
        self,
        *,
        started_event: threading.Event,
        release_event: threading.Event,
        token: CancellationToken | None = None,
        fail_with: Exception | None = None,
        object_name: str | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.started_event = started_event
        self.release_event = release_event
        self._token = token
        self._fail_with = fail_with
        if object_name is not None:
            self.setObjectName(object_name)

    def run(self) -> None:
        self.started_event.set()
        self.release_event.wait(timeout=5.0)
        if self.isInterruptionRequested() or (
            self._token is not None and self._token.is_cancellation_requested
        ):
            return
        if self._fail_with is not None:
            self.work_failed.emit(self._fail_with)
            return
        self.work_completed.emit("done")


class _MovedWorker(QObject):
    """QObject worker moved onto a dedicated QThread via moveToThread()."""

    work_done = Signal(str)
    finished = Signal()

    def __init__(
        self,
        entered_event: threading.Event,
        release_event: threading.Event,
    ) -> None:
        super().__init__()
        self._entered_event = entered_event
        self._release_event = release_event

    @Slot()
    def do_work(self) -> None:
        self._entered_event.set()
        self._release_event.wait(timeout=5.0)
        if not QThread.currentThread().isInterruptionRequested():
            self.work_done.emit("moved-ok")
        self.finished.emit()


@dataclass(frozen=True)
class _ConnectionStub:
    """Minimal connection descriptor expected by ManifestDiscoveryWorker."""

    stable_id: str
    name: str


class _GatedLibraryService:
    """Event-gated fake library service for real worker thread integration."""

    def __init__(
        self,
        *,
        entered_event: threading.Event | None = None,
        release_event: threading.Event | None = None,
        connections: list[_ConnectionStub] | None = None,
        manifest_collections: list[dict[str, str]] | None = None,
        collection: Collection | None = None,
        error: Exception | None = None,
        raise_cancelled: bool = False,
    ) -> None:
        self.entered_event = entered_event
        self.release_event = release_event
        self._connections = connections or []
        self._manifest_collections = manifest_collections or []
        self._collection = collection or Collection(name="Remote Vars")
        self._error = error
        self._raise_cancelled = raise_cancelled

    def _gate(self, cancellation_token: CancellationToken | None) -> None:
        if self.entered_event is not None:
            self.entered_event.set()
        unregister = None
        if cancellation_token is not None and self.release_event is not None:
            unregister = cancellation_token.register_callback(self.release_event.set)
        try:
            if self.release_event is not None:
                self.release_event.wait(timeout=5.0)
        finally:
            if unregister is not None:
                unregister()
        if self._raise_cancelled and cancellation_token is not None:
            cancellation_token.throw_if_cancellation_requested()
        if self._error is not None:
            raise self._error

    def list_connections(
        self,
        cancellation_token: CancellationToken | None = None,
    ) -> list[_ConnectionStub]:
        self._gate(cancellation_token)
        return list(self._connections)

    def list_manifest_collections(
        self,
        connection_id: str,
        cancellation_token: CancellationToken | None = None,
    ) -> list[dict[str, str]]:
        return list(self._manifest_collections)

    def read_collection(
        self,
        connection_id: str,
        collection_path: str,
        cancellation_token: CancellationToken | None = None,
    ) -> Collection:
        self._gate(cancellation_token)
        return self._collection


def _reclaim_qthread(
    thread: QThread,
    release_event: threading.Event | None,
    qapp: QApplication,
) -> None:
    """Unblock, interrupt, quit, and join a QThread deterministically."""
    if release_event is not None:
        release_event.set()
    thread.requestInterruption()
    thread.quit()
    assert thread.wait(2000), "QThread leaked past test teardown"
    qapp.processEvents()


def test_direct_qthread_subclass_lifecycle_and_interruption(qapp: QApplication) -> None:
    """Real QThread subclass transitions running->finished and honors interruption."""
    started = threading.Event()
    release = threading.Event()
    completed: list[str] = []
    finished_signals: list[bool] = []

    thread = _EventGatedQThread(started_event=started, release_event=release)
    thread.work_completed.connect(completed.append)
    thread.finished.connect(lambda: finished_signals.append(True))

    try:
        thread.start()
        assert started.wait(timeout=2.0), "QThread failed to enter run()"
        assert thread.isRunning() is True
        assert thread.isFinished() is False

        thread.requestInterruption()
        assert thread.isInterruptionRequested() is True
        release.set()
        process_until(lambda: bool(finished_signals) and thread.isFinished(), timeout_ms=5000)

        assert thread.isRunning() is False
        assert thread.isFinished() is True
        assert completed == []
    finally:
        _reclaim_qthread(thread, release, qapp)


def test_move_to_thread_worker_cross_thread_signal_and_quit(qapp: QApplication) -> None:
    """QObject.moveToThread(QThread) delivers queued signals and quits cleanly."""
    entered = threading.Event()
    release = threading.Event()
    results: list[str] = []

    thread = QThread()
    worker = _MovedWorker(entered, release)
    worker.moveToThread(thread)
    thread.started.connect(worker.do_work)
    worker.work_done.connect(results.append)
    worker.finished.connect(thread.quit)
    worker.finished.connect(worker.deleteLater)

    try:
        thread.start()
        assert entered.wait(timeout=2.0), "Moved worker failed to enter slot"
        assert thread.isRunning() is True

        release.set()
        process_until(lambda: bool(results) and thread.isFinished(), timeout_ms=5000)

        assert results == ["moved-ok"]
        assert thread.isFinished() is True
    finally:
        _reclaim_qthread(thread, release, qapp)


def test_adaptive_thread_join_fast_cooperative_exit_with_cancellation_token(
    qapp: QApplication,
) -> None:
    """CancellationToken callback unblocks real QThread for fast adaptive_thread_join."""
    started = threading.Event()
    release = threading.Event()
    completed: list[str] = []
    cts = CancellationTokenSource()
    unregister = cts.token.register_callback(release.set)

    thread = _EventGatedQThread(
        started_event=started,
        release_event=release,
        token=cts.token,
        object_name="FastCooperativeQThread",
    )
    thread.work_completed.connect(completed.append)

    try:
        thread.start()
        assert started.wait(timeout=2.0)

        cts.cancel("fast cooperative cancel")
        joined = adaptive_thread_join(thread, timeout=2.0)
        qapp.processEvents()

        assert joined is True
        assert thread.isFinished() is True
        assert completed == []
    finally:
        unregister()
        cts.dispose()
        _reclaim_qthread(thread, release, qapp)


def test_adaptive_thread_join_slow_drain_progressive_backoff(
    qapp: QApplication,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Slow-draining QThread polls across progressive slices and resolves objectName()."""
    started = threading.Event()
    release = threading.Event()
    completed: list[str] = []
    timer = threading.Timer(0.04, release.set)

    thread = _EventGatedQThread(
        started_event=started,
        release_event=release,
        object_name="SlowDrainQThread",
    )
    thread.work_completed.connect(completed.append)
    policy = AdaptiveJoinPolicy(initial_poll=0.005, multiplier=1.5, max_poll=0.020)

    try:
        thread.start()
        assert started.wait(timeout=2.0)

        with caplog.at_level(logging.DEBUG, logger="pypost.core.cancellation"):
            timer.start()
            joined = adaptive_thread_join(thread, timeout=1.0, policy=policy)
        process_until(lambda: bool(completed), timeout_ms=5000)

        assert joined is True
        assert thread.isFinished() is True
        assert completed == ["done"]
        slice_logs = [
            rec.message
            for rec in caplog.records
            if "Adaptive thread join polling slice: thread=SlowDrainQThread" in rec.message
        ]
        assert len(slice_logs) >= 2
        assert any(
            "Adaptive thread join succeeded: thread=SlowDrainQThread" in rec.message
            for rec in caplog.records
        )
    finally:
        timer.cancel()
        _reclaim_qthread(thread, release, qapp)


def test_adaptive_thread_join_deadline_timeout_and_object_name_warning(
    qapp: QApplication,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Unresponsive QThread returns False at deadline, logs warning, and reclaims cleanly."""
    started = threading.Event()
    release = threading.Event()

    thread = _EventGatedQThread(
        started_event=started,
        release_event=release,
        object_name="HungQThread",
    )
    policy = AdaptiveJoinPolicy(initial_poll=0.010, multiplier=1.5, max_poll=0.020)

    try:
        thread.start()
        assert started.wait(timeout=2.0)

        with caplog.at_level(logging.WARNING, logger="pypost.core.cancellation"):
            joined = adaptive_thread_join(thread, timeout=0.05, policy=policy)

        assert joined is False
        assert thread.isRunning() is True
        assert any(
            "Worker thread exceeded join deadline: thread=HungQThread" in rec.message
            for rec in caplog.records
        )
    finally:
        _reclaim_qthread(thread, release, qapp)


def test_adaptive_thread_join_not_started_and_already_finished_qthread(
    qapp: QApplication,
) -> None:
    """Not-yet-started and already-finished QThreads return True immediately."""
    not_started = QThread()
    assert not_started.isRunning() is False
    assert adaptive_thread_join(not_started, timeout=0.5) is True

    started = threading.Event()
    release = threading.Event()
    finished_thread = _EventGatedQThread(started_event=started, release_event=release)
    try:
        finished_thread.start()
        assert started.wait(timeout=2.0)
        release.set()
        assert finished_thread.wait(2000)
        assert finished_thread.isFinished() is True
        assert adaptive_thread_join(finished_thread, timeout=0.5) is True
    finally:
        _reclaim_qthread(finished_thread, release, qapp)


def test_manifest_discovery_worker_completion_and_failure_signals(
    qapp: QApplication,
) -> None:
    """ManifestDiscoveryWorker delivers discovery_completed and discovery_failed signals."""
    completed_payloads: list[tuple[Any, int]] = []
    release_ok = threading.Event()
    release_ok.set()
    ok_service = _GatedLibraryService(
        release_event=release_ok,
        connections=[_ConnectionStub(stable_id="conn-1", name="Team Lib")],
        manifest_collections=[{"name": "Auth", "path": "auth.json"}],
    )
    worker_ok = ManifestDiscoveryWorker(ok_service, generation_id=7)
    worker_ok.discovery_completed.connect(
        lambda entries, gen: completed_payloads.append((entries, gen))
    )

    try:
        worker_ok.start()
        process_until(lambda: bool(completed_payloads) and worker_ok.isFinished(), timeout_ms=5000)
        assert completed_payloads == [
            ([("Auth (Team Lib)", ("library", "conn-1", "auth.json"))], 7)
        ]
    finally:
        _reclaim_qthread(worker_ok, release_ok, qapp)

    failed_payloads: list[tuple[Exception, int]] = []
    release_err = threading.Event()
    release_err.set()
    err_service = _GatedLibraryService(
        release_event=release_err,
        error=RuntimeError("discovery exploded"),
    )
    worker_err = ManifestDiscoveryWorker(err_service, generation_id=8)
    worker_err.discovery_failed.connect(
        lambda exc, gen: failed_payloads.append((exc, gen))
    )

    try:
        worker_err.start()
        process_until(lambda: bool(failed_payloads) and worker_err.isFinished(), timeout_ms=5000)
        assert len(failed_payloads) == 1
        assert isinstance(failed_payloads[0][0], RuntimeError)
        assert str(failed_payloads[0][0]) == "discovery exploded"
        assert failed_payloads[0][1] == 8
    finally:
        _reclaim_qthread(worker_err, release_err, qapp)


@pytest.mark.parametrize(
    ("raise_cancelled", "post_cancel_error"),
    [
        (False, None),
        (True, None),
        (False, RuntimeError("late transport failure")),
    ],
)
def test_manifest_discovery_worker_cancel_suppresses_stale_signals(
    qapp: QApplication,
    raise_cancelled: bool,
    post_cancel_error: Exception | None,
) -> None:
    """Cancelling ManifestDiscoveryWorker mid-flight suppresses completion and error signals."""
    entered = threading.Event()
    release = threading.Event()
    completed: list[tuple[Any, int]] = []
    failed: list[tuple[Exception, int]] = []

    service = _GatedLibraryService(
        entered_event=entered,
        release_event=release,
        connections=[_ConnectionStub(stable_id="conn-1", name="Team Lib")],
        manifest_collections=[{"name": "Auth", "path": "auth.json"}],
        error=post_cancel_error,
        raise_cancelled=raise_cancelled,
    )
    worker = ManifestDiscoveryWorker(service, generation_id=11)
    worker.discovery_completed.connect(lambda entries, gen: completed.append((entries, gen)))
    worker.discovery_failed.connect(lambda exc, gen: failed.append((exc, gen)))

    try:
        worker.start()
        assert entered.wait(timeout=2.0)

        worker.cancel()
        assert adaptive_thread_join(worker, timeout=1.0) is True
        qapp.processEvents()

        assert completed == []
        assert failed == []
        assert worker.isFinished() is True
    finally:
        _reclaim_qthread(worker, release, qapp)


def test_collection_fetch_worker_completion_and_cancel_suppression(
    qapp: QApplication,
) -> None:
    """CollectionFetchWorker emits fetch_completed normally and suppresses signals on cancel."""
    expected_col = Collection(name="Payments")
    release_ok = threading.Event()
    release_ok.set()
    completed: list[tuple[Any, int]] = []

    ok_service = _GatedLibraryService(release_event=release_ok, collection=expected_col)
    worker_ok = CollectionFetchWorker(
        ok_service,
        connection_id="conn-1",
        collection_path="payments.json",
        generation_id=3,
    )
    worker_ok.fetch_completed.connect(lambda col, gen: completed.append((col, gen)))

    try:
        worker_ok.start()
        process_until(lambda: bool(completed) and worker_ok.isFinished(), timeout_ms=5000)
        assert len(completed) == 1
        assert completed[0][0].name == "Payments"
        assert completed[0][1] == 3
    finally:
        _reclaim_qthread(worker_ok, release_ok, qapp)

    entered_cancel = threading.Event()
    release_cancel = threading.Event()
    cancel_completed: list[tuple[Any, int]] = []
    cancel_failed: list[tuple[Exception, int]] = []
    cancel_service = _GatedLibraryService(
        entered_event=entered_cancel,
        release_event=release_cancel,
        error=RuntimeError("post-cancel error"),
    )
    worker_cancel = CollectionFetchWorker(
        cancel_service,
        connection_id="conn-1",
        collection_path="payments.json",
        generation_id=4,
    )
    worker_cancel.fetch_completed.connect(
        lambda col, gen: cancel_completed.append((col, gen))
    )
    worker_cancel.fetch_failed.connect(
        lambda exc, gen: cancel_failed.append((exc, gen))
    )

    try:
        worker_cancel.start()
        assert entered_cancel.wait(timeout=2.0)

        worker_cancel.cancel()
        assert adaptive_thread_join(worker_cancel, timeout=1.0) is True
        qapp.processEvents()

        assert cancel_completed == []
        assert cancel_failed == []
        assert worker_cancel.isFinished() is True
    finally:
        _reclaim_qthread(worker_cancel, release_cancel, qapp)


def test_import_dialog_real_qthread_cancel_and_reject_teardown(
    qapp: QApplication,
) -> None:
    """ImportCollectionVariablesDialog cancels and joins real QThread workers cleanly."""
    entered_discovery = threading.Event()
    release_discovery = threading.Event()
    service = _GatedLibraryService(
        entered_event=entered_discovery,
        release_event=release_discovery,
        connections=[_ConnectionStub(stable_id="conn-1", name="Team Lib")],
        manifest_collections=[{"name": "Auth", "path": "auth.json"}],
    )

    dialog = ImportCollectionVariablesDialog(
        Environment(name="Staging"),
        library_service=service,
    )
    fetch_worker: CollectionFetchWorker | None = None
    fetch_release = threading.Event()

    try:
        # 1. Cancel active ManifestDiscoveryWorker directly via _cancel_discovery_worker().
        assert entered_discovery.wait(timeout=2.0)
        first_worker = dialog._active_discovery_worker
        assert isinstance(first_worker, ManifestDiscoveryWorker)
        assert first_worker.isRunning() is True

        dialog._cancel_discovery_worker(timeout=1.0)
        assert dialog._active_discovery_worker is None
        assert first_worker.isFinished() is True

        # 2. Start a second discovery and a real CollectionFetchWorker, then reject().
        entered_discovery.clear()
        release_discovery.clear()
        dialog._start_manifest_discovery()
        assert entered_discovery.wait(timeout=2.0)
        second_worker = dialog._active_discovery_worker
        assert isinstance(second_worker, ManifestDiscoveryWorker)
        assert second_worker.isRunning() is True

        entered_fetch = threading.Event()
        fetch_service = _GatedLibraryService(
            entered_event=entered_fetch,
            release_event=fetch_release,
        )
        fetch_worker = CollectionFetchWorker(
            fetch_service,
            connection_id="conn-1",
            collection_path="auth.json",
            generation_id=1,
            parent=dialog,
        )
        dialog._active_fetch_worker = fetch_worker
        fetch_worker.start()
        assert entered_fetch.wait(timeout=2.0)
        assert fetch_worker.isRunning() is True

        # 3. Cancel active CollectionFetchWorker directly via _cancel_fetch_worker().
        dialog._cancel_fetch_worker(timeout=1.0)
        assert dialog._active_fetch_worker is None
        assert fetch_worker.isFinished() is True

        # 4. Start another CollectionFetchWorker and verify reject() joins both.
        entered_fetch.clear()
        fetch_release.clear()
        fetch_worker = CollectionFetchWorker(
            fetch_service,
            connection_id="conn-1",
            collection_path="auth.json",
            generation_id=2,
            parent=dialog,
        )
        dialog._active_fetch_worker = fetch_worker
        fetch_worker.start()
        assert entered_fetch.wait(timeout=2.0)
        assert fetch_worker.isRunning() is True

        dialog.reject()
        qapp.processEvents()

        assert dialog._active_discovery_worker is None
        assert dialog._active_fetch_worker is None
        assert second_worker.isFinished() is True
        assert fetch_worker.isFinished() is True
    finally:
        release_discovery.set()
        fetch_release.set()
        if dialog._active_discovery_worker is not None:
            _reclaim_qthread(dialog._active_discovery_worker, release_discovery, qapp)
        if fetch_worker is not None and fetch_worker.isRunning():
            _reclaim_qthread(fetch_worker, fetch_release, qapp)
        dispose_qt_root(dialog, qapp)
