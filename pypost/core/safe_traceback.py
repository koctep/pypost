"""Render bounded Python traceback locations without inspecting exception payloads."""

from collections import deque


def _locations(exc: BaseException) -> str:
    frames: deque[str] = deque(maxlen=20)
    tb = exc.__traceback__
    while tb is not None:
        frame = tb.tb_frame
        module = frame.f_globals.get("__name__")
        if type(module) is not str:
            module = "<unknown>"
        frames.append(f"{module}:{tb.tb_lineno} in {frame.f_code.co_name}")
        tb = tb.tb_next
    locations = " -> ".join(frames) or "<no frames>"
    return f"{type(exc).__name__} at {locations}"


def safe_traceback(exc: BaseException) -> str:
    """Show only locations for the failure and at most two visible causes."""
    seen: set[int] = set()
    parts: list[str] = []
    current: BaseException | None = exc
    while current is not None and len(parts) < 3 and id(current) not in seen:
        seen.add(id(current))
        parts.append(_locations(current))
        cause = current.__cause__
        if cause is None and not current.__suppress_context__:
            cause = current.__context__
        current = cause
    return " ".join(" caused by ".join(parts).splitlines())
