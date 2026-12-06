# PYPOST-1523: Zombie thread tracking and reaper registry for timed-out workers

## Research

Inspection of the PyPost codebase (`pypost/core/cancellation.py`, `pypost/main.py`, `pypost/daemon.py`, `pypost/ui/main_window_lifecycle.py`, `pypost/ui/presenters/library_presenter.py`, `pypost/ui/dialogs/import_collection_variables_dialog.py`, and `pypost/core/qt/mcp_server.py`) shows:

1. **Current Bounded Join Behavior (`pypost/core/cancellation.py`)**:
   - `adaptive_thread_join(thread, timeout=..., *, policy=..., token=..., thread_name=...)` supports `SupportsWaitOrJoin` (`SupportsJoin` for `threading.Thread` via `is_alive()` / `join()`, and `SupportsWait` for `QThread` via `isRunning()` / `wait()`).
   - When the join deadline expires with `_is_thread_alive(thread)` still `True`, `adaptive_thread_join` logs a single `WARNING` (`"Worker thread exceeded join deadline: ..."`) and returns `False`.
   - Callers such as `ImportCollectionVariablesDialog._cancel_and_join_worker` (`pypost/ui/dialogs/import_collection_variables_dialog.py:335-350`), `LibraryPresenter.cancel_all_operations` (`pypost/ui/presenters/library_presenter.py:965`), and `McpServer.stop` (`pypost/core/qt/mcp_server.py:217`) then proceed with teardown and drop or nullify their worker references.

2. **Application Lifecycle & Exit Hooks**:
   - **Desktop GUI (`pypost/main.py:155-195`)**: `main()` creates `QApplication`, runs `compose_app()`, starts `AgentUiAttachHost`, executes `app.exec()`, stops `attach_host`, logs `app_shutdown`, calls `composed.mcp_registry.stop_all()` and `composed.metrics.stop_server()`, and calls `sys.exit(exit_code)`.
   - **Main Window Close (`pypost/ui/main_window_lifecycle.py:158-174`)**: `shutdown_for_exit()` flushes state, runs `window.teardown(timeout_ms=5000)`, waits for encrypted storage if needed, and stops MCP controllers.
   - **Headless Daemon (`pypost/daemon.py:32-75`)**: `main()` connects `application.aboutToQuit.connect(runtime.shutdown)` and calls `runtime.shutdown()` in a `finally:` block after `application.exec()`.
   - Neither `main.py` nor `daemon.py` currently performs a centralized final pass over timed-out background workers.

3. **Python Threading & Qt Compatibility Constraints**:
   - Python/Qt threads cannot be safely force-killed without risking corrupted interpreter/Qt state.
   - Holding a strong reference to a timed-out `threading.Thread` or `QThread` prevents premature Python wrapper garbage collection while the underlying thread is still executing, and ensures `id(thread)` remains unique for the lifetime of the tracked entry.
   - `threading.Timer` with `daemon=True` provides a lightweight, Qt-free periodic reaper that works identically in GUI, headless daemon, and unit-test environments without requiring a running `QEventLoop`.

## Implementation Plan

1. **Create `pypost/core/zombie_thread_registry.py`**:
   - Implement `ZombieWorkerSnapshot`, `ZombieShutdownReport`, and `ZombieThreadRegistry` with thread-safe (`threading.Lock`) registration, idempotent `id(thread)` deduplication, lazy `threading.Timer(daemon=True)` periodic reaping, rate-limited periodic warning logs, inspection (`count`, `snapshot()`), and bounded `shutdown(timeout=...)`.
   - Provide process-wide singleton accessor `get_zombie_thread_registry()` with `atexit` fallback registration.
2. **Integrate with `pypost/core/cancellation.py`**:
   - Add keyword-only `track_on_timeout: bool = True` to `adaptive_thread_join(...)`.
   - When `adaptive_thread_join` times out while `_is_thread_alive(thread)` is `True` and `track_on_timeout` is `True`, register the worker in `get_zombie_thread_registry()`.
   - Re-export `get_zombie_thread_registry` or keep imports clean without circular dependencies (`zombie_thread_registry.py` does not need to import `adaptive_thread_join` if `shutdown()` uses a local/injected join helper or `cancellation.py` imports `zombie_thread_registry` lazily/directly).
3. **Integrate with Application Exit Hooks**:
   - `pypost/main.py`: Call `get_zombie_thread_registry().shutdown(timeout=2.0)` during `app_shutdown` after `composed.mcp_registry.stop_all()` and `composed.metrics.stop_server()`.
   - `pypost/daemon.py`: Call `get_zombie_thread_registry().shutdown(timeout=2.0)` in the `finally:` shutdown block after `runtime.shutdown()`.
   - Register `atexit` hook on singleton creation as a safety net for non-standard exits.
4. **Testing & Verification**:
   - Write Step 3 failing repro tests first (`tests/test_pypost_1523_zombie_reaper_repro.py`), verify red, implement Steps 1–3 until green, then run `make check` and `make typecheck`.

**Mandatory — Failing Repro (next Step 3):**
- **Test file**: `tests/test_pypost_1523_zombie_reaper_repro.py` (with module-level `pytestmark = pytest.mark.timeout(30)` and per-test `@pytest.mark.timeout(10)`).
- **What it asserts**:
  1. Calling `adaptive_thread_join(worker, timeout=0.02)` on a `threading.Event`-blocked worker returns `False` and automatically registers the worker in `get_zombie_thread_registry()` (`count == 1`, `snapshot()` contains worker name and `alive=True`), while `track_on_timeout=False` skips registration.
  2. Duplicate registration of the same worker (`id(worker)`) is idempotent (`count == 1`).
  3. Periodic reaper detects when the `threading.Event` is released, joins/reaps the worker, removes it from the registry (`count == 0`), and logs an info reap message (`caplog`).
  4. Rate-limited periodic warning: a worker remaining alive across multiple fast reaper intervals emits a warning only once per `warning_interval` rather than on every sweep.
  5. Concurrent `register`, `reap_once`, and `snapshot` calls from multiple threads complete without race conditions or exceptions.
  6. `shutdown(timeout=...)` stops the periodic timer, reaps workers that finish within budget, honors the bounded timeout for permanently blocked workers, logs a summary warning for remaining workers, and returns an accurate `ZombieShutdownReport`.
  7. Exit hooks in `pypost/main.py` and `pypost/daemon.py` invoke `shutdown` on the registry.
- **How to force failure without external deps**: Use `threading.Thread` and duck-typed `SupportsWait` worker doubles blocked on `threading.Event` instances, plus short test-configured `reap_interval` / `warning_interval` on `ZombieThreadRegistry` instances (no sleeps or live network/Qt event loops).
- **Sequencing**: Research (Step 2) → Write red test `tests/test_pypost_1523_zombie_reaper_repro.py` and confirm failure (Step 3) → Implement `zombie_thread_registry.py`, `cancellation.py` hook, and exit hooks until green (Step 4).

## Architecture

### System Module Diagram

```mermaid
flowchart TD
    Caller["Callers (ImportDialog, LibraryPresenter, McpServer)"] -->|"adaptive_thread_join(worker, timeout, track_on_timeout=True)"| Cancel["pypost.core.cancellation"]
    Cancel -->|"on timeout & still alive"| Registry["pypost.core.zombie_thread_registry.ZombieThreadRegistry"]
    Registry -->|"lazy start when count > 0"| Reaper["threading.Timer (daemon=True)"]
    Reaper -->|"reap_once() on interval"| Registry
    Registry -->|"strong ref + liveness/join"| Worker["SupportsWaitOrJoin (Thread / QThread / Double)"]
    Main["pypost.main / pypost.daemon / atexit"] -->|"shutdown(timeout=2.0)"| Registry
```

### Module Responsibilities

1. **`pypost/core/zombie_thread_registry.py`**:
   - **`ZombieWorkerEntry`** (internal dataclass): Holds `worker_id: int`, `thread: SupportsWaitOrJoin` (strong reference), `name: str`, `registered_at: float`, and `last_warned_at: float`.
   - **`ZombieWorkerSnapshot`** (frozen dataclass): Public read-only view (`worker_id`, `name`, `registered_at`, `elapsed_seconds`, `alive`).
   - **`ZombieShutdownReport`** (frozen dataclass): Result of `shutdown()` (`reaped_count`, `remaining_count`, `remaining_names`, `elapsed_seconds`).
   - **`ZombieThreadRegistry`**:
     - Thread-safe state guarded by `threading.Lock`.
     - Lazy background reaper using `threading.Timer(reap_interval, ...)` with `daemon=True`, active **only** while tracked entries exist and shutdown has not started.
     - Periodic `reap_once()` removes finished workers (performing a non-blocking final join to release OS/thread resources) and emits rate-limited `WARNING` logs for workers still alive beyond `warning_interval`.
     - Bounded `shutdown(timeout=...)` cancels the timer, prevents new timer scheduling, attempts cooperative bounded joins across remaining workers without holding the registry lock, removes reaped entries, and logs a clear summary of any unjoined workers.
   - **`get_zombie_thread_registry()`**: Thread-safe singleton accessor registering an `atexit` fallback cleanup.

2. **`pypost/core/cancellation.py`**:
   - Extends `adaptive_thread_join` with `track_on_timeout: bool = True`.
   - On deadline expiration with `_is_thread_alive(thread) == True`, delegates to `get_zombie_thread_registry().register(thread, name=name)` if `track_on_timeout` is `True`.
   - Preserves existing non-blocking return (`False`) and all existing `SupportsWaitOrJoin` behavior.

3. **`pypost/main.py` & `pypost/daemon.py`**:
   - Invoke `get_zombie_thread_registry().shutdown(timeout=2.0)` during application exit teardown after subsystem shutdowns complete.

### Module Interaction Scheme

1. **Normal Worker Teardown**: `adaptive_thread_join` joins the worker within deadline and returns `True`. `ZombieThreadRegistry` is untouched and no timer is running.
2. **Timed-Out Worker Handoff**: `adaptive_thread_join` hits its deadline, logs the initial timeout warning, calls `registry.register(thread, name=name)`, and returns `False`. `register()` stores the strong reference keyed by `id(thread)` (idempotently) and starts the daemon `threading.Timer` if none is active.
3. **Periodic Reaping**: When the timer fires, `reap_once()` checks liveness outside the lock (or via brief snapshot), reaps finished workers, logs `INFO` on reap, logs rate-limited `WARNING` for persistent workers, and reschedules the timer only if `count > 0` and not shutting down.
4. **Application Exit**: `main.py` / `daemon.py` / `atexit` calls `registry.shutdown(timeout=2.0)`. The timer is cancelled, remaining workers are given a bounded cooperative join pass (with `track_on_timeout=False` to prevent re-registration), finished workers are removed, and any remaining stuck workers are logged at `WARNING`.

### Architectural Patterns & Justification

- **Registry Pattern + Strong Reference Ownership**: Centralizes lifecycle ownership of abandoned `SupportsWaitOrJoin` workers in one place, preventing silent reference loss and `id()` reuse collisions while workers are still running.
- **Lazy Daemon Timer (`threading.Timer`)**: Avoids spawning persistent background threads when no zombie workers exist (zero overhead in the nominal case) and works uniformly in both Qt GUI and headless/test environments.
- **Lock-Free Blocking / Snapshot-Then-Act**: Holding `threading.Lock` only for fast dictionary/timer mutations and releasing it before `join()`/`wait()` or logging prevents deadlocks if a worker's completion interacts with the registry.
- **Cooperative Bounded Shutdown**: Honors strict exit deadlines using proportional/remaining budget allocation so one permanently hung worker cannot starve other workers or hang process exit.

### Main Interfaces and APIs

```python
@dataclass(frozen=True)
class ZombieWorkerSnapshot:
    worker_id: int
    name: str
    registered_at: float
    elapsed_seconds: float
    alive: bool

@dataclass(frozen=True)
class ZombieShutdownReport:
    reaped_count: int
    remaining_count: int
    remaining_names: tuple[str, ...]
    elapsed_seconds: float

class ZombieThreadRegistry:
    def __init__(
        self,
        reap_interval: float = 5.0,
        warning_interval: float = 30.0,
    ) -> None: ...

    @property
    def count(self) -> int: ...

    def register(
        self,
        thread: SupportsWaitOrJoin | None,
        name: str | None = None,
    ) -> bool: ...

    def snapshot(self) -> list[ZombieWorkerSnapshot]: ...

    def reap_once(self) -> int: ...

    def shutdown(self, timeout: float = 2.0) -> ZombieShutdownReport: ...

    def clear(self) -> None: ...

def get_zombie_thread_registry() -> ZombieThreadRegistry: ...
```

And in `pypost/core/cancellation.py`:

```python
def adaptive_thread_join(
    thread: SupportsWaitOrJoin | None,
    timeout: float | None = None,
    *,
    policy: AdaptiveJoinPolicy | None = None,
    token: CancellationToken | None = None,
    thread_name: str | None = None,
    track_on_timeout: bool = True,
) -> bool: ...
```

## Q&A

1. **Why key the registry by `id(thread)`?**
   - Duck-typed `SupportsWait` / `QThread` instances are not guaranteed to be hashable, whereas `id(thread)` is always an `int`. Because the registry retains a strong reference to `thread` until it is reaped or removed, Python cannot reuse that `id()` for another object while the entry is active.
2. **How do we avoid circular imports between `cancellation.py` and `zombie_thread_registry.py`?**
   - `zombie_thread_registry.py` can define or import lightweight liveness/join helpers (or `cancellation.py` can import `get_zombie_thread_registry` from `pypost.core.zombie_thread_registry` while `zombie_thread_registry.py` imports `SupportsWaitOrJoin` / `_is_thread_alive` / `_slice_join` / `_resolve_thread_name` from a shared module or via local import inside `shutdown()`). Using a local import for `adaptive_thread_join` inside `shutdown()` (or sharing the small helpers) completely avoids circular import issues at module load time.
3. **Why use `reap_interval=5.0` and `warning_interval=30.0` as defaults?**
   - A 5-second sweep interval promptly releases finished workers with negligible CPU overhead, while a 30-second warning interval gives operators visibility into persistent zombies without flooding logs. Both are configurable via constructor arguments for deterministic, fast unit tests.
