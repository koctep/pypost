"""In-memory ring buffer of recent inbound MCP server operations (PYPOST-141)."""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from pypost.core.execution_context import execution_id_or_dash, get_execution_id
from pypost.core.sensitive_text_sanitizer import sanitize_text

logger = logging.getLogger(__name__)

DEFAULT_MAX_ENTRIES = 100


@dataclass(frozen=True)
class McpActivityEntry:
    """One recorded MCP server operation for UI inspection."""

    id: str
    timestamp: datetime
    operation: str  # MCP protocol operation, such as "list_tools" or "call_tool"
    outcome: str  # "success" | "error" | "validation_error"
    tool_name: str | None = None
    tool_count: int | None = None
    mcp_arg_count: int | None = None
    http_status: int | None = None
    detail: str | None = None
    duration_ms: float | None = None
    execution_id: str | None = None

    @property
    def details(self) -> str | None:
        return self.detail

    @staticmethod
    def _sanitize_detail(detail: str | None) -> str | None:
        if detail is None:
            return None
        return sanitize_text(detail)

    def to_dict(self) -> dict[str, Any]:
        """Serialize this activity entry to a JSON-safe, sanitized dictionary."""
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat(),
            "operation": self.operation,
            "outcome": self.outcome,
            "tool_name": self.tool_name,
            "tool_count": self.tool_count,
            "mcp_arg_count": self.mcp_arg_count,
            "http_status": self.http_status,
            "detail": self._sanitize_detail(self.detail),
            "duration_ms": self.duration_ms,
            "execution_id": self.execution_id,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> McpActivityEntry:
        """Rebuild an activity entry from a serialized dictionary."""
        raw_ts = data.get("timestamp")
        if isinstance(raw_ts, datetime):
            timestamp = raw_ts if raw_ts.tzinfo is not None else raw_ts.replace(tzinfo=timezone.utc)
        elif isinstance(raw_ts, str):
            parsed = datetime.fromisoformat(raw_ts)
            timestamp = parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)
        else:
            timestamp = datetime.now(timezone.utc)

        raw_tool_count = data.get("tool_count")
        tool_count = (
            int(raw_tool_count)
            if raw_tool_count is not None and not isinstance(raw_tool_count, bool)
            else None
        )
        raw_arg_count = data.get("mcp_arg_count")
        mcp_arg_count = (
            int(raw_arg_count)
            if raw_arg_count is not None and not isinstance(raw_arg_count, bool)
            else None
        )
        raw_http_status = data.get("http_status")
        http_status = (
            int(raw_http_status)
            if raw_http_status is not None and not isinstance(raw_http_status, bool)
            else None
        )
        raw_duration_ms = data.get("duration_ms")
        duration_ms = (
            float(raw_duration_ms)
            if raw_duration_ms is not None and not isinstance(raw_duration_ms, bool)
            else None
        )
        raw_detail = data.get("detail")
        detail = cls._sanitize_detail(str(raw_detail) if raw_detail is not None else None)
        raw_tool_name = data.get("tool_name")
        raw_execution_id = data.get("execution_id")
        execution_id = raw_execution_id.strip() if isinstance(raw_execution_id, str) else None
        return cls(
            id=str(data.get("id") or uuid.uuid4()),
            timestamp=timestamp,
            operation=str(data.get("operation") or ""),
            outcome=str(data.get("outcome") or "error"),
            tool_name=str(raw_tool_name) if raw_tool_name is not None else None,
            tool_count=tool_count,
            mcp_arg_count=mcp_arg_count,
            http_status=http_status,
            detail=detail,
            duration_ms=duration_ms,
            execution_id=execution_id or None,
        )

    @staticmethod
    def new_list_tools(tool_count: int) -> McpActivityEntry:
        return McpActivityEntry(
            id=str(uuid.uuid4()),
            timestamp=datetime.now(timezone.utc),
            operation="list_tools",
            outcome="success",
            tool_count=tool_count,
        )

    @staticmethod
    def new_call_tool(
        tool_name: str,
        *,
        outcome: str,
        mcp_arg_count: int,
        http_status: int | None = None,
        detail: str | None = None,
        duration_ms: float | None = None,
        execution_id: str | None = None,
    ) -> McpActivityEntry:
        explicit_id = execution_id.strip() if isinstance(execution_id, str) else None
        return McpActivityEntry(
            id=str(uuid.uuid4()),
            timestamp=datetime.now(timezone.utc),
            operation="call_tool",
            outcome=outcome,
            tool_name=tool_name,
            mcp_arg_count=mcp_arg_count,
            http_status=http_status,
            detail=McpActivityEntry._sanitize_detail(detail),
            duration_ms=duration_ms,
            execution_id=explicit_id or get_execution_id(),
        )


class McpActivityLog:
    """Thread-safe ring buffer of recent MCP activity with optional append callback."""

    def __init__(
        self,
        max_entries: int = DEFAULT_MAX_ENTRIES,
        on_append: Callable[[McpActivityEntry], None] | None = None,
    ) -> None:
        self._max_entries = max(1, max_entries)
        self._entries: list[McpActivityEntry] = []
        self._lock = threading.Lock()
        self._on_append = on_append

    def append(self, entry: McpActivityEntry) -> None:
        with self._lock:
            self._entries.append(entry)
            if len(self._entries) > self._max_entries:
                overflow = len(self._entries) - self._max_entries
                del self._entries[:overflow]
        logger.info(
            "mcp_activity_recorded operation=%s outcome=%s tool_name=%s tool_count=%s "
            "mcp_arg_count=%s http_status=%s duration_ms=%s execution_id=%s",
            entry.operation,
            entry.outcome,
            entry.tool_name,
            entry.tool_count,
            entry.mcp_arg_count,
            entry.http_status,
            entry.duration_ms,
            execution_id_or_dash(entry.execution_id),
        )
        if self._on_append is not None:
            self._on_append(entry)

    def get_entries(self) -> list[McpActivityEntry]:
        with self._lock:
            return list(reversed(self._entries))

    def count(self) -> int:
        with self._lock:
            return len(self._entries)

    def clear(self) -> None:
        with self._lock:
            removed = len(self._entries)
            self._entries.clear()
        if removed:
            logger.info("mcp_activity_cleared count=%d", removed)
