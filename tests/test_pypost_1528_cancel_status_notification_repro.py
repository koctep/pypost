"""Failing repro tests for cancel status notification in LibraryManagerDialog (PYPOST-1528).

Assertions (Red before fix, Green after):
- ``test_operation_cancelled_displays_transient_status_in_detail_panel``: emitting
  ``operation_cancelled`` displays a non-blocking cancellation message in
  ``detail_panel.progress_label`` and starts a single-shot auto-clear timer.
- ``test_cancel_status_auto_clears_after_timer_or_new_operation``: the transient
  cancellation status clears automatically when the timer expires and is
  superseded when a new operation starts.
- ``test_cancel_during_dialog_close_stops_timer_and_skips_ui_update``: closing
  the dialog stops the timer, marks ``_torn_down``, and ignores subsequent
  ``operation_cancelled`` signals without raising or showing modals.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from pypost.core.git_service import GitLibraryService
from pypost.ui.dialogs.library_dialogs import LibraryManagerDialog
from pypost.ui.presenters.library_presenter import LibraryPresenter
from tests.helpers.qt_wait import wait_until
from tests.helpers.qt_widget_dispose import dispose_qt_root

pytestmark = pytest.mark.timeout(30)


@pytest.fixture
def qt_roots(qapp: QApplication) -> Iterator[list[QWidget]]:
    """Collect dialogs created by a test and dispose them (newest first) on teardown."""
    roots: list[QWidget] = []
    try:
        yield roots
    finally:
        while roots:
            dispose_qt_root(roots.pop(), qapp)


def _make_manager_dialog(
    tmp_path: Path,
    qt_roots: list[QWidget],
) -> tuple[LibraryManagerDialog, LibraryPresenter]:
    """Construct an offline, Git-free LibraryManagerDialog and register it for cleanup."""
    service = MagicMock(spec=GitLibraryService)
    service.base_dir = tmp_path
    presenter = LibraryPresenter(service=service)
    dialog = LibraryManagerDialog(presenter=presenter)
    qt_roots.append(dialog)
    return dialog, presenter


def _capture_message_boxes(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, tuple[object, ...]]]:
    """Patch QMessageBox modal helpers to record any unexpected popups."""
    calls: list[tuple[str, tuple[object, ...]]] = []
    for method_name in ("information", "warning", "critical", "question"):
        monkeypatch.setattr(
            QMessageBox,
            method_name,
            lambda *args, _name=method_name, **kwargs: calls.append((_name, args))
            or QMessageBox.StandardButton.Ok,
        )
    return calls


@pytest.mark.timeout(10)
def test_operation_cancelled_displays_transient_status_in_detail_panel(
    qapp: QApplication,
    qt_roots: list[QWidget],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Emitting operation_cancelled must show a transient status in detail_panel."""
    modal_calls = _capture_message_boxes(monkeypatch)
    dialog, presenter = _make_manager_dialog(tmp_path, qt_roots)

    presenter.operation_cancelled.emit("pull")
    qapp.processEvents()

    status_text = dialog.detail_panel.progress_label.text()
    assert status_text != "", "Expected cancellation status in detail_panel.progress_label"
    assert "cancel" in status_text.lower()
    assert "pull" in status_text.lower()
    assert modal_calls == [], f"Unexpected modal dialog(s) shown on cancel: {modal_calls}"
    assert dialog._cancel_status_timer.isSingleShot() is True
    assert dialog._cancel_status_timer.isActive() is True


@pytest.mark.timeout(10)
def test_cancel_status_auto_clears_after_timer_or_new_operation(
    qapp: QApplication,
    qt_roots: list[QWidget],
    tmp_path: Path,
) -> None:
    """Cancel status must auto-clear on timer expiry and be superseded by new operations."""
    dialog, presenter = _make_manager_dialog(tmp_path, qt_roots)

    presenter.operation_cancelled.emit("refresh")
    qapp.processEvents()
    assert "refresh" in dialog.detail_panel.progress_label.text().lower()
    assert dialog._cancel_status_timer.isActive() is True

    dialog._cancel_status_timer.setInterval(20)
    dialog._cancel_status_timer.start()
    wait_until(
        lambda: dialog.detail_panel.progress_label.text() == "",
        timeout=1.0,
        interval=0.01,
        message="cancel status label did not auto-clear after timer expiry",
    )

    presenter.operation_cancelled.emit("refresh")
    qapp.processEvents()
    assert dialog._cancel_status_timer.isActive() is True

    presenter.select_library("lib1", refresh=False)
    presenter.operation_state_changed.emit("lib1", "pull", True)
    qapp.processEvents()
    assert dialog._cancel_status_timer.isActive() is False
    assert dialog.detail_panel.progress_label.text() == "Pull in progress..."


@pytest.mark.timeout(10)
def test_cancel_during_dialog_close_stops_timer_and_skips_ui_update(
    qapp: QApplication,
    qt_roots: list[QWidget],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Closing the dialog must stop the cancel timer and ignore post-teardown signals."""
    modal_calls = _capture_message_boxes(monkeypatch)
    dialog, presenter = _make_manager_dialog(tmp_path, qt_roots)

    presenter.operation_cancelled.emit("pull")
    qapp.processEvents()
    assert dialog._cancel_status_timer.isActive() is True

    dialog.close()
    qapp.processEvents()

    assert dialog._torn_down is True
    assert dialog._cancel_status_timer.isActive() is False

    text_at_close = dialog.detail_panel.progress_label.text()
    presenter.operation_cancelled.emit("clone")
    qapp.processEvents()

    assert modal_calls == []
    assert dialog.detail_panel.progress_label.text() == text_at_close
