# PYPOST-1520: Multi-threaded stress and race-condition tests for nested cancellation

## Research

### Codebase Inspection

1. **Cooperative Cancellation Primitives (`pypost/core/cancellation.py`)**:
   - `CancellationTokenSource` uses `threading.Lock` (`_lock`) and `threading.Event` (`_event`) to guarantee thread-safe state transitions across `cancel()`, `is_cancellation_requested`, `cancellation_reason`, and `register_callback()`.
   - `CancellationToken.throw_if_cancellation_requested()` performs a lock-free `threading.Event.is_set()` check and raises `OperationCancelledError`.
   - `adaptive_thread_join()` provides bounded, adaptive-backoff thread joining with deadline enforcement.

2. **Nested Library Lookup & Read Paths (`pypost/core/library_manager_service.py`)**:
   - `list_connections(cancellation_token)` checks cancellation before and after `connection_store.load()` and `predefined_library.discover()`.
   - `get_connection(stable_id, cancellation_token)` delegates to `list_connections(cancellation_token=...)` with pre- and post-delegation checkpoints.
   - `read_manifest(stable_id, cancellation_token)` delegates to `get_connection(...)` then calls `find_and_read_manifest(...)`.
   - `list_manifest_collections(stable_id, cancellation_token)` calls `get_connection(...)`, `find_and_read_manifest(...)`, `validate_manifest_collections(...)`, and checks `cancellation_token` on every iteration of `manifest.collections` before `read_collection_file(...)`.
   - `read_collection(stable_id, relative_path, cancellation_token)` calls `list_manifest_collections(...)`, checks `cancellation_token`, re-resolves `get_connection(...)`, and raises `ValueError("library_invalid: selected library is no longer connected")` if the connection disappeared between calls.
   - `disconnect(stable_id)` removes the registry entry via `connection_store.remove(stable_id)`. `delete(record, confirmed=True)` removes the managed clone directory via `git_service.delete_library_at(...)`, deletes overlay state, and removes the registry entry.

3. **Collection Import Service (`pypost/core/library_collection_import.py`)**:
   - `list_entries(connection=None, *, cancellation_token=None)` calls `_connections(cancellation_token=...)` (when `connection is None`), checks `cancellation_token` at the start of each connection iteration and each `manifest.collections` iteration.
   - `resolve_entries(entries, *, cancellation_token=None)` checks `cancellation_token` at the start of each selected entry, then calls `_find_connection(entry.library_id, cancellation_token=cancellation_token)` inside a `try ... except LibraryCollectionImportError ... except Exception:` block.
   - **Concurrency Edge Case Found**: In `resolve_entries` (`pypost/core/library_collection_import.py:305-374`), `_find_connection` is executed inside the `try ... except Exception as exc:` block (line 369). If mid-flight cancellation arrives while `_find_connection` is executing, `OperationCancelledError` is caught by `except Exception` and converted into a per-entry diagnostic string instead of propagating `OperationCancelledError`.

4. **Connection Registry Persistence (`pypost/core/library_connection_store.py`)**:
   - `save()` writes to a temporary file (`tempfile.mkstemp`) and atomically swaps `self.path` via `os.replace()`. Concurrent readers of `self.path` see either the complete pre-update or post-update JSON.
   - `LibraryConnectionStore.load()` mutates instance attributes `self.diagnostics` and `self._disconnected_legacy` without a `threading.Lock`, and `LibraryManagerService.list_connections()` mutates `self.diagnostics` without a lock. Concurrent `add()`/`remove()` calls perform unsynchronized read-modify-write cycles on `self.path`.

5. **Existing Test Coverage & Repo Patterns**:
   - `tests/test_forward_cancellation_nested_helpers_repro.py` and `tests/test_library_import_cancel_checkpoints_repro.py` cover single-threaded forwarding, pre-cancelled tokens, and synchronous hook-based mid-loop cancellation.
   - Existing concurrency tests in `tests/` (e.g., `tests/test_session_slots_stress.py`, `tests/test_library_operation_interrupt_repro.py`, `tests/test_presenter_teardown_contract_repro.py`) consistently use `threading.Event`, `threading.Barrier`, `pytest.mark.timeout(...)`, and bounded `wait(timeout=...)` / `join(timeout=...)` instead of `time.sleep`.

### Deterministic Concurrency Testing Research

- Using `threading.Barrier(parties, timeout=...)` aligns worker and controller threads at exact execution boundaries before releasing them simultaneously, avoiding scheduler-dependent `time.sleep` flakiness.
- Using paired `threading.Event` gates (`entered` / `release`) with bounded `.wait(timeout=...)` guarantees deterministic mid-flight interleaving (e.g., pausing a reader thread inside a wrapped I/O or lookup function while another thread triggers `cts.cancel()` or `manager.disconnect()`/`delete()`).
- Combining `pytest.mark.timeout(...)` (`do-testing` Integration/Benchmark tier: 60s) with bounded internal waits ensures any deadlock surfaces immediately as a `BrokenBarrierError` or timeout failure rather than hanging CI.

## Implementation Plan

1. **Create Dedicated Concurrency & Stress Integration Test Suite**:
   - Add `tests/test_nested_cancellation_concurrency_stress.py` (Qt-free, isolated `tmp_path` fixtures, module-level `pytestmark = pytest.mark.timeout(60)`).
   - Build local synchronization & fault-injection helpers (gate wrappers around `find_and_read_manifest`, `load_collection_import_candidates`, and `connection_store.load`, plus a thread-safe outcome/exception collector and guaranteed `finally` thread teardown).
2. **Implement Three Required Concurrency Test Groups**:
   - **Group A — Mid-Flight Cross-Thread Cancellation**: Deterministic `Event`-gated cancellation from a controller thread while worker threads are mid-flight inside `LibraryManagerService` (`get_connection`, `read_manifest`, `list_manifest_collections`, `read_collection`) and `LibraryCollectionImportService` (`list_entries`, `resolve_entries`).
   - **Group B — Concurrent Connection Deletion / Disconnection During Active Nested Reads**: `Barrier`/`Event`-synchronized races where a mutator thread calls `disconnect()` or `delete(confirmed=True)` (including simultaneous duplicate disconnect/delete calls) while a reader thread is between `list_manifest_collections` and `get_connection`/`read_collection_file` or inside `list_entries`/`resolve_entries`.
   - **Group C — High-Scale (100+ Connections) Parallel Stress & Rapid Cancellation**: Provision 120 isolated library connections on `tmp_path`, launch 12–16 parallel worker threads synchronized with `threading.Barrier`, mix uncancelled and rapidly cancelled `CancellationTokenSource` instances, and assert clean results, prompt aborts, and zero orphaned threads via `adaptive_thread_join`.
3. **Verify & Handle Any Surfaced Production Concurrency Bug**:
   - If the mid-flight cancellation test for `LibraryCollectionImportService.resolve_entries` confirms that `OperationCancelledError` from `_find_connection` is swallowed by `except Exception` (line 369), apply a minimal `except OperationCancelledError: raise` guard in `resolve_entries`.
4. **Run Quality Gates**:
   - Execute `make check` (`lint`, `test`, `verify-ai-tasks`) and `make typecheck`.

**Mandatory — Failing Repro (next Step 3):** `N/A — no behavioral change`. This ticket is an additive multi-threaded stress and race-condition test suite for existing PYPOST-1452 cooperative cancellation behavior; production code modifications are out of scope unless verification uncovers a genuine concurrency bug (such as the `resolve_entries` `_find_connection` `OperationCancelledError` catch noted above, which will be addressed minimally if confirmed during Step 4).

## Architecture

### System Module Diagram

```mermaid
flowchart TD
    subgraph Harness["Test Harness (tests/test_nested_cancellation_concurrency_stress.py)"]
        Gates["Deterministic Gates (threading.Event / threading.Barrier)"]
        Workers["Worker Threads (Readers / Importers)"]
        Controller["Cancellation Controller Thread"]
        Mutator["Connection Mutator Thread (disconnect / delete)"]
        Collector["Thread-Safe Outcome & Exception Collector"]
    end

    subgraph SUT["System Under Test (pypost.core)"]
        CTS["CancellationTokenSource / CancellationToken"]
        ImportSvc["LibraryCollectionImportService"]
        MgrSvc["LibraryManagerService"]
        Store["LibraryConnectionStore (tmp_path JSON)"]
    end

    Gates --> Workers
    Gates --> Controller
    Gates --> Mutator
    Workers -->|"list_entries / resolve_entries"| ImportSvc
    Workers -->|"get_connection / read_collection / list_manifest_collections"| MgrSvc
    Controller -->|"cancel()"| CTS
    Mutator -->|"disconnect() / delete()"| MgrSvc
    ImportSvc -->|"cancellation_token"| MgrSvc
    ImportSvc -->|"throw_if_cancellation_requested()"| CTS
    MgrSvc -->|"throw_if_cancellation_requested()"| CTS
    MgrSvc -->|"load() / remove()"| Store
    Workers --> Collector
    Mutator --> Collector
```

### Module Responsibilities

1. **Test Harness & Synchronization Layer (`tests/test_nested_cancellation_concurrency_stress.py`)**:
   - **Isolated Fixture Builder**: Creates temporary library directories (`pypost-library.yaml` + `collections/*.json`) and a `LibraryConnectionStore` backed by `tmp_path`, avoiding any shared user home state (`~/.pypost`).
   - **Deterministic Gate Wrappers**: Injects `threading.Event` (`entered`, `release`) into targeted collaborator boundaries (`connection_store.load`, `find_and_read_manifest`, `load_collection_import_candidates`) using `unittest.mock.patch` so the worker thread deterministically pauses mid-operation while the controller or mutator thread acts.
   - **Thread Lifecycle & Outcome Collector**: Collects return values and exceptions from all spawned `threading.Thread` workers in a lock-protected structure, joins every thread in a `finally` block using `adaptive_thread_join(..., timeout=5.0)`, and asserts `not thread.is_alive()` to guarantee zero leaked threads.

2. **Test Scenario Groups**:
   - **Group A — Mid-Flight Cross-Thread Cancellation**:
     - Covers `LibraryManagerService.read_collection` (cancel while paused between `list_manifest_collections` and nested `get_connection`), `LibraryManagerService.list_manifest_collections` (cancel between manifest entries), `LibraryCollectionImportService.list_entries` (cancel mid-iteration from controller thread), and `LibraryCollectionImportService.resolve_entries` (cancel mid-`_find_connection` and mid-entry resolution).
     - Verifies `OperationCancelledError` is raised promptly and subsequent connections/collections are skipped.
   - **Group B — Concurrent Connection Deletion / Disconnection During Active Nested Reads**:
     - Covers `LibraryManagerService.read_collection` racing with `manager.disconnect(stable_id)` and `manager.delete(record, confirmed=True)` (via a `GitLibraryService` double or `tmp_path` clone root).
     - Covers `LibraryCollectionImportService.list_entries` and `resolve_entries` racing with concurrent `disconnect()` / `delete()`, plus simultaneous duplicate `disconnect()` / `delete()` calls.
     - Verifies zero deadlocks, zero `AssertionError` or unhandled crashes, intact remaining connections, and valid domain outcomes (either successful read before deletion, `ValueError("library_invalid: ...")` / `FileNotFoundError`, or per-entry diagnostic errors in `LibraryCollectionImportService`).
   - **Group C — 100+ Connection Parallel Stress & Rapid Cancellation**:
     - Provisions 120 connections in `LibraryConnectionStore` on `tmp_path`.
     - Launches 12+ worker threads synchronized at a `threading.Barrier` executing parallel `list_entries`, `resolve_entries`, `get_connection`, and `read_collection` calls.
     - Cancels half of the `CancellationTokenSource` instances immediately or mid-flight while leaving the remaining tokens active.
     - Verifies all workers finish within bounded timeout, uncancelled workers return complete results, cancelled workers raise `OperationCancelledError`, and all threads tear down cleanly.

### Architectural Patterns & Justification

- **Deterministic Gate & Barrier Pattern**: Replaces fragile `time.sleep` delays with `threading.Event` and `threading.Barrier(..., timeout=...)`, ensuring race windows are exercised reliably on both fast and heavily loaded CI runners.
- **Bounded Waits & Explicit Pytest Timeouts**: Complies with `do-testing` rules via module-level `pytestmark = pytest.mark.timeout(60)` and bounded `.wait(timeout=...)` on all events, barriers, and thread joins.
- **No Unsynchronized Shared Mutable Assertions**: Because `LibraryConnectionStore.diagnostics` and `LibraryManagerService.diagnostics` are unsynchronized instance lists, concurrent tests assert on method return values, raised domain/cancellation exceptions, and persisted store contents rather than `service.diagnostics`.

### Main Interfaces

- `LibraryManagerService`:
  - `list_connections(cancellation_token: CancellationToken | None = None) -> list[LibraryConnectionRecord]`
  - `get_connection(stable_id: str, cancellation_token: CancellationToken | None = None) -> Optional[LibraryConnectionRecord]`
  - `read_manifest(stable_id: str, cancellation_token: CancellationToken | None = None)`
  - `list_manifest_collections(stable_id: str, cancellation_token: CancellationToken | None = None) -> list[dict[str, Any]]`
  - `read_collection(stable_id: str, relative_path: str, cancellation_token: CancellationToken | None = None)`
  - `disconnect(stable_id: str) -> bool`
  - `delete(record: LibraryConnectionRecord, confirmed: bool = False) -> bool`
- `LibraryCollectionImportService`:
  - `list_entries(connection: LibraryConnectionRecord | None = None, *, cancellation_token: CancellationToken | None = None) -> list[LibraryCollectionImportEntry]`
  - `resolve_entries(entries: Iterable[LibraryCollectionImportEntry], *, cancellation_token: CancellationToken | None = None) -> LibraryCollectionImportResolution`
- `CancellationTokenSource` / `CancellationToken`:
  - `cancel(reason: str | None = None) -> None`
  - `throw_if_cancellation_requested() -> None`
  - `adaptive_thread_join(thread, timeout=..., ...) -> bool`

## Q&A

- **Q**: Why does `20-architecture.md` classify Step 3 as `N/A — no behavioral change` while noting an edge case in `resolve_entries`?
  **A**: PYPOST-1520 is scoped as an additive test suite (`10-requirements.md`). Production code is only modified if a concrete concurrency bug is exposed during test execution. If `resolve_entries` swallows `OperationCancelledError` from `_find_connection` in Step 4, a minimal `except OperationCancelledError: raise` fix will be applied then.
- **Q**: Why use `pytest.mark.timeout(60)` instead of `10`?
  **A**: Per `do-testing/SKILL.md`, integration and stress/benchmark tests with 100+ connections on `tmp_path` belong to the 60–120s tier to avoid false timeouts under parallel CI load, while all internal synchronization waits remain tightly bounded (e.g., 5s).
