"""Build the MCP server dialogs from flat input names (PYPOST-1750).

Only supplied names are forwarded, so production defaults stay under test.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

from pypost.ui.dialogs.mcp_servers_dialog import McpServersDialog, _McpServerEditor
from pypost.ui.mcp_dialog_inputs import (
    LegacyMcpSetting,
    McpEditorDefaults,
    McpEditorLibrary,
    McpEditorWorkspace,
    McpServerOperations,
    McpServersWorkspace,
)

# The field tables map a flat name to its constructor input and the field of that group.
_SERVERS_DIRECT = ("library_service", "builtin_view", "parent")
_SERVERS_GROUPS = {
    "operations": McpServerOperations,
    "workspace": McpServersWorkspace,
    "legacy": LegacyMcpSetting,
}
_SERVERS_FIELDS = {
    "configurations": ("operations", "configurations"),
    "status_for": ("operations", "status_for"),
    "save": ("operations", "save"),
    "remove": ("operations", "remove"),
    "start": ("operations", "start"),
    "stop": ("operations", "stop"),
    "activity": ("operations", "activity"),
    "save_library": ("operations", "save_library"),
    "collections": ("workspace", "collections"),
    "environments": ("workspace", "environments"),
    "create_environment": ("workspace", "create_environment"),
    "create_collection": ("workspace", "create_collection"),
    "legacy_environment": ("legacy", "environment"),
    "legacy_host": ("legacy", "host"),
    "legacy_port": ("legacy", "port"),
}
_EDITOR_DIRECT = ("configuration", "existing_configurations", "builtin_view", "parent")
_EDITOR_GROUPS = {
    "workspace": McpEditorWorkspace,
    "defaults": McpEditorDefaults,
    "library": McpEditorLibrary,
}
_EDITOR_FIELDS = {
    "collections": ("workspace", "collections"),
    "environments": ("workspace", "environments"),
    "get_collections": ("workspace", "get_collections"),
    "get_environments": ("workspace", "get_environments"),
    "create_collection": ("workspace", "create_collection"),
    "create_environment": ("workspace", "create_environment"),
    "default_environment": ("defaults", "environment"),
    "default_host": ("defaults", "host"),
    "default_port": ("defaults", "port"),
    "library_selections": ("library", "selections"),
    "library_service": ("library", "service"),
    "library_worker_factory": ("library", "worker_factory"),
}


def _group_inputs(
    inputs: Mapping[str, Any],
    direct: Collection[str],
    groups: Mapping[str, type],
    fields: Mapping[str, tuple[str, str]],
    optional: Collection[str] = (),
) -> dict[str, Any]:
    """Return constructor inputs; an optional group without supplied fields is left out."""
    unknown = sorted(set(inputs) - set(direct) - set(fields))
    if unknown:
        raise TypeError(f"unknown dialog inputs: {', '.join(unknown)}")
    grouped: dict[str, dict[str, Any]] = {name: {} for name in groups}
    result: dict[str, Any] = {}
    for name, value in inputs.items():
        if name in fields:
            group, field = fields[name]
            grouped[group][field] = value
        else:
            result[name] = value
    for name, values in grouped.items():
        if values or name not in optional:
            result[name] = groups[name](**values)
    return result


def make_servers_dialog(**inputs: Any) -> McpServersDialog:
    """Build the server list from flat input names."""
    return McpServersDialog(
        **_group_inputs(inputs, _SERVERS_DIRECT, _SERVERS_GROUPS, _SERVERS_FIELDS)
    )


def make_server_editor(**inputs: Any) -> _McpServerEditor:
    """Build the server editor from flat input names."""
    return _McpServerEditor(
        **_group_inputs(
            inputs, _EDITOR_DIRECT, _EDITOR_GROUPS, _EDITOR_FIELDS, optional=("library",)
        )
    )
