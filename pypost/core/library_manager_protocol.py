"""Protocol for library manager collaborators consumed by collection import."""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from pypost.core.cancellation import CancellationToken
from pypost.models.library_manager import LibraryConnectionRecord


@runtime_checkable
class LibraryManagerProtocol(Protocol):
    """Read-only connection lookup surface required by LibraryCollectionImportService."""

    def list_connections(
        self,
        cancellation_token: CancellationToken | None = None,
    ) -> list[LibraryConnectionRecord]: ...

    def get_connection(
        self,
        stable_id: str,
        cancellation_token: CancellationToken | None = None,
    ) -> LibraryConnectionRecord | None: ...
