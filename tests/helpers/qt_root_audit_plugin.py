"""Pytest plugin that audits surviving ``Library*`` top-level Qt widgets after teardown.

Used by ``tests/test_pypost_1441_failing_repro.py`` to verify that every test in
``tests/test_ui_library_manager.py`` disposes its created ``Library*`` dialogs
during fixture teardown instead of leaving live top-level roots behind.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator

import pytest
import shiboken6
from PySide6.QtWidgets import QApplication


class _QtRootAuditState:
    def __init__(self) -> None:
        self.surviving_roots: list[tuple[str, list[str]]] = []


_AUDIT_KEY = pytest.StashKey[_QtRootAuditState]()


def pytest_configure(config: pytest.Config) -> None:
    """Initialize per-session audit state."""
    config.stash[_AUDIT_KEY] = _QtRootAuditState()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_teardown(
    item: pytest.Item,
    nextitem: pytest.Item | None,
) -> Iterator[None]:
    """Record any ``Library*`` top-level widgets still valid after fixture teardown."""
    del nextitem
    yield
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        return
    surviving = [
        type(widget).__name__
        for widget in app.topLevelWidgets()
        if shiboken6.isValid(widget) and type(widget).__name__.startswith("Library")
    ]
    if surviving:
        state = item.config.stash.get(_AUDIT_KEY, None)
        if state is not None:
            state.surviving_roots.append((item.nodeid, surviving))


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Fail the child session and report offending tests/widgets if any survived."""
    del exitstatus
    state = session.config.stash.get(_AUDIT_KEY, None)
    if state is None or not state.surviving_roots:
        return
    sys.stderr.write("SURVIVING_QT_ROOTS detected after fixture teardown:\n")
    for nodeid, widget_classes in state.surviving_roots:
        sys.stderr.write(f"  - {nodeid}: {', '.join(widget_classes)}\n")
    session.exitstatus = pytest.ExitCode.TESTS_FAILED
