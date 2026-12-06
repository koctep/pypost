# PYPOST-1518: Add Protocol and static typing for LibraryManager collaborator

## Research

1. **Existing Protocol Conventions in `pypost/core/`**:
   - Dedicated protocol modules exist across `pypost/core/` (e.g., `pypost/core/http_client_protocol.py` defining `HTTPClientProtocol`, `pypost/core/execute_request_protocol.py` defining `ExecuteRequestProtocol`, `pypost/core/metrics_protocol.py` defining `MetricsTrackerProtocol`).
   - Each protocol uses `from __future__ import annotations`, `@runtime_checkable`, and `class <Name>Protocol(Protocol):` with `...` method bodies.
2. **Current `LibraryCollectionImportService` Collaborator Usage (`pypost/core/library_collection_import.py`)**:
   - Line 181: `def __init__(self, *, library_manager: Any) -> None:` stores `self.library_manager = library_manager`.
   - Line 518 (`_connections`): looks up `getattr(self.library_manager, "list_connections", None)` and invokes it via `call_with_cancellation_token(list_connections, cancellation_token=cancellation_token)`, then filters `[record for record in records or [] if isinstance(record, LibraryConnectionRecord)]`.
   - Line 550 (`_find_connection`): looks up `getattr(self.library_manager, "get_connection", None)` and invokes it via `call_with_cancellation_token(get_connection, stable_id, cancellation_token=cancellation_token)`, checking `isinstance(record, LibraryConnectionRecord)`.
3. **Production Collaborator (`pypost/core/library_manager_service.py`)**:
   - `LibraryManagerService.list_connections(self, cancellation_token: CancellationToken | None = None) -> list[LibraryConnectionRecord]`
   - `LibraryManagerService.get_connection(self, stable_id: str, cancellation_token: CancellationToken | None = None) -> Optional[LibraryConnectionRecord]`
   - `LibraryManagerService` does not import `library_collection_import.py`, and `library_collection_import.py` does not import `library_manager_service.py`.
4. **UI Presenter Callers**:
   - `pypost/ui/presenters/collection_import_actions.py` (line 95): `CollectionImportActions.__init__` accepts `library_manager: object | None = None` and passes it to `LibraryCollectionImportService(library_manager=manager)` at line 539 (falling back to `LibraryManagerService()` when `None`).
   - `pypost/ui/presenters/collections_presenter.py` (line 70): `CollectionsPresenter.__init__` accepts `library_manager: object | None = None` and forwards it to `CollectionImportActions(..., library_manager=library_manager, ...)` at line 159.
   - Neither file currently has entries in `mypy-baseline.json`, and `pyproject.toml` runs mypy with `files = ["pypost/core", "pypost/models", "pypost/ui"]`, `warn_return_any = true`, `check_untyped_defs = true`, and `no_implicit_optional = true`.
5. **Test Doubles & Backward Compatibility**:
   - `tests/test_forward_cancellation_nested_helpers_repro.py` defines `_LegacyManagerDouble` (`list_connections(self)` and `get_connection(self, stable_id: str)` without `cancellation_token`) and uses `MagicMock`.
   - `tests/test_library_import_cancel_checkpoints_repro.py` defines `_FakeLibraryManager` (`list_connections(self)` and `get_connection(self, library_id: str)` without `cancellation_token`).
   - `tests/test_collection_import_library_pypost_1279_repro.py` uses `MagicMock`.
   - `tests/test_predefined_library_pypost_1281_repro.py` passes a real `LibraryManagerService`.
   - Keeping `call_with_cancellation_token` in `_connections` and `_find_connection` preserves runtime compatibility with legacy test doubles that omit `cancellation_token`.

## Implementation Plan

1. **Define `LibraryManagerProtocol` (`pypost/core/library_manager_protocol.py`)**:
   - Create a dedicated protocol module defining `@runtime_checkable class LibraryManagerProtocol(Protocol)` with `list_connections` and `get_connection` signatures matching `LibraryManagerService`.
2. **Type `LibraryCollectionImportService` (`pypost/core/library_collection_import.py`)**:
   - Replace `library_manager: Any` with `library_manager: LibraryManagerProtocol` in `LibraryCollectionImportService.__init__`.
   - Re-export `LibraryManagerProtocol` in `__all__` for convenience.
   - Update `_connections` and `_find_connection` to access `self.library_manager.list_connections` and `self.library_manager.get_connection` directly through `call_with_cancellation_token(...)` instead of untyped `getattr(..., None)` lookups, while preserving `call_with_cancellation_token` and `isinstance(..., LibraryConnectionRecord)` runtime guards.
3. **Update Presenter Collaborator Annotations**:
   - Update `library_manager: LibraryManagerProtocol | None = None` in `CollectionImportActions.__init__` (`pypost/ui/presenters/collection_import_actions.py`) and `CollectionsPresenter.__init__` (`pypost/ui/presenters/collections_presenter.py`) so mypy validates the end-to-end presenter-to-service wiring without new errors.
4. **Verify Quality Gates**:
   - Run `make typecheck`, `make lint`, targeted `make test`, and `make check`.

**Mandatory — Failing Repro (next Step 3):**
Write an automated red contract test at `tests/test_library_manager_protocol_repro.py` before any production edits. It will assert:
1. `LibraryManagerProtocol` is importable from `pypost.core.library_manager_protocol` and decorated with `@runtime_checkable`.
2. `LibraryManagerService` satisfies `isinstance(service, LibraryManagerProtocol)` at runtime (without live external deps, using a `tmp_path`-backed `LibraryConnectionStore` and `GitLibraryService`).
3. `LibraryManagerProtocol.list_connections` and `LibraryManagerProtocol.get_connection` expose `cancellation_token` parameters in `inspect.signature`.
4. `typing.get_type_hints(LibraryCollectionImportService.__init__)["library_manager"]` resolves to `LibraryManagerProtocol` (not `Any`).

Sequencing: Step 3 writes `tests/test_library_manager_protocol_repro.py` and confirms it fails RED (`ImportError` / `AssertionError` against `Any`) → Step 4 implements `LibraryManagerProtocol` and typing updates until the repro test and all existing suites pass GREEN. Runtime import and cancellation behavior remains unchanged.

## Architecture

### Module Diagram

```mermaid
flowchart LR
    UI["CollectionsPresenter / CollectionImportActions (pypost/ui/presenters/)"] -->|passes LibraryManagerProtocol| Svc["LibraryCollectionImportService (pypost/core/library_collection_import.py)"]
    Svc -->|depends on| Proto["LibraryManagerProtocol (pypost/core/library_manager_protocol.py)"]
    Impl["LibraryManagerService (pypost/core/library_manager_service.py)"] -.->|structurally satisfies| Proto
    Proto -->|uses| Cancel["CancellationToken (pypost/core/cancellation.py)"]
    Proto -->|returns| Model["LibraryConnectionRecord (pypost/models/library_manager.py)"]
```

### Module Responsibilities and Dependencies

| Module | Responsibility | Dependencies |
| --- | --- | --- |
| `pypost/core/library_manager_protocol.py` | Defines `@runtime_checkable` `LibraryManagerProtocol` contract for connection listing and lookup with optional cancellation. | `pypost.core.cancellation.CancellationToken`, `pypost.models.library_manager.LibraryConnectionRecord` |
| `pypost/core/library_collection_import.py` | Accepts `library_manager: LibraryManagerProtocol`; invokes protocol methods via `call_with_cancellation_token` for legacy test-double compatibility. | `pypost.core.library_manager_protocol.LibraryManagerProtocol` |
| `pypost/core/library_manager_service.py` | Concrete production implementation; structurally satisfies `LibraryManagerProtocol` with no behavioral changes. | `pypost.core.cancellation`, `pypost.models.library_manager` |
| `pypost/ui/presenters/collection_import_actions.py` & `collections_presenter.py` | Propagate `LibraryManagerProtocol \| None` type annotation from presenter entry points into `LibraryCollectionImportService`. | `pypost.core.library_manager_protocol.LibraryManagerProtocol` |

### Interface Definition (`pypost/core/library_manager_protocol.py`)

```python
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
```

### Architectural Patterns & Justification

- **Dependency Inversion via `typing.Protocol`**: Decouples `LibraryCollectionImportService` from `LibraryManagerService` without inheritance coupling, matching existing `pypost/core/*_protocol.py` modules (`HTTPClientProtocol`, `MetricsTrackerProtocol`).
- **`@runtime_checkable` Protocol**: Allows runtime `isinstance` checks in tests and defensive callers without requiring `LibraryManagerService` to inherit from the protocol.
- **Acyclic Module Placement**: Placing `LibraryManagerProtocol` in `pypost/core/library_manager_protocol.py` avoids any import cycle between `library_collection_import.py`, `library_manager_service.py`, and `pypost/ui/presenters/`.
- **Preserved `call_with_cancellation_token` Adapter**: Keeps runtime backward compatibility with legacy test doubles (`_LegacyManagerDouble`, `_FakeLibraryManager`) that omit `cancellation_token`, while static type checking enforces the full `LibraryManagerProtocol` contract on typed production code.

### Verification Strategy

- `make typecheck`: Validates `LibraryManagerProtocol`, `LibraryCollectionImportService`, `LibraryManagerService`, and presenter callers against `mypy-baseline.json` with zero new errors.
- `make lint`: Ensures flake8 and doc-lint compliance on new/modified modules.
- Targeted `make test` (`tests/test_library_manager_protocol_repro.py`, `tests/test_forward_cancellation_nested_helpers_repro.py`, `tests/test_library_import_cancel_checkpoints_repro.py`, `tests/test_collection_import_library_pypost_1279_repro.py`, `tests/test_predefined_library_pypost_1281_repro.py`): Verifies protocol conformance and zero behavioral regression.
- `make check`: Runs full combined quality gate (`lint`, `test`, `verify-ai-tasks`).

## Q&A

1. **Q: Why place `LibraryManagerProtocol` in `pypost/core/library_manager_protocol.py` instead of inside `library_collection_import.py`?**
   - **A**: Existing protocols in `pypost/core/` (`http_client_protocol.py`, `execute_request_protocol.py`, `metrics_protocol.py`) use dedicated `*_protocol.py` modules, and a dedicated module keeps imports acyclic across `library_collection_import.py`, `library_manager_service.py`, and UI presenters.
2. **Q: Why retain `call_with_cancellation_token` in `_connections` and `_find_connection` after typing `self.library_manager` as `LibraryManagerProtocol`?**
   - **A**: Existing test doubles (`_LegacyManagerDouble` and `_FakeLibraryManager`) omit `cancellation_token` in their method signatures. Retaining `call_with_cancellation_token` preserves runtime compatibility for those tests while `LibraryManagerProtocol` enforces the full signature statically.
3. **Q: Are `active_manager: Any` parameters on `apply_candidates` and `import_entries` also changed in this task?**
   - **A**: No. PYPOST-1518 is scoped specifically to the `library_manager` collaborator (`LibraryManagerProtocol`).
