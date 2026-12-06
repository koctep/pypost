"""Centralized tracking and bounded reaping for timed-out background workers (PYPOST-1523)."""

from __future__ import annotations

import atexit
from dataclasses import dataclass
import logging
import threading
import time

from pypost.core.cancellation import (
    SupportsWaitOrJoin,
    _is_thread_alive,
    _resolve_thread_name,
    _slice_join,
    adaptive_thread_join,
)

logger = logging.getLogger(__name__)


@dataclass
class _ZombieWorkerEntry:
    """Internal mutable tracking record for a timed-out worker."""

    worker_id: int
    thread: SupportsWaitOrJoin
    name: str
    registered_at: float
    last_warned_at: float
    reaping: bool = False


@dataclass(frozen=True)
class ZombieWorkerSnapshot:
    """Read-only diagnostic snapshot of a tracked zombie worker."""

    worker_id: int
    name: str
    registered_at: float
    elapsed_seconds: float
    alive: bool


@dataclass(frozen=True)
class ZombieShutdownReport:
    """Summary returned by ``ZombieThreadRegistry.shutdown``."""

    reaped_count: int
    remaining_count: int
    remaining_names: tuple[str, ...]
    elapsed_seconds: float


class ZombieThreadRegistry:
    """Thread-safe registry that tracks, warns on, and reaps timed-out workers."""

    def __init__(
        self,
        reap_interval: float = 5.0,
        warning_interval: float = 30.0,
    ) -> None:
        if reap_interval <= 0:
            raise ValueError("reap_interval must be positive")
        if warning_interval <= 0:
            raise ValueError("warning_interval must be positive")
        self._reap_interval = float(reap_interval)
        self._warning_interval = float(warning_interval)
        self._lock = threading.Lock()
        self._entries: dict[int, _ZombieWorkerEntry] = {}
        self._timer: threading.Timer | None = None
        self._shutting_down = False

    @property
    def count(self) -> int:
        """Return the number of currently tracked zombie workers."""
        with self._lock:
            return len(self._entries)

    def register(
        self,
        thread: SupportsWaitOrJoin | None,
        name: str | None = None,
    ) -> bool:
        """Register a timed-out worker idempotently.

        Returns True if the worker was newly registered, False if it was None,
        already finished, already tracked, or the registry is shutting down.
        """
        if thread is None or not _is_thread_alive(thread):
            return False

        worker_id = id(thread)
        resolved_name = _resolve_thread_name(thread, name)
        now = time.monotonic()

        with self._lock:
            if self._shutting_down or worker_id in self._entries:
                return False
            self._entries[worker_id] = _ZombieWorkerEntry(
                worker_id=worker_id,
                thread=thread,
                name=resolved_name,
                registered_at=now,
                last_warned_at=now,
            )
            self._schedule_timer_locked()
            return True

    def snapshot(self) -> list[ZombieWorkerSnapshot]:
        """Return a point-in-time diagnostic snapshot of all tracked workers."""
        with self._lock:
            entries = list(self._entries.values())

        now = time.monotonic()
        return [
            ZombieWorkerSnapshot(
                worker_id=entry.worker_id,
                name=entry.name,
                registered_at=entry.registered_at,
                elapsed_seconds=max(0.0, now - entry.registered_at),
                alive=_is_thread_alive(entry.thread),
            )
            for entry in entries
        ]

    def reap_once(self) -> int:
        """Sweep tracked workers, reaping finished ones and warning on lingering ones."""
        with self._lock:
            entries = list(self._entries.values())

        if not entries:
            return 0

        finished_entries: list[_ZombieWorkerEntry] = []
        warning_candidates: list[tuple[_ZombieWorkerEntry, float]] = []

        for entry in entries:
            if not _is_thread_alive(entry.thread):
                _join_finished_entry(entry, context="final")
                finished_entries.append(entry)
            else:
                now = time.monotonic()
                if now - entry.last_warned_at >= self._warning_interval:
                    warning_candidates.append((entry, now))

        reaped_entries: list[_ZombieWorkerEntry] = []
        warned_entries: list[tuple[_ZombieWorkerEntry, float]] = []

        with self._lock:
            for entry in finished_entries:
                active = self._entries.get(entry.worker_id)
                if active is not None and not active.reaping:
                    active.reaping = True
                    reaped_entries.append(active)

            for entry, warn_time in warning_candidates:
                active = self._entries.get(entry.worker_id)
                if (
                    active is not None
                    and not active.reaping
                    and warn_time - active.last_warned_at >= self._warning_interval
                ):
                    active.last_warned_at = warn_time
                    warned_entries.append((active, warn_time))

        for entry in reaped_entries:
            elapsed = max(0.0, time.monotonic() - entry.registered_at)
            logger.info(
                "Reaped finished zombie worker: worker=%s elapsed=%.3fs",
                entry.name,
                elapsed,
            )

        if reaped_entries:
            with self._lock:
                for entry in reaped_entries:
                    self._entries.pop(entry.worker_id, None)

        for entry, warn_time in warned_entries:
            elapsed = max(0.0, warn_time - entry.registered_at)
            logger.warning(
                "Zombie worker still alive: worker=%s elapsed=%.3fs",
                entry.name,
                elapsed,
            )

        return len(reaped_entries)

    def shutdown(self, timeout: float = 2.0) -> ZombieShutdownReport:
        """Stop periodic reaping and perform a bounded final join pass over remaining workers."""
        start_time = time.monotonic()
        deadline = start_time + max(0.0, timeout)

        with self._lock:
            self._shutting_down = True
            timer = self._timer
            self._timer = None
            entries = list(self._entries.values())

        if timer is not None:
            timer.cancel()

        if not entries:
            return ZombieShutdownReport(
                reaped_count=0,
                remaining_count=0,
                remaining_names=(),
                elapsed_seconds=max(0.0, time.monotonic() - start_time),
            )

        reaped_entries: list[_ZombieWorkerEntry] = []
        alive_entries: list[_ZombieWorkerEntry] = []

        for entry in entries:
            if not _is_thread_alive(entry.thread):
                _join_finished_entry(entry, context="shutdown")
                reaped_entries.append(entry)
            else:
                alive_entries.append(entry)

        still_alive: list[_ZombieWorkerEntry] = []
        total_alive = len(alive_entries)
        for index, entry in enumerate(alive_entries):
            remaining_budget = max(0.0, deadline - time.monotonic())
            remaining_workers = total_alive - index
            if remaining_budget > 0 and remaining_workers > 0:
                per_worker_budget = remaining_budget / remaining_workers
                joined = adaptive_thread_join(
                    entry.thread,
                    timeout=per_worker_budget,
                    thread_name=entry.name,
                    track_on_timeout=False,
                )
            else:
                joined = not _is_thread_alive(entry.thread)

            if joined or not _is_thread_alive(entry.thread):
                reaped_entries.append(entry)
            else:
                still_alive.append(entry)

        with self._lock:
            for entry in reaped_entries:
                self._entries.pop(entry.worker_id, None)

        remaining_names = tuple(entry.name for entry in still_alive)
        elapsed_seconds = max(0.0, time.monotonic() - start_time)

        if reaped_entries:
            logger.info(
                "ZombieThreadRegistry shutdown reaped %d worker(s) in %.3fs",
                len(reaped_entries),
                elapsed_seconds,
            )

        if still_alive:
            logger.warning(
                "ZombieThreadRegistry shutdown completed with %d lingering worker(s): %s",
                len(still_alive),
                ", ".join(remaining_names),
            )

        return ZombieShutdownReport(
            reaped_count=len(reaped_entries),
            remaining_count=len(still_alive),
            remaining_names=remaining_names,
            elapsed_seconds=elapsed_seconds,
        )

    def clear(self) -> None:
        """Cancel any active reaper timer, clear tracked entries, and reset shutdown state."""
        with self._lock:
            timer = self._timer
            self._timer = None
            self._entries.clear()
            self._shutting_down = False

        if timer is not None:
            timer.cancel()

    def _schedule_timer_locked(self) -> None:
        if self._shutting_down or not self._entries or self._timer is not None:
            return
        timer = threading.Timer(self._reap_interval, self._on_timer)
        timer.daemon = True
        timer.name = "pypost-zombie-reaper"
        self._timer = timer
        timer.start()

    def _on_timer(self) -> None:
        with self._lock:
            self._timer = None
            if self._shutting_down:
                return

        self.reap_once()

        with self._lock:
            if not self._shutting_down and self._entries and self._timer is None:
                self._schedule_timer_locked()


def _join_finished_entry(entry: _ZombieWorkerEntry, context: str) -> None:
    """Best-effort zero-timeout join for an already-finished worker."""
    try:
        _slice_join(entry.thread, 0.0)
    except Exception:
        logger.debug(
            "Ignoring error during %s join of finished zombie worker: worker=%s",
            context,
            entry.name,
            exc_info=True,
        )


_registry_lock = threading.Lock()
_registry: ZombieThreadRegistry | None = None
_atexit_registered = False


def _shutdown_singleton_registry() -> None:
    if _registry is not None:
        try:
            _registry.shutdown(timeout=2.0)
        except Exception:
            logger.debug("Ignoring error during atexit zombie registry shutdown", exc_info=True)


def get_zombie_thread_registry() -> ZombieThreadRegistry:
    """Return the process-wide ZombieThreadRegistry singleton."""
    global _registry, _atexit_registered
    with _registry_lock:
        if _registry is None:
            _registry = ZombieThreadRegistry()
        if not _atexit_registered:
            atexit.register(_shutdown_singleton_registry)
            _atexit_registered = True
        return _registry


__all__ = [
    "ZombieShutdownReport",
    "ZombieThreadRegistry",
    "ZombieWorkerSnapshot",
    "get_zombie_thread_registry",
]
