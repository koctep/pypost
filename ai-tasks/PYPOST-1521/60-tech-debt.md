# PYPOST-1521: Technical Debt Analysis

## Shortcuts Taken

- **Legacy duck-typing fallbacks omitted from `SupportsWait`**:
  - `_is_thread_alive` in `pypost/core/cancellation.py` (L208–L213) retains runtime `getattr` fallbacks for `is_running` and `isFinished`, whereas `SupportsWait` (L190–L195) only requires `isRunning(self) -> bool` and `wait(self, msecs: int, /) -> bool | None`.
  - **Impact**: A custom test double implementing only `is_running`/`wait` or `isFinished`/`wait` without `isRunning` works at runtime but would be rejected by `mypy` when passed to `adaptive_thread_join`. This is an intentional trade-off (documented in `20-architecture.md`) to keep `SupportsWait` aligned with `PySide6.QtCore.QThread` and avoid loosening the static contract.
- **No static `cancel()` requirement on `SupportsWaitOrJoin`**:
  - `ImportCollectionVariablesDialog._cancel_and_join_worker` (`pypost/ui/dialogs/import_collection_variables_dialog.py`, L344–L346) continues to look up `cancel()` via `getattr(worker, "cancel", None)` because `threading.Thread` and bare `QThread` do not implement `cancel()`. Intentional per `20-architecture.md`.

## Code Quality Issues

- **No new code quality issues introduced by PYPOST-1521**:
  - `SupportsJoin`, `SupportsWait`, and `SupportsWaitOrJoin` in `pypost/core/cancellation.py` have concise docstrings, are exported in `__all__`, and declare `wait(self, msecs: int, /) -> bool | None` with a positional-only parameter matching `PySide6.QtCore.QThread.wait`.
  - `make lint` and `make typecheck` pass with 0 new warnings or errors.
- **Pre-existing minor duplication in worker name resolution**:
  - `ImportCollectionVariablesDialog._cancel_discovery_worker` (L357) and `_cancel_fetch_worker` (L365) resolve `getattr(worker, "name", None) or ...` before calling `_cancel_and_join_worker` (L349), which repeats `getattr(worker, "name", None) or name` before delegating to `adaptive_thread_join` (`_resolve_thread_name`). Pre-existing and benign.

## Missing Tests

- **Timeout markers**: `tests/test_pypost_1521_protocol_repro.py` declares module-level `pytestmark = pytest.mark.timeout(60)` (L17) — **no missing-timeout-marker `BLOCKER`**.
- **Native `PySide6.QtCore.QThread` runtime conformance**:
  - `tests/test_pypost_1521_protocol_repro.py` verifies `isinstance(threading.Thread(), SupportsJoin)` and `isinstance(_QtStyleWorkerDouble(), SupportsWait)`, but does not instantiate a real `PySide6.QtCore.QThread` in the unit test. Native `QThread` lifecycle/integration testing is already tracked separately in `PYPOST-1522`.
- **Negative static `mypy` rejection test**:
  - `test_runtime_checkable_conformance` verifies runtime `isinstance` rejection for `object()` and `_PartialAliveOnly`, and `make typecheck` verifies all production callers (`adaptive_thread_join`, `_cancel_and_join_worker`, `LibraryPresenter`, `MCPServerManager`). There is no dedicated `mypy` subprocess test asserting that `mypy` rejects a non-conforming argument; adding one is unnecessary given `make typecheck` coverage.

## Performance Concerns

- **None**. `SupportsJoin`, `SupportsWait`, and `SupportsWaitOrJoin` are static typing constructs. Neither `adaptive_thread_join` nor `_cancel_and_join_worker` invokes `isinstance(..., SupportsWaitOrJoin)` in runtime polling paths, preserving zero runtime overhead.

## Follow-up Tasks

- **New `BLOCKER` items**: None.
- **New unticketed `NON-BLOCKER` items**: None.
- **Already-tracked related Sprint 2104 tickets** (do not duplicate):
  - `PYPOST-1522` — Native `PySide6.QtCore.QThread` OS lifecycle integration tests.
  - `PYPOST-1523` — Zombie thread tracking / reaper registry.
- **Pre-existing baseline test failures** (already tracked; unrelated to `PYPOST-1521`):
  - `PYPOST-1474`, `PYPOST-1475`, `PYPOST-1553`, `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567`, `PYPOST-1586`, `PYPOST-1587`.
