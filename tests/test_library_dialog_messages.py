"""Characterize all 24 library message sites before moving their presentation."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox

from pypost.models.library_manager import LibrarySourceType
from pypost.ui.dialogs import library_dialogs as dialogs

pytestmark = pytest.mark.timeout(10)
Button = QMessageBox.StandardButton


@pytest.fixture
def boxes(monkeypatch, qapp):
    captured = SimpleNamespace(events=[], reply=Button.No)

    def capture(kind):
        def show(parent, title, text, buttons=Button.Ok, defaultButton=Button.NoButton):
            captured.events.append((kind, parent, title, text, buttons, defaultButton))
            return captured.reply if kind == "question" else Button.Ok

        return show

    for kind in ("warning", "information", "critical", "question"):
        monkeypatch.setattr(QMessageBox, kind, capture(kind))
    return captured


@pytest.fixture
def manager(boxes):
    presenter = Mock(selected_library_id="demo", cached_status=None)
    presenter.get_local_path.return_value = "/repo/demo"
    dialog = dialogs.LibraryManagerDialog(presenter)
    yield dialog
    dialog.deleteLater()


def check_notice(boxes, parent, kind, title, text):
    assert boxes.events == [(kind, parent, title, text, Button.Ok, Button.NoButton)]


@pytest.mark.parametrize("method, text", [
    ("_on_commit_only", "Please enter a commit message."),
    ("_on_commit_and_push", "Please enter a commit message."),
    ("_on_clone", "Repository URL is required."),
])
def test_validation(boxes, method, text):
    dialog = (
        dialogs.LibraryCloneDialog() if method == "_on_clone"
        else dialogs.LibraryCommitPushDialog("demo", [])
    )
    getattr(dialog, method)()
    check_notice(boxes, dialog, "warning", "Validation Error", text)
    dialog.deleteLater()


@pytest.mark.parametrize("operation, title, text", [
    ("pull", "Pull Complete", "Library 'demo' is up to date."),
    ("switch_branch", "Branch Switched", "Switched to main."),
    ("connect", "Connected", "The local library was connected in place."),
    ("disconnect", "Disconnected", "Library 'demo' was disconnected."),
    ("delete", "Removed", "Library 'demo' was removed."),
    ("clone", "Success", "Library cloned successfully."),
    ("copy_to_editable", "Copy Complete", "The bundled library was copied into editable storage."),
    ("commit", "Success", "Changes committed locally."),
    ("push", "Success", "Changes pushed to remote."),
    ("commit_and_push", "Success", "Changes committed and pushed to remote."),
])
def test_completion(manager, boxes, operation, title, text):
    manager._on_operation_completed("demo", operation, SimpleNamespace(current_branch="main"))
    check_notice(boxes, manager, "information", title, text)


def test_branch_fallback_and_suppressed_notices(manager, boxes):
    manager._on_operation_completed("demo", "push", False)
    manager._on_operation_completed("demo", "clone", SimpleNamespace(success=False))
    manager._on_operation_completed("demo", "unknown", True)
    manager._on_operation_completed("demo", "switch_branch", True)
    check_notice(
        boxes, manager, "information", "Branch Switched", "Switched to the selected branch."
    )


@pytest.mark.parametrize("action", ["async", "clone", "connect", "copy_to_editable", "commit"])
def test_failure(manager, boxes, monkeypatch, action):
    error = RuntimeError("private message")
    presenter = manager.presenter
    presenter.get_diagnostic_message.return_value = ("Safe title", "Safe detail")
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: "/repo")
    child = Mock(selected_action="commit")
    child.exec.return_value = QDialog.DialogCode.Accepted
    child.get_clone_params.return_value = ("url", "demo", "main", None)
    monkeypatch.setattr(dialogs, "LibraryCloneDialog", Mock(return_value=child))
    monkeypatch.setattr(dialogs, "LibraryCommitPushDialog", Mock(return_value=child))
    presenter.clone_library_async.side_effect = error
    presenter.connect_local_library_async.side_effect = error
    presenter.copy_predefined_library.side_effect = error
    presenter.commit_library_async.side_effect = error
    if action == "async":
        manager._on_operation_failed("demo", "pull", error)
    elif action == "commit":
        manager._open_commit_push_dialog("demo", [])
    else:
        getattr(manager, f"_on_{action}_clicked")()
    presenter.get_diagnostic_message.assert_called_once_with(error)
    check_notice(boxes, manager, "critical", "Safe title", "Safe detail")


def test_path_copied(manager, boxes, monkeypatch):
    clipboard = Mock()
    monkeypatch.setattr(QApplication, "clipboard", lambda: clipboard)
    manager._on_copy_path_clicked()
    clipboard.setText.assert_called_once_with("/repo/demo")
    check_notice(boxes, manager, "information", "Path Copied", "Copied local path:\n/repo/demo")


@pytest.mark.parametrize("action, registered, title, text", [
    ("disconnect", False, "Library Unavailable", "The selected library is no longer connected."),
    ("delete", False, "Delete Unavailable", "The selected library is no longer connected."),
    ("delete", True, "Delete Unavailable",
     "Registered local directories can only be disconnected."),
])
def test_unavailable(manager, boxes, action, registered, title, text):
    manager.presenter.get_connection_record.return_value = (
        SimpleNamespace(source_type=LibrarySourceType.REGISTERED) if registered else None
    )
    getattr(manager, f"_on_{action}_clicked")()
    check_notice(boxes, manager, "information", title, text)


@pytest.mark.parametrize("reply", [Button.No, Button.Yes])
@pytest.mark.parametrize("action, title, text", [
    ("disconnect", "Disconnect Library",
     "Disconnect 'Demo' (Cloned managed copy) at /repo/demo?\nAll local files will be retained."),
    ("delete", "Delete Local Clone",
     "Permanently delete 'Demo' (Cloned managed copy) at /repo/demo?\n"
     "The local clone, overlay, and local changes will be removed; the remote is unchanged."),
])
def test_confirmation(manager, boxes, reply, action, title, text):
    manager.presenter.get_connection_record.return_value = SimpleNamespace(
        source_type=LibrarySourceType.CLONED, display_name="Demo"
    )
    boxes.reply = reply
    getattr(manager, f"_on_{action}_clicked")()
    assert boxes.events == [
        ("question", manager, title, text, Button.Yes | Button.No, Button.No)
    ]
    operation = getattr(manager.presenter, f"{action}_library_async")
    if reply == Button.No:
        operation.assert_not_called()
    elif action == "delete":
        operation.assert_called_once_with("demo", confirmed=True)
    else:
        operation.assert_called_once_with("demo")
