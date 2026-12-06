# PYPOST-1527: Configurable Per-Operation Join Grace Period in LibraryPresenter

## Research

### Codebase Inspection Findings

1. **Current Bulk Cancellation and Teardown (`pypost/ui/presenters/library_presenter.py`)**:
   - `LibraryPresenter.__init__` (lines 117–168) accepts `service`, `overlay_manager`, `parent`, `connection_store`, `metrics`, and `clock`, with no presenter-level configuration or settings object.
   - `LibraryPresenter.cancel_all_operations(self, timeout_ms: int = 1000) -> bool` (lines 929–972):
     - Immediately returns `True` when no workers in `self._workers` are running (`worker.isRunning()`).
     - Calls `worker.cancel()` on every running worker and logs `library_presenter_operation_cancelling library_id=%s operation=%s`.
     - If `timeout_ms <= 0`, returns `all(not worker.isRunning() for _, worker in running_workers)` without waiting.
     - Otherwise, computes a single shared deadline `deadline = time.monotonic() + (timeout_ms / 1000.0)` and sequentially calls `adaptive_thread_join(worker, timeout=remaining)` for each running worker.
   - `LibraryPresenter.teardown(self, timeout_ms: int = 1000) -> None` (lines 974–995):
     - Idempotent via `self._torn_down`.
     - Logs `library_presenter_teardown_started timeout_ms=%d active_ops=%d`.
     - Calls `self.cancel_all_operations(timeout_ms=timeout_ms)`, emits `operation_state_changed(lib_id, op, False)` for remaining `_active_operations`, clears `_active_operations` and `_workers`, and logs `library_presenter_teardown_completed`.
   - `LibraryPresenter.close(self, timeout_ms: int = 1000) -> None` (lines 997–999):
     - Delegates directly to `self.teardown(timeout_ms=timeout_ms)`.

2. **Cooperative Cancellation Primitives (`pypost/core/cancellation.py`)**:
   - `CancellationTokenSource` / `CancellationToken` provide thread-safe cooperative cancellation.
   - `adaptive_thread_join(thread, timeout=..., ...)` polls `SupportsWaitOrJoin` workers (`QThread` via `isRunning()`/`wait()`, `threading.Thread` via `is_alive()`/`join()`) with adaptive backoff up to `timeout` seconds.

3. **Worker & Dialog Integration**:
   - `LibraryOperationWorker` (`pypost/core/qt/library_operation_worker.py`) wraps one injected service callable on a `QThread`, exposing `cancel()` which sets `_cancelled = True`, calls `requestInterruption()`, and cancels its `CancellationTokenSource`.
   - `LibraryManagerDialog` (`pypost/ui/dialogs/library_dialogs.py`, lines 710–723) invokes `self.presenter.teardown()` (with no arguments) in `closeEvent` and `reject`.

4. **Repository Settings & Policy Conventions**:
   - `CollectionImportLifecyclePolicy` (`pypost/core/collection_import_lifecycle_policy.py`) establishes the repo pattern for presenter/lifecycle timing configuration: a `@dataclass(frozen=True)` with `__post_init__` validation that explicitly rejects `bool` (`isinstance(value, bool)`), non-`int`, and out-of-range values, plus a `resolve_*` helper method.
   - `AppSettings` (`pypost/models/settings.py`) holds application-wide persisted user preferences; `LibraryPresenter` is currently decoupled from `AppSettings` and does not require persisted UI settings changes for PYPOST-1527.

5. **Existing Contract Tests**:
   - `tests/test_library_presenter_cancel_repro.py` verifies `cancel_operation`, `cancel_all_operations`, `teardown(timeout_ms=...)`, `close(timeout_ms=...)`, idempotency, late signal suppression, idle instant return, dialog close hooks, and observability log assertions (including `"timeout_ms=1000"` in `library_presenter_teardown_started` when `teardown()` is called with default arguments).

## Implementation Plan

1. **Introduce `LibraryPresenterSettings` (`pypost/ui/presenters/library_presenter.py`)**:
   - Define `DEFAULT_CANCEL_TIMEOUT_MS = 1000`.
   - Define `@dataclass(frozen=True) class LibraryPresenterSettings` with `cancel_timeout_ms: int = DEFAULT_CANCEL_TIMEOUT_MS` and `operation_cancel_timeouts_ms: Mapping[str, int] = field(default_factory=dict)`.
   - Implement `__post_init__` validation and defensive immutable wrapping (`MappingProxyType`) of `operation_cancel_timeouts_ms`.
   - Implement `resolve_cancel_timeout_ms(self, operation: str, timeout_ms: int | None = None) -> int` enforcing the precedence order.
2. **Integrate Settings into `LibraryPresenter`**:
   - Add optional `settings: Optional[LibraryPresenterSettings] = None` parameter to `LibraryPresenter.__init__` (defaulting to `LibraryPresenterSettings()`), and expose a read-only `settings` property.
   - Update `cancel_all_operations(self, timeout_ms: int | None = None) -> bool`, `teardown(self, timeout_ms: int | None = None) -> None`, and `close(self, timeout_ms: int | None = None) -> None`.
   - Update `cancel_all_operations` to cancel all running workers immediately, resolve each worker's grace period using `self._settings.resolve_cancel_timeout_ms(op, timeout_ms=timeout_ms)`, and join each worker against its own deadline anchored to a shared `cancel_started = time.monotonic()` timestamp.
   - Update `teardown` logging to emit the effective default or explicit `timeout_ms` (`timeout_ms if timeout_ms is not None else self._settings.cancel_timeout_ms`).
3. **Preserve Full Backward Compatibility**:
   - Callers constructing `LibraryPresenter(...)` without `settings` get `cancel_timeout_ms=1000` and empty `operation_cancel_timeouts_ms`.
   - Callers invoking `cancel_all_operations(timeout_ms=...)`, `teardown(timeout_ms=...)`, or `close(timeout_ms=...)` with an explicit `int` override all configured per-operation and default settings.
   - Callers invoking `teardown()` with no arguments (such as `LibraryManagerDialog.closeEvent` / `reject`) automatically honor `LibraryPresenterSettings`.
4. **Add Unit/Contract Tests & Run Quality Gates**:
   - Verify red tests fail before production changes, implement changes until green, and run `make check` and `make typecheck`.

**Mandatory — Failing Repro (next Step 3):**
- **File**: `tests/test_pypost_1527_cancel_grace_period_repro.py`
- **Sequencing**: Research (Step 2) -> write red test file without modifying production code (Step 3) -> implement `LibraryPresenterSettings` and `LibraryPresenter` updates until all tests pass (Step 4).
- **How failure is forced without live external deps**: Uses `MagicMock(spec=GitLibraryService)` and simulated cooperative worker callables synchronized with `threading.Event` and `CancellationToken`, requiring no live Git CLI, network remotes, or filesystem repositories.
- **Assertions (desired behavior)**:
  1. `test_library_presenter_settings_validation_and_precedence`: `LibraryPresenterSettings` is importable from `pypost.ui.presenters.library_presenter`, defaults to `cancel_timeout_ms=1000` and empty `operation_cancel_timeouts_ms`, enforces precedence (`explicit timeout_ms > operation_cancel_timeouts_ms[op] > cancel_timeout_ms > 1000`), and raises `ValueError` on negative integers, booleans, non-integer timeouts, or blank operation names.
  2. `test_presenter_uses_configured_default_cancel_timeout`: `LibraryPresenter(service=..., settings=LibraryPresenterSettings(cancel_timeout_ms=2500))` allows a cooperative worker taking ~1200 ms to drain cleanly when `cancel_all_operations()` is called without `timeout_ms` (returns `True`).
  3. `test_presenter_per_operation_grace_period_overrides_default`: With `cancel_timeout_ms=100` and `operation_cancel_timeouts_ms={"clone": 2500}`, a `clone` worker taking ~1200 ms to exit finishes cleanly on `cancel_all_operations()`, while an unconfigured operation uses the 100 ms default.
  4. `test_presenter_explicit_timeout_overrides_settings`: Calling `cancel_all_operations(timeout_ms=100)` or `teardown(timeout_ms=100)` overrides `operation_cancel_timeouts_ms={"clone": 5000}` and `cancel_timeout_ms=3000`, returning `False` within a bounded wait (`< 1000 ms`) for a stuck worker.
  5. `test_presenter_teardown_and_close_honor_settings`: `teardown()` and `close()` (with `timeout_ms=None`) apply `LibraryPresenterSettings`, log the effective `timeout_ms` in `library_presenter_teardown_started`, and remain idempotent.
  6. `test_presenter_zero_grace_period_cancels_without_blocking`: Configuring `operation_cancel_timeouts_ms={"refresh": 0}` (or passing `timeout_ms=0`) requests cancellation asynchronously without waiting for worker exit.
  7. `test_presenter_multi_operation_concurrent_grace_periods`: When `refresh` (100 ms) and `clone` (2500 ms) run concurrently, `cancel_all_operations()` cancels both immediately and gives `clone` its full grace period anchored to cancellation start without summing timeouts unnecessarily.

## Architecture

### System Module Diagram

```mermaid
flowchart TD
    Dialog["LibraryManagerDialog (closeEvent / reject)"] -->|"teardown()"| Presenter["LibraryPresenter"]
    Caller["External Caller"] -->|"cancel_all_operations(timeout_ms) / teardown(timeout_ms)"| Presenter
    Settings["LibraryPresenterSettings"] -->|"cancel_timeout_ms & operation_cancel_timeouts_ms"| Presenter
    Presenter -->|"resolve_cancel_timeout_ms(op, timeout_ms)"| Settings
    Presenter -->|"worker.cancel()"| Worker["LibraryOperationWorker (QThread)"]
    Presenter -->|"adaptive_thread_join(worker, timeout=remaining)"| CancelCore["pypost.core.cancellation"]
    CancelCore -->|"wait(msecs) / isRunning()"| Worker
```

### Module Responsibilities

| Module / Component | Responsibility |
| --- | --- |
| `LibraryPresenterSettings` (`pypost/ui/presenters/library_presenter.py`) | Immutable configuration value object holding `cancel_timeout_ms` and `operation_cancel_timeouts_ms`, validating inputs on construction, and resolving per-operation grace periods with deterministic precedence. |
| `LibraryPresenter` (`pypost/ui/presenters/library_presenter.py`) | Owns `self._settings`, initiates cooperative cancellation on all running workers, resolves per-operation join deadlines anchored to cancellation start, and coordinates `teardown` / `close` lifecycle and observability logging. |
| `pypost.core.cancellation` (`adaptive_thread_join`) | Executes bounded adaptive-backoff thread joins against each `LibraryOperationWorker` up to the resolved remaining deadline. |
| `LibraryOperationWorker` (`pypost/core/qt/library_operation_worker.py`) | Propagates cooperative cancellation (`requestInterruption()` + `CancellationTokenSource.cancel()`) to the background service callable. |
| `LibraryManagerDialog` (`pypost/ui/dialogs/library_dialogs.py`) | Invokes `self.presenter.teardown()` on close/reject; no changes required because `teardown()` defaults to `timeout_ms=None` and reads `self._settings`. |

### Module Interaction Scheme

```mermaid
sequenceDiagram
    participant C as Caller / Dialog
    participant P as LibraryPresenter
    participant S as LibraryPresenterSettings
    participant W as LibraryOperationWorker
    participant J as adaptive_thread_join

    C->>P: cancel_all_operations(timeout_ms=None)
    alt No running workers
        P-->>C: return True (immediate)
    else Active workers exist
        loop For each (lib_id, op), worker
            P->>S: resolve_cancel_timeout_ms(op, timeout_ms)
            S-->>P: resolved_ms
            P->>W: worker.cancel()
        end
        Note over P: cancel_started = time.monotonic()
        loop For each (lib_id, op), worker with resolved_ms
            alt resolved_ms <= 0
                P->>W: check worker.isRunning()
            else resolved_ms > 0
                Note over P: remaining = max(0.0, cancel_started + resolved_ms/1000 - now)
                P->>J: adaptive_thread_join(worker, timeout=remaining)
                J-->>P: joined (bool)
            end
        end
        P-->>C: return all_joined
    end
```

### Architectural Patterns and Justification

1. **Immutable Policy Value Object (`@dataclass(frozen=True)`)**:
   - Mirrors `CollectionImportLifecyclePolicy` in `pypost/core/collection_import_lifecycle_policy.py`.
   - Freezing the dataclass and wrapping `operation_cancel_timeouts_ms` in `types.MappingProxyType` prevents accidental runtime mutation of shared settings instances across presenters or tests.
2. **Dependency Injection with Backward-Compatible Defaults**:
   - `LibraryPresenter.__init__` accepts `settings: Optional[LibraryPresenterSettings] = None` and defaults to `LibraryPresenterSettings()`, ensuring zero breaking changes for existing call sites and tests.
3. **Shared Cancellation Anchor (`cancel_started`) for Per-Operation Deadlines**:
   - All running workers are signalled with `worker.cancel()` before any join wait begins, and each worker's deadline is computed as `cancel_started + (resolved_ms / 1000.0)`.
   - Because workers abort concurrently on separate `QThread`s, total wall-clock wait is bounded by `max(resolved_ms)` rather than `sum(resolved_ms)`, keeping UI teardown responsive while giving heavy operations (e.g., `clone`) their full configured grace period.

### Interfaces and Validation Rules

#### `LibraryPresenterSettings`

```python
DEFAULT_CANCEL_TIMEOUT_MS: int = 1000

@dataclass(frozen=True)
class LibraryPresenterSettings:
    """Configuration for LibraryPresenter cancellation and teardown grace periods."""

    cancel_timeout_ms: int = DEFAULT_CANCEL_TIMEOUT_MS
    operation_cancel_timeouts_ms: Mapping[str, int] = field(default_factory=dict)

    def resolve_cancel_timeout_ms(
        self,
        operation: str,
        timeout_ms: int | None = None,
    ) -> int:
        ...
```

#### Precedence Rules

For a given `operation` name and optional caller `timeout_ms`:
1. **Explicit caller `timeout_ms`** (when `timeout_ms is not None`) — takes highest precedence. Values `<= 0` trigger asynchronous cancellation without waiting.
2. **Per-operation override** (`operation_cancel_timeouts_ms[operation]`) — used when `timeout_ms is None` and `operation` is present in `operation_cancel_timeouts_ms`.
3. **Configured presenter default** (`cancel_timeout_ms`) — used when `timeout_ms is None` and `operation` has no per-operation entry.
4. **Built-in fallback (`1000` ms)** — default value of `LibraryPresenterSettings.cancel_timeout_ms` when no custom settings are supplied.

#### Validation Rules

- **`LibraryPresenterSettings.cancel_timeout_ms`**:
  - Must be an `int` and **not** a `bool` (`isinstance(value, bool) or not isinstance(value, int)` raises `ValueError`).
  - Must be `>= 0` (negative values raise `ValueError`; `0` is permitted to configure non-blocking asynchronous cancellation by default).
- **`LibraryPresenterSettings.operation_cancel_timeouts_ms`**:
  - Must be a `Mapping` (non-mapping raises `ValueError` / `TypeError` — normalized to `ValueError` for predictable validation).
  - Each key must be a non-empty `str` (`not isinstance(op, str) or not op.strip()` raises `ValueError`).
  - Each value must be a non-negative `int` and **not** a `bool` (`isinstance(ms, bool) or not isinstance(ms, int) or ms < 0` raises `ValueError`).
  - Stored internally as `MappingProxyType(dict(self.operation_cancel_timeouts_ms))` so external dict mutations cannot bypass validation.
- **Call-time `timeout_ms` in `cancel_all_operations`, `teardown`, `close`**:
  - `None` means "use `LibraryPresenterSettings` resolution".
  - When not `None`, must be an `int` and **not** a `bool` (`isinstance(timeout_ms, bool) or not isinstance(timeout_ms, int)` raises `ValueError`).
  - Non-positive values (`timeout_ms <= 0`) are accepted at call time and trigger asynchronous cancellation without blocking, preserving backward compatibility.

#### Updated `LibraryPresenter` Signatures

```python
class LibraryPresenter(QObject):
    def __init__(
        self,
        service: Optional[GitLibraryService | LibraryManagerService] = None,
        overlay_manager: Optional[LocalOverlayManager] = None,
        parent: Optional[QObject] = None,
        connection_store: Optional[LibraryConnectionStore] = None,
        metrics: MetricsTrackerProtocol | None = None,
        clock: Optional[Callable[[], datetime]] = None,
        settings: Optional[LibraryPresenterSettings] = None,
    ) -> None: ...

    @property
    def settings(self) -> LibraryPresenterSettings: ...

    def cancel_all_operations(self, timeout_ms: int | None = None) -> bool: ...
    def teardown(self, timeout_ms: int | None = None) -> None: ...
    def close(self, timeout_ms: int | None = None) -> None: ...
```

#### Backward Compatibility

- Existing callers instantiating `LibraryPresenter(...)` without `settings` receive `LibraryPresenterSettings()` (`cancel_timeout_ms=1000`, `operation_cancel_timeouts_ms={}`).
- Existing callers calling `cancel_all_operations()`, `teardown()`, or `close()` without arguments experience identical 1000 ms default behavior and identical `library_presenter_teardown_started timeout_ms=1000 ...` log output.
- Existing callers passing explicit `timeout_ms` (e.g., `teardown(timeout_ms=500)` or `cancel_all_operations(timeout_ms=0)`) continue to have their explicit `timeout_ms` honored directly.

## Q&A

- **Q: Why is `LibraryPresenterSettings` a standalone frozen dataclass rather than fields on `AppSettings`?**
  - **A**: `LibraryPresenter` currently has no dependency on `AppSettings`, and `PYPOST-1527` scopes grace-period configuration to the presenter and cancellation policy layer. Keeping `LibraryPresenterSettings` self-contained avoids coupling presenter lifecycle tests to persisted user settings, while allowing `AppSettings` to populate `LibraryPresenterSettings` in the future if UI-exposed settings are added.
- **Q: How are multiple concurrent operations with different grace periods joined?**
  - **A**: All running workers are cancelled first, then each worker is joined up to `cancel_started + (resolved_ms / 1000.0)` using `adaptive_thread_join`. This guarantees each operation receives up to its configured grace period while bounding total wall-clock wait to the maximum resolved grace period rather than the sum.
- **Q: Why allow `0` in `LibraryPresenterSettings` while rejecting negative values?**
  - **A**: A `0` ms grace period has a well-defined meaning in the requirements ("triggers cooperative cancellation asynchronously without waiting for worker exit"), making it useful for lightweight operations like `refresh`. Negative values in persistent configuration are ambiguous/invalid and therefore rejected with `ValueError`, while call-time `timeout_ms <= 0` remains accepted for backward compatibility.
