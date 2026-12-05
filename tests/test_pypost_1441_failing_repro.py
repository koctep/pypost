"""Lifetime contract and failing repro tests for LibraryManagerDialog (PYPOST-1441).

Assertions:
- ``test_unreferenced_manager_dialog_is_released`` (Red): unreferenced dialog and
  presenter must be released by GC (currently pinned by ``manifest_loaded`` lambda).
- ``test_disposed_manager_dialog_releases_presenter`` (Red): ``dispose_qt_root``
  tears down the presenter and releases both weakrefs.
- ``test_manifest_loaded_updates_collections_panel`` (Green guard): emitting
  ``manifest_loaded`` populates ``collections_panel``.
- ``test_library_manager_ui_file_leaves_no_dialog_roots`` (Red): running
  ``tests/test_ui_library_manager.py`` with the root-audit plugin must leave no
  surviving ``Library*`` top-level widgets after any test's teardown.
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
from PySide6.QtWidgets import QApplication

from pypost.core.git_service import GitLibraryService
from pypost.models.library_manifest import LibraryManifest
from pypost.ui.dialogs.library_dialogs import LibraryManagerDialog
from pypost.ui.presenters.library_presenter import LibraryPresenter
from tests.helpers.qt_widget_dispose import dispose_qt_root

pytestmark = pytest.mark.timeout(30)

_REPO_ROOT = Path(__file__).resolve().parents[1]
_LIBRARY_MANAGER_UI = "tests/test_ui_library_manager.py"
_AUDIT_PLUGIN = "tests.helpers.qt_root_audit_plugin"
_SUBPROCESS_TIMEOUT_S = 60.0


def _make_manager_dialog(tmp_path: Path) -> tuple[LibraryManagerDialog, LibraryPresenter]:
    """Construct an offline, Git-free LibraryManagerDialog and its presenter."""
    service = MagicMock(spec=GitLibraryService)
    service.base_dir = tmp_path
    presenter = LibraryPresenter(service=service)
    dialog = LibraryManagerDialog(presenter=presenter)
    return dialog, presenter


def _describe_returncode(returncode: int) -> str:
    if returncode >= 0:
        return f"exit code {returncode}"
    raw_signum = -returncode
    try:
        name = signal.Signals(raw_signum).name
    except ValueError:
        name = "unknown signal"
    return f"killed by signal {raw_signum} ({name})"


def test_unreferenced_manager_dialog_is_released(
    qapp: QApplication,
    tmp_path: Path,
) -> None:
    """Unreferenced dialog and presenter must be released after GC."""
    dialog, presenter = _make_manager_dialog(tmp_path)
    dialog_ref = weakref.ref(dialog)
    presenter_ref = weakref.ref(presenter)

    del dialog
    del presenter
    for _ in range(3):
        gc.collect()

    try:
        assert dialog_ref() is None, (
            "LibraryManagerDialog remained alive after dropping all Python references"
        )
        assert presenter_ref() is None, (
            "LibraryPresenter remained alive after dropping all Python references"
        )
    finally:
        leaked_dialog = dialog_ref()
        if leaked_dialog is not None:
            dispose_qt_root(leaked_dialog, qapp)


def test_disposed_manager_dialog_releases_presenter(
    qapp: QApplication,
    tmp_path: Path,
) -> None:
    """dispose_qt_root must tear down the presenter and release both weakrefs."""
    dialog, presenter = _make_manager_dialog(tmp_path)
    dialog_ref = weakref.ref(dialog)
    presenter_ref = weakref.ref(presenter)

    teardown_calls: list[int] = []
    orig_teardown = LibraryPresenter.teardown

    def _tracked_teardown(
        self_presenter: LibraryPresenter, *args: object, **kwargs: object
    ) -> None:
        teardown_calls.append(1)
        orig_teardown(self_presenter, *args, **kwargs)  # type: ignore[arg-type]

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(LibraryPresenter, "teardown", _tracked_teardown)
        dispose_qt_root(dialog, qapp)
    assert len(teardown_calls) >= 1, "presenter.teardown() was not called on dispose"
    assert not shiboken6.isValid(dialog), "C++ dialog object remained valid after dispose"

    del dialog
    del presenter
    for _ in range(3):
        gc.collect()

    assert dialog_ref() is None, (
        "LibraryManagerDialog wrapper remained alive after dispose_qt_root"
    )
    assert presenter_ref() is None, (
        "LibraryPresenter remained alive after dispose_qt_root"
    )


def test_manifest_loaded_updates_collections_panel(
    qapp: QApplication,
    tmp_path: Path,
) -> None:
    """Emitting manifest_loaded must populate the collections panel."""
    dialog, presenter = _make_manager_dialog(tmp_path)
    try:
        manifest = LibraryManifest(
            schema_version="1.0.0",
            id="payments-library",
            name="Payments Team Library",
            version="2.1.0",
            description="Shared payment processing and checkout collections.",
            collections=[
                "collections/checkout.json",
                "collections/billing.json",
            ],
        )
        presenter.manifest_loaded.emit(manifest)
        qapp.processEvents()

        items = [
            dialog.collections_panel.collections_list.item(idx).text()
            for idx in range(dialog.collections_panel.collections_list.count())
        ]
        assert items == [
            "collections/checkout.json",
            "collections/billing.json",
        ]
    finally:
        dispose_qt_root(dialog, qapp)


@pytest.mark.timeout(90)
def test_library_manager_ui_file_leaves_no_dialog_roots() -> None:
    """No Library* top-level widget may survive any test's teardown."""
    env = {
        **os.environ,
        "QT_QPA_PLATFORM": "offscreen",
        "PYTHONPATH": str(_REPO_ROOT),
        "PYTHONFAULTHANDLER": "1",
    }
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            _LIBRARY_MANAGER_UI,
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
    assert "14 passed" in result.stdout, (
        f"Expected 14 passed tests in {_LIBRARY_MANAGER_UI}, got "
        f"{_describe_returncode(result.returncode)}.\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert result.returncode == 0, (
        f"Child pytest failed ({_describe_returncode(result.returncode)}).\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
