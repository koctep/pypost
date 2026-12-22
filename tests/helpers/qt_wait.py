"""Bounded Qt event-loop polling helpers for tests.

Re-exports the production agent wait helper so tests do not maintain a second
poll loop (PYPOST-837 / PYPOST-840). Prefer importing from ``pypost.agent`` in
new agent-facing tests.
"""

from __future__ import annotations

import socket

from PySide6.QtCore import Qt, QTimer

from pypost.agent.ui_wait import wait_until

__all__ = ["wait_for_port", "wait_past_timer", "wait_until"]


def wait_past_timer(window_ms: int) -> None:
    """Observe the full window for a forbidden late update before asserting."""
    sentinel = QTimer()
    sentinel.setSingleShot(True)
    sentinel.setTimerType(Qt.TimerType.PreciseTimer)
    sentinel.start(window_ms)
    try:
        wait_until(
            lambda: not sentinel.isActive(),
            timeout=window_ms / 1000 + 1,
            interval=0.005,
            condition_name="late update observation window",
        )
    finally:
        sentinel.stop()


def wait_for_port(host: str, port: int, timeout: float = 10.0) -> None:
    """Wait for a loopback listener without blocking event-driven startup."""
    def listening() -> bool:
        try:
            with socket.create_connection((host, port), timeout=0.2):
                return True
        except OSError:
            return False

    wait_until(listening, timeout=timeout, condition_name=f"listener {host}:{port}")
