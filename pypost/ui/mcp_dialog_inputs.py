"""Typed input groups for the MCP server list and the server editor (PYPOST-1750)."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from pypost.core.collection_creation import CreateWorkspaceCollection
from pypost.core.environment_creation import CreateEnvironment
from pypost.core.mcp_activity_log import McpActivityEntry
from pypost.core.mcp_server_registry import McpServerStatus
from pypost.models.models import Collection, Environment
from pypost.models.settings import McpServerConfiguration


@dataclass(frozen=True, kw_only=True)
class McpServerOperations:
    """Queries and actions the server list runs on configured servers."""

    configurations: Callable[[], list[McpServerConfiguration]]
    status_for: Callable[[str], McpServerStatus]
    save: Callable[[McpServerConfiguration], None]
    remove: Callable[[str], None]
    start: Callable[[str], None]
    stop: Callable[[str], None]
    activity: Callable[[str], list[McpActivityEntry]]
    save_library: Callable[[McpServerConfiguration, dict, object], None] | None = None


@dataclass(frozen=True, kw_only=True)
class McpServersWorkspace:
    """Live workspace providers and creators for the server list."""

    collections: Callable[[], Iterable[Collection]]
    environments: Callable[[], Iterable[Environment]]
    create_environment: CreateEnvironment | None = None
    create_collection: CreateWorkspaceCollection | None = None


@dataclass(frozen=True, kw_only=True)
class LegacyMcpSetting:
    """Legacy MCP setting offered for conversion, also the source of new-server defaults."""

    environment: Callable[[], Environment | None]
    host: str
    port: int


@dataclass(frozen=True, kw_only=True)
class McpEditorWorkspace:
    """Workspace items shown when the editor opens, with optional live providers."""

    collections: list[Collection]
    environments: list[Environment]
    get_collections: Callable[[], Iterable[Collection]] | None = None
    get_environments: Callable[[], Iterable[Environment]] | None = None
    create_collection: CreateWorkspaceCollection | None = None
    create_environment: CreateEnvironment | None = None


@dataclass(frozen=True, kw_only=True)
class McpEditorDefaults:
    """Initial values for a new server."""

    environment: Environment | None
    host: str
    port: int


@dataclass(frozen=True, kw_only=True)
class McpEditorLibrary:
    """Optional library sources for the editor."""

    selections: list[dict[str, object]] | None = None
    service: Any = None
    worker_factory: Callable[..., Any] | None = None
