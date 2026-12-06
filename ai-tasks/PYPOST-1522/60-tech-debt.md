# PYPOST-1522: Technical Debt Analysis

## Shortcuts Taken

1. **Direct private attribute assignment for `CollectionFetchWorker` in dialog teardown test**:
   - In `tests/test_qthread_lifecycle_integration.py` (`test_import_dialog_real_qthread_cancel_and_reject_teardown`, lines 585 and 605), `CollectionFetchWorker` instances are constructed in the test and assigned directly to `dialog._active_fetch_worker` rather than triggered through the dialog's UI/slot path. This keeps the test focused on real `QThread` cancellation and `reject()` teardown without driving full UI selection state, but leaves the dialog's own `CollectionFetchWorker` creation/signal-wiring path untested under real `QThread` in this suite.
2. **Wall-clock `threading.Timer` in slow-drain progressive backoff test**:
   - `test_adaptive_thread_join_slow_drain_progressive_backoff` (`tests/test_qthread_lifecycle_integration.py:283`) uses `threading.Timer(0.04, release.set)` against `AdaptiveJoinPolicy(initial_poll=0.005, multiplier=1.5, max_poll=0.020)` and `assert len(slice_logs) >= 2`. Under extreme CI CPU starvation, if the timer fires before the second polling slice runs, the slice-count assertion could become timing-sensitive.
3. **Un-gated `list_manifest_collections` in `_GatedLibraryService`**:
   - `_GatedLibraryService.list_manifest_collections` (`tests/test_qthread_lifecycle_integration.py:152-157`) returns immediately without calling `_gate(cancellation_token)`, so mid-flight cancellation during the second phase of `ManifestDiscoveryWorker.run()` is not exercised.

## Code Quality Issues

1. **Multi-scenario test functions**:
   - `test_manifest_discovery_worker_completion_and_failure_signals` (`tests/test_qthread_lifecycle_integration.py:374-420`) and `test_collection_fetch_worker_completion_and_cancel_suppression` (`tests/test_qthread_lifecycle_integration.py:469-531`) each exercise two independent lifecycle scenarios sequentially in one test function with separate `try/finally` blocks. Splitting each into single-scenario tests would improve failure isolation and readability.

## Missing Tests

1. **`LibraryPresenter` real `QThread` teardown and budget sharing**:
   - `ai-tasks/PYPOST-1522/20-architecture.md` and `10-requirements.md` identify `LibraryPresenter.cancel_all_operations(timeout_ms)` and `teardown(timeout_ms)` as UI worker cancellation paths, but `tests/test_qthread_lifecycle_integration.py` does not yet exercise `LibraryPresenter` with real `QThread` workers and shared timeout budgets.
2. **`CollectionFetchWorker` normal failure (`fetch_failed`) and `OperationCancelledError` suppression**:
   - `ManifestDiscoveryWorker` tests both `discovery_failed` emission and `OperationCancelledError` (`raise_cancelled=True`) suppression on cancel, whereas `CollectionFetchWorker` in `tests/test_qthread_lifecycle_integration.py` only covers `fetch_completed` and post-cancel `RuntimeError` suppression.
3. **`adaptive_thread_join` `INFO` drain-progress log and explicit `token=` argument**:
   - `tests/test_qthread_lifecycle_integration.py` verifies `DEBUG` slice logs and `WARNING` timeout logs, but does not verify `INFO` drain-progress logging (`policy.progress_log_interval`) or passing `token=cts.token` directly to `adaptive_thread_join()` with a real `QThread`.
4. **Mid-flight cancellation during `ManifestDiscoveryWorker` `list_manifest_collections()` phase**:
   - Only `list_connections()` is gated by `_GatedLibraryService._gate()`.

## Performance Concerns

- **None**. `PYPOST-1522` is an additive test-only change (`tests/test_qthread_lifecycle_integration.py`) with no production code modifications. Test execution uses bounded `threading.Event` barriers, a `0.04s` timer in the slow-drain test, and a `0.05s` deadline in the timeout-boundary test, keeping total runtime well under 1 second.

## Follow-up Tasks

- **No `BLOCKER` items**: All tests declare module-level `pytestmark = pytest.mark.timeout(60)` (signal-based, compatible with Qt event loops), use bounded waits, and reclaim all `QThread` instances in `try/finally` blocks.
- `NON-BLOCKER`: Expand `tests/test_qthread_lifecycle_integration.py` to cover `LibraryPresenter.cancel_all_operations()` / `teardown()` with real `QThread` workers, `CollectionFetchWorker` `fetch_failed` and `OperationCancelledError` paths, `adaptive_thread_join(..., token=...)` / `INFO` drain-progress logging, and dialog-driven `CollectionFetchWorker` instantiation. → [PYPOST-1598](https://pypost.atlassian.net/browse/PYPOST-1598)
- `NON-BLOCKER`: Refactor multi-scenario test functions in `tests/test_qthread_lifecycle_integration.py` into single-scenario tests and, if CI timing flakiness ever occurs, replace `threading.Timer(0.04, release.set)` with a deterministic slice-triggered release. → [PYPOST-1599](https://pypost.atlassian.net/browse/PYPOST-1599)
- Note: Zombie thread tracking/reaper is already tracked in `PYPOST-1523`, static `Protocol` contracts in `PYPOST-1521`, and pre-existing baseline test failures in `PYPOST-1474`, `PYPOST-1475`, `PYPOST-1553`, `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567`, `PYPOST-1586`, `PYPOST-1587`.
