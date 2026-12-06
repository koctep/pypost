"""Step 3 failing repro tests for PYPOST-1521 thread join protocols."""

from __future__ import annotations

import threading
import typing
from typing import Any

import pytest

from pypost.core import cancellation
from pypost.core.cancellation import adaptive_thread_join
from pypost.ui.dialogs.import_collection_variables_dialog import (
    ImportCollectionVariablesDialog,
)

pytestmark = pytest.mark.timeout(60)


class _QtStyleWorkerDouble:
    """Minimal Qt-style worker double implementing isRunning and wait."""

    def isRunning(self) -> bool:
        return False

    def wait(self, msecs: int, /) -> bool:
        return True


class _PartialAliveOnly:
    """Non-conforming object implementing only is_alive without join."""

    def is_alive(self) -> bool:
        return False


def test_protocol_exports_in_cancellation() -> None:
    """SupportsJoin, SupportsWait, and SupportsWaitOrJoin are exported."""
    for symbol in ("SupportsJoin", "SupportsWait", "SupportsWaitOrJoin"):
        assert hasattr(cancellation, symbol), f"{symbol} missing from pypost.core.cancellation"
        assert symbol in cancellation.__all__, f"{symbol} missing from __all__"


def test_runtime_checkable_conformance() -> None:
    """Protocols are @runtime_checkable for Thread, Qt doubles, and non-conforming objects."""
    from pypost.core.cancellation import SupportsJoin, SupportsWait

    thread = threading.Thread()
    qt_worker = _QtStyleWorkerDouble()
    non_conforming = object()
    partial = _PartialAliveOnly()

    assert isinstance(thread, SupportsJoin)
    assert not isinstance(thread, SupportsWait)

    assert isinstance(qt_worker, SupportsWait)
    assert not isinstance(qt_worker, SupportsJoin)

    assert not isinstance(non_conforming, SupportsJoin)
    assert not isinstance(non_conforming, SupportsWait)
    assert not isinstance(partial, SupportsJoin)
    assert not isinstance(partial, SupportsWait)


def test_adaptive_thread_join_type_hints() -> None:
    """adaptive_thread_join thread parameter resolves to SupportsWaitOrJoin | None."""
    hints = typing.get_type_hints(adaptive_thread_join)
    assert hints["thread"] is not Any
    assert hints["thread"] != Any | None

    from pypost.core.cancellation import SupportsWaitOrJoin

    assert hints["thread"] == SupportsWaitOrJoin | None


def test_dialog_cancel_and_join_worker_type_hints() -> None:
    """_cancel_and_join_worker worker parameter resolves to SupportsWaitOrJoin | None."""
    hints = typing.get_type_hints(ImportCollectionVariablesDialog._cancel_and_join_worker)
    assert hints["worker"] is not Any
    assert hints["worker"] != Any | None

    from pypost.core.cancellation import SupportsWaitOrJoin

    assert hints["worker"] == SupportsWaitOrJoin | None
