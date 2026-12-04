"""Shared MCP server port uniqueness validation and port suggestion helpers."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence
from typing import Any

from pydantic import ValidationError

from pypost.models.settings import AppSettings, McpServerConfiguration

logger = logging.getLogger(__name__)

MIN_MCP_PORT = 1024
MAX_MCP_PORT = 65535


def format_server_label(configuration: McpServerConfiguration) -> str:
    """Format a server configuration's display name and stable ID."""
    if configuration.name and configuration.name != configuration.id:
        return f"{configuration.name} ({configuration.id})"
    return configuration.id


def find_duplicate_port_conflict(
    servers: Sequence[McpServerConfiguration],
    *,
    target_id: str | None = None,
) -> tuple[int, McpServerConfiguration] | None:
    """Return ``(port, conflicting_server)`` if a duplicate port exists."""
    if target_id is not None:
        target = next((item for item in servers if item.id == target_id), None)
        if target is not None:
            for existing in servers:
                if existing.id != target_id and existing.port == target.port:
                    return (target.port, existing)
    seen: dict[int, McpServerConfiguration] = {}
    for server in servers:
        prior = seen.get(server.port)
        if prior is not None:
            return (server.port, prior)
        seen[server.port] = server
    return None


def infer_changed_server_id(
    previous: Any,
    candidate: AppSettings,
) -> str | None:
    """Identify the server row added or modified relative to ``previous``."""
    if not isinstance(previous, AppSettings):
        return None
    previous_by_id = {item.id: item for item in previous.mcp_servers}
    for item in candidate.mcp_servers:
        if item.id not in previous_by_id or previous_by_id[item.id] != item:
            return item.id
    return None


def validate_app_settings_payload(
    payload: dict[str, Any],
    *,
    rows: Sequence[McpServerConfiguration],
    target_id: str | None = None,
) -> AppSettings:
    """Validate an ``AppSettings`` payload and translate port-uniqueness errors."""
    try:
        return AppSettings.model_validate(payload)
    except ValidationError as exc:
        if any("unique ports" in str(err.get("msg", "")) for err in exc.errors()):
            conflict = find_duplicate_port_conflict(rows, target_id=target_id)
            if conflict is not None:
                port, existing = conflict
                logger.warning(
                    "mcp_port_uniqueness_rejected port=%d target_id=%s conflicting_id=%s",
                    port,
                    target_id or "unknown",
                    existing.id,
                )
                raise ValueError(
                    f"MCP server port {port} is already used by "
                    f"{format_server_label(existing)}"
                ) from exc
            logger.warning(
                "mcp_port_uniqueness_rejected target_id=%s reason=duplicate_port",
                target_id or "unknown",
            )
            raise ValueError("MCP server configurations must use unique ports") from exc
        raise


def validate_candidate_app_settings(
    candidate: AppSettings,
    *,
    target_id: str | None = None,
) -> AppSettings:
    """Re-validate an ``AppSettings`` candidate without relying on ``model_copy``."""
    return validate_app_settings_payload(
        candidate.model_dump(),
        rows=candidate.mcp_servers,
        target_id=target_id,
    )


def suggest_available_port(
    preferred_port: int,
    existing_configurations: Iterable[McpServerConfiguration],
) -> int:
    """Return ``preferred_port`` if unused, else the nearest free port in [1024, 65535]."""
    used_ports = {config.port for config in existing_configurations}
    start = min(MAX_MCP_PORT, max(MIN_MCP_PORT, preferred_port))
    span = MAX_MCP_PORT - MIN_MCP_PORT + 1
    for offset in range(span):
        candidate = MIN_MCP_PORT + ((start - MIN_MCP_PORT + offset) % span)
        if candidate not in used_ports:
            return candidate
    logger.warning("mcp_port_suggestion_exhausted preferred_port=%d", preferred_port)
    return start
