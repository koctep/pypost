"""Guard how the MCP server list wires its editor and its actions (PYPOST-1750)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any
from unittest.mock import MagicMock

import pytest
from PySide6.QtWidgets import QComboBox, QMessageBox, QPushButton

from pypost.core.builtin_collections import BuiltinCollectionView
from pypost.core.mcp_server_registry import McpServerStatus
from pypost.models.models import Collection, Environment
from pypost.models.settings import McpServerConfiguration
from pypost.ui.dialogs.mcp_servers_dialog import McpServersDialog, _McpServerEditor
from tests.helpers.mcp_dialogs import make_server_editor, make_servers_dialog
from tests.helpers.qt_widget_dispose import dispose_qt_root

pytestmark = pytest.mark.timeout(30)

LEGACY_BUTTON = "Convert current legacy MCP setting…"
OPENERS = pytest.mark.parametrize("opener", ["_add", "_edit"])


class ServerList:
    """Server list over mutable workspace data; opened editors are recorded, not run."""

    def __init__(self) -> None:
        self.collections = [Collection(id="col-1", name="First")]
        self.environments = [Environment(id="env-1", name="Dev")]
        self.editors: list[_McpServerEditor] = []
        self.while_open: Callable[[_McpServerEditor], None] = lambda _editor: None
        self.dialogs: list[McpServersDialog] = []

    def build(self, **inputs: Any) -> McpServersDialog:
        server = McpServerConfiguration(
            id="srv-1", port=1090, collection_id="col-1", environment_id="env-1"
        )
        defaults: dict[str, Any] = {
            "configurations": lambda: [server],
            "status_for": lambda server_id: McpServerStatus(server_id, "stopped"),
            "save": MagicMock(), "remove": MagicMock(), "start": MagicMock(),
            "stop": MagicMock(), "activity": lambda _id: [],
            "collections": lambda: list(self.collections),
            "environments": lambda: list(self.environments),
            "legacy_environment": lambda: None,
            "legacy_host": "127.0.0.1", "legacy_port": 1080,
        }
        dialog = make_servers_dialog(**{**defaults, **inputs})
        dialog._table.selectRow(0)
        self.dialogs.append(dialog)
        return dialog

    def exec_editor(self, editor: _McpServerEditor) -> int:
        self.editors.append(editor)
        self.while_open(editor)
        return 0


@pytest.fixture
def servers(qapp, monkeypatch: pytest.MonkeyPatch) -> Iterator[ServerList]:
    harness = ServerList()
    monkeypatch.setattr(_McpServerEditor, "exec", lambda editor: harness.exec_editor(editor))
    yield harness
    for dialog in harness.dialogs:
        dispose_qt_root(dialog, qapp)


def combo_ids(combo: QComboBox) -> list[str]:
    return [combo.itemData(i) for i in range(combo.count())]


@OPENERS
def test_second_opening_shows_current_workspace(servers: ServerList, opener: str) -> None:
    dialog = servers.build()
    getattr(dialog, opener)()
    servers.collections.append(Collection(id="col-2", name="Second"))
    servers.environments.append(Environment(id="env-2", name="Prod"))
    getattr(dialog, opener)()

    first, second = servers.editors
    assert combo_ids(first._collection) == ["col-1"]
    assert combo_ids(first._environment) == ["env-1"]
    assert combo_ids(second._collection) == ["col-1", "col-2"]
    assert combo_ids(second._environment) == ["env-1", "env-2"]


@OPENERS
def test_open_editor_sees_items_created_later(servers: ServerList, opener: str) -> None:
    seen: list[tuple[list[str], list[str]]] = []

    def create_items(editor: _McpServerEditor) -> None:
        servers.collections.append(Collection(id="col-2", name="Second"))
        servers.environments.append(Environment(id="env-2", name="Prod"))
        seen.append((
            [item.id for item in editor._collection_copy._collections()],
            [item.id for item in editor._get_environments()],
        ))

    servers.while_open = create_items
    getattr(servers.build(), opener)()

    assert seen == [(["col-1", "col-2"], ["env-1", "env-2"])]


@OPENERS
def test_editor_receives_services_creators_and_parent(servers: ServerList, opener: str) -> None:
    library_service = MagicMock()
    builtin_view = MagicMock(spec=BuiltinCollectionView)
    builtin_view.list_entries.return_value = []
    create_environment, create_collection = MagicMock(), MagicMock()
    dialog = servers.build(
        library_service=library_service, builtin_view=builtin_view,
        create_environment=create_environment, create_collection=create_collection,
    )
    getattr(dialog, opener)()

    (editor,) = servers.editors
    assert editor._library_picker is not None
    assert editor._library_picker.library_service is library_service
    assert editor._builtin_view is builtin_view
    assert editor._create_environment is create_environment
    assert editor._collection_copy._create is create_collection
    assert editor.parent() is dialog


def buttons(dialog: McpServersDialog, text: str) -> list[QPushButton]:
    return [b for b in dialog.findChildren(QPushButton) if b.text() == text]


@pytest.mark.parametrize(
    ("text", "operation"),
    [("Start", "start"), ("Stop", "stop"), ("Remove", "remove"), ("Activity…", "activity")],
)
def test_action_reaches_only_its_own_callback(
    servers: ServerList, monkeypatch: pytest.MonkeyPatch, text: str, operation: str
) -> None:
    monkeypatch.setattr(
        QMessageBox, "question", MagicMock(return_value=QMessageBox.StandardButton.Yes)
    )
    monkeypatch.setattr("pypost.ui.dialogs.mcp_servers_dialog.McpActivityDialog", MagicMock())
    configurations = [
        McpServerConfiguration(
            id=server_id, port=port, collection_id="col-1", environment_id="env-1"
        )
        for server_id, port in (("srv-1", 1090), ("srv-2", 1091))
    ]
    names = ("save", "save_library", "remove", "start", "stop", "activity")
    callbacks = {name: MagicMock() for name in names}
    dialog = servers.build(configurations=lambda: configurations, **callbacks)
    dialog._table.selectRow(1)
    (button,) = buttons(dialog, text)
    button.click()

    callbacks.pop(operation).assert_called_once_with("srv-2")
    for callback in callbacks.values():
        callback.assert_not_called()


def test_legacy_button_preselects_environment_with_mcp(servers: ServerList) -> None:
    legacy = Environment(id="legacy", name="Legacy", enable_mcp=True)
    servers.environments.append(legacy)
    before = legacy.model_dump()
    dialog = servers.build(
        legacy_environment=lambda: legacy, legacy_host="0.0.0.0", legacy_port=1095
    )
    (button,) = buttons(dialog, LEGACY_BUTTON)
    button.click()

    (editor,) = servers.editors
    assert editor._environment.currentData() == "legacy"
    assert editor._host.text() == "0.0.0.0"
    assert editor._port.value() == 1095
    assert legacy.model_dump() == before


@pytest.mark.parametrize("legacy", [None, Environment(id="off", name="Off", enable_mcp=False)])
def test_legacy_button_absent_without_mcp(
    servers: ServerList, legacy: Environment | None
) -> None:
    assert buttons(servers.build(legacy_environment=lambda: legacy), LEGACY_BUTTON) == []


@pytest.mark.parametrize("builder", [make_servers_dialog, make_server_editor])
def test_builders_reject_unknown_names(builder: Callable[..., Any]) -> None:
    with pytest.raises(TypeError, match="colections"):
        builder(colections=[])
