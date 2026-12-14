"""Per-instance operation gate for ``MCPServerRegistry`` (PYPOST-1647).

The registry lock (L2) guards only registry state. Lifecycle operations on one MCP instance
(start, stop, reconfigure, remove, reconfiguration commit / rollback) are serialized by this
gate instead, so their blocking calls and signal emits run with L2 released and operations on
different instances never wait for each other.

- ``operation(id)`` waits while another thread owns ``id``. The owning thread re-enters at
  once (a slot on the operation's own emit may call back into the registry, FR-R2a).
- ``run_or_defer(id, effect)`` never waits: while another thread owns ``id`` the effect is
  queued (FR-R5). The thread that finishes the outermost operation applies the queued
  effects in arrival order, on every exit path, before it drops ownership.

Lock order: gate, then L2. The owner table is guarded by L2 itself, through a
``threading.Condition`` on it.
"""

from __future__ import annotations

import logging
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Callable, Iterator

# Gate events belong to the registry's operations, so they stay on the registry logger.
logger = logging.getLogger("pypost.core.mcp_server_registry")

Effect = Callable[[], None]


@dataclass
class _Owner:
    """The owning thread, its re-entry depth, and the effects deferred until it leaves."""

    thread: int
    depth: int = 1
    deferred: list[Effect] = field(default_factory=list)


class InstanceOperationGate:
    """Owner table ``instance id -> (thread, depth, deferred effects)`` guarded by ``lock``."""

    def __init__(self, lock: threading.RLock) -> None:
        self._lock = lock
        self._condition = threading.Condition(lock)
        self._owners: dict[str, _Owner] = {}

    @contextmanager
    def operation(self, instance_id: str) -> Iterator[None]:
        """Own ``instance_id`` for the ``with`` body; re-entrant on the owning thread.

        The caller must not hold the lock: ``Condition.wait`` would fully release a
        re-entrant hold and expose the caller's half-updated state.
        """
        held = self._lock._is_owned()  # type: ignore[attr-defined]
        assert not held, "gate entered with the registry lock held"
        with self._condition:
            while not self._try_claim(instance_id):
                self._condition.wait()
        try:
            yield
        finally:
            self._release(instance_id)

    def run_or_defer(self, instance_id: str | None, effect: Effect) -> None:
        """Run ``effect`` as an operation now, or queue it while another thread owns the id.

        An unknown instance (``None``) runs at once: the effect filters it.
        """
        if instance_id is None:
            effect()
            return
        with self._lock:
            claimed = self._try_claim(instance_id)
            if not claimed:
                deferred = self._owners[instance_id].deferred
                deferred.append(effect)
                queued = len(deferred)
        if not claimed:
            # Logged with the lock released: a handler's I/O must not stall L2.
            logger.debug(
                "mcp_registry_worker_event_deferred instance_id=%s queued=%d",
                instance_id,
                queued,
            )
            return
        try:
            effect()
        finally:
            self._release(instance_id)

    def owned_by_current_thread(self) -> frozenset[str]:
        """Instance ids the calling thread owns (an operation of its own is in progress)."""
        me = threading.get_ident()
        with self._lock:
            return frozenset(key for key, owner in self._owners.items() if owner.thread == me)

    def _try_claim(self, instance_id: str) -> bool:
        """Claim or re-enter ``instance_id``; ``False`` if another thread owns it."""
        me = threading.get_ident()
        owner = self._owners.get(instance_id)
        if owner is None:
            self._owners[instance_id] = _Owner(me)
            return True
        if owner.thread != me:
            return False
        owner.depth += 1
        return True

    def _release(self, instance_id: str) -> None:
        """Leave one level; the outermost exit drains deferred effects, then drops ownership.

        The drain keeps depth 1, so a nested operation started by an effect's slot goes
        1 -> 2 -> 1 and neither drains nor drops the owner.

        An ``Exception`` from an effect is logged and contained (``_apply``). A
        ``BaseException`` (for example ``KeyboardInterrupt``) abandons the drain: ownership
        is dropped and waiters are woken, as an RLock ``with`` releases on any exception, and
        the exception propagates on this thread. The rest of that batch and any effect
        deferred after it are dropped with the owner entry.
        """
        while True:
            with self._lock:
                batch = self._take_batch_or_leave(instance_id)
            if batch is None:
                return
            logger.debug(
                "mcp_registry_deferred_worker_events_applied instance_id=%s count=%d",
                instance_id,
                len(batch),
            )
            try:
                self._apply(instance_id, batch)
            except BaseException:
                self._abandon(instance_id)
                raise

    def _abandon(self, instance_id: str) -> None:
        """Drop ownership after an escaping ``BaseException`` and wake every waiter."""
        with self._lock:
            self._owners.pop(instance_id, None)
            self._condition.notify_all()

    def _take_batch_or_leave(self, instance_id: str) -> list[Effect] | None:
        """Under the lock: the next deferred batch, or ``None`` once this level is left."""
        owner = self._owners[instance_id]
        if owner.depth > 1:
            owner.depth -= 1
            return None
        batch, owner.deferred = owner.deferred, []
        if batch:
            return batch
        del self._owners[instance_id]
        self._condition.notify_all()
        return None

    @staticmethod
    def _apply(instance_id: str, batch: list[Effect]) -> None:
        """Run a drained batch with the lock released; one effect's error spares the rest."""
        for effect in batch:
            try:
                effect()
            except Exception:
                logger.exception(
                    "mcp_registry_deferred_worker_event_error instance_id=%s", instance_id
                )
