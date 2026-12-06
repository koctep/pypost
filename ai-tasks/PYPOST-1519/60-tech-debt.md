# PYPOST-1519: Technical Debt Analysis

## Shortcuts Taken

- **Duck-typed `get_connection` / `_connections` fallback retained in `LibraryCollectionImportService._find_connection`** ([pypost/core/library_collection_import.py](file:///home/src/pypost/core/library_collection_import.py#L545-L561)):
  - `_find_connection` checks `isinstance(matched, LibraryConnectionRecord)` and `matched is None` before falling back to `self._connections(...)`, rather than requiring every test double to configure `get_connection`. This intentional compatibility shim avoids breaking legacy `list_connections`-only or unconfigured `MagicMock` test doubles and is already tracked for future simplification under `PYPOST-1591`.
- No temporary workarounds, hardcoded values, or deviations from [20-architecture.md](file:///home/src/ai-tasks/PYPOST-1519/20-architecture.md) were introduced.

## Code Quality Issues

- **Double connection lookup and full-manifest collection read in `LibraryManagerService.read_collection`** ([pypost/core/library_manager_service.py](file:///home/src/pypost/core/library_manager_service.py#L186-L207)):
  - `read_collection` calls `self.list_manifest_collections(stable_id, ...)` (which calls `get_connection`, parses the manifest, and reads every declared collection file) and then calls `self.get_connection(stable_id, ...)` a second time before re-reading the target collection file. PYPOST-1519 scoped `read_collection` strictly to replacing `assert record is not None` with `ValueError("library_invalid: selected library is no longer connected")`, leaving the pre-existing redundant lookup and file reads intact.
- **Minor cancellation-logging inconsistency** ([pypost/core/library_manager_service.py](file:///home/src/pypost/core/library_manager_service.py#L136-L207)):
  - `get_connection` and `read_manifest` log `*_cancelled` at `DEBUG` on `OperationCancelledError`, whereas `list_manifest_collections` and `read_collection` let `OperationCancelledError` propagate without a local debug log.

## Missing Tests

- All new tests in [tests/test_pypost_1519_failing_repro.py](file:///home/src/tests/test_pypost_1519_failing_repro.py#L13) declare `pytestmark = pytest.mark.timeout(60)` (no missing-timeout **BLOCKER**).
- **Post-`get_connection` cancellation check in `_find_connection`** ([pypost/core/library_collection_import.py](file:///home/src/pypost/core/library_collection_import.py#L552-L553)):
  - `tests/test_pypost_1519_failing_repro.py` tests hit, miss, absent `get_connection`, and non-record sentinel fallback, while cancellation forwarding is covered in `tests/test_forward_cancellation_nested_helpers_repro.py`. There is no dedicated unit test specifically cancelling the token *after* `get_connection` returns and before `_find_connection` returns the matched record.

## Performance Concerns

- **PYPOST-1519 scope resolved**: `LibraryCollectionImportService._find_connection` now resolves both hits and misses in a single `connection_store.load()` + `predefined_library.discover()` traversal when backed by `LibraryManagerService`.
- **Adjacent pre-existing concern in `LibraryManagerService.read_collection`**: Because `read_collection` delegates path validation to `list_manifest_collections` and then calls `get_connection` again, reading a single collection still triggers two `list_connections` traversals and parses every collection file in the manifest.

## Follow-up Tasks

- **Already tracked (no duplicate ticket needed)**:
  - `PYPOST-1591`: Simplify legacy `_connections` / `_find_connection` test-double fallbacks once test doubles implement `get_connection` directly.
  - Known baseline test failures (already tracked): `PYPOST-1474`, `PYPOST-1475`, `PYPOST-1553`, `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567`, `PYPOST-1586`, `PYPOST-1587`.
- **`NON-BLOCKER` — Optimize `LibraryManagerService.read_collection` redundant lookup and manifest read**: → [PYPOST-1594](https://pypost.atlassian.net/browse/PYPOST-1594)
  - Avoid calling `get_connection` twice and avoid reading all unrelated collection files in `list_manifest_collections` when `read_collection` only needs to validate `relative_path` against the manifest and read that single collection.
