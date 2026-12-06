"""Failing repro tests for PYPOST-1518: LibraryManagerProtocol and static typing."""
from __future__ import annotations

import inspect
from pathlib import Path
from typing import Any, get_type_hints

import pytest

from pypost.core.git_service import GitLibraryService
from pypost.core.library_collection_import import LibraryCollectionImportService
from pypost.core.library_connection_store import LibraryConnectionStore
from pypost.core.library_manager_service import LibraryManagerService

pytestmark = pytest.mark.timeout(60)


def test_library_manager_protocol_is_importable_and_runtime_checkable() -> None:
    """LibraryManagerProtocol is importable and decorated with @runtime_checkable."""
    from pypost.core.library_manager_protocol import LibraryManagerProtocol

    assert getattr(LibraryManagerProtocol, "_is_runtime_protocol", False) is True


def test_library_manager_service_satisfies_protocol(tmp_path: Path) -> None:
    """LibraryManagerService structurally satisfies LibraryManagerProtocol."""
    from pypost.core.library_manager_protocol import LibraryManagerProtocol

    service = LibraryManagerService(
        git_service=GitLibraryService(base_dir=tmp_path / "libraries"),
        connection_store=LibraryConnectionStore(path=tmp_path / "connections.json"),
        include_predefined=False,
    )

    assert isinstance(service, LibraryManagerProtocol)


def test_library_manager_protocol_exposes_cancellation_token_params() -> None:
    """Protocol methods expose cancellation_token parameters in their signatures."""
    from pypost.core.library_manager_protocol import LibraryManagerProtocol

    list_sig = inspect.signature(LibraryManagerProtocol.list_connections)
    get_sig = inspect.signature(LibraryManagerProtocol.get_connection)

    assert "cancellation_token" in list_sig.parameters
    assert "stable_id" in get_sig.parameters
    assert "cancellation_token" in get_sig.parameters


def test_library_collection_import_service_init_uses_protocol() -> None:
    """LibraryCollectionImportService.__init__ types library_manager as LibraryManagerProtocol."""
    hints = get_type_hints(LibraryCollectionImportService.__init__)
    assert "library_manager" in hints
    assert hints["library_manager"] is not Any

    from pypost.core.library_manager_protocol import LibraryManagerProtocol

    assert hints["library_manager"] is LibraryManagerProtocol
