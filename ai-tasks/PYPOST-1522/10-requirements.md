# PYPOST-1522: Native PySide6 QThread integration and lifecycle test suite

## Goals

Previously, thread teardown and cooperative cancellation behavior for UI background workers (such as in PYPOST-1453) were verified primarily against in-memory duck-typed Python doubles rather than real operating-system threads managed by Qt. While duck-typed doubles validate control-flow logic, they cannot guarantee that real `PySide6.QtCore.QThread` instances—with native C++/Qt thread scheduling, `wait(msecs)` semantics, `isRunning()`/`isFinished()` state transitions, and queued cross-thread signal delivery—behave identically without deadlocks, crashes, missed signals, or hung teardown.

The business goal of PYPOST-1522 is to establish end-to-end confidence in background worker lifecycle reliability so that users experience responsive cancellation, safe dialog/presenter teardown, and crash-free Qt signal handling under real OS thread execution.

## User Stories

1. **As a desktop application user**, when I cancel an in-progress background operation or close a dialog while work is running, I want the background worker to stop cooperatively and release UI resources promptly so the application remains responsive and never freezes or crashes.
2. **As a desktop application user**, when a background operation completes or fails normally before cancellation, I want its results or errors to be delivered reliably to the UI via Qt signals without race conditions or stale updates.
3. **As a maintainer**, I want automated integration verification exercising real `PySide6.QtCore.QThread` instances with native Qt event loops, signals, cooperative cancellation, and adaptive thread join so that regressions in native Qt threading semantics are caught automatically in CI.

## Definition of Done

1. **Real OS-level QThread Lifecycle Verified**: Automated tests spawn and execute real `PySide6.QtCore.QThread` workers (not only Python mocks or duck-typed doubles) through start, execution, completion, and teardown.
2. **Cooperative Cancellation End-to-End**: Cancelling a running `QThread` worker via cooperative cancellation (cancellation token, interruption request, and/or worker cancel hook) causes the worker to stop cleanly and join within bounded teardown deadlines.
3. **Adaptive Join Behavior with Native QThread**: `adaptive_thread_join` is verified against real `QThread` instances across all key outcomes:
   - Fast cooperative exit (returns `True` promptly without waiting for the full timeout).
   - Slow drain within deadline (completes and returns `True` after progressive polling slices).
   - Unresponsive worker exceeding deadline (returns `False` cleanly when the deadline expires, with safe cleanup afterwards so no orphaned threads leak past test completion).
   - Already-finished or not-yet-started `QThread` (returns `True` immediately).
4. **Native Qt Event Loop & Signal Delivery**: Cross-thread Qt signals emitted from real `QThread` workers are delivered through a real Qt event loop, and cancelled workers do not emit stale completion or failure signals after cancellation.
5. **Production Worker Integration**: Existing Qt worker lifecycles (such as collection variable import workers and/or library presenter workers) are exercised with real `QThread` execution and cooperative cancellation/teardown.
6. **Test Suite Determinism and Bounded Execution**: All new integration tests are deterministic, declare explicit execution timeouts, clean up all spawned threads before exiting, and pass under headless CI execution.

## Task Description

### Programming Language

- **Python**

### Functional Requirements

1. **Native QThread Execution**: Tests must exercise real `PySide6.QtCore.QThread` objects scheduled on OS threads, including `start()`, `isRunning()`, `isFinished()`, `requestInterruption()`, `isInterruptionRequested()`, and `wait(msecs)`.
2. **Cooperative Cancellation Integration**: Verify integration between `CancellationTokenSource` / `CancellationToken` (including cancellation callbacks and `OperationCancelledError`) and `QThread` worker lifecycles.
3. **Adaptive Thread Join Validation**: Verify `adaptive_thread_join` (and `AdaptiveJoinPolicy`) correctly handles real `QThread` millisecond `wait(msecs)` semantics, `objectName()` thread naming in diagnostics, fast-exit latency, progressive backoff on slow drain, and timeout boundary behavior.
4. **Qt Signal & Event Loop Integrity**: Verify that signals emitted from background `QThread` workers (completion, failure, and `finished` lifecycle signals) are processed accurately by a Qt event loop, and that cooperative cancellation suppresses stale completion/failure emissions.
5. **UI Worker Lifecycle Coverage**: Exercise real `QThread` workers used in the UI layer (such as `ManifestDiscoveryWorker`, `CollectionFetchWorker`, or `ImportCollectionVariablesDialog` / `LibraryPresenter` worker cancellation paths) under real thread scheduling.

### Non-Functional Requirements

1. **Determinism**: Tests must synchronize via thread-safe primitives or Qt signal/event-loop waits rather than fragile fixed sleeps, avoiding flakiness under CI load.
2. **Bounded Execution & Timeout Compliance**: Every test must define explicit pytest timeout markers and complete within a short bounded duration.
3. **No Thread Leaks**: Every spawned `QThread` (including intentionally slow or timed-out test workers) must be unblocked and cleanly joined during test teardown so no background threads remain alive after tests finish.
4. **Headless Compatibility**: Tests must run reliably in headless Linux environments (consistent with the repository's existing Qt test suite).

### Scope Boundaries

- **In Scope**:
  - Authoring an automated integration test suite for real `PySide6.QtCore.QThread` lifecycles, cooperative cancellation, `adaptive_thread_join`, and native Qt event loops/signals.
  - Fixing any minor lifecycle or testability defect uncovered in `pypost/core/cancellation.py` or Qt workers only if strictly required to satisfy the real `QThread` lifecycle contract.
- **Out of Scope**:
  - Implementing a zombie thread tracking/reaper registry (tracked separately in PYPOST-1523).
  - Defining new static `Protocol` contracts for thread join objects (already tracked in PYPOST-1521).
  - Rewriting production UI dialogs or unrelated worker classes.

### Main Domain Entities

- **Qt Worker Thread (`QThread`)**: An OS-backed background execution unit managed by Qt, exposing running/finished state, interruption requests, and millisecond-bounded wait.
- **Cooperative Cancellation Token**: A thread-safe cancellation signal and callback mechanism used to notify running workers to abort work promptly.
- **Adaptive Thread Join**: A bounded polling coordinator that waits for a worker thread to terminate using progressive intervals up to a deadline.
- **Qt Event Loop & Signals**: The message-dispatch mechanism that delivers cross-thread completion, failure, and lifecycle notifications from background workers to receivers.

## Q&A

1. **Q: Why is a separate integration suite needed if PYPOST-1453 already tested `adaptive_thread_join`?**
   **A:** PYPOST-1453's tests used duck-typed Python doubles (`DuckTypedWorkerDouble`, etc.) and `threading.Thread` rather than real `PySide6.QtCore.QThread` instances. Real `QThread` instances involve C++/Qt native thread state transitions, `wait(msecs)` integer millisecond contracts, and queued signal delivery through a Qt event loop, which were identified as a missing test gap in `ai-tasks/PYPOST-1453/60-tech-debt.md`.
2. **Q: Are production code changes expected?**
   **A:** This task is primarily an integration test suite task. Production code should not be modified unless running against real `QThread` instances exposes a genuine defect in cooperative cancellation or `adaptive_thread_join`.
