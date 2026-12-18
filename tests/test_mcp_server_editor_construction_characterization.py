"""Characterization tests for ``_McpServerEditor.__init__`` (PYPOST-1722, FR-14).

These tests pin the construction of the Add / Edit MCP server editor at ``eb78876b`` before
its section-builder split. PYPOST-1750 grouped the constructor inputs, so CH-1 now pins the
grouped signature; every other case keeps its original assertions: attribute set, identity and
defaults, port suggestion, combo contents, the guarded built-in catalogue, library state and
listing paths, preselection, the 21-row layout and focus chain, the signal connection set, the
``_initializing`` window and initial sync call sequence, logs, and exception propagation.

Harness: the editor is built in the module ``qapp`` (offscreen, ``tests/conftest.py``) and is
never shown, ``exec()``'d, or given an event loop, so no waits exist. Collaborators are
recording doubles (built-in view, library service, held / synchronous worker factories,
environment / collection providers). Class-level slot recorders wrap the editor handlers
before construction and delegate as ``original(self, *args[:n])`` (``n`` = the original's
positional arity) so PySide6 surplus signal arguments never reach the real slot. Case IDs
CH-1..CH-15 follow ``ai-tasks/PYPOST-1722/20-architecture.md`` § Test plan.
"""

from __future__ import annotations

import inspect
import logging
import uuid
from types import SimpleNamespace
from typing import Any, Callable

import pytest
from PySide6.QtWidgets import QDialogButtonBox, QFormLayout, QWidget

import pypost.ui.dialogs.mcp_servers_dialog as dialog_module
from pypost.models.models import Collection, Environment
from pypost.models.settings import McpServerConfiguration
from pypost.ui.dialogs.mcp_servers_dialog import _ConfigureVariablesButton, _McpServerEditor
from pypost.ui.mcp_dialog_inputs import (
    McpEditorDefaults,
    McpEditorLibrary,
    McpEditorWorkspace,
)
from pypost.ui.mcp_library_source_picker import LibraryMcpSourcePicker
from pypost.ui.mcp_port_validation import MAX_MCP_PORT, MIN_MCP_PORT
from pypost.ui.widgets.mcp_server_headers_table import McpServerHeadersTable
from tests.helpers.mcp_dialogs import make_server_editor

pytestmark = pytest.mark.timeout(60)

LOGGER = "pypost.ui.dialogs.mcp_servers_dialog"
TABLE_LOGGER = "pypost.ui.widgets.mcp_server_headers_table"
PICKER_LOGGER = "pypost.ui.mcp_library_source_picker"
DEFAULT_PORT = 18080
TOOLTIP = "This collection is shipped with PyPost and updated on application upgrade."
LOADING = "Loading connected libraries…"
LISTING_INFO = "mcp_library_discovery_started operation=libraries"
SAVE_CANCEL = QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel

RECORDED_SLOTS = (
    "_on_environment_changed", "_on_configure_variables_clicked", "_create_paired_environment",
    "_refresh_copy_action", "_mark_copy_closed", "_accept_if_complete", "reject",
    "_on_server_type_changed", "_on_collection_source_changed", "_on_library_changed",
    "_on_library_collection_changed", "_on_library_profile_changed", "_on_port_changed",
    "_begin_library_listing", "_update_configure_variables_button_state",
    "_populate_library_environment", "prepare_library_collections",
)

FR3_ATTRIBUTES = frozenset({
    "_id", "_enabled", "_create_environment", "_get_environments", "_copy_pending",
    "_copy_closed", "_existing_configurations", "_last_port_error", "_layout", "_name",
    "_host", "_port", "_server_type", "_builtin_view", "_collection", "_collection_source",
    "_builtin_collection", "_library", "_library_records", "_library_collection",
    "_library_selections", "_library_picker", "_library_profile", "_library_variables",
    "_library_variable_fields", "_library_variable_types", "_library_secret_names",
    "_library_overlay", "_library_profile_unavailable", "_library_collection_stale",
    "_target_library_id", "_target_collection_path", "_target_collection_identity",
    "_library_listing_request", "_library_manifest_request", "_last_collection_source",
    "_initializing", "_environment", "_environments_by_id", "_upstream_url",
    "_upstream_transport", "_headers_table", "_configure_variables_btn", "_collection_copy",
    "_copy_environment", "_error",
})

_EMPTY = inspect.Parameter.empty
SIGNATURE = (
    ("workspace", _EMPTY), ("configuration", _EMPTY), ("defaults", _EMPTY),
    ("existing_configurations", None), ("library", McpEditorLibrary()),
    ("builtin_view", None), ("parent", None),
)
GROUP_SIGNATURES = {
    McpEditorWorkspace: (
        ("collections", _EMPTY), ("environments", _EMPTY), ("get_collections", None),
        ("get_environments", None), ("create_collection", None), ("create_environment", None),
    ),
    McpEditorDefaults: (("environment", _EMPTY), ("host", _EMPTY), ("port", _EMPTY)),
    McpEditorLibrary: (("selections", None), ("service", None), ("worker_factory", None)),
}

# Construction call sequence ``(slot, _initializing)`` recorded at eb78876b for every
# non-library mode (new, workspace, proxy, built-in).
BASE_SEQUENCE = [
    ("_on_environment_changed", True),
    ("_on_server_type_changed", True),
    ("_on_collection_source_changed", True),
    ("_refresh_copy_action", True),
    ("_update_configure_variables_button_state", True),
    ("_update_configure_variables_button_state", True),
    ("_on_collection_source_changed", False),
    ("_refresh_copy_action", False),
    ("_update_configure_variables_button_state", False),
    ("_update_configure_variables_button_state", False),
]

ROWS = (
    ("Name", "_name"), ("Host", "_host"), ("Port", "_port"), ("Server Type", "_server_type"),
    ("Collection Source", "_collection_source"), ("Collection", "_collection"),
    ("Built-in Collection", "_builtin_collection"), ("Connected Library", "_library"),
    ("Library Collection", "_library_collection"), ("Library Profile", "_library_profile"),
    ("Library Variables", "_library_variables"), ("", "_configure_variables_btn"),  # no label
    ("Upstream URL", "_upstream_url"), ("Transport", "_upstream_transport"),
    ("Custom Headers", "_headers_table"), ("Environment", "_environment"),
    (None, "copy.button"), (None, "copy.note"), (None, "_copy_environment"),
    (None, "_error"), (None, "box"),
)

FOCUS_CHAIN = [
    "_headers_table", "_name", "_host", "_port", "_server_type", "_collection_source",
    "_collection", "_builtin_collection", "_library", "_library_collection",
    "_library_profile", "_configure_variables_btn", "_upstream_url", "_upstream_transport",
    "_environment", "copy.button", "copy.note", "_copy_environment", "_error", "box", "save",
    "cancel",
]


class Sentinel(Exception):
    """Raised by a monkeypatched collaborator; must propagate as the same object."""


class Halt(BaseException):
    """A ``BaseException`` the catalogue guard must not swallow (FR-6, FR-12)."""


class RecordingBuiltinView:
    """``BuiltinCollectionView`` double: counts ``list_entries``; optional raise."""

    def __init__(self, entries: list[Any] | None = None, raises: BaseException | None = None):
        self.entries = list(entries or [])
        self.raises = raises
        self.calls = 0

    def list_entries(self) -> list[Any]:
        self.calls += 1
        if self.raises is not None:
            raise self.raises
        return list(self.entries)


class FakeLibraryService:
    """Has ``list_connections`` only, so a manifest listing raises the FR-12 ValueError."""

    def __init__(self, records: list[Any] | None = None) -> None:
        self.records = list(records or [])
        self.list_connections_calls = 0

    def list_connections(self) -> list[Any]:
        self.list_connections_calls += 1
        return list(self.records)


class HeldWorker:
    def __init__(self, operation: Callable[[], Any]) -> None:
        self.operation = operation
        self.handler: Callable[[Any], None] | None = None

    def start(self, handler: Callable[[Any], None]) -> None:
        self.handler = handler


class HeldWorkerFactory:
    """Records every operation; workers store their handler and never complete."""

    def __init__(self) -> None:
        self.workers: list[HeldWorker] = []

    def __call__(self, operation: Callable[[], Any]) -> HeldWorker:
        worker = HeldWorker(operation)
        self.workers.append(worker)
        return worker


class SyncWorker(HeldWorker):
    def start(self, handler: Callable[[Any], None]) -> None:
        handler(self.operation())


class SyncWorkerFactory(HeldWorkerFactory):
    """Workers complete synchronously inside ``start``."""

    def __call__(self, operation: Callable[[], Any]) -> HeldWorker:
        worker = SyncWorker(operation)
        self.workers.append(worker)
        return worker


class Provider:
    """Recording zero-argument provider (``get_environments`` / ``get_collections``)."""

    def __init__(self, values: list[Any]) -> None:
        self.values = values
        self.calls = 0

    def __call__(self) -> list[Any]:
        self.calls += 1
        return self.values


class SlotRecorder:
    """Class-level wrappers around editor slots, installed before construction."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.calls: list[tuple[str, Any]] = []
        self.passthrough = True
        for name in RECORDED_SLOTS:
            original = _McpServerEditor.__dict__[name]
            monkeypatch.setattr(_McpServerEditor, name, self._wrap(name, original))

    def _wrap(self, name: str, original: Callable[..., Any]) -> Callable[..., Any]:
        params = list(inspect.signature(original).parameters.values())[1:]
        positional = (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        arity = sum(param.kind in positional for param in params)

        def wrapper(editor: _McpServerEditor, *args: Any) -> Any:
            self.calls.append((name, getattr(editor, "_initializing", None)))
            if self.passthrough:
                return original(editor, *args[:arity])
            return None

        return wrapper

    def names(self) -> list[str]:
        return [name for name, _flag in self.calls]

    def flags(self, name: str) -> list[Any]:
        return [flag for slot, flag in self.calls if slot == name]


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch) -> SlotRecorder:
    return SlotRecorder(monkeypatch)


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    for name in (LOGGER, TABLE_LOGGER, PICKER_LOGGER):
        caplog.set_level(logging.DEBUG, logger=name)
    return caplog


def messages(caplog: pytest.LogCaptureFixture, logger: str, level: int | None = None) -> list:
    return [
        record.getMessage() for record in caplog.records
        if record.name == logger and (level is None or record.levelno == level)
    ]


def entries() -> list[SimpleNamespace]:
    return [
        SimpleNamespace(name="Echo", collection_path="builtin/echo.json",
                        environment_path="builtin/echo.env.json"),
        SimpleNamespace(name="Weather", collection_path="builtin/weather.json",
                        environment_path="builtin/weather.env.json"),
    ]


def selection(name: str | None = "Orders", variables: list[Any] | None = None) -> dict:
    item: dict[str, Any] = {
        "library_id": "lib-1", "manifest_id": "man-1", "path": "collections/orders.json",
        "index": 0,
    }
    if name is not None:
        item["name"] = name
    if variables is not None:
        item["manifest_variables"] = variables
    return item


def config(**fields: Any) -> McpServerConfiguration:
    base: dict[str, Any] = {"id": "srv-1", "port": 18090}
    base.update(fields)
    return McpServerConfiguration(**base)


def workspace_config(**fields: Any) -> McpServerConfiguration:
    return config(collection_id="col-b", environment_id="env-b", **fields)


def library_config(**fields: Any) -> McpServerConfiguration:
    return config(library_id="lib-1", manifest_id="man-1",
                  library_collection_path="collections/orders.json",
                  library_collection_index=0, **fields)


def proxy_config(**fields: Any) -> McpServerConfiguration:
    return config(server_type="proxy", upstream_url="http://up.example/mcp", **fields)


def builtin_config(path: str = "builtin/weather.json") -> McpServerConfiguration:
    return config(bundled_library=True, library_id="pypost-examples", manifest_id="examples",
                  library_collection_path=path)


def make_kwargs(**overrides: Any) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "collections": [Collection(id="col-a", name="Alpha"), Collection(id="col-b", name="Beta")],
        "environments": [
            Environment(id="env-a", name="Env A", variables={"TOKEN": "t"}),
            Environment(id="env-b", name="Env B"),
        ],
        "configuration": None,
        "default_environment": None,
        "default_host": "127.0.0.1",
        "default_port": DEFAULT_PORT,
        "builtin_view": RecordingBuiltinView(entries()),
    }
    kwargs.update(overrides)
    return kwargs


def build(**overrides: Any) -> tuple[_McpServerEditor, dict[str, Any]]:
    kwargs = make_kwargs(**overrides)
    return make_server_editor(**kwargs), kwargs


def items(combo: Any) -> list[tuple[str, Any]]:
    return [(combo.itemText(i), combo.itemData(i)) for i in range(combo.count())]


def shown(editor: _McpServerEditor, field: QWidget) -> bool:
    """Field and its form label are not explicitly hidden (the dialog is never shown)."""
    label = editor._layout.labelForField(field)
    return not field.isHidden() and (label is None or not label.isHidden())


def field_shown_label_hidden(editor: _McpServerEditor, field: QWidget) -> bool:
    """Source-driven rows: the label copies ``field.isVisible()``, False while unshown."""
    label = editor._layout.labelForField(field)
    return not field.isHidden() and label is not None and label.isHidden()


def button_box(editor: _McpServerEditor) -> QDialogButtonBox:
    item = editor._layout.itemAt(20, QFormLayout.ItemRole.SpanningRole)
    assert item is not None
    box = item.widget()
    assert isinstance(box, QDialogButtonBox)
    return box


def named_widgets(editor: _McpServerEditor) -> dict[str, Any]:
    box = button_box(editor)
    widgets = {name: getattr(editor, name) for _label, name in ROWS if name[0] == "_"}
    widgets.update({
        "copy.button": editor._collection_copy.button, "copy.note": editor._collection_copy.note,
        "box": box, "save": box.button(QDialogButtonBox.StandardButton.Save),
        "cancel": box.button(QDialogButtonBox.StandardButton.Cancel),
    })
    return widgets


def snapshot(editor: _McpServerEditor) -> tuple[Any, ...]:
    """Observable construction state used to compare a recorded and an unpatched run."""
    widgets = named_widgets(editor)
    combos = ("_server_type", "_collection_source", "_collection", "_builtin_collection",
              "_environment", "_upstream_transport", "_library_collection")
    return (
        tuple(getattr(editor, name).currentIndex() for name in combos),
        tuple(sorted(name for name, widget in widgets.items()
                     if isinstance(widget, QWidget) and widget.isHidden())),
        editor._error.text(), editor._port.value(), editor._initializing,
        editor._last_collection_source, editor._configure_variables_btn.isEnabled(),
    )


# CH-1 ------------------------------------------------------------------------------------


def test_ch1_signature_attributes_and_local_button_box(qapp, recorder) -> None:
    signature = inspect.signature(_McpServerEditor.__init__)
    params = list(signature.parameters.values())

    assert params[0].name == "self"
    assert [(p.name, p.default) for p in params[1:]] == list(SIGNATURE)
    assert {p.kind for p in params[1:]} == {inspect.Parameter.KEYWORD_ONLY}
    assert signature.return_annotation == "None"
    for group, expected in GROUP_SIGNATURES.items():
        group_params = list(inspect.signature(group).parameters.values())
        assert [(p.name, p.default) for p in group_params] == list(expected)
        assert {p.kind for p in group_params} == {inspect.Parameter.KEYWORD_ONLY}
        assert group.__dataclass_params__.frozen

    editor, _kwargs = build()
    attributes = {name for name in vars(editor) if name.startswith("_")}
    assert attributes == FR3_ATTRIBUTES
    assert len(FR3_ATTRIBUTES) == 46
    assert not any(isinstance(value, QDialogButtonBox) for value in vars(editor).values())


# CH-2 ------------------------------------------------------------------------------------


def test_ch2_new_server_identity_and_defaults(qapp, recorder, logs) -> None:
    existing = [workspace_config(id="other", port=19000)]
    editor, kwargs = build(existing_configurations=existing)

    assert editor.windowTitle() == "Add MCP server"
    assert uuid.UUID(editor._id).version == 4
    assert editor._enabled is False
    assert editor._name.text() == ""
    assert editor._host.text() == "127.0.0.1"
    assert editor._upstream_url.text() == ""
    assert editor._existing_configurations == existing
    assert editor._existing_configurations is not existing
    assert editor._get_environments() is kwargs["environments"]
    assert editor._create_environment is None
    assert editor._copy_pending is False and editor._copy_closed is False
    assert editor._last_port_error is None
    assert (editor._port.minimum(), editor._port.maximum()) == (MIN_MCP_PORT, MAX_MCP_PORT)
    assert editor._port.value() == DEFAULT_PORT
    assert not any("port_suggested" in m for m in messages(logs, LOGGER))
    assert editor._environment.currentIndex() == 0


def test_ch2_taken_default_port_is_suggested_with_debug(qapp, recorder, logs) -> None:
    existing = [workspace_config(id="other", port=DEFAULT_PORT)]
    editor, _kwargs = build(existing_configurations=existing)

    assert editor._port.value() == DEFAULT_PORT + 1
    assert messages(logs, LOGGER, logging.DEBUG) == [
        f"mcp_server_editor_port_suggested preferred={DEFAULT_PORT} "
        f"suggested={DEFAULT_PORT + 1}"
    ]
    assert recorder.flags("_on_port_changed") == []


def test_ch2_given_callables_and_default_environment(qapp, recorder) -> None:
    get_environments = Provider([])
    create_environment = object()
    kwargs = make_kwargs()
    editor, _kwargs = build(
        get_environments=get_environments, create_environment=create_environment,
        default_environment=kwargs["environments"][1],
    )

    assert editor._get_environments is get_environments
    assert editor._create_environment is create_environment
    assert editor._environment.currentData() == "env-b"


# CH-3 ------------------------------------------------------------------------------------


def test_ch3_combo_contents(qapp, recorder) -> None:
    view = RecordingBuiltinView(entries())
    selections = [selection("Named"), {"path": "p2"}, {}]
    editor, kwargs = build(builtin_view=view, library_selections=selections)

    assert items(editor._server_type) == [("Local Collection", "local"),
                                          ("Upstream Proxy", "proxy")]
    assert items(editor._collection_source) == [
        ("Workspace collection", "workspace"), ("Connected library", "library"),
        ("Built-in", "builtin"),
    ]
    assert items(editor._upstream_transport) == [
        ("Streamable HTTP", "streamable_http"), ("Server-Sent Events (SSE)", "sse"),
    ]
    assert items(editor._collection) == [("Alpha", "col-a"), ("Beta", "col-b")]
    assert items(editor._environment) == [("Env A", "env-a"), ("Env B", "env-b")]
    assert editor._environments_by_id == {env.id: env for env in kwargs["environments"]}
    assert items(editor._library_collection) == [
        ("Named", selections[0]), ("p2", selections[1]), ("Library collection", selections[2]),
    ]
    assert editor._library_selections is selections
    combo = editor._builtin_collection
    assert [combo.itemText(i) for i in range(combo.count())] == [
        "Echo (read-only)", "Weather (read-only)"]
    assert all(combo.itemData(i) is view.entries[i] for i in range(2))
    assert [combo.itemData(i, 3) for i in range(2)] == [TOOLTIP, TOOLTIP]
    assert editor._builtin_view is view and view.calls == 1
    assert editor._library.count() == 0 and editor._library_profile.count() == 0
    assert editor._library_records == {} and editor._library_overlay == {}
    assert editor._library_variable_fields == {} and editor._library_variable_types == {}
    assert editor._library_secret_names == set()
    assert editor._library_profile_unavailable is False
    assert editor._library_collection_stale is False
    assert editor._library_listing_request is None
    assert editor._library_manifest_request is None
    assert editor._library_picker is None
    assert editor._target_library_id is None and editor._target_collection_path is None
    assert editor._target_collection_identity is None


def test_ch3_default_builtin_view_and_empty_selections(qapp, recorder, monkeypatch) -> None:
    created: list[RecordingBuiltinView] = []

    def default_view() -> RecordingBuiltinView:
        created.append(RecordingBuiltinView(entries()))
        return created[-1]

    monkeypatch.setattr(dialog_module, "BuiltinCollectionView", default_view)
    editor, _kwargs = build(builtin_view=None)

    assert len(created) == 1 and editor._builtin_view is created[0]
    assert created[0].calls == 1
    assert editor._library_selections == [] and editor._library_collection.count() == 0


# CH-4 ------------------------------------------------------------------------------------


def test_ch4_catalogue_exception_logged_and_combo_empty(qapp, recorder, logs) -> None:
    view = RecordingBuiltinView(entries(), raises=RuntimeError("boom"))
    editor, _kwargs = build(builtin_view=view)

    assert editor._builtin_collection.count() == 0
    assert view.calls == 1
    assert messages(logs, LOGGER, logging.WARNING) == [
        "Failed to load builtin collection entries: boom"]
    assert editor._layout.rowCount() == 21


def test_ch4_catalogue_base_exception_propagates(qapp, recorder, logs) -> None:
    halt = Halt()
    with pytest.raises(Halt) as info:
        build(builtin_view=RecordingBuiltinView(raises=halt))

    assert info.value is halt
    assert messages(logs, LOGGER, logging.WARNING) == []


# CH-5 ------------------------------------------------------------------------------------


def test_ch5_workspace_edit_preselects_saved_values(qapp, recorder, logs) -> None:
    configuration = workspace_config(host="10.0.0.5", enabled=True)
    clash = workspace_config(id="other", port=18090)
    editor, _kwargs = build(configuration=configuration, existing_configurations=[clash])

    assert editor.windowTitle() == "Edit MCP server"
    assert editor._id == "srv-1"
    assert editor._enabled is True
    assert editor._name.text() == ""
    assert editor._host.text() == "10.0.0.5"
    assert editor._port.value() == 18090
    assert editor._error.text() == ""
    assert editor._last_port_error is None
    assert recorder.flags("_on_port_changed") == []
    assert editor._collection.currentData() == "col-b"
    assert editor._environment.currentData() == "env-b"
    assert editor._collection_source.currentData() == "workspace"
    assert not any("port_suggested" in m for m in messages(logs, LOGGER))


def test_ch5_named_server_and_unknown_ids_keep_first_item(qapp, recorder) -> None:
    configuration = config(name="Mine", collection_id="nope", environment_id="gone")
    editor, _kwargs = build(configuration=configuration)

    assert editor._name.text() == "Mine"
    assert editor._collection.currentIndex() == 0
    assert editor._environment.currentIndex() == 0


def test_ch5_no_environments_stays_unselected(qapp, recorder, logs) -> None:
    editor, _kwargs = build(configuration=workspace_config(), environments=[])

    assert editor._environment.currentIndex() == -1
    assert messages(logs, TABLE_LOGGER) == ["Cleared environment binding from headers table"]


# CH-6 ------------------------------------------------------------------------------------


def test_ch6_proxy_edit_with_headers_and_sse(qapp, recorder) -> None:
    headers = {"X-Key": "v1", "Authorization": "Bearer {{TOKEN}}"}
    editor, _kwargs = build(configuration=proxy_config(upstream_transport="sse",
                                                       headers=headers))

    assert editor._server_type.currentData() == "proxy"
    assert editor._upstream_transport.currentData() == "sse"
    assert editor._upstream_url.text() == "http://up.example/mcp"
    assert editor._headers_table.get_data() == headers
    for field in (editor._upstream_url, editor._upstream_transport, editor._headers_table):
        assert shown(editor, field)
    for field in (editor._collection_source, editor._collection):
        label = editor._layout.labelForField(field)
        assert field.isHidden() and label is not None and label.isHidden()


def test_ch6_proxy_without_headers_skips_set_data(qapp, recorder, monkeypatch) -> None:
    calls: list[Any] = []
    monkeypatch.setattr(McpServerHeadersTable, "set_data", lambda table, data: calls.append(data))
    editor, _kwargs = build(configuration=proxy_config())

    assert calls == []
    assert editor._upstream_transport.currentData() == "streamable_http"


# CH-7 ------------------------------------------------------------------------------------


@pytest.mark.parametrize(("path", "index"), [("builtin/weather.json", 1), ("other.json", 0)])
def test_ch7_builtin_edit_preselects_matching_entry(qapp, recorder, path, index) -> None:
    editor, _kwargs = build(configuration=builtin_config(path))

    assert editor._collection_source.currentData() == "builtin"
    assert editor._builtin_collection.currentIndex() == index
    assert field_shown_label_hidden(editor, editor._builtin_collection)
    assert not editor._collection_copy.button.isHidden()
    assert not editor._copy_environment.isHidden()
    assert editor._library.count() == 0


def test_ch7_builtin_edit_preselects_first_of_duplicate_paths(qapp, recorder) -> None:
    duplicate = SimpleNamespace(name="Echo2", collection_path="builtin/echo.json",
                                environment_path="x")
    editor, _kwargs = build(configuration=builtin_config("builtin/echo.json"),
                            builtin_view=RecordingBuiltinView(entries() + [duplicate]))

    assert editor._builtin_collection.count() == 3
    assert editor._builtin_collection.currentIndex() == 0


# CH-8 ------------------------------------------------------------------------------------


@pytest.mark.parametrize("variables", [[{"name": "TOKEN"}], None])
def test_ch8_library_edit_with_held_worker(qapp, recorder, logs, variables) -> None:
    service, factory = FakeLibraryService(), HeldWorkerFactory()
    editor, _kwargs = build(
        configuration=library_config(), library_selections=[selection(variables=variables)],
        library_service=service, library_worker_factory=factory,
    )

    assert isinstance(editor._library_picker, LibraryMcpSourcePicker)
    assert editor._library_picker.library_service is service
    assert editor._library_picker.worker_factory is factory
    assert editor._target_library_id == "lib-1"
    assert editor._target_collection_path == "collections/orders.json"
    assert editor._target_collection_identity == _McpServerEditor._selection_identity(
        {"library_id": "lib-1", "manifest_id": "man-1", "path": "collections/orders.json",
         "index": 0})
    assert editor._target_collection_identity is not None
    assert len(factory.workers) == 1
    assert messages(logs, PICKER_LOGGER, logging.INFO) == [LISTING_INFO]
    assert editor._error.text() == LOADING
    assert editor._library_listing_request is not None
    assert recorder.flags("_begin_library_listing") == [True, False, False]
    assert service.list_connections_calls == 0
    assert recorder.flags("_populate_library_environment") == []
    assert recorder.flags("prepare_library_collections") == []
    assert recorder.flags("_on_library_changed") == []
    assert editor._collection_source.currentData() == "library"
    assert editor._environment.isHidden()
    for field in (editor._library, editor._library_collection, editor._library_profile):
        assert field_shown_label_hidden(editor, field)
    variables_label = editor._layout.labelForField(editor._library_variables)
    assert variables_label is not None and not variables_label.isHidden()
    button = editor._configure_variables_btn
    assert (not button.isHidden(), button.isEnabled()) == (bool(variables), bool(variables))


# CH-9 ------------------------------------------------------------------------------------


def test_ch9_library_without_service_has_no_picker(qapp, recorder, logs) -> None:
    editor, _kwargs = build(configuration=library_config(), library_selections=[selection()])

    assert editor._library_picker is None
    assert messages(logs, PICKER_LOGGER) == []
    assert editor._error.text() == ""
    assert editor._library_listing_request is None
    assert recorder.flags("_begin_library_listing") == [True, False, False]
    for field in (editor._library, editor._library_collection, editor._library_profile):
        assert field_shown_label_hidden(editor, field)


# CH-10 -----------------------------------------------------------------------------------


def test_ch10_proxy_with_saved_library_starts_final_listing(qapp, recorder, logs) -> None:
    factory = HeldWorkerFactory()
    editor, _kwargs = build(
        configuration=proxy_config(library_id="lib-1"), library_service=FakeLibraryService(),
        library_worker_factory=factory,
    )

    assert editor._server_type.currentData() == "proxy"
    assert editor._collection_source.currentData() == "library"
    assert recorder.flags("_begin_library_listing") == [False]
    assert recorder.names()[-2:] == [
        "_begin_library_listing", "_update_configure_variables_button_state"]
    assert len(factory.workers) == 1
    assert messages(logs, PICKER_LOGGER, logging.INFO) == [LISTING_INFO]
    assert editor._error.text() == LOADING


# CH-11 -----------------------------------------------------------------------------------


def test_ch11_synchronous_worker_raises_after_two_listings(qapp, recorder, logs) -> None:
    service = FakeLibraryService([SimpleNamespace(stable_id="lib-1", display_name="Lib")])
    factory = SyncWorkerFactory()
    with pytest.raises(
        ValueError, match="library_invalid: connected library service cannot list collections"
    ):
        build(configuration=library_config(), library_selections=[selection()],
              library_service=service, library_worker_factory=factory)

    started = [m for m in messages(logs, PICKER_LOGGER, logging.INFO) if "started" in m]
    assert started == [
        LISTING_INFO, LISTING_INFO,
        "mcp_library_discovery_started operation=collections library_id=lib-1",
    ]
    assert service.list_connections_calls == 2
    assert len(factory.workers) == 3
    assert recorder.flags("_begin_library_listing") == [True, False]
    assert recorder.flags("_on_library_changed") == [True, False]
    assert recorder.flags("prepare_library_collections") == [False]


# CH-12 -----------------------------------------------------------------------------------

MODES = {
    "new": dict,
    "workspace": lambda: {"configuration": workspace_config()},
    "proxy": lambda: {"configuration": proxy_config(headers={"X-Key": "v"})},
    "builtin": lambda: {"configuration": builtin_config()},
}


@pytest.mark.parametrize("mode", sorted(MODES))
def test_ch12_initial_sync_sequence(qapp, recorder, logs, mode) -> None:
    get_environments, get_collections = Provider([]), Provider([])
    editor, _kwargs = build(get_environments=get_environments,
                            get_collections=get_collections, **MODES[mode]())

    assert recorder.calls == BASE_SEQUENCE
    assert editor._initializing is False
    assert editor._last_collection_source == editor._collection_source.currentData()
    assert get_environments.calls == 2
    assert get_collections.calls == 0
    expected_env = "env-b" if mode == "workspace" else "env-a"
    assert editor._environment.currentData() == expected_env
    assert messages(logs, TABLE_LOGGER) == [
        f"Bound environment '{editor._environment.currentText()}' ({expected_env}) with "
        f"{1 if expected_env == 'env-a' else 0} variables to headers table"
    ]


def test_ch12_recorder_does_not_change_observable_state(qapp, monkeypatch) -> None:
    plain = {mode: snapshot(build(**factory())[0]) for mode, factory in MODES.items()}
    SlotRecorder(monkeypatch)
    recorded = {mode: snapshot(build(**factory())[0]) for mode, factory in MODES.items()}

    assert recorded == plain


# CH-13 -----------------------------------------------------------------------------------


@pytest.mark.parametrize("with_providers", [False, True])
def test_ch13_rows_widgets_and_focus_chain(qapp, recorder, with_providers) -> None:
    create_collection, get_collections = object(), Provider([])
    overrides = (
        {"create_collection": create_collection, "get_collections": get_collections}
        if with_providers else {}
    )
    editor, kwargs = build(**overrides)
    layout = editor._layout
    widgets = named_widgets(editor)

    assert editor.layout() is layout
    assert layout.rowCount() == 21
    for row, (label_text, name) in enumerate(ROWS):
        span = layout.itemAt(row, QFormLayout.ItemRole.SpanningRole)
        if label_text is None:
            assert span is not None and span.widget() is widgets[name], (row, name)
            continue
        assert span is None, (row, name)
        label = layout.itemAt(row, QFormLayout.ItemRole.LabelRole)
        field = layout.itemAt(row, QFormLayout.ItemRole.FieldRole)
        if label_text:
            assert label is not None and label.widget().text() == label_text, (row, name)
        else:
            assert label is None, (row, name)  # addRow("", widget) creates no label item
        expected = editor._library_variables if name == "_library_variables" else widgets[name]
        assert (field.widget() or field.layout()) is expected, (row, name)
    assert button_box(editor).standardButtons() == SAVE_CANCEL
    assert len(button_box(editor).buttons()) == 2

    assert editor._headers_table.minimumHeight() == 140
    assert editor._error.styleSheet() == "color: #b00020;"
    assert editor._error.wordWrap() is True and editor._error.text() == ""
    button = editor._configure_variables_btn
    assert isinstance(button, _ConfigureVariablesButton)
    assert button.text() == "Configure Variables…"
    assert button.objectName() == "pypost_mcp_server_configure_variables_button"
    assert button.autoDefault() is False
    assert editor._copy_environment.text() == "Create editable copy of paired environment"
    assert editor._copy_environment.autoDefault() is False
    copy = editor._collection_copy
    if with_providers:
        assert copy._create is create_collection and copy._collections is get_collections
        assert get_collections.calls == 0
    else:
        assert copy._create is None and copy._collections() is kwargs["collections"]

    by_id = {id(widget): name for name, widget in widgets.items()}
    chain: list[str] = []
    current = editor.nextInFocusChain()
    for _step in range(500):
        if current is editor:
            break
        if id(current) in by_id and by_id[id(current)] not in chain:
            chain.append(by_id[id(current)])
        current = current.nextInFocusChain()
    assert current is editor, "focus chain did not return to the editor"
    assert chain == FOCUS_CHAIN


# CH-14 -----------------------------------------------------------------------------------


def test_ch14_each_signal_reaches_exactly_one_editor_slot(qapp, recorder) -> None:
    editor, _kwargs = build()
    box = button_box(editor)
    recorder.passthrough = False
    emissions: list[tuple[Callable[[], Any], str]] = [
        (lambda: editor._environment.currentIndexChanged.emit(0), "_on_environment_changed"),
        (lambda: editor._configure_variables_btn.clicked.emit(),
         "_on_configure_variables_clicked"),
        (lambda: editor._copy_environment.clicked.emit(), "_create_paired_environment"),
        (lambda: editor._builtin_collection.currentIndexChanged.emit(0), "_refresh_copy_action"),
        (lambda: editor.finished.emit(0), "_mark_copy_closed"),
        (lambda: box.accepted.emit(), "_accept_if_complete"),
        (lambda: box.rejected.emit(), "reject"),
        (lambda: editor._server_type.currentIndexChanged.emit(0), "_on_server_type_changed"),
        (lambda: editor._collection_source.currentIndexChanged.emit(0),
         "_on_collection_source_changed"),
        (lambda: editor._library.currentIndexChanged.emit(0), "_on_library_changed"),
        (lambda: editor._library_collection.currentIndexChanged.emit(0),
         "_on_library_collection_changed"),
        (lambda: editor._library_profile.currentIndexChanged.emit(0),
         "_on_library_profile_changed"),
        (lambda: editor._port.valueChanged.emit(DEFAULT_PORT), "_on_port_changed"),
    ]
    for emit, slot in emissions:
        recorder.calls.clear()
        emit()
        assert recorder.calls == [(slot, False)], slot

    recorder.calls.clear()
    editor._collection_copy.button.clicked.emit()
    assert recorder.calls == []


# CH-15 -----------------------------------------------------------------------------------


def _raise(sentinel: Sentinel) -> Callable[..., Any]:
    def raiser(*_args: Any, **_kwargs: Any) -> Any:
        raise sentinel

    return raiser


@pytest.mark.parametrize("target", [
    "suggest_available_port", "LibraryMcpSourcePicker", "BuiltinCollectionCopy",
    "_on_server_type_changed",
])
def test_ch15_collaborator_exceptions_propagate(qapp, logs, monkeypatch, target) -> None:
    sentinel = Sentinel(target)
    owner = _McpServerEditor if target.startswith("_on") else dialog_module
    monkeypatch.setattr(owner, target, _raise(sentinel))

    with pytest.raises(Sentinel) as info:
        build(library_service=FakeLibraryService(), library_worker_factory=HeldWorkerFactory())

    assert info.value is sentinel
    assert not any("Failed to load builtin" in m for m in messages(logs, LOGGER))
