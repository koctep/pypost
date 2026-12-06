# PYPOST-1527: Technical Debt Analysis

## Summary

- **BLOCKER**: None (0 blockers; all new tests in `tests/test_pypost_1527_cancel_grace_period_repro.py` declare module-level `pytestmark = pytest.mark.timeout(30)` and per-test `@pytest.mark.timeout(10)`).
- **NON-BLOCKER**: 6 minor follow-up / deferred items documented below.

## Shortcuts Taken

1. **`NON-BLOCKER` — `LibraryPresenterSettings` is not yet wired into `AppSettings` or `LibraryManagerDialog`**:
   - `LibraryPresenterSettings` (`pypost/ui/presenters/library_presenter.py`) is a standalone frozen dataclass injected via `LibraryPresenter.__init__(..., settings=...)`.
   - `AppSettings` (`pypost/models/settings.py`) and `LibraryManagerDialog` (`pypost/ui/dialogs/library_dialogs.py`) do not yet expose or persist user-configurable cancellation grace periods, and `LibraryPresenterSettings` defaults `operation_cancel_timeouts_ms` to `{}` (preserving 1000 ms fallback for all operations unless configured by the caller).
   - This was intentionally scoped out of `PYPOST-1527` to keep presenter lifecycle configuration decoupled from persisted UI settings.

## Code Quality Issues

1. **`NON-BLOCKER` — Sequential join order in `LibraryPresenter.cancel_all_operations` is not sorted by `resolved_ms`**:
   - In `pypost/ui/presenters/library_presenter.py`, `cancel_all_operations` cancels all running workers up front, anchors deadlines to `cancel_started = time.monotonic()`, and joins workers in `self._workers` insertion order.
   - If a long-timeout worker (e.g., `2500` ms) appears before a short-timeout worker (e.g., `100` ms) and hangs for its full grace period, the `library_presenter_operation_cancel_timeout` warning for the shorter-timeout worker is delayed until after the longer-timeout join returns (with `remaining = 0.0`).
   - Total wall-clock wait remains bounded by `max(resolved_ms)`, so functional correctness is preserved; sorting `worker_timeouts` by `resolved_ms` ascending would emit timeout warnings promptly per deadline.

2. **`NON-BLOCKER` — Exact-match operation keys without whitespace normalization**:
   - `LibraryPresenterSettings.__post_init__` rejects blank keys (`not op.strip()`), but stores keys verbatim without stripping surrounding whitespace. Callers passing padded or differently cased operation names would fall back to `cancel_timeout_ms`.

3. **`NON-BLOCKER` — Non-blocking `0` ms grace period during `teardown()` leaves worker unwinding asynchronously**:
   - When `operation_cancel_timeouts_ms` configures `0` ms for an operation (or `timeout_ms <= 0` is passed), `teardown()` requests cancellation, does not wait for thread exit, and clears `self._workers` and `self._active_operations`. This matches the existing `timeout_ms <= 0` contract and is documented in `50-observability.md`.

## Missing Tests

1. **`NON-BLOCKER` — Explicit test coverage for call-time `timeout_ms` type/negative edge cases**:
   - `tests/test_pypost_1527_cancel_grace_period_repro.py` validates `LibraryPresenterSettings` rejection of `bool`, `float`, `str`, and negative `int`, and tests call-time `timeout_ms=100` and settings-level `0` ms.
   - Call-time `_validate_optional_int_timeout` rejection of `bool`/`str` on `cancel_all_operations` / `teardown` / `close`, as well as explicit `TypeError` assertions on mutating `settings.operation_cancel_timeouts_ms` (`MappingProxyType`), are not directly asserted in `tests/test_pypost_1527_cancel_grace_period_repro.py`.

## Performance Concerns

- None identified. All running workers are signalled with `worker.cancel()` before any join begins, and per-operation deadlines share `cancel_started = time.monotonic()`, bounding total teardown/cancellation wait to `max(resolved_ms)` rather than `sum(resolved_ms)`.

## Follow-up Tasks

1. **`NON-BLOCKER` — Wire `LibraryPresenterSettings` to `AppSettings` / dialog construction (optional product follow-up)**: -> [PYPOST-1606](https://pypost.atlassian.net/browse/PYPOST-1606)
   - If user-configurable or operation-specific default grace periods (e.g., longer default for `clone`) are desired at the application level, construct `LibraryPresenterSettings` from `AppSettings` when instantiating `LibraryPresenter` in `LibraryManagerDialog`.
2. **`NON-BLOCKER` — Sort `worker_timeouts` by `resolved_ms` ascending in `LibraryPresenter.cancel_all_operations`**: -> [PYPOST-1607](https://pypost.atlassian.net/browse/PYPOST-1607)
   - Ensures shorter-deadline timeout warnings are logged promptly rather than after a longer-deadline worker finishes waiting.
3. **`NON-BLOCKER` — Add edge-case assertions to `tests/test_pypost_1527_cancel_grace_period_repro.py`**: -> [PYPOST-1608](https://pypost.atlassian.net/browse/PYPOST-1608)
   - Cover call-time `_validate_optional_int_timeout` errors (`bool`/`str`), negative call-time `timeout_ms`, and `MappingProxyType` immutability on `LibraryPresenterSettings.operation_cancel_timeouts_ms`.
4. **`NON-BLOCKER — pre-existing` — Unrelated pre-existing suite failures**:
   - No new failures were introduced by `PYPOST-1527`. Any unrelated pre-existing test failures in the broader repository suite remain tracked under existing keys (`PYPOST-1474`, `PYPOST-1475`, `PYPOST-1553`, `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567`, `PYPOST-1586`, `PYPOST-1587`).
