"""Qt-free execution identifier context and log-formatting helpers."""

from __future__ import annotations

from collections.abc import Iterator
import contextlib
from contextvars import ContextVar
from typing import Final
import uuid

EXECUTION_ID_FIELD: Final[str] = "execution_id"

_EXECUTION_ID_HEX_LENGTH: Final[int] = 16
_UNBOUND_PLACEHOLDER: Final[str] = "-"

_current_execution_id: ContextVar[str | None] = ContextVar(
    "pypost_execution_id",
    default=None,
)

__all__ = (
    "EXECUTION_ID_FIELD",
    "ensure_execution_context",
    "execution_context",
    "execution_id_or_dash",
    "execution_id_suffix",
    "get_execution_id",
    "new_execution_id",
    "optional_execution_context",
)


def _normalize_execution_id(execution_id: str | None) -> str | None:
    """Strip whitespace and collapse empty execution identifiers to None."""
    if execution_id is None:
        return None
    stripped = execution_id.strip()
    return stripped or None


def _resolve_execution_id(execution_id: str | None) -> str | None:
    """Resolve an explicit identifier first, falling back to the active context."""
    return _normalize_execution_id(execution_id) or _current_execution_id.get()


def new_execution_id() -> str:
    """Return a fresh opaque 16-character lowercase hex execution identifier."""
    return uuid.uuid4().hex[:_EXECUTION_ID_HEX_LENGTH]


def get_execution_id() -> str | None:
    """Return the active execution identifier for the current context, or None."""
    return _current_execution_id.get()


def execution_id_or_dash(execution_id: str | None = None) -> str:
    """Return an explicit or active execution identifier, or '-' when unbound."""
    return _resolve_execution_id(execution_id) or _UNBOUND_PLACEHOLDER


def execution_id_suffix(execution_id: str | None = None) -> str:
    """Return ' execution_id=<id>' for an explicit or active identifier, else ''."""
    resolved = _resolve_execution_id(execution_id)
    if resolved is None:
        return ""
    return f" {EXECUTION_ID_FIELD}={resolved}"


@contextlib.contextmanager
def execution_context(execution_id: str | None = None) -> Iterator[str]:
    """Bind an explicit or freshly minted execution identifier for the block."""
    bound = _normalize_execution_id(execution_id) or new_execution_id()
    token = _current_execution_id.set(bound)
    try:
        yield bound
    finally:
        _current_execution_id.reset(token)


@contextlib.contextmanager
def ensure_execution_context(execution_id: str | None = None) -> Iterator[str]:
    """Reuse an active execution identifier unless overridden, or mint a new one."""
    bound = _resolve_execution_id(execution_id) or new_execution_id()
    token = _current_execution_id.set(bound)
    try:
        yield bound
    finally:
        _current_execution_id.reset(token)


@contextlib.contextmanager
def optional_execution_context(execution_id: str | None) -> Iterator[str | None]:
    """Bind a non-blank execution identifier, or act as a strict no-op when absent."""
    normalized = _normalize_execution_id(execution_id)
    if normalized is None:
        yield None
        return
    token = _current_execution_id.set(normalized)
    try:
        yield normalized
    finally:
        _current_execution_id.reset(token)
