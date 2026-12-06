# PYPOST-1522: Native PySide6 QThread Integration and Lifecycle Test Suite

## Research

### Codebase Analysis

1. **Core Cancellation & Adaptive Join (`pypost/core/cancellation.py`)**:
   - `CancellationTokenSource` / `CancellationToken`: Thread-safe cooperative cancellation using `threading.Lock` and `threading.Event`, supporting `cancel(reason)`, `is_cancellation_requested`, `wait(timeout)`, `register_callback(cb)`, `throw_if_cancellation_requested()` (raising `OperationCancelledError`), and `dispose()`.
   - `SupportsWait`: `@runtime_checkable` protocol defining `isRunning() -> bool` and `wait(msecs: int, /) -> bool | None`, matching `PySide6.QtCore.QThread`.
   - `_is_thread_alive(thread)`: Polymorphically checks `is_alive()` (`threading.Thread`), then `isRunning()` / `is_running()`, then `not isFinished()`.
   - `_slice_join(thread, slice_timeout)`: Converts `slice_timeout` seconds into integer milliseconds via `max(1, int(round(slice_timeout * 1000)))` and calls `wait_fn(msecs)` (with `TypeError` fallback to float seconds for Python doubles).
   - `_resolve_thread_name(thread, thread_name)`: Checks explicit `thread_name`, `thread.name`, callable `thread.objectName()` (Qt `QObject.objectName()`), string `objectName`, and finally `type(thread).__name__`.
   - `adaptive_thread_join(thread, timeout, *, policy, token, thread_name)`:
     - Immediately returns `True` if `thread is None` or `not _is_thread_alive(thread)` (covers not-yet-started and already-finished `QThread` instances).
     - Polls in progressive slices starting at `policy.initial_poll` (`0.005s`), multiplied by `policy.multiplier` (`1.5`), capped at `policy.max_poll` (`0.100s`), up to `timeout` (default `policy.default_timeout = 2.0s`).
     - Emits structured `DEBUG` logs per slice and on success, `INFO` drain progress every `policy.progress_log_interval` (`0.500s`), and `WARNING` on deadline expiration, returning `False`.
   - `call_with_cancellation_token(fn, *args, cancellation_token=..., **kwargs)`: Inspects signature and forwards `cancellation_token` when accepted.

2. **UI Workers & Lifecycle Wiring**:
   - `ManifestDiscoveryWorker(QThread)` (`pypost/ui/workers/manifest_discovery_worker.py`):
     - Signals: `discovery_completed = Signal(object, int)` and `discovery_failed = Signal(Exception, int)`.
     - `cancel()`: Sets `_cancelled = True`, calls `self.requestInterruption()`, and cancels `self._cts` (`CancellationTokenSource`).
     - `run()`: Calls `library_service.list_connections` and `list_manifest_collections` via `call_with_cancellation_token`, checks `_cancelled` / `isInterruptionRequested()`, suppresses `OperationCancelledError` and post-cancel errors, emits `discovery_completed` or `discovery_failed` only if not cancelled, and disposes `self._cts` in `finally`.
   - `CollectionFetchWorker(QThread)` (`pypost/ui/workers/collection_fetch_worker.py`):
     - Signals: `fetch_completed = Signal(object, int)` and `fetch_failed = Signal(Exception, int)`.
     - Same cooperative cancellation, stale signal suppression on cancel, and `self._cts.dispose()` pattern.
   - `ImportCollectionVariablesDialog` (`pypost/ui/dialogs/import_collection_variables_dialog.py`):
     - `_cancel_and_join_worker(worker, name, timeout)`: Invokes `worker.cancel()` (catching/logging exceptions) and delegates to `adaptive_thread_join`.
     - `_cancel_discovery_worker()` / `_cancel_fetch_worker()`: Clears active worker references and delegates to `_cancel_and_join_worker`.
     - Generation ID tracking (`_discovery_generation`, stale signal discard in `_on_discovery_completed` / `_on_discovery_failed`).
   - `LibraryPresenter` (`pypost/ui/presenters/library_presenter.py`):
     - `cancel_all_operations(timeout_ms)` & `teardown(timeout_ms)`: Cancels running `QThread` workers in `self._workers`, runs `adaptive_thread_join(worker, timeout=remaining)` across remaining budget, and pumps `QCoreApplication.instance().processEvents()`.

3. **Existing Qt Test Infrastructure (`tests/`)**:
   - `tests/conftest.py`: Sets `QT_QPA_PLATFORM=offscreen` before Qt imports, provides module-scoped `qapp` fixture, and enforces `pytest_runtest_setup` requiring an explicit `pytest.mark.timeout` on every collected test.
   - `tests/helpers/process_until.py`: Provides `process_until(predicate, timeout_s=...)` using a nested `QEventLoop` guarded by a daemon deadline scheduler so silent signals cannot hang `exec()`.
   - `tests/helpers/qt_wait.py`: Re-exports `wait_until` for bounded `processEvents()` polling.
   - `tests/helpers/qt_widget_dispose.py`: Provides `dispose_qt_root(widget, qapp)` for safe top-level widget teardown (`close` → `processEvents` → `deleteLater` → `sendPostedEvents(DeferredDelete)` → `processEvents`).
   - `tests/test_import_dialog_adaptive_worker_join_repro.py`: Previously tested `adaptive_thread_join` and `ImportCollectionVariablesDialog` using duck-typed Python doubles (`DuckTypedWorkerDouble`, `DynamicWorkerDouble`, `UnresponsiveWorkerDouble`), leaving real `PySide6.QtCore.QThread` C++/Qt semantics unverified.

4. **PySide6 `QThread` Semantics (Qt Documentation)**:
   - `QThread.requestInterruption()` sets an internal cooperative interruption flag checked via `isInterruptionRequested()`.
   - `QThread.isRunning()` is `True` between `start()` and `run()` exit; `QThread.isFinished()` becomes `True` once `run()` completes.
   - `QThread.wait(msecs)` blocks the caller in integer milliseconds until thread exit or timeout, returning `bool`.
   - Cross-thread signals from a `QThread` subclass or `moveToThread` worker are queued onto the receiver's thread event loop (`Qt.QueuedConnection` by default across threads), requiring `QEventLoop` / `qapp.processEvents()` to dispatch.

---

## Implementation Plan

### High-Level Plan

Create a dedicated, additive integration test suite in `tests/test_qthread_lifecycle_integration.py` that exercises real `PySide6.QtCore.QThread` instances across:

1. **Direct `QThread` Subclass & `moveToThread` Worker Lifecycle**:
   - Start, `isRunning()`/`isFinished()` state transitions, `requestInterruption()`, `isInterruptionRequested()`, and clean `wait(msecs)` teardown.
2. **Cooperative Cancellation Integration**:
   - `CancellationTokenSource` / `CancellationToken` callbacks and `OperationCancelledError` driving real `QThread` exit.
3. **`adaptive_thread_join` & `AdaptiveJoinPolicy` against Real `QThread`**:
   - Fast cooperative exit (`< deadline`, returns `True` promptly).
   - Slow drain within deadline (progressive backoff slices, returns `True`).
   - Unresponsive worker exceeding deadline (returns `False`, logs warning, then unblocks and joins in `finally`).
   - Already-finished and not-yet-started `QThread` (returns `True` immediately).
   - `QObject.objectName()` diagnostic resolution in `adaptive_thread_join` logs.
4. **Native Qt Signals & Event Loop Integrity**:
   - Cross-thread signal delivery (`finished`, custom completion/failure signals) via `process_until` / `QEventLoop` / `qapp.processEvents()`.
   - Stale signal suppression when cancelled mid-flight.
5. **Production UI Worker & Teardown Integration**:
   - Real `ManifestDiscoveryWorker` and `CollectionFetchWorker` execution with deterministic `threading.Event`-gated fake `library_service` (normal completion, cooperative cancellation, error suppression after cancel).
   - `ImportCollectionVariablesDialog` wiring (`_cancel_discovery_worker` / `_cancel_fetch_worker` / `reject()`) with real running `QThread` workers and `dispose_qt_root` cleanup.

### Mandatory — Failing Repro (next Step 3)

**`N/A — no behavioral change`**: PYPOST-1522 is an additive integration test suite verifying existing `pypost/core/cancellation.py`, `ManifestDiscoveryWorker`, `CollectionFetchWorker`, and `ImportCollectionVariablesDialog` behavior against real `PySide6.QtCore.QThread` instances. No production behavior changes are planned unless running the new suite exposes a genuine defect (in which case a targeted red test and fix would be scoped).

---

## Architecture

### System Module Diagram

```mermaid
flowchart TD
    Suite["tests/test_qthread_lifecycle_integration.py\n(pytestmark = pytest.mark.timeout(60))"]

    subgraph TestHelpers["Test Infrastructure & Synchronization"]
        Conftest["tests/conftest.py\n(qapp, QT_QPA_PLATFORM=offscreen)"]
        ProcessUntil["tests/helpers/process_until.py\n(QEventLoop bounded wait)"]
        Dispose["tests/helpers/qt_widget_dispose.py\n(dispose_qt_root)"]
        Sync["threading.Event gates\n(deterministic, zero time.sleep)"]
    end

    subgraph TestWorkers["Local Real QThread Test Doubles"]
        DirectSub["_EventGatedQThread(QThread)\n(direct run() + requestInterruption)"]
        MovedObj["_MovedWorker(QObject) + QThread\n(moveToThread + quit/wait)"]
        FakeLib["_GatedLibraryService\n(Event-gated list_connections / read_collection)"]
    end

    subgraph ProductionTargets["Production Modules Under Test"]
        Cancel["pypost/core/cancellation.py\n(adaptive_thread_join, AdaptiveJoinPolicy,\nCancellationTokenSource)"]
        ManifestW["pypost/ui/workers/manifest_discovery_worker.py\n(ManifestDiscoveryWorker)"]
        FetchW["pypost/ui/workers/collection_fetch_worker.py\n(CollectionFetchWorker)"]
        Dialog["pypost/ui/dialogs/import_collection_variables_dialog.py\n(ImportCollectionVariablesDialog)"]
    end

    Suite --> Conftest
    Suite --> ProcessUntil
    Suite --> Dispose
    Suite --> Sync
    Suite --> DirectSub
    Suite --> MovedObj
    Suite --> FakeLib

    DirectSub --> Cancel
    MovedObj --> Cancel
    FakeLib --> ManifestW
    FakeLib --> FetchW
    ManifestW --> Cancel
    FetchW --> Cancel
    Dialog --> ManifestW
    Dialog --> FetchW
    Dialog --> Cancel
```

### Module Descriptions & Responsibilities

| Component | Responsibility |
| --- | --- |
| `tests/test_qthread_lifecycle_integration.py` | Houses all real-`QThread` integration tests with module-level `pytestmark = pytest.mark.timeout(60)` (signal-based default timeout, compatible with GUI event loops per `do-testing`), `try/finally` thread cleanup, and `caplog` assertions where warning/debug diagnostics are verified. |
| `_EventGatedQThread(QThread)` (test-local) | Real `QThread` subclass whose `run()` signals `started_event`, waits on `release_event.wait(timeout=...)` and/or `isInterruptionRequested()` / `CancellationToken.wait()`, emits completion/failure signals only when not cancelled, and supports `objectName()` naming. |
| `_MovedWorker(QObject)` + `QThread` (test-local) | Exercises Qt's `moveToThread(thread)` pattern (`started` -> `work`, `finished` -> `thread.quit`) with `QEventLoop` signal delivery and `quit()`/`wait()` teardown. |
| `_GatedLibraryService` (test-local) | Deterministic fake service for `ManifestDiscoveryWorker` and `CollectionFetchWorker` using `threading.Event` barriers (`entered_event`, `proceed_event`) so tests pause the worker mid-flight without `time.sleep` and unblock cleanly on cancel or teardown. |
| `tests/helpers/process_until.py` | Drives bounded `QEventLoop` waiting for cross-thread Qt signals (`discovery_completed`, `finished`, etc.) without polling sleeps. |
| `tests/helpers/qt_widget_dispose.py` | Cleans up `ImportCollectionVariablesDialog` via `dispose_qt_root(dialog, qapp)` in `finally` blocks to drain `DeferredDelete` events. |

### Module Interaction Scheme

1. **Test Setup & Synchronization**:
   - Each test receives the module-scoped `qapp` fixture.
   - Worker threads signal a `threading.Event` (`entered`) upon entering `run()`, allowing the test thread to deterministically observe `worker.isRunning() is True` before triggering cancellation or join.
   - No `time.sleep()` is used for synchronization; slow-drain tests release `proceed_event` from a `threading.Timer` or callback after a bounded slice, or use `CancellationToken.register_callback(proceed_event.set)` for cooperative exit.

2. **Thread Cleanup Guarantee (`try/finally`)**:
   - Every test that starts a `QThread` (especially timeout-boundary tests where `adaptive_thread_join` intentionally returns `False`) wraps execution in `try ... finally`:
     ```python
     try:
         ...
     finally:
         proceed_event.set()
         thread.requestInterruption()
         thread.quit()
         assert thread.wait(2000), "QThread leaked past test teardown"
         qapp.processEvents()
     ```
   - This guarantees zero orphaned OS threads survive past any test, even on assertion failure.

3. **Timeout & Event Loop Rules (`do-testing`)**:
   - `pytestmark = pytest.mark.timeout(60)` at module scope using pytest-timeout's default signal method (never `method="thread"` with a running Qt event loop).
   - Every internal `threading.Event.wait(timeout=...)` and `QThread.wait(msecs)` uses a bounded timeout (`<= 5.0s` / `2000ms`).
   - All `QEventLoop` waits use `process_until(..., timeout_s=5.0)` from `tests/helpers/process_until.py`.

### Architectural Patterns & Justification

1. **Event-Gate Synchronization over Wall-Clock Sleeps**:
   - *Justification*: `time.sleep` causes flakiness under CI CPU contention. `threading.Event` barriers make worker entry, mid-flight cancellation, and slow-drain timing deterministic.
2. **Guaranteed `try/finally` Thread Reclamation**:
   - *Justification*: Real `PySide6.QtCore.QThread` objects abort the Python/Qt process (`QThread: Destroyed while thread is still running`) if garbage-collected while still running. Explicit `unblock -> requestInterruption -> quit -> wait(2000)` in `finally` prevents crashes and leaks.
3. **Reuse of Repository Qt Test Helpers**:
   - *Justification*: Reusing `qapp`, `process_until`, and `dispose_qt_root` avoids duplicating event-loop or widget-disposal boilerplate and inherits existing hang-resistance guarantees.

### Key Interfaces / Contracts Verified

- `adaptive_thread_join(thread: SupportsWaitOrJoin | None, timeout: float | None = None, *, policy: AdaptiveJoinPolicy | None = None, token: CancellationToken | None = None, thread_name: str | None = None) -> bool`
- `QThread` native interface: `start()`, `isRunning()`, `isFinished()`, `requestInterruption()`, `isInterruptionRequested()`, `wait(msecs: int) -> bool`, `quit()`, `objectName()`, `setObjectName(str)`, `finished` signal.
- `ManifestDiscoveryWorker(library_service, generation_id, parent=None)`: `start()`, `cancel()`, `discovery_completed(object, int)`, `discovery_failed(Exception, int)`.
- `CollectionFetchWorker(library_service, connection_id, collection_path, generation_id, parent=None)`: `start()`, `cancel()`, `fetch_completed(object, int)`, `fetch_failed(Exception, int)`.
- `ImportCollectionVariablesDialog`: `_start_manifest_discovery()`, `_cancel_discovery_worker()`, `_cancel_fetch_worker()`, `reject()`.

---

## Q&A

1. **Q: Should `tests/test_qthread_lifecycle_integration.py` use `method="thread"` for `pytest.mark.timeout`?**
   **A:** No. Per `do-testing/SKILL.md`, GUI/event-loop tests must use the default signal-based timeout (`pytestmark = pytest.mark.timeout(60)`) because `method="thread"` can segfault while a Qt event loop is running.

2. **Q: How are slow-drain and timeout-boundary tests kept deterministic without `time.sleep`?**
   **A:** For fast cooperative exit, `CancellationToken.register_callback(release_event.set)` unblocks the worker immediately on cancel. For slow-drain within deadline, a short `threading.Timer` (e.g., `0.04s`) sets `release_event` while `adaptive_thread_join` polls with `AdaptiveJoinPolicy(initial_poll=0.005, multiplier=1.5, max_poll=0.020)` and `timeout=1.0`, verifying `joined is True` and multiple polling slices in `caplog`. For timeout boundary, `release_event` stays unset during `adaptive_thread_join(thread, timeout=0.05)` (asserting `joined is False` and warning log), and is then set in `finally` before `thread.wait(2000)`.
