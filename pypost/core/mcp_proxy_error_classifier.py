"""Stateless, sanitized failure classification for upstream MCP proxy exceptions."""
from __future__ import annotations

import asyncio
import enum
import ssl
from collections import deque
from dataclasses import dataclass
from typing import Literal

import httpx
from mcp.shared.exceptions import McpError
from mcp.types import METHOD_NOT_FOUND

from pypost.core.mcp_proxy_headers import McpUnresolvedVariableError

MAX_CAUSE_DEPTH = 5
MAX_CAUSE_COUNT = 8

LifecycleStage = Literal["initialize", "call"]


class ProxyErrorCategory(str, enum.Enum):
    """Closed-set failure categories for upstream MCP proxy operations."""

    UNRESOLVED_VARIABLE = "unresolved_variable"
    UPSTREAM_AUTH = "upstream_auth"
    UPSTREAM_SERVER_ERROR = "upstream_server_error"
    UPSTREAM_HTTP_ERROR = "upstream_http_error"
    TIMEOUT = "timeout"
    TLS_ERROR = "tls_error"
    NETWORK_ERROR = "network_error"
    UNSUPPORTED_CAPABILITY = "unsupported_capability"
    MCP_PROTOCOL = "mcp_protocol"
    UNKNOWN = "unknown"


_CATEGORY_PRIORITY: dict[ProxyErrorCategory, int] = {
    ProxyErrorCategory.UNRESOLVED_VARIABLE: 0,
    ProxyErrorCategory.UPSTREAM_AUTH: 1,
    ProxyErrorCategory.UPSTREAM_SERVER_ERROR: 2,
    ProxyErrorCategory.UPSTREAM_HTTP_ERROR: 3,
    ProxyErrorCategory.TIMEOUT: 4,
    ProxyErrorCategory.TLS_ERROR: 5,
    ProxyErrorCategory.NETWORK_ERROR: 6,
    ProxyErrorCategory.UNSUPPORTED_CAPABILITY: 7,
    ProxyErrorCategory.MCP_PROTOCOL: 8,
    ProxyErrorCategory.UNKNOWN: 9,
}


@dataclass(frozen=True)
class ProxyCauseSummary:
    """Sanitized metadata for one underlying cause in an exception chain or group."""

    exception_type: str
    category: ProxyErrorCategory
    http_status: int | None = None
    mcp_code: int | None = None


@dataclass(frozen=True)
class ProxyFailureClassification:
    """Structured, secret-free diagnostic summary for a failed proxy operation."""

    category: ProxyErrorCategory
    operation: str
    stage: LifecycleStage
    exception_type: str
    http_status: int | None = None
    mcp_code: int | None = None
    causes: tuple[ProxyCauseSummary, ...] = ()
    truncated: bool = False


def is_cancellation_exception(exc: BaseException) -> bool:
    """Return True if *exc* is a CancelledError or a cancellation-only group."""
    visited: set[int] = set()
    stack: list[BaseException] = [exc]
    while stack:
        current = stack.pop()
        obj_id = id(current)
        if obj_id in visited:
            continue
        visited.add(obj_id)
        if isinstance(current, asyncio.CancelledError):
            continue
        if isinstance(current, BaseExceptionGroup) and current.exceptions:
            stack.extend(current.exceptions)
            continue
        return False
    return True


def _classify_single(
    exc: BaseException,
) -> tuple[ProxyErrorCategory, int | None, int | None]:
    if isinstance(exc, McpUnresolvedVariableError):
        return (ProxyErrorCategory.UNRESOLVED_VARIABLE, None, None)

    if isinstance(exc, httpx.HTTPStatusError):
        status_code = exc.response.status_code if exc.response is not None else None
        if status_code in (401, 403):
            return (ProxyErrorCategory.UPSTREAM_AUTH, status_code, None)
        if status_code is not None and 500 <= status_code <= 599:
            return (ProxyErrorCategory.UPSTREAM_SERVER_ERROR, status_code, None)
        return (ProxyErrorCategory.UPSTREAM_HTTP_ERROR, status_code, None)

    # Check ssl.SSLError and TimeoutError before OSError (both inherit from OSError).
    if isinstance(exc, ssl.SSLError):
        return (ProxyErrorCategory.TLS_ERROR, None, None)

    if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
        return (ProxyErrorCategory.TIMEOUT, None, None)

    if isinstance(exc, (httpx.ConnectError, httpx.NetworkError, OSError)):
        return (ProxyErrorCategory.NETWORK_ERROR, None, None)

    if isinstance(exc, McpError):
        error_obj = getattr(exc, "error", None)
        raw_code = getattr(error_obj, "code", None)
        mcp_code = raw_code if isinstance(raw_code, int) else None
        if mcp_code == METHOD_NOT_FOUND:
            return (ProxyErrorCategory.UNSUPPORTED_CAPABILITY, None, mcp_code)
        return (ProxyErrorCategory.MCP_PROTOCOL, None, mcp_code)

    return (ProxyErrorCategory.UNKNOWN, None, None)


def _iter_child_exceptions(exc: BaseException) -> list[BaseException]:
    children: list[BaseException] = []
    if isinstance(exc, BaseExceptionGroup):
        children.extend(exc.exceptions)
    if exc.__cause__ is not None:
        children.append(exc.__cause__)
    elif exc.__context__ is not None and not exc.__suppress_context__:
        children.append(exc.__context__)
    return children


def _candidate_sort_key(
    category: ProxyErrorCategory,
    http_status: int | None,
    mcp_code: int | None,
) -> tuple[int, int, int, int, int]:
    """Return a deterministic comparison key for proxy failure candidates."""
    return (
        _CATEGORY_PRIORITY[category],
        0 if http_status is not None else 1,
        http_status if http_status is not None else 0,
        0 if mcp_code is not None else 1,
        mcp_code if mcp_code is not None else 0,
    )


def classify_proxy_exception(
    exc: BaseException,
    *,
    operation: str,
    stage: LifecycleStage,
) -> ProxyFailureClassification:
    """Classify *exc* into a bounded, sanitized diagnostic record.

    Never reads or stores ``str(exc)``, URLs, headers, or response bodies.
    """
    root_category, root_http_status, root_mcp_code = _classify_single(exc)
    best_category = root_category
    best_http_status = root_http_status
    best_mcp_code = root_mcp_code
    best_key = _candidate_sort_key(best_category, best_http_status, best_mcp_code)

    causes: list[ProxyCauseSummary] = []
    truncated = False
    visited: set[int] = {id(exc)}
    queue: deque[tuple[BaseException, int]] = deque(
        (child, 1) for child in _iter_child_exceptions(exc)
    )

    while queue:
        current, depth = queue.popleft()
        obj_id = id(current)
        if obj_id in visited:
            continue
        visited.add(obj_id)

        if isinstance(current, asyncio.CancelledError):
            continue

        if depth > MAX_CAUSE_DEPTH:
            truncated = True
            continue

        if len(causes) >= MAX_CAUSE_COUNT:
            truncated = True
            break

        cat, http_status, mcp_code = _classify_single(current)
        causes.append(
            ProxyCauseSummary(
                exception_type=type(current).__name__,
                category=cat,
                http_status=http_status,
                mcp_code=mcp_code,
            )
        )

        candidate_key = _candidate_sort_key(cat, http_status, mcp_code)
        if candidate_key < best_key:
            best_category = cat
            best_http_status = http_status
            best_mcp_code = mcp_code
            best_key = candidate_key

        if depth < MAX_CAUSE_DEPTH:
            for child in _iter_child_exceptions(current):
                if id(child) not in visited:
                    queue.append((child, depth + 1))
        elif _iter_child_exceptions(current):
            truncated = True

    return ProxyFailureClassification(
        category=best_category,
        operation=operation,
        stage=stage,
        exception_type=type(exc).__name__,
        http_status=best_http_status,
        mcp_code=best_mcp_code,
        causes=tuple(causes),
        truncated=truncated,
    )


def format_proxy_causes(causes: tuple[ProxyCauseSummary, ...]) -> str:
    """Format bounded cause summaries for structured log emission."""
    if not causes:
        return "none"
    parts: list[str] = []
    for cause in causes:
        entry = f"{cause.exception_type}:{cause.category.value}"
        if cause.http_status is not None:
            entry = f"{entry}:http={cause.http_status}"
        if cause.mcp_code is not None:
            entry = f"{entry}:mcp={cause.mcp_code}"
        parts.append(entry)
    return ",".join(parts)
