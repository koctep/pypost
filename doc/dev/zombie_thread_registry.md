# Zombie Thread Registry and Reaper (PYPOST-1523)

## Overview

`pypost.core.zombie_thread_registry` provides centralized lifecycle tracking, periodic reaping, rate-limited warning diagnostics, and bounded application-exit cleanup for background workers that exceed their teardown join deadline.

When [`adaptive_thread_join`](../../pypost/core/cancellation.py#L253-L334) times out while a worker is still alive, callers can return immediately to keep the UI responsive without silently leaking or losing track of the lingering worker. Instead, the worker is handed off to the process-wide `ZombieThreadRegistry` singleton.

## Architecture

```mermaid
flowchart TD
    Caller["Callers (Dialogs, Presenters, McpServer)"] -->|"adaptive_thread_join(worker, timeout, track_on_timeout=True)"| Cancel["pypost.core.cancellation"]
    Cancel -->|"on timeout while alive"| Registry["ZombieThreadRegistry"]
    Registry -->|"lazy start when count > 0"| Reaper["threading.Timer (daemon=True)"]
    Reaper -->|"reap_once() on interval"| Registry
    Registry -->|"strong ref + liveness/join"| Worker["SupportsWaitOrJoin (Thread / QThread / Double)"]
    Exit["pypost.main / pypost.daemon / atexit"] -->|"shutdown(timeout=2.0)"| Registry
```

### Key Components

- **Registry ownership (`ZombieThreadRegistry`)**: Thread-safe (`threading.Lock`) container keyed by `id(thread)`. Holding a strong reference to each timed-out `SupportsWaitOrJoin` worker prevents premature wrapper garbage collection and guarantees `id()` uniqueness while the worker remains tracked.
- **Lazy daemon reaper (`threading.Timer`)**: A `daemon=True` timer named `"pypost-zombie-reaper"` is started only when at least one worker is tracked and `shutdown()` has not begun. When all tracked workers are reaped, no background timer runs.
- **Snapshot-then-act locking**: `reap_once()` and `shutdown()` copy active entries under the lock, then perform liveness checks, joins, and logging outside the lock to avoid deadlocks.
- **Bounded cooperative exit**: `shutdown(timeout=2.0)` stops the reaper timer, prevents new registrations, distributes the remaining time budget across still-alive workers using `adaptive_thread_join(..., track_on_timeout=False)`, and logs any remaining unjoined workers.

## API / Usage

### `ZombieThreadRegistry`

Located in [`pypost/core/zombie_thread_registry.py`](../../pypost/core/zombie_thread_registry.py):

- `ZombieThreadRegistry(reap_interval: float = 5.0, warning_interval: float = 30.0)`: Creates a registry instance. Both intervals must be positive (`ValueError` otherwise).
- `count -> int`: Returns the number of currently tracked workers.
- `register(thread: SupportsWaitOrJoin | None, name: str | None = None) -> bool`: Idempotently registers a live worker. Returns `False` if `thread` is `None`, already finished, already tracked, or the registry is shutting down.
- `snapshot() -> list[ZombieWorkerSnapshot]`: Returns a point-in-time list of `ZombieWorkerSnapshot(worker_id, name, registered_at, elapsed_seconds, alive)` records.
- `reap_once() -> int`: Sweeps tracked workers, runs a best-effort zero-timeout join on finished workers, removes them from the registry, and emits rate-limited `WARNING` logs for workers still alive past `warning_interval`. Returns the number of reaped workers.
- `shutdown(timeout: float = 2.0) -> ZombieShutdownReport`: Cancels the reaper timer, performs a bounded final join pass over remaining workers, and returns `ZombieShutdownReport(reaped_count, remaining_count, remaining_names, elapsed_seconds)`.
- `clear() -> None`: Cancels any active timer, clears tracked entries, and resets shutdown state (primarily for test isolation).

### `get_zombie_thread_registry()`

Returns the process-wide `ZombieThreadRegistry` singleton and registers an `atexit` fallback (`_shutdown_singleton_registry`) on first initialization.

### `adaptive_thread_join(..., track_on_timeout: bool = True)`

In [`pypost/core/cancellation.py`](../../pypost/core/cancellation.py#L253-L334):

- `track_on_timeout` defaults to `True`. When the join deadline expires and `_is_thread_alive(thread)` is still `True`, `adaptive_thread_join` registers the worker with `get_zombie_thread_registry().register(thread, name=name)` before returning `False`.
- Pass `track_on_timeout=False` when a caller explicitly handles timeout retention itself or during `ZombieThreadRegistry.shutdown()` to prevent re-registration.

## Exit Shutdown Hooks

Application exit paths invoke `get_zombie_thread_registry().shutdown(timeout=2.0)` after subsystem teardown:

- **Desktop GUI** ([`pypost/main.py`](../../pypost/main.py#L190-L198)): Called after `composed.mcp_registry.stop_all()` and `composed.metrics.stop_server()` before `sys.exit(exit_code)`.
- **Headless daemon** ([`pypost/daemon.py`](../../pypost/daemon.py#L68-L73)): Called in the `finally:` block immediately after `runtime.shutdown()`.
- **`atexit` fallback** ([`pypost/core/zombie_thread_registry.py`](../../pypost/core/zombie_thread_registry.py#L322-L339)): Safety net for non-standard exits when the singleton was initialized.

## Configuration

| Parameter | Default | Description |
| --- | --- | --- |
| `reap_interval` | `5.0` s | Interval between periodic `reap_once()` timer sweeps while entries exist. |
| `warning_interval` | `30.0` s | Minimum per-worker interval between repeated `"Zombie worker still alive"` warnings. |
| `shutdown(timeout=...)` | `2.0` s | Total cooperative join budget during application exit. |

## Troubleshooting

- **Repeated `"Zombie worker still alive"` warnings**: Identify the `worker=<name>` and `elapsed=<seconds>` fields in logs. Check whether the worker honors `CancellationToken` or `QThread.isInterruptionRequested()`, or whether blocking I/O needs an abort callback (see [HTTP Transport Abort and Session Teardown](http_transport_abort.md)).
- **`"ZombieThreadRegistry shutdown completed with N lingering worker(s)"` at exit**: One or more workers did not finish within the `2.0s` exit budget. Python/Qt threads are never force-killed to avoid corrupting interpreter or Qt state; inspect the worker names listed in the warning to add cooperative cancellation checkpoints.
- **Inspecting active zombies at runtime**: Call `get_zombie_thread_registry().snapshot()` in diagnostics or tests to inspect `worker_id`, `name`, `elapsed_seconds`, and `alive`.
