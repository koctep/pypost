# PYPOST-1519: Optimize Library Connection Lookup and Standardize Disconnected Library Error

## Research

Inspection of the current implementation and test suite establishes the following facts:

1. **Double Store Traversal in `LibraryCollectionImportService._find_connection`** ([pypost/core/library_collection_import.py](file:///home/src/pypost/core/library_collection_import.py#L533-L563)):
   - `_find_connection(stable_id, cancellation_token=...)` currently calls `self._connections(cancellation_token=cancellation_token)` (which invokes `library_manager.list_connections`) and scans the returned list for `record.stable_id == stable_id`.
   - When no match is found, `_find_connection` falls through and invokes `library_manager.get_connection(stable_id, cancellation_token=...)`.
   - In `LibraryManagerService.get_connection` ([pypost/core/library_manager_service.py](file:///home/src/pypost/core/library_manager_service.py#L88-L110)), the implementation calls `self.list_connections(cancellation_token=cancellation_token)` and filters the returned records.
   - Consequently, on any lookup miss against `LibraryManagerService`, `connection_store.load(...)` and `predefined_library.discover()` are executed **twice**.

2. **Test-Double Compatibility Constraints**:
   - `tests/test_forward_cancellation_nested_helpers_repro.py` requires:
     - `resolve_entries` forwards `cancellation_token` to `_find_connection` and `library_manager.get_connection`, asserting `mock_manager.get_connection.assert_called_once_with("lib-alpha", cancellation_token=token)` when `list_connections.return_value = []` and `get_connection.return_value = None`.
     - Legacy collaborators without a `cancellation_token` parameter (`_LegacyManagerDouble`) work via `call_with_cancellation_token`.
     - Pre-cancelled tokens raise `OperationCancelledError` before invoking `get_connection` or `list_connections`.
   - `tests/test_collection_import_library_pypost_1279_repro.py` constructs `manager = MagicMock()` with only `manager.list_connections.return_value = [record, clone_record]`, leaving `manager.get_connection` unconfigured (so calling it returns a `MagicMock`, not `LibraryConnectionRecord` or `None`).

3. **Bare Assertion in `LibraryManagerService.read_collection`** ([pypost/core/library_manager_service.py](file:///home/src/pypost/core/library_manager_service.py#L186-L207)):
   - `read_collection` validates the collection path via `self.list_manifest_collections(stable_id, cancellation_token=cancellation_token)`, then calls `record = self.get_connection(stable_id, cancellation_token=cancellation_token)` and executes `assert record is not None`.
   - If the library is disconnected between `list_manifest_collections` and `get_connection`, `read_collection` raises `AssertionError` (or is stripped under `python -O`).
   - Sibling methods `read_manifest` (line 127) and `list_manifest_collections` (line 146) in `LibraryManagerService`, as well as `pypost/core/library_runtime_resolver.py` (line 91), use the standardized domain error: `raise ValueError("library_invalid: selected library is no longer connected")`. The `library_invalid` prefix is a registered metric/error category in `pypost/core/metrics_registry.py`.

## Implementation Plan

1. **Single-Pass `_find_connection` Resolution (`pypost/core/library_collection_import.py`)**:
   - Check `cancellation_token` and emit the existing `library_collection_find_connection_lookup` debug log.
   - Prefer `library_manager.get_connection` first via `call_with_cancellation_token`:
     - If `get_connection` is callable on `self.library_manager`:
       - Call it with `(stable_id, cancellation_token=cancellation_token)` and re-check `cancellation_token`.
       - If the return value is an instance of `LibraryConnectionRecord`, return it immediately.
       - If the return value is `None`, return `None` immediately (authoritative miss in a single store traversal).
       - Otherwise (e.g., an unconfigured `MagicMock` in partial test doubles), fall back to `self._connections(cancellation_token=cancellation_token)` and scan for `record.stable_id == stable_id`.
     - If `get_connection` is not present/callable on `self.library_manager`, fall back directly to `self._connections(cancellation_token=cancellation_token)`.
   - Preserve `OperationCancelledError` handling and `library_collection_find_connection_cancelled` debug logging.

2. **Standardized Domain Error in `LibraryManagerService.read_collection` (`pypost/core/library_manager_service.py`)**:
   - Replace `assert record is not None` at line 205 with:
     ```python
     if record is None:
         raise ValueError("library_invalid: selected library is no longer connected")
     ```

3. **Verification**:
   - Run `make check` and `make typecheck` (wrapped with `td-log` when available) after implementation to ensure all existing tests, new repro tests, linting, typechecking, and AI task checks pass.

**Mandatory — Failing Repro (next Step 3):**
- **Location**: `tests/test_pypost_1519_failing_repro.py` (with `pytestmark = pytest.mark.timeout(10)`).
- **What it asserts**:
  1. *Single-pass miss in `_find_connection`*: Using `LibraryCollectionImportService` wired to a real `LibraryManagerService` with a mock `connection_store` (`load.return_value = []`) and mock `predefined_library` (`discover.return_value = None`, `diagnostics = []`), calling `service._find_connection("missing-lib")` returns `None` and invokes `connection_store.load` **at most once** (`assert mock_store.load.call_count == 1`). Under the current code, this fails with `call_count == 2`.
  2. *Standardized `library_invalid` error in `read_collection`*: Using `LibraryManagerService` with mock dependencies, patching `list_manifest_collections` to return `[{"path": "collections/col1.json"}]` and `get_connection` to return `None`, calling `manager.read_collection("lib-alpha", "collections/col1.json")` raises `ValueError` matching `"library_invalid: selected library is no longer connected"`. Under the current code, this fails with `AssertionError`.
- **No external dependencies**: All tests use in-memory `MagicMock` dependencies and `pytest.raises` without network, disk, or Qt event-loop requirements.
- **Sequencing**: Step 2 architecture approval -> Step 3 write `tests/test_pypost_1519_failing_repro.py` and verify red failures -> Step 4 implement fixes in `library_collection_import.py` and `library_manager_service.py` until green -> Steps 5-8 cleanup, observability, tech-debt review, and dev docs.

## Architecture

### System Module Diagram

```mermaid
flowchart TD
    Caller["Import / UI / Service Caller"] --> ImportSvc["LibraryCollectionImportService._find_connection"]
    ImportSvc -->|"1. get_connection available?"| GetConn["library_manager.get_connection(stable_id, token)"]
    GetConn -->|"LibraryConnectionRecord"| Hit["Return record (1 traversal)"]
    GetConn -->|"None"| Miss["Return None (1 traversal)"]
    GetConn -->|"Non-record sentinel (e.g. unconfigured MagicMock)"| Fallback["_connections(token) -> list_connections"]
    ImportSvc -->|"get_connection absent"| Fallback
    Fallback --> Scan["Scan records for stable_id"]

    ReadCaller["Collection Read Caller"] --> ReadCol["LibraryManagerService.read_collection"]
    ReadCol --> ListMeta["list_manifest_collections(stable_id, token)"]
    ListMeta --> ReFetch["get_connection(stable_id, token)"]
    ReFetch -->|"record is None"| Err["Raise ValueError('library_invalid: selected library is no longer connected')"]
    ReFetch -->|"LibraryConnectionRecord"| ReadFile["read_collection_file(resolve_path(record) / relative_path)"]
```

### Module Responsibilities

- **`pypost.core.library_collection_import.LibraryCollectionImportService`**:
  - Coordinates listing, resolving, materializing, and refreshing library-backed collections.
  - `_find_connection` resolves a single library connection by `stable_id` with cooperative cancellation and test-double compatibility, delegating single-record lookup to `library_manager.get_connection` first.
- **`pypost.core.library_manager_service.LibraryManagerService`**:
  - Authoritative manager for registered, cloned, and predefined library connections, manifests, and collection files.
  - `get_connection` performs a single `list_connections` traversal and returns `LibraryConnectionRecord | None`.
  - `read_collection` validates manifest declaration and reads the collection file, raising `ValueError("library_invalid: ...")` if the connection disappears between validation and read.

### Module Interaction Scheme

1. **Normal Lookup (Hit or Miss) via `LibraryManagerService`**:
   - `_find_connection` checks cancellation -> logs lookup -> calls `get_connection(stable_id, cancellation_token=...)` -> `LibraryManagerService.get_connection` calls `list_connections(...)` once -> returns `LibraryConnectionRecord` or `None` -> `_find_connection` returns directly without calling `_connections()`.
2. **Partial Test-Double Lookup (`MagicMock` with only `list_connections` configured)**:
   - `_find_connection` calls `get_connection(...)` -> receives an unconfigured `MagicMock` (neither `LibraryConnectionRecord` nor `None`) -> falls back to `_connections(...)` -> `list_connections(...)` -> scans for `stable_id`.
3. **Concurrent Disconnection During `read_collection`**:
   - `list_manifest_collections` succeeds -> library is disconnected -> `get_connection` returns `None` -> `read_collection` raises `ValueError("library_invalid: selected library is no longer connected")`.

### Architectural Patterns and Justification

- **Query-First with Duck-Typed Fallback**: Delegating to `get_connection` first eliminates the redundant `list_connections` traversal on misses against `LibraryManagerService` while preserving backward compatibility with legacy or partial test doubles (`MagicMock` or `list_connections`-only doubles) and keeping `call_with_cancellation_token` support intact.
- **Standardized Domain Error Contract**: Using `ValueError("library_invalid: selected library is no longer connected")` aligns `read_collection` with `read_manifest`, `list_manifest_collections`, and `library_runtime_resolver`, ensuring callers and metrics handle concurrent disconnection uniformly and safely even under `python -O`.

### Main Interfaces

- `LibraryCollectionImportService._find_connection(self, stable_id: str, cancellation_token: CancellationToken | None = None) -> LibraryConnectionRecord | None`
  - Raises `OperationCancelledError` if cancelled before, during, or after lookup.
  - Returns `LibraryConnectionRecord` on match or `None` on miss in at most one connection-store traversal when backed by `LibraryManagerService`.
- `LibraryManagerService.read_collection(self, stable_id: str, relative_path: str, cancellation_token: CancellationToken | None = None) -> Collection`
  - Raises `OperationCancelledError` on cancellation.
  - Raises `ValueError("collection_missing: ...")` if `relative_path` is not declared.
  - Raises `ValueError("library_invalid: selected library is no longer connected")` if `get_connection` returns `None`.

## Q&A

- **Q**: Why query `get_connection` first instead of replacing `_find_connection` with `_connections()` only?
  - **A**: `tests/test_forward_cancellation_nested_helpers_repro.py` explicitly asserts that `resolve_entries` forwards `cancellation_token` to `library_manager.get_connection`. Querying `get_connection` first satisfies that contract, avoids double traversal on `LibraryManagerService` misses, and still allows a safe fallback when a `MagicMock` only configures `list_connections`.
- **Q**: Why check `isinstance(matched, LibraryConnectionRecord)` and `matched is None` explicitly?
  - **A**: An unconfigured `MagicMock.get_connection(...)` returns a `MagicMock` object, which is truthy and neither `None` nor `LibraryConnectionRecord`. Treating only `LibraryConnectionRecord` and `None` as authoritative results preserves existing `MagicMock`-based tests without sacrificing single-pass miss behavior on real managers.
- **Q**: Why raise `ValueError("library_invalid: selected library is no longer connected")` instead of a new custom exception?
  - **A**: `LibraryManagerService.read_manifest`, `LibraryManagerService.list_manifest_collections`, and `library_runtime_resolver` all use this exact `ValueError("library_invalid: ...")` contract, which downstream callers and `metrics_registry` already expect.
