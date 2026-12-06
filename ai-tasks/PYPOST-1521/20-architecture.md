# PYPOST-1521: Define Protocol for Polymorphic Thread Join Objects

## Research

### Codebase Inspection
1. **`pypost/core/cancellation.py`**:
   - `_is_thread_alive(thread: Any) -> bool` (lines 180–193) inspects `is_alive`, `isRunning`, `is_running`, and `isFinished` via `getattr`.
   - `_slice_join(thread: Any, slice_timeout: float) -> None` (lines 196–208) inspects `join` (called as `join(timeout=slice_timeout)`) and `wait` (called as `wait(msecs)` with `int`, falling back on `TypeError` to `wait(slice_timeout)`).
   - `_resolve_thread_name(thread: Any, thread_name: str | None = None) -> str` (lines 211–227) resolves `thread_name`, `thread.name`, `thread.objectName()`, `thread.objectName`, or `type(thread).__name__`.
   - `adaptive_thread_join(thread: Any | None, ...)` (lines 230–305) accepts `Any | None` and delegates to the three helpers above.
   - `__all__` (lines 344–352) currently exports `AdaptiveJoinPolicy`, `CancellationState`, `CancellationToken`, `CancellationTokenSource`, `OperationCancelledError`, `adaptive_thread_join`, and `call_with_cancellation_token`.
2. **`pypost/ui/dialogs/import_collection_variables_dialog.py`**:
   - Imports `adaptive_thread_join` from `pypost.core.cancellation` (line 19).
   - `_cancel_and_join_worker(self, worker: Any, name: str = "Worker", timeout: float = 1.0) -> bool` (lines 334–350) accepts `worker: Any`, optionally calls `worker.cancel()`, and delegates to `adaptive_thread_join`.
   - Callers `_cancel_discovery_worker` and `_cancel_fetch_worker` pass `ManifestDiscoveryWorker | None` and `CollectionFetchWorker | None`, both of which subclass `PySide6.QtCore.QThread`.
3. **Other Callers of `adaptive_thread_join`**:
   - `pypost/core/qt/mcp_server.py:217` passes `server_thread: threading.Thread`.
   - `pypost/ui/presenters/library_presenter.py:965` passes `worker: LibraryOperationWorker` (a `QThread` subclass).
   - No other dialog worker teardown helpers in `pypost/ui/dialogs/` call `adaptive_thread_join`.
4. **Thread & Qt Stubs (`PySide6.QtCore.QThread` vs `threading.Thread`)**:
   - `threading.Thread` exposes `is_alive(self) -> bool` and `join(self, timeout: float | None = None) -> None`.
   - `PySide6.QtCore.QThread` (in `PySide6/QtCore.pyi`) exposes:
     - `def isRunning(self, /) -> bool: ...`
     - `def isFinished(self, /) -> bool: ...`
     - `@typing.overload def wait(self, time: int, /) -> bool: ...`
     - `@typing.overload def wait(self, /, deadline: QDeadlineTimer | QDeadlineTimer.ForeverConstant | int = ...) -> bool: ...`
   - **Critical typing constraint**: `QThread.wait` declares `time: int, /` as **positional-only**. A `Protocol` method `def wait(self, msecs: int) -> ...` *without* `/` would reject `QThread` in `mypy` because `QThread.wait` cannot be called with a keyword argument. Declaring `def wait(self, msecs: int, /) -> bool | None: ...` in the protocol accepts `QThread`, `wait(msecs: int = 0) -> bool` doubles, and `wait(timeout: float = 0.0) -> bool` doubles (parameter types are contravariant, and `int` is a subtype of `float`).
5. **Static Type Gate (`mypy-baseline.json` / `scripts/check_mypy_baseline.py`)**:
   - `pyproject.toml` configures mypy with `python_version = "3.11"`, `warn_return_any = true`, `check_untyped_defs = true`, `no_implicit_optional = true`.
   - `make typecheck` enforces an exact multiset match against `mypy-baseline.json` (currently 175 known errors; `cancellation.py`, `import_collection_variables_dialog.py`, and `library_presenter.py` each have 0 baselined errors, and `mcp_server.py` has 2 unrelated baselined errors).

## Implementation Plan

1. **Define Structural Protocols in `pypost/core/cancellation.py`**:
   - Add `@runtime_checkable class SupportsJoin(Protocol)` with `is_alive(self) -> bool` and `join(self, timeout: float | None = None) -> None`.
   - Add `@runtime_checkable class SupportsWait(Protocol)` with `isRunning(self) -> bool` and `wait(self, msecs: int, /) -> bool | None`.
   - Define `SupportsWaitOrJoin: TypeAlias = SupportsJoin | SupportsWait`.
   - Export `SupportsJoin`, `SupportsWait`, and `SupportsWaitOrJoin` in `__all__`.
2. **Type `adaptive_thread_join` and Internal Helpers in `pypost/core/cancellation.py`**:
   - Update `_is_thread_alive(thread: SupportsWaitOrJoin | None) -> bool`.
   - Update `_slice_join(thread: SupportsWaitOrJoin, slice_timeout: float) -> None`.
   - Update `_resolve_thread_name(thread: SupportsWaitOrJoin | None, thread_name: str | None = None) -> str`.
   - Update `adaptive_thread_join(thread: SupportsWaitOrJoin | None, ...) -> bool`.
   - Preserve all existing runtime `getattr` dispatch and fallback behavior unchanged.
3. **Type Dialog Worker Helper in `pypost/ui/dialogs/import_collection_variables_dialog.py`**:
   - Import `SupportsWaitOrJoin` from `pypost.core.cancellation`.
   - Update `_cancel_and_join_worker(self, worker: SupportsWaitOrJoin | None, name: str = "Worker", timeout: float = 1.0) -> bool`.
4. **Verify**:
   - Run `make typecheck` (confirming 0 new mypy errors and no baseline drift).
   - Run `make check` (`lint`, `test`, `verify-ai-tasks`).

**Mandatory — Failing Repro (next Step 3):**
- **Test file**: `tests/test_pypost_1521_protocol_repro.py` (with module-level `pytestmark = pytest.mark.timeout(30)` and per-test `@pytest.mark.timeout(10)`).
- **What it asserts**:
  1. `SupportsJoin`, `SupportsWait`, and `SupportsWaitOrJoin` are importable from `pypost.core.cancellation` and included in `__all__`.
  2. Structural `@runtime_checkable` conformance: `threading.Thread` satisfies `SupportsJoin`, Qt-style `isRunning`/`wait` worker doubles (and `QThread`) satisfy `SupportsWait`, and an incompatible object (missing `is_alive`/`join` and `isRunning`/`wait`) satisfies neither.
  3. `typing.get_type_hints(adaptive_thread_join)["thread"]` and `typing.get_type_hints(ImportCollectionVariablesDialog._cancel_and_join_worker)["worker"]` resolve to `SupportsWaitOrJoin | None` rather than `Any | None` / `Any`.
- **How it fails before Step 4**: Fails immediately on `ImportError` for `SupportsWaitOrJoin` (and type-hint assertions against `Any`).
- **Sequencing**: Step 2 architecture approval → Step 3 write red repro test and confirm failure via `make test` → Step 4 implement protocols and annotations until `make check` and `make typecheck` pass green.

## Architecture

### System Module Diagram

```mermaid
flowchart LR
    subgraph UI["UI Layer"]
        Dialog["ImportCollectionVariablesDialog\n(_cancel_and_join_worker)"]
        Presenter["LibraryPresenter\n(cancel_all_operations)"]
    end

    subgraph QtCore["Qt / Server Layer"]
        MCP["MCPServerManager\n(stop_server)"]
        QThread["QThread / Workers\n(isRunning, wait)"]
    end

    subgraph Core["Cancellation Subsystem (pypost.core.cancellation)"]
        Proto["SupportsJoin | SupportsWait\n(SupportsWaitOrJoin)"]
        Join["adaptive_thread_join\n(_is_thread_alive, _slice_join, _resolve_thread_name)"]
    end

    StdThread["threading.Thread\n(is_alive, join)"]

    Dialog -->|"worker: SupportsWaitOrJoin | None"| Join
    Presenter -->|"QThread worker"| Join
    MCP -->|"threading.Thread"| Join
    QThread -.->|"structurally satisfies"| Proto
    StdThread -.->|"structurally satisfies"| Proto
    Proto -->|"static type contract"| Join
```

### Module Descriptions and Responsibilities

| Module | Responsibility |
| --- | --- |
| `pypost.core.cancellation` | Defines and exports `SupportsJoin`, `SupportsWait`, and `SupportsWaitOrJoin`; enforces the contract on `adaptive_thread_join` and its internal helpers while preserving runtime duck-typed dispatch. |
| `pypost.ui.dialogs.import_collection_variables_dialog` | Uses `SupportsWaitOrJoin | None` on `_cancel_and_join_worker` so dialog teardown paths gain static type checking without circular imports. |
| `pypost.ui.presenters.library_presenter` & `pypost.core.qt.mcp_server` | Existing callers passing `QThread` subclasses and `threading.Thread`; automatically verified by `mypy` against `SupportsWaitOrJoin` with no code changes needed. |

### Selected Architectural Patterns and Justification

- **Structural Subtyping (`typing.Protocol` + Union `TypeAlias`)**:
  - Chosen over an ABC/base class because `threading.Thread`, `PySide6.QtCore.QThread`, and lightweight test doubles cannot share a common inheritance hierarchy (NFR-2).
  - Splitting into `SupportsJoin` (`is_alive` + `join`) and `SupportsWait` (`isRunning` + `wait`) combined via `SupportsWaitOrJoin = SupportsJoin | SupportsWait` prevents false positives from partially implemented objects (e.g., an object with `is_alive` but neither `join` nor `wait` is rejected by `mypy`).
- **Positional-Only Parameter in `SupportsWait.wait`**:
  - `def wait(self, msecs: int, /) -> bool | None` aligns with `PySide6.QtCore.QThread.wait(self, time: int, /) -> bool` and remains compatible with keyword-or-positional test doubles (`wait(self, msecs: int = 0) -> bool`).
- **Zero-Overhead Runtime Preservation**:
  - `@runtime_checkable` enables `isinstance` checks in tests without altering the runtime `getattr` polling loop in `_is_thread_alive` or `_slice_join` (NFR-1, FR-4).

### Main Interfaces

```python
@runtime_checkable
class SupportsJoin(Protocol):
    """Structural protocol for Python threading.Thread-like joinable workers."""

    def is_alive(self) -> bool: ...

    def join(self, timeout: float | None = None) -> None: ...


@runtime_checkable
class SupportsWait(Protocol):
    """Structural protocol for Qt QThread-like waitable workers."""

    def isRunning(self) -> bool: ...

    def wait(self, msecs: int, /) -> bool | None: ...


SupportsWaitOrJoin: TypeAlias = SupportsJoin | SupportsWait
```

- `adaptive_thread_join(thread: SupportsWaitOrJoin | None, timeout: float | None = None, *, policy: AdaptiveJoinPolicy | None = None, token: CancellationToken | None = None, thread_name: str | None = None) -> bool`
- `ImportCollectionVariablesDialog._cancel_and_join_worker(self, worker: SupportsWaitOrJoin | None, name: str = "Worker", timeout: float = 1.0) -> bool`

## Q&A

- **Q**: Why use a union of two Protocols (`SupportsJoin | SupportsWait`) instead of a single Protocol with optional/all methods?
  - **A**: A single Protocol requiring both `join` and `wait` would reject both `threading.Thread` and `QThread`. A union `SupportsJoin | SupportsWait` ensures any worker implements at least one complete `(liveness, wait/join)` pair.
- **Q**: Does `SupportsWaitOrJoin` require a `cancel()` method?
  - **A**: No. `threading.Thread`, bare `QThread`, and some test doubles do not define `cancel()`. `_cancel_and_join_worker` checks `getattr(worker, "cancel", None)` defensively, so omitting `cancel()` from the protocol preserves compatibility for all worker kinds.
