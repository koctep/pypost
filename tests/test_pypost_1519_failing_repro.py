"""Failing reproduction tests for PYPOST-1519."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pypost.core.library_collection_import import LibraryCollectionImportService
from pypost.core.library_manager_service import LibraryManagerService
from pypost.models.library_manager import LibraryConnectionRecord, LibrarySourceType

pytestmark = pytest.mark.timeout(60)


def test_find_connection_miss_traverses_store_once(tmp_path: Path) -> None:
    """_find_connection should traverse connection_store.load at most once on a miss."""
    mock_git_service = MagicMock()
    mock_git_service.base_dir = tmp_path

    mock_store = MagicMock()
    mock_store.load.return_value = []
    mock_store.diagnostics = []

    mock_overlay = MagicMock()

    mock_predefined = MagicMock()
    mock_predefined.discover.return_value = None
    mock_predefined.diagnostics = []

    manager = LibraryManagerService(
        git_service=mock_git_service,
        connection_store=mock_store,
        overlay_manager=mock_overlay,
        predefined_library=mock_predefined,
        include_predefined=True,
    )
    service = LibraryCollectionImportService(library_manager=manager)

    result = service._find_connection("missing-lib")

    assert result is None
    assert mock_store.load.call_count == 1


def test_read_collection_disconnected_library_raises_library_invalid(tmp_path: Path) -> None:
    """read_collection should raise ValueError('library_invalid: ...') when connection is gone."""
    mock_git_service = MagicMock()
    mock_git_service.base_dir = tmp_path

    mock_store = MagicMock()
    mock_store.diagnostics = []

    mock_overlay = MagicMock()

    mock_predefined = MagicMock()
    mock_predefined.diagnostics = []

    manager = LibraryManagerService(
        git_service=mock_git_service,
        connection_store=mock_store,
        overlay_manager=mock_overlay,
        predefined_library=mock_predefined,
        include_predefined=False,
    )

    with (
        patch.object(
            manager,
            "list_manifest_collections",
            return_value=[{"path": "collections/col1.json"}],
        ),
        patch.object(manager, "get_connection", return_value=None),
        pytest.raises(ValueError, match="library_invalid: selected library is no longer connected"),
    ):
        manager.read_collection("lib-alpha", "collections/col1.json")


def test_find_connection_hit_skips_list_connections(tmp_path: Path) -> None:
    """_find_connection returns a get_connection hit without calling list_connections."""
    record = LibraryConnectionRecord(
        stable_id="lib-alpha",
        local_path=tmp_path,
        source_type=LibrarySourceType.REGISTERED,
    )
    mock_manager = MagicMock()
    mock_manager.get_connection.return_value = record

    service = LibraryCollectionImportService(library_manager=mock_manager)
    result = service._find_connection("lib-alpha")

    assert result is record
    mock_manager.get_connection.assert_called_once_with("lib-alpha")
    mock_manager.list_connections.assert_not_called()


def test_find_connection_falls_back_when_get_connection_absent(tmp_path: Path) -> None:
    """_find_connection should fall back to list_connections when get_connection is absent."""
    record = LibraryConnectionRecord(
        stable_id="lib-legacy",
        local_path=tmp_path,
        source_type=LibrarySourceType.REGISTERED,
    )

    class _LegacyListOnlyManager:
        def list_connections(self):
            return [record]

    service = LibraryCollectionImportService(library_manager=_LegacyListOnlyManager())
    result = service._find_connection("lib-legacy")

    assert result is record


def test_find_connection_falls_back_on_non_record_sentinel(tmp_path: Path) -> None:
    """_find_connection falls back to list_connections on a MagicMock sentinel."""
    record = LibraryConnectionRecord(
        stable_id="lib-sentinel",
        local_path=tmp_path,
        source_type=LibrarySourceType.REGISTERED,
    )
    mock_manager = MagicMock()
    mock_manager.list_connections.return_value = [record]

    service = LibraryCollectionImportService(library_manager=mock_manager)
    result = service._find_connection("lib-sentinel")

    assert result is record
    mock_manager.get_connection.assert_called_once_with("lib-sentinel")
    mock_manager.list_connections.assert_called_once_with()
