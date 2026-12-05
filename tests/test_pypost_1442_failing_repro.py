"""Lifetime contract and failing repro tests for delete open tabs (PYPOST-1442).

Assertions:
- ``test_unreferenced_tabs_presenter_is_released`` (Red): unreferenced
  ``TabsPresenter`` and its ``QTabWidget`` must be released by GC (currently
  pinned by self-capturing Qt signal lambdas).
- ``test_closed_request_tab_is_deleted_on_collection_delete`` (Red): after
  ``close_tabs_for_request_ids`` and ``DeferredDelete`` drain, the removed
  ``RequestTab`` must be invalid (``not shiboken6.isValid``) and its weakref
  must be dead.
- ``test_dispose_qt_root_on_tabs_presenter_widget_does_not_raise`` (Red):
  ``dispose_qt_root(tabs_presenter.widget, qapp)`` must complete without
  ``RuntimeError`` from ``ResponseMaskController.eventFilter``.
- ``test_delete_open_tabs_integration_leaves_no_qt_roots`` (Red): running
  ``tests/test_delete_open_tabs_integration.py`` with the root-audit plugin
  must report 4 passes, normal exit, and 0 surviving ``QTabWidget``/``QWidget``
  top-level roots after any test's teardown.
- ``test_plus_tab_and_request_signals_still_work`` (Green guard): emitting
  ``new_tab_requested`` and ``request_editor.send_requested`` /
  ``save_requested`` must still route to ``TabsPresenter``.
"""

from __future__ import annotations

import gc
import os
import signal
import subprocess
import sys
import weakref
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import shiboken6
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

from pypost.models.models import Collection, RequestData
from pypost.models.settings import AppSettings
from pypost.ui.presenters.collections_presenter import CollectionsPresenter
from pypost.ui.presenters.tabs_presenter import RequestTab, TabsPresenter
from pypost.ui.widgets.new_tab_protocol_picker import TabProtocol
from tests.helpers.qt_widget_dispose import dispose_qt_root
from tests.test_delete_open_tabs_integration import (
    CollectionsFakeRequestManager,
    FakeMetrics,
    FakeStateManager,
    TabsFakeRequestManager,
)

pytestmark = pytest.mark.timeout(30)

_REPO_ROOT = Path(__file__).resolve().parents[1]
_INTEGRATION_TEST = "tests/test_delete_open_tabs_integration.py"
_AUDIT_PLUGIN = "tests.helpers.qt_root_audit_plugin"
_SUBPROCESS_TIMEOUT_S = 60.0


def _safe_dispose(widget: object, qapp: QApplication) -> None:
    """Best-effort Qt root cleanup that does not mask primary test failures."""
    if widget is None:
        return
    try:
        dispose_qt_root(widget, qapp)  # type: ignore[arg-type]
    except RuntimeError:
        pass


def _make_tabs_presenter(
    tab_requests: list[RequestData] | None = None,
) -> TabsPresenter:
    """Construct an offline TabsPresenter with fake managers."""
    tabs_rm = TabsFakeRequestManager(tab_requests or [])
    tabs_sm = FakeStateManager()
    return TabsPresenter(
        tabs_rm,
        tabs_sm,
        AppSettings(),
        metrics=MagicMock(),
        protocol_picker=lambda _parent: TabProtocol.HTTP,
    )


def _make_connected_presenters(
    collections: list[Collection],
    tab_requests: list[RequestData] | None = None,
) -> tuple[CollectionsPresenter, TabsPresenter]:
    """Construct wired CollectionsPresenter and TabsPresenter with fakes."""
    col_rm = CollectionsFakeRequestManager(collections)
    col_sm = FakeStateManager()
    col_metrics = FakeMetrics()
    collections_presenter = CollectionsPresenter(col_rm, col_sm, col_metrics, icons={})
    collections_presenter.load_collections()

    tabs_presenter = _make_tabs_presenter(tab_requests=tab_requests)
    collections_presenter.requests_deleted.connect(
        tabs_presenter.close_tabs_for_request_ids,
    )
    return collections_presenter, tabs_presenter


def _describe_returncode(returncode: int) -> str:
    if returncode >= 0:
        return f"exit code {returncode}"
    raw_signum = -returncode
    try:
        name = signal.Signals(raw_signum).name
    except ValueError:
        name = "unknown signal"
    return f"killed by signal {raw_signum} ({name})"


def test_unreferenced_tabs_presenter_is_released(qapp: QApplication) -> None:
    """Unreferenced TabsPresenter and its QTabWidget must be released after GC."""
    req = RequestData(id="r1", name="Get users", method="GET")
    tabs_presenter = _make_tabs_presenter(tab_requests=[req])
    tabs_presenter.add_new_tab(req, save_state=False)

    presenter_ref = weakref.ref(tabs_presenter)
    widget_ref = weakref.ref(tabs_presenter.widget)

    del tabs_presenter
    for _ in range(3):
        gc.collect()

    try:
        assert presenter_ref() is None, (
            "TabsPresenter remained alive after dropping all Python references"
        )
        assert widget_ref() is None, (
            "QTabWidget remained alive after dropping all Python references"
        )
    finally:
        _safe_dispose(widget_ref(), qapp)


def test_closed_request_tab_is_deleted_on_collection_delete(
    qapp: QApplication,
) -> None:
    """Removed RequestTab must be destroyed after close_tabs_for_request_ids."""
    req1 = RequestData(id="r1", name="Get users", method="GET")
    req2 = RequestData(id="r2", name="Other", method="GET")
    col = Collection(id="c1", name="My API", requests=[req1, req2])
    collections_presenter, tabs_presenter = _make_connected_presenters(
        [col],
        tab_requests=[req1, req2],
    )
    try:
        tabs_presenter.add_new_tab(req1, save_state=False)
        tabs_presenter.add_new_tab(req2, save_state=False)

        removed_tab = tabs_presenter.widget.widget(0)
        assert isinstance(removed_tab, RequestTab)
        tab_ref = weakref.ref(removed_tab)

        collections_presenter._tree_actions.handle_delete("r1", "request", "Get users")
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        qapp.processEvents()

        assert not shiboken6.isValid(removed_tab), (
            "Closed RequestTab C++ object remained valid after collection delete"
        )
        del removed_tab
        for _ in range(3):
            gc.collect()
        assert tab_ref() is None, (
            "Closed RequestTab Python wrapper remained alive after DeferredDelete"
        )
    finally:
        collections_presenter.teardown()
        tabs_presenter.teardown()
        _safe_dispose(collections_presenter._panel, qapp)
        _safe_dispose(tabs_presenter.widget, qapp)


def test_dispose_qt_root_on_tabs_presenter_widget_does_not_raise(
    qapp: QApplication,
) -> None:
    """dispose_qt_root on TabsPresenter.widget must not raise RuntimeError."""
    req = RequestData(id="r1", name="Get users", method="GET")
    tabs_presenter = _make_tabs_presenter(tab_requests=[req])
    tabs_presenter.add_new_tab(req, save_state=False)
    tabs_presenter.close_tabs_for_request_ids(["r1"])

    tabs_presenter.teardown()
    dispose_qt_root(tabs_presenter.widget, qapp)
    assert not shiboken6.isValid(tabs_presenter.widget)


@pytest.mark.timeout(90)
def test_delete_open_tabs_integration_leaves_no_qt_roots() -> None:
    """No QTabWidget/QWidget top-level root may survive any test's teardown."""
    env = {
        **os.environ,
        "QT_QPA_PLATFORM": "offscreen",
        "PYTHONPATH": str(_REPO_ROOT),
        "PYTHONFAULTHANDLER": "1",
        "QT_ROOT_AUDIT_PREFIXES": "QTabWidget,QWidget",
    }
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            _INTEGRATION_TEST,
            "-p",
            _AUDIT_PLUGIN,
            "-q",
            "--tb=line",
        ],
        cwd=_REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=_SUBPROCESS_TIMEOUT_S,
        check=False,
    )

    assert result.returncode >= 0, (
        f"Child pytest crashed ({_describe_returncode(result.returncode)}).\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert "4 passed" in result.stdout, (
        f"Expected 4 passed tests in {_INTEGRATION_TEST}, got "
        f"{_describe_returncode(result.returncode)}.\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert result.returncode == 0, (
        f"Child pytest failed ({_describe_returncode(result.returncode)}).\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )


def test_plus_tab_and_request_signals_still_work(
    qapp: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Plus-tab and RequestEditor signals must still route to TabsPresenter."""
    send_calls: list[tuple[RequestTab, RequestData]] = []
    save_calls: list[tuple[RequestTab, RequestData]] = []

    def _spy_send(
        _self: TabsPresenter,
        sender_tab: RequestTab,
        request_data: RequestData,
    ) -> None:
        send_calls.append((sender_tab, request_data))

    def _spy_save(
        _self: TabsPresenter,
        source_tab: RequestTab,
        request_data: RequestData,
    ) -> None:
        save_calls.append((source_tab, request_data))

    monkeypatch.setattr(TabsPresenter, "_handle_send_request", _spy_send)
    monkeypatch.setattr(TabsPresenter, "_handle_save_request", _spy_save)

    tabs_presenter = _make_tabs_presenter()
    try:
        tabs_presenter._header.new_tab_requested.emit()
        qapp.processEvents()

        tab = tabs_presenter.widget.widget(0)
        assert isinstance(tab, RequestTab)

        req = RequestData(id="r1", name="Probe", method="GET")
        tab.request_editor.send_requested.emit(req)
        tab.request_editor.save_requested.emit(req)
        qapp.processEvents()

        assert send_calls == [(tab, req)]
        assert save_calls == [(tab, req)]
    finally:
        tabs_presenter.teardown()
        _safe_dispose(tabs_presenter.widget, qapp)
