"""Multi-threaded stress and race-condition tests for nested cooperative cancellation.

Implements PYPOST-1520 test groups:
- Group A: Mid-flight cross-thread cancellation (LibraryManagerService &
  LibraryCollectionImportService) using deterministic threading.Event gates.
- Group B: Concurrent connection disconnection/deletion racing active nested
  reads and duplicate disconnect/delete calls.
- Group C: 100+ connection parallel stress & rapid cancellation with
  threading.Barrier synchronization and clean thread teardown.
"""

from __future__ import annotations

import json
from pathlib import Path
import threading
from typing import Any
from unittest.mock import patch

import pytest

from pypost.core.cancellation import (
    CancellationTokenSource,
    OperationCancelledError,
    adaptive_thread_join,
)
from pypost.core.git_service import GitLibraryService
from pypost.core.library_collection_import import (
    LibraryCollectionImportEntry,
    LibraryCollectionImportResolution,
    LibraryCollectionImportService,
)
from pypost.core.library_connection_store import LibraryConnectionStore
from pypost.core.library_manager_service import LibraryManagerService
from pypost.core.library_manifest import find_and_read_manifest
from pypost.core.collection_serializer import read_collection_file
from pypost.core.local_overlay_manager import LocalOverlayManager
from pypost.models.library_manager import LibraryConnectionRecord, LibrarySourceType

pytestmark = pytest.mark.timeout(60)

_WAIT_TIMEOUT = 5.0


class _OutcomeCollector:
    """Thread-safe collector for worker return values and exceptions."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.results: dict[int, Any] = {}
        self.errors: dict[int, BaseException] = {}

    def record_result(self, worker_id: int, value: Any) -> None:
        with self._lock:
            self.results[worker_id] = value

    def record_error(self, worker_id: int, exc: BaseException) -> None:
        with self._lock:
            self.errors[worker_id] = exc


def _create_library_dir(
    parent: Path,
    lib_id: str,
    collection_names: list[str],
) -> Path:
    """Create a valid library directory with manifest and collection JSON files."""
    root = parent / lib_id
    collections_dir = root / "collections"
    collections_dir.mkdir(parents=True, exist_ok=True)
    declared_paths: list[str] = []
    for name in collection_names:
        rel_path = f"collections/{name}.json"
        declared_paths.append(rel_path)
        (root / rel_path).write_text(
            json.dumps(
                {
                    "id": f"{lib_id}-{name}",
                    "name": f"{lib_id}-{name}",
                    "requests": [],
                }
            ),
            encoding="utf-8",
        )
    manifest_lines = [
        f"id: {lib_id}",
        f"name: Library {lib_id}",
        "collections:",
        *[f"  - {path}" for path in declared_paths],
    ]
    (root / "pypost-library.yaml").write_text(
        "\n".join(manifest_lines) + "\n",
        encoding="utf-8",
    )
    return root


def _make_manager(
    tmp_path: Path,
) -> tuple[LibraryManagerService, LibraryConnectionStore, Path]:
    """Build an isolated LibraryManagerService backed by tmp_path."""
    clones_dir = tmp_path / "clones"
    clones_dir.mkdir(parents=True, exist_ok=True)
    store = LibraryConnectionStore(path=tmp_path / "connections.json")
    overlay = LocalOverlayManager(base_dir=tmp_path / "overlays")
    git_service = GitLibraryService(base_dir=clones_dir)
    manager = LibraryManagerService(
        git_service=git_service,
        connection_store=store,
        overlay_manager=overlay,
        include_predefined=False,
    )
    return manager, store, clones_dir


def _register_library(
    store: LibraryConnectionStore,
    root_parent: Path,
    lib_id: str,
    collection_names: list[str],
    source_type: LibrarySourceType = LibrarySourceType.REGISTERED,
) -> LibraryConnectionRecord:
    """Create a library on disk and add its record to the store."""
    # Register before creating the directory so legacy_base_dir discovery in
    # store.add() -> store.load() does not see the directory as already connected.
    lib_root = root_parent / lib_id
    record = LibraryConnectionRecord(
        stable_id=lib_id,
        manifest_id=lib_id,
        display_name=f"Library {lib_id}",
        local_path=lib_root,
        source_type=source_type,
    )
    saved = store.add(record)
    _create_library_dir(root_parent, lib_id, collection_names)
    return saved


def _join_threads(threads: list[threading.Thread]) -> None:
    """Join all threads with bounded adaptive wait and assert clean exit."""
    for thread in threads:
        adaptive_thread_join(thread, timeout=_WAIT_TIMEOUT)
    for thread in threads:
        assert not thread.is_alive(), f"Thread {thread.name} did not terminate cleanly"


# ---------------------------------------------------------------------------
# Group A: Mid-Flight Cross-Thread Cancellation
# ---------------------------------------------------------------------------


def test_group_a_read_collection_mid_flight_cross_thread_cancel(tmp_path: Path) -> None:
    """Cancel while read_collection is paused before nested get_connection."""
    manager, store, _ = _make_manager(tmp_path)
    _register_library(store, tmp_path / "libs", "lib-alpha", ["col1"])

    cts = CancellationTokenSource()
    entered = threading.Event()
    release = threading.Event()
    collector = _OutcomeCollector()
    orig_load = store.load
    load_calls = 0

    def _gated_load(*args: Any, **kwargs: Any) -> list[LibraryConnectionRecord]:
        nonlocal load_calls
        load_calls += 1
        if load_calls == 2:
            # Pause inside read_collection's nested get_connection() call.
            entered.set()
            assert release.wait(timeout=_WAIT_TIMEOUT)
        return orig_load(*args, **kwargs)

    def _worker() -> None:
        try:
            res = manager.read_collection(
                "lib-alpha",
                "collections/col1.json",
                cancellation_token=cts.token,
            )
            collector.record_result(0, res)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            collector.record_error(0, exc)

    worker = threading.Thread(target=_worker, name="worker-read-collection")
    try:
        with patch.object(store, "load", side_effect=_gated_load):
            worker.start()
            assert entered.wait(timeout=_WAIT_TIMEOUT)
            cts.cancel("mid-flight read_collection cancel")
            release.set()
            _join_threads([worker])
    finally:
        release.set()
        _join_threads([worker])

    assert isinstance(collector.errors.get(0), OperationCancelledError)
    assert 0 not in collector.results


def test_group_a_list_manifest_collections_mid_flight_cancel(tmp_path: Path) -> None:
    """Cancel while list_manifest_collections is paused on the first collection."""
    manager, store, _ = _make_manager(tmp_path)
    _register_library(store, tmp_path / "libs", "lib-alpha", ["col1", "col2", "col3"])

    cts = CancellationTokenSource()
    entered = threading.Event()
    release = threading.Event()
    collector = _OutcomeCollector()
    read_calls = 0

    def _gated_read(path: Path) -> Any:
        nonlocal read_calls
        read_calls += 1
        if read_calls == 1:
            entered.set()
            assert release.wait(timeout=_WAIT_TIMEOUT)
        return read_collection_file(path)

    def _worker() -> None:
        try:
            res = manager.list_manifest_collections(
                "lib-alpha",
                cancellation_token=cts.token,
            )
            collector.record_result(0, res)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            collector.record_error(0, exc)

    worker = threading.Thread(target=_worker, name="worker-list-manifest")
    try:
        with patch(
            "pypost.core.library_manager_service.read_collection_file",
            side_effect=_gated_read,
        ):
            worker.start()
            assert entered.wait(timeout=_WAIT_TIMEOUT)
            cts.cancel("mid-flight list_manifest_collections cancel")
            release.set()
            _join_threads([worker])
    finally:
        release.set()
        _join_threads([worker])

    assert isinstance(collector.errors.get(0), OperationCancelledError)
    assert read_calls == 1


def test_group_a_import_list_entries_mid_flight_cancel(tmp_path: Path) -> None:
    """Cancel while LibraryCollectionImportService.list_entries is mid-iteration."""
    manager, store, _ = _make_manager(tmp_path)
    _register_library(store, tmp_path / "libs", "lib-one", ["col1", "col2"])
    _register_library(store, tmp_path / "libs", "lib-two", ["col3"])
    import_service = LibraryCollectionImportService(library_manager=manager)

    cts = CancellationTokenSource()
    entered = threading.Event()
    release = threading.Event()
    collector = _OutcomeCollector()
    manifest_calls = 0

    def _gated_manifest(root: Path) -> tuple[Any, Path]:
        nonlocal manifest_calls
        manifest_calls += 1
        if manifest_calls == 1:
            entered.set()
            assert release.wait(timeout=_WAIT_TIMEOUT)
        return find_and_read_manifest(root)

    def _worker() -> None:
        try:
            res = import_service.list_entries(cancellation_token=cts.token)
            collector.record_result(0, res)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            collector.record_error(0, exc)

    worker = threading.Thread(target=_worker, name="worker-import-list")
    try:
        with patch(
            "pypost.core.library_collection_import.find_and_read_manifest",
            side_effect=_gated_manifest,
        ):
            worker.start()
            assert entered.wait(timeout=_WAIT_TIMEOUT)
            cts.cancel("mid-flight list_entries cancel")
            release.set()
            _join_threads([worker])
    finally:
        release.set()
        _join_threads([worker])

    assert isinstance(collector.errors.get(0), OperationCancelledError)
    assert manifest_calls == 1


def test_group_a_import_resolve_entries_mid_flight_cancel(tmp_path: Path) -> None:
    """Cancel while LibraryCollectionImportService.resolve_entries is inside _find_connection."""
    manager, store, _ = _make_manager(tmp_path)
    _register_library(store, tmp_path / "libs", "lib-one", ["col1"])
    _register_library(store, tmp_path / "libs", "lib-two", ["col2"])
    import_service = LibraryCollectionImportService(library_manager=manager)
    entries = import_service.list_entries()
    assert len(entries) == 2

    cts = CancellationTokenSource()
    entered = threading.Event()
    release = threading.Event()
    collector = _OutcomeCollector()
    orig_load = store.load
    load_calls = 0

    def _gated_load(*args: Any, **kwargs: Any) -> list[LibraryConnectionRecord]:
        nonlocal load_calls
        load_calls += 1
        if load_calls == 1:
            entered.set()
            assert release.wait(timeout=_WAIT_TIMEOUT)
        return orig_load(*args, **kwargs)

    def _worker() -> None:
        try:
            res = import_service.resolve_entries([entries[0]], cancellation_token=cts.token)
            collector.record_result(0, res)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            collector.record_error(0, exc)

    worker = threading.Thread(target=_worker, name="worker-import-resolve")
    try:
        with patch.object(store, "load", side_effect=_gated_load):
            worker.start()
            assert entered.wait(timeout=_WAIT_TIMEOUT)
            cts.cancel("mid-flight resolve_entries cancel")
            release.set()
            _join_threads([worker])
    finally:
        release.set()
        _join_threads([worker])

    assert isinstance(collector.errors.get(0), OperationCancelledError)
    assert load_calls == 1


# ---------------------------------------------------------------------------
# Group B: Concurrent Connection Disconnection / Deletion Races
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("action", ["disconnect", "delete"])
def test_group_b_read_collection_races_disconnect_and_delete(
    tmp_path: Path,
    action: str,
) -> None:
    """Disconnect or delete a connection while read_collection is between nested calls."""
    manager, store, clones_dir = _make_manager(tmp_path)
    target_record = _register_library(
        store,
        clones_dir,
        "lib-target",
        ["col1"],
        source_type=LibrarySourceType.CLONED,
    )
    _register_library(store, tmp_path / "libs", "lib-keep", ["col_keep"])

    entered = threading.Event()
    release = threading.Event()
    collector = _OutcomeCollector()
    orig_list_manifest = manager.list_manifest_collections

    def _gated_list_manifest(
        stable_id: str,
        cancellation_token: Any = None,
    ) -> list[dict[str, Any]]:
        res = orig_list_manifest(stable_id, cancellation_token=cancellation_token)
        if stable_id == "lib-target":
            entered.set()
            assert release.wait(timeout=_WAIT_TIMEOUT)
        return res

    def _reader() -> None:
        try:
            col = manager.read_collection("lib-target", "collections/col1.json")
            collector.record_result(0, col)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            collector.record_error(0, exc)

    def _mutator() -> None:
        try:
            assert entered.wait(timeout=_WAIT_TIMEOUT)
            if action == "disconnect":
                removed = manager.disconnect(target_record.stable_id)
            else:
                removed = manager.delete(target_record, confirmed=True)
            collector.record_result(1, removed)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            collector.record_error(1, exc)
        finally:
            release.set()

    reader = threading.Thread(target=_reader, name="reader-race")
    mutator = threading.Thread(target=_mutator, name="mutator-race")
    try:
        with patch.object(manager, "list_manifest_collections", side_effect=_gated_list_manifest):
            reader.start()
            mutator.start()
            _join_threads([reader, mutator])
    finally:
        release.set()
        _join_threads([reader, mutator])

    assert 1 not in collector.errors
    assert collector.results.get(1) is True
    assert isinstance(collector.errors.get(0), ValueError)
    assert "library_invalid" in str(collector.errors[0])

    # Remaining connection must remain intact and readable.
    remaining = manager.list_connections()
    assert [rec.stable_id for rec in remaining] == ["lib-keep"]
    kept_col = manager.read_collection("lib-keep", "collections/col_keep.json")
    assert kept_col.name == "lib-keep-col_keep"


def test_group_b_import_service_races_concurrent_duplicate_disconnect_and_delete(
    tmp_path: Path,
) -> None:
    """Barrier-synchronized duplicate disconnect/delete racing list_entries & resolve_entries."""
    manager, store, clones_dir = _make_manager(tmp_path)
    _register_library(
        store,
        clones_dir,
        "lib-del-0",
        ["col1"],
        source_type=LibrarySourceType.CLONED,
    )
    del_rec_1 = _register_library(
        store,
        clones_dir,
        "lib-del-1",
        ["col1"],
        source_type=LibrarySourceType.CLONED,
    )
    _register_library(store, tmp_path / "libs", "lib-keep-0", ["col1"])
    _register_library(store, tmp_path / "libs", "lib-keep-1", ["col1"])

    import_service = LibraryCollectionImportService(library_manager=manager)
    initial_entries = import_service.list_entries()
    assert len(initial_entries) == 4

    barrier = threading.Barrier(6, timeout=_WAIT_TIMEOUT)
    collector = _OutcomeCollector()

    def _list_worker(worker_id: int) -> None:
        try:
            barrier.wait()
            for _ in range(5):
                entries = import_service.list_entries()
                assert isinstance(entries, list)
            collector.record_result(worker_id, True)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            collector.record_error(worker_id, exc)

    def _resolve_worker(worker_id: int) -> None:
        try:
            barrier.wait()
            for _ in range(5):
                resolution = import_service.resolve_entries(initial_entries)
                assert isinstance(resolution, LibraryCollectionImportResolution)
            collector.record_result(worker_id, True)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            collector.record_error(worker_id, exc)

    def _disconnect_worker(worker_id: int) -> None:
        try:
            barrier.wait()
            res = manager.disconnect("lib-del-0")
            collector.record_result(worker_id, res)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            collector.record_error(worker_id, exc)

    def _delete_worker(worker_id: int) -> None:
        try:
            barrier.wait()
            res = manager.delete(del_rec_1, confirmed=True)
            collector.record_result(worker_id, res)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            collector.record_error(worker_id, exc)

    threads = [
        threading.Thread(target=_list_worker, args=(0,), name="race-list"),
        threading.Thread(target=_resolve_worker, args=(1,), name="race-resolve"),
        threading.Thread(target=_disconnect_worker, args=(2,), name="race-disc-a"),
        threading.Thread(target=_disconnect_worker, args=(3,), name="race-disc-b"),
        threading.Thread(target=_delete_worker, args=(4,), name="race-del-a"),
        threading.Thread(target=_delete_worker, args=(5,), name="race-del-b"),
    ]
    try:
        for thread in threads:
            thread.start()
        _join_threads(threads)
    finally:
        barrier.abort()
        _join_threads(threads)

    # Readers (0, 1) and duplicate disconnect workers (2, 3) must not error.
    for idx in (0, 1, 2, 3):
        assert idx not in collector.errors, (
            f"Worker {idx} raised unexpected error: {collector.errors.get(idx)}"
        )
    assert collector.results.get(0) is True
    assert collector.results.get(1) is True
    assert isinstance(collector.results.get(2), bool)
    assert isinstance(collector.results.get(3), bool)

    # Duplicate delete workers (4, 5): at least one succeeds; a racing second
    # delete_library_at() may return False or raise FileNotFoundError on rmtree.
    for idx in (4, 5):
        if idx in collector.errors:
            assert isinstance(collector.errors[idx], FileNotFoundError)
        else:
            assert isinstance(collector.results.get(idx), bool)
    assert any(collector.results.get(idx) is True for idx in (4, 5))

    # Ensure kept libraries remain intact and resolvable.
    remaining_ids = {rec.stable_id for rec in manager.list_connections()}
    assert {"lib-keep-0", "lib-keep-1"}.issubset(remaining_ids)


# ---------------------------------------------------------------------------
# Group C: 100+ Connection Parallel Stress & Rapid Cancellation
# ---------------------------------------------------------------------------


def test_group_c_120_connections_parallel_stress_and_rapid_cancellation(
    tmp_path: Path,
) -> None:
    """Provision 120 connections and stress 12 parallel workers with mixed cancellation."""
    manager, store, _ = _make_manager(tmp_path)
    libs_root = tmp_path / "libs_120"
    records: list[LibraryConnectionRecord] = []
    for idx in range(120):
        lib_id = f"lib-{idx:03d}"
        lib_dir = _create_library_dir(libs_root, lib_id, ["col1"])
        records.append(
            LibraryConnectionRecord(
                stable_id=lib_id,
                manifest_id=lib_id,
                display_name=f"Library {lib_id}",
                local_path=lib_dir,
                source_type=LibrarySourceType.REGISTERED,
            )
        )
    store.save(records)

    import_service = LibraryCollectionImportService(library_manager=manager)
    sample_entries: list[LibraryCollectionImportEntry] = [
        LibraryCollectionImportEntry(
            library_id=f"lib-{idx:03d}",
            manifest_id=f"lib-{idx:03d}",
            collection_path="collections/col1.json",
            display_name=f"lib-{idx:03d}-col1",
            source_type=LibrarySourceType.REGISTERED,
        )
        for idx in range(0, 120, 5)
    ]

    num_workers = 12
    barrier = threading.Barrier(num_workers + 1, timeout=_WAIT_TIMEOUT)
    collector = _OutcomeCollector()
    sources = [CancellationTokenSource() for _ in range(num_workers)]

    # Workers 0..3: pre-cancelled before barrier release.
    for idx in range(4):
        sources[idx].cancel(f"pre-cancel-{idx}")

    def _stress_worker(worker_id: int) -> None:
        token = sources[worker_id].token
        try:
            barrier.wait()
            mode = worker_id % 4
            if mode == 0:
                res: Any = import_service.list_entries(cancellation_token=token)
            elif mode == 1:
                res = import_service.resolve_entries(sample_entries, cancellation_token=token)
            elif mode == 2:
                res = manager.get_connection("lib-050", cancellation_token=token)
            else:
                res = manager.read_collection(
                    "lib-050",
                    "collections/col1.json",
                    cancellation_token=token,
                )
            collector.record_result(worker_id, res)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            collector.record_error(worker_id, exc)

    threads = [
        threading.Thread(target=_stress_worker, args=(idx,), name=f"stress-{idx}")
        for idx in range(num_workers)
    ]
    try:
        for thread in threads:
            thread.start()
        barrier.wait()
        # Workers 4..5: rapid mid-flight cancellation immediately after barrier release.
        sources[4].cancel("rapid-mid-flight-4")
        sources[5].cancel("rapid-mid-flight-5")
        _join_threads(threads)
    finally:
        barrier.abort()
        _join_threads(threads)

    # Pre-cancelled workers (0..3) must raise OperationCancelledError.
    for idx in range(4):
        assert isinstance(
            collector.errors.get(idx), OperationCancelledError
        ), f"Pre-cancelled worker {idx} did not raise OperationCancelledError"

    # Rapidly cancelled workers (4..5) must either raise OperationCancelledError or
    # have completed cleanly before the cancel signal was observed.
    for idx in range(4, 6):
        if idx in collector.errors:
            assert isinstance(collector.errors[idx], OperationCancelledError)
        else:
            assert idx in collector.results

    # Active workers (6..11) must all succeed with complete results and zero errors.
    for idx in range(6, num_workers):
        assert idx not in collector.errors, (
            f"Active worker {idx} failed with {collector.errors.get(idx)}"
        )
        result = collector.results.get(idx)
        mode = idx % 4
        if mode == 0:
            assert isinstance(result, list) and len(result) == 120
        elif mode == 1:
            assert isinstance(result, LibraryCollectionImportResolution)
            assert len(result.candidates) == len(sample_entries)
            assert not result.errors
        elif mode == 2:
            assert isinstance(result, LibraryConnectionRecord)
            assert result.stable_id == "lib-050"
        else:
            assert result.name == "lib-050-col1"
