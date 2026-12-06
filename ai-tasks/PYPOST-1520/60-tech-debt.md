# PYPOST-1520: Technical Debt Analysis

## Shortcuts Taken

1. **Subset Assertion for Concurrent Connection Mutations (`tests/test_nested_cancellation_concurrency_stress.py:521-524`)**:
   In `test_group_b_import_service_races_concurrent_duplicate_disconnect_and_delete`, the final check asserts `{"lib-keep-0", "lib-keep-1"}.issubset(remaining_ids)` rather than exact equality `remaining_ids == {"lib-keep-0", "lib-keep-1"}`. Because `LibraryConnectionStore.remove()` performs an unsynchronized read-modify-write (`load()` -> filter -> `save()`), concurrent `disconnect("lib-del-0")` and `delete("lib-del-1")` calls can overwrite each other's removals. The test works around this pre-existing store behavior instead of locking `LibraryConnectionStore` (which is outside PYPOST-1520's test-only scope).
2. **Omitting Assertions on `service.diagnostics` Under Concurrency (`tests/test_nested_cancellation_concurrency_stress.py`)**:
   As noted in `ai-tasks/PYPOST-1520/20-architecture.md`, `LibraryConnectionStore.diagnostics` and `LibraryManagerService.diagnostics` are unsynchronized mutable lists mutated during `load()` / `list_connections()`. Concurrent tests avoid asserting on `diagnostics` to prevent false failures from racy list replacement.
3. **Allowing `FileNotFoundError` on Duplicate `delete()` (`tests/test_nested_cancellation_concurrency_stress.py:512-519`)**:
   Duplicate concurrent `manager.delete(del_rec_1, confirmed=True)` calls accept either a `bool` return or `FileNotFoundError` from the underlying directory removal, rather than making `GitLibraryService.delete_library_at` / `LibraryManagerService.delete` idempotent under concurrent deletion.

## Code Quality Issues

1. **Unsynchronized Read-Modify-Write & Shared State in `LibraryConnectionStore` / `LibraryManagerService`**:
   - `LibraryConnectionStore.add()` / `remove()` perform unlocked read-modify-write cycles on `connections.json`, which can drop a concurrent update when two different connections are added or removed simultaneously.
   - `LibraryConnectionStore.load()` (`self.diagnostics`, `self._disconnected_legacy`) and `LibraryManagerService.list_connections()` (`self.diagnostics`) mutate instance attributes without a `threading.Lock`.
2. **Minimal `OperationCancelledError` Guard Scope in `LibraryCollectionImportService.resolve_entries` (`pypost/core/library_collection_import.py:367-368`)**:
   - The `except OperationCancelledError: raise` addition cleanly prevents `_find_connection` cancellations from being swallowed by `except Exception as exc:` (`pypost/core/library_collection_import.py:371`). However, `resolve_entries` still only checks `cancellation_token` at the top of `for entry in selected:` (`line 303-304`) and inside `_find_connection`; it does not re-check `cancellation_token` after `find_and_read_manifest(root)` (`line 315`), after `load_collection_import_candidates(collection_path)` (`line 334`), or inside `for collection_index in indexes:` (`line 349`).
3. **Timeout Markers**:
   - Verified: `tests/test_nested_cancellation_concurrency_stress.py:40` declares module-level `pytestmark = pytest.mark.timeout(60)`. No missing timeout markers (no `BLOCKER`).

## Missing Tests

1. **Deterministic Mid-Flight Gates for `LibraryManagerService.get_connection` and `read_manifest`**:
   - Group A (`tests/test_nested_cancellation_concurrency_stress.py:152-340`) uses deterministic `threading.Event` gates for `read_collection`, `list_manifest_collections`, `import_service.list_entries`, and `import_service.resolve_entries`. `get_connection` is exercised in Group C stress without a dedicated deterministic mid-flight gate, and `read_manifest` is only exercised indirectly via `list_manifest_collections` / `list_entries`.
2. **Multi-Entry `resolve_entries` Mid-Flight Cancellation After `load_collection_import_candidates`**:
   - `test_group_a_import_resolve_entries_mid_flight_cancel` passes a single entry (`[entries[0]]`) and gates `store.load` inside `_find_connection`. There is no multi-entry test gating `load_collection_import_candidates` to verify cancellation between resolving entry 0 and entry 1.
3. **Pre-Existing Baseline Test Failures**:
   - No new failures were introduced by PYPOST-1520. Any pre-existing baseline failures in the full suite remain tracked under existing Jira keys `PYPOST-1474`, `PYPOST-1475`, `PYPOST-1553`, `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567`, `PYPOST-1586`, and `PYPOST-1587` (no duplicate tickets needed).

## Performance Concerns

- **Production Code (`pypost/core/library_collection_import.py`)**: None. Adding `except OperationCancelledError: raise` has zero runtime overhead on the non-cancelled path and exits immediately on cancellation.
- **Test Suite (`tests/test_nested_cancellation_concurrency_stress.py`)**: `test_group_c_120_connections_parallel_stress_and_rapid_cancellation` creates 120 YAML manifests and 120 JSON collection files on `tmp_path` and runs 12 parallel worker threads (with `list_entries` workers reading all 120 manifests/collections). This is bounded by `pytest.mark.timeout(60)` and `_WAIT_TIMEOUT = 5.0` and is appropriate for an integration/stress test.

## Follow-up Tasks

- `NON-BLOCKER`: Add a `threading.Lock` (or atomic read-modify-write synchronization) to `LibraryConnectionStore` (`add`, `remove`, `load` state attributes) and `LibraryManagerService.diagnostics` so concurrent mutations to distinct connections cannot lose updates or race on `diagnostics`. → [PYPOST-1595](https://pypost.atlassian.net/browse/PYPOST-1595)
- `NON-BLOCKER`: Add mid-loop `cancellation_token.throw_if_cancellation_requested()` checkpoints in `LibraryCollectionImportService.resolve_entries` (after `find_and_read_manifest` / `load_collection_import_candidates` and inside `for collection_index in indexes:`), plus a multi-entry deterministic gate test in `tests/test_nested_cancellation_concurrency_stress.py`. → [PYPOST-1596](https://pypost.atlassian.net/browse/PYPOST-1596)
- `NON-BLOCKER`: Make `GitLibraryService.delete_library_at` / `LibraryManagerService.delete` idempotent against concurrent `FileNotFoundError` when two threads delete the same cloned directory simultaneously. → [PYPOST-1597](https://pypost.atlassian.net/browse/PYPOST-1597)
- `NON-BLOCKER — pre-existing`: Existing baseline test suite failures remain tracked under `PYPOST-1474`, `PYPOST-1475`, `PYPOST-1553`, `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567`, `PYPOST-1586`, and `PYPOST-1587`.
