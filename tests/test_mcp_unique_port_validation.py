"""Comprehensive regression tests for PYPOST-1560 unique MCP port validation."""

from __future__ import annotations

import logging
import socket
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from pypost.core import server_bind
from pypost.core.config_manager import ConfigManager
from pypost.core.library_manager_service import LibraryManagerService
from pypost.core.local_overlay_manager import LocalOverlayManager
from pypost.core.mcp_server_registry import MCPServerRegistry, McpServerStatus
from pypost.models.library_manifest import LocalLibraryOverlay
from pypost.models.models import Collection, Environment
from pypost.models.settings import AppSettings, McpServerConfiguration
from pypost.ui.dialogs.mcp_servers_dialog import _McpServerEditor, suggest_available_port
from pypost.ui.mcp_server_controller import (
    CheckedSettingsStore,
    LibraryMcpSaveTransaction,
    McpServerSettingsController,
)
from tests.helpers.mcp_dialogs import make_server_editor, make_servers_dialog
from tests.test_mcp_standalone_execution_repro import _create_test_library

pytestmark = pytest.mark.timeout(30)

_BUILTIN_JIRA_PATH = "collections/jira_mcp.json"


def _workspace_config(
    instance_id: str = "srv-workspace",
    *,
    name: str = "Workspace Server",
    host: str = "127.0.0.1",
    port: int = 1080,
) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=instance_id,
        name=name,
        collection_id="col-1",
        environment_id="env-1",
        host=host,
        port=port,
        enabled=False,
    )


def _proxy_config(
    instance_id: str = "srv-proxy",
    *,
    name: str = "Proxy Server",
    host: str = "0.0.0.0",
    port: int = 1080,
) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=instance_id,
        name=name,
        server_type="proxy",
        upstream_url="http://127.0.0.1:8080/mcp",
        host=host,
        port=port,
        enabled=False,
    )


def _builtin_config(
    instance_id: str = "srv-builtin",
    *,
    name: str = "Built-in Jira",
    host: str = "0.0.0.0",
    port: int = 1080,
) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=instance_id,
        name=name,
        host=host,
        port=port,
        server_type="local",
        library_id="pypost-examples",
        manifest_id="pypost-examples",
        library_collection_path=_BUILTIN_JIRA_PATH,
        bundled_library=True,
        environment_id="env-1",
        enabled=False,
    )


def _library_config(
    selection: dict,
    *,
    instance_id: str = "srv-library",
    name: str = "Library Server",
    host: str = "0.0.0.0",
    port: int = 1080,
) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=instance_id,
        name=name,
        host=host,
        port=port,
        server_type="local",
        library_id=str(selection["library_id"]),
        manifest_id=str(selection["manifest_id"]),
        library_collection_path=str(selection["path"]),
        library_collection_index=selection.get("index"),
        environment_id="env-1",
        enabled=False,
    )


def _controller_with_config_manager(
    config_manager: ConfigManager,
    *,
    library_service: LibraryManagerService,
) -> McpServerSettingsController:
    return McpServerSettingsController(
        config_manager=config_manager,
        collection_lookup=lambda cid: (
            Collection(id="col-1", name="Workspace") if cid == "col-1" else None
        ),
        environment_lookup=lambda eid: (
            Environment(id="env-1", name="Dev") if eid == "env-1" else None
        ),
        metrics=MagicMock(),
        template_service=MagicMock(),
        mcp_manager=MagicMock(),
        library_service=library_service,
    )


@pytest.mark.parametrize("row_type", ["workspace", "proxy", "builtin", "library"])
@pytest.mark.parametrize(
    ("existing_host", "candidate_host"),
    [
        ("127.0.0.1", "127.0.0.1"),
        ("127.0.0.1", "0.0.0.0"),
        ("0.0.0.0", "::1"),
    ],
)
def test_unique_port_rejected_pre_persistence_across_row_types_and_hosts(
    tmp_path: Path,
    row_type: str,
    existing_host: str,
    candidate_host: str,
) -> None:
    """Duplicate ports are rejected before disk/journal/overlay writes across all row types."""
    service, selection = _create_test_library(tmp_path / "lib")
    assert isinstance(service.overlay_manager, LocalOverlayManager)
    initial_overlay = LocalLibraryOverlay(
        library_id=str(selection["library_id"]),
        active_profile="prod",
        overrides={"note": "initial"},
    )
    service.overlay_manager.save_overlay(initial_overlay)

    config_manager = ConfigManager(config_dir=tmp_path / "cfg")
    existing = _workspace_config(
        "srv-existing", name="Primary Server", host=existing_host, port=1080
    )
    config_manager.save_config(AppSettings(mcp_servers=[existing]))
    initial_bytes = config_manager.config_path.read_bytes()

    save_calls: list[AppSettings] = []
    original_save = config_manager.save_config

    def spy_save(settings: AppSettings) -> None:
        save_calls.append(settings)
        original_save(settings)

    config_manager.save_config = spy_save  # type: ignore[method-assign]

    controller = _controller_with_config_manager(config_manager, library_service=service)

    if row_type == "workspace":
        candidate = _workspace_config("srv-new", host=candidate_host, port=1080)
    elif row_type == "proxy":
        candidate = _proxy_config("srv-new", host=candidate_host, port=1080)
    elif row_type == "builtin":
        candidate = _builtin_config("srv-new", host=candidate_host, port=1080)
    else:
        candidate = _library_config(
            selection, instance_id="srv-new", host=candidate_host, port=1080
        )

    with pytest.raises(ValueError) as exc_info:
        controller.upsert_mcp_server(candidate)

    message = str(exc_info.value)
    assert "persistence_failure" not in message
    assert "1080" in message
    assert "Primary Server" in message
    assert save_calls == []
    assert not (config_manager.config_dir / ".mcp-library-save-journal.json").exists()
    assert list(config_manager.config_dir.glob(".mcp-library-save-*")) == []
    assert config_manager.config_path.read_bytes() == initial_bytes
    assert (
        service.overlay_manager.get_overlay(str(selection["library_id"])).overrides
        == {"note": "initial"}
    )
    assert [cfg.id for cfg in controller.mcp_server_configurations()] == ["srv-existing"]
    assert [cfg.id for cfg in controller.registry.list_configurations()] == ["srv-existing"]


def test_successful_unique_port_saves_across_all_row_types(tmp_path: Path) -> None:
    """Unique ports across workspace, proxy, built-in, and library rows persist cleanly."""
    service, selection = _create_test_library(tmp_path / "lib")
    config_manager = ConfigManager(config_dir=tmp_path / "cfg")
    controller = _controller_with_config_manager(config_manager, library_service=service)

    rows = [
        _workspace_config("srv-workspace", host="127.0.0.1", port=1081),
        _proxy_config("srv-proxy", host="0.0.0.0", port=1082),
        _builtin_config("srv-builtin", host="127.0.0.1", port=1083),
        _library_config(selection, instance_id="srv-library", host="::1", port=1084),
    ]
    for row in rows:
        controller.upsert_mcp_server(row)

    persisted = config_manager.load_config_strict()
    assert [(item.id, item.port) for item in persisted.mcp_servers] == [
        ("srv-workspace", 1081),
        ("srv-proxy", 1082),
        ("srv-builtin", 1083),
        ("srv-library", 1084),
    ]
    assert len(controller.registry.list_configurations()) == 4


def test_editing_existing_row_allows_self_port_and_unique_port_change(
    tmp_path: Path,
) -> None:
    """Editing an existing row allows keeping its own port and rejects other rows' ports."""
    service, _selection = _create_test_library(tmp_path / "lib")
    config_manager = ConfigManager(config_dir=tmp_path / "cfg")
    row_a = _workspace_config("srv-a", name="Alpha", host="127.0.0.1", port=1080)
    row_b = _proxy_config("srv-b", name="Beta", host="0.0.0.0", port=1081)
    config_manager.save_config(AppSettings(mcp_servers=[row_a, row_b]))

    controller = _controller_with_config_manager(config_manager, library_service=service)

    # Keeping self-port succeeds.
    edited_same_port = _workspace_config(
        "srv-a", name="Alpha Renamed", host="0.0.0.0", port=1080
    )
    controller.upsert_mcp_server(edited_same_port)
    assert controller.mcp_server_configurations()[0].name == "Alpha Renamed"
    assert controller.mcp_server_configurations()[0].host == "0.0.0.0"

    # Colliding with peer row_b fails pre-persistence and names Beta.
    bytes_before = config_manager.config_path.read_bytes()
    with pytest.raises(ValueError) as exc_info:
        controller.upsert_mcp_server(
            _workspace_config("srv-a", name="Alpha Renamed", host="127.0.0.1", port=1081)
        )
    assert "1081" in str(exc_info.value)
    assert "Beta" in str(exc_info.value)
    assert config_manager.config_path.read_bytes() == bytes_before

    # Moving to a new unused port succeeds.
    controller.upsert_mcp_server(
        _workspace_config("srv-a", name="Alpha Renamed", host="127.0.0.1", port=1082)
    )
    assert [cfg.port for cfg in config_manager.load_config_strict().mcp_servers] == [
        1082,
        1081,
    ]


def test_reconfigure_running_row_rejects_duplicate_port_before_registry_reconfigure() -> None:
    """Running-row reconfigure and _replace_mcp_server_configuration reject duplicate ports."""
    row_a = _workspace_config("srv-a", name="Alpha", port=1080)
    row_b = _proxy_config("srv-b", name="Beta", port=1081)
    settings = AppSettings(mcp_servers=[row_a, row_b])
    saved: list[AppSettings] = []
    config_manager = MagicMock()
    config_manager.save_config.side_effect = saved.append
    registry = MagicMock(spec=MCPServerRegistry)
    registry.is_running.return_value = True

    controller = McpServerSettingsController(
        settings_provider=lambda: settings,
        config_manager=config_manager,
        metrics=MagicMock(),
        template_service=MagicMock(),
        mcp_manager=MagicMock(),
        registry=registry,
    )

    with pytest.raises(ValueError) as exc_info:
        controller.upsert_mcp_server(
            _workspace_config("srv-a", name="Alpha", port=1081)
        )
    assert "1081" in str(exc_info.value)
    assert "Beta" in str(exc_info.value)
    registry.reconfigure.assert_not_called()
    assert saved == []
    assert settings.mcp_servers[0].port == 1080

    # Completion path guard also refuses duplicate port writes.
    with pytest.raises(ValueError) as replace_exc:
        controller._replace_mcp_server_configuration(
            _workspace_config("srv-a", name="Alpha", port=1081),
            "reconfigure",
        )
    assert "1081" in str(replace_exc.value)
    assert saved == []
    assert settings.mcp_servers[0].port == 1080


def test_configuration_duplicate_port_check_is_distinct_from_runtime_socket_bind(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Config-time duplicate port rejection never probes OS sockets."""
    probe_calls: list[tuple[str, int]] = []

    def forbid_probe(host: str, port: int) -> None:
        probe_calls.append((host, port))
        raise AssertionError("Configuration validation must not probe runtime OS sockets")

    monkeypatch.setattr(server_bind, "validate_host_and_port", forbid_probe)

    service, _selection = _create_test_library(tmp_path / "lib")
    config_manager = ConfigManager(config_dir=tmp_path / "cfg")
    existing = _workspace_config("srv-1", host="127.0.0.1", port=1080)
    config_manager.save_config(AppSettings(mcp_servers=[existing]))
    controller = _controller_with_config_manager(config_manager, library_service=service)

    with pytest.raises(ValueError, match="1080"):
        controller.upsert_mcp_server(_proxy_config("srv-2", host="0.0.0.0", port=1080))

    previous = AppSettings(mcp_servers=[existing])
    invalid_candidate = previous.model_copy(
        update={"mcp_servers": [existing, _proxy_config("srv-2", port=1080)]}
    )
    with pytest.raises(ValueError, match="1080"):
        LibraryMcpSaveTransaction(
            store=CheckedSettingsStore(),
            previous=previous,
            candidate=invalid_candidate,
            overlay={},
        ).commit()

    assert probe_calls == []

    # Restore real runtime OS probe and confirm external socket conflicts report separately.
    monkeypatch.undo()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        occupied_port = sock.getsockname()[1]
        with pytest.raises(ValueError) as runtime_exc:
            server_bind.validate_host_and_port("127.0.0.1", occupied_port)
        assert "unavailable" in str(runtime_exc.value).lower()
        assert "port_in_use" in str(runtime_exc.value).lower()


def test_suggest_available_port_edge_cases() -> None:
    """Port suggestion skips occupied ports, wraps from 65535 to 1024, and clamps bounds."""
    assert suggest_available_port(1080, []) == 1080
    assert suggest_available_port(1080, [_workspace_config(port=1080)]) == 1081
    assert (
        suggest_available_port(
            1080,
            [_workspace_config("a", port=1080), _proxy_config("b", port=1081)],
        )
        == 1082
    )
    assert suggest_available_port(65535, [_workspace_config(port=65535)]) == 1024
    assert suggest_available_port(80, [_workspace_config(port=1024)]) == 1025


@pytest.mark.timeout(60)
@pytest.mark.usefixtures("qapp")
def test_editor_edit_mode_preserves_self_port_and_rejects_other_row_port(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Editing an existing row keeps self-port valid while rejecting peer rows' ports."""
    row_a = _workspace_config("srv-a", name="Alpha", port=1080)
    row_b = _proxy_config("srv-b", name="Beta", port=1081)
    saved: list[McpServerConfiguration] = []

    dialog = make_servers_dialog(
        configurations=lambda: [row_a, row_b],
        status_for=lambda _id: McpServerStatus(_id, "stopped"),
        save=saved.append,
        remove=lambda _id: None,
        start=lambda _id: None,
        stop=lambda _id: None,
        activity=lambda _id: [],
        collections=lambda: [Collection(id="col-1", name="Workspace")],
        environments=lambda: [Environment(id="env-1", name="Dev")],
        legacy_environment=lambda: None,
        legacy_host="127.0.0.1",
        legacy_port=1080,
    )
    dialog._table.selectRow(0)

    def edit_keep_self_port(editor: _McpServerEditor) -> int:
        assert editor._port.value() == 1080
        # Setting another row's port displays conflict and blocks accept.
        editor._port.setValue(1081)
        assert "1081" in editor._error.text()
        assert "Beta" in editor._error.text()
        editor._accept_if_complete()
        assert editor.result() == 0

        # Restoring self-port clears conflict and allows acceptance.
        editor._port.setValue(1080)
        assert editor._error.text() == ""
        editor._accept_if_complete()
        return editor.result()

    monkeypatch.setattr(_McpServerEditor, "exec", edit_keep_self_port)
    dialog._edit()

    assert len(saved) == 1
    assert saved[0].id == "srv-a"
    assert saved[0].port == 1080


@pytest.mark.timeout(60)
@pytest.mark.usefixtures("qapp")
def test_editor_port_change_does_not_clobber_unrelated_library_error() -> None:
    """Live port validation clears only its own conflict message, preserving library errors."""
    existing = _workspace_config("srv-a", name="Alpha", port=1080)
    editor = make_server_editor(
        collections=[Collection(id="col-1", name="Workspace")],
        environments=[Environment(id="env-1", name="Dev")],
        configuration=None,
        default_environment=None,
        default_host="127.0.0.1",
        default_port=1080,
        existing_configurations=[existing],
    )
    assert editor._port.value() == 1081

    unrelated = "The saved library collection is unavailable or stale."
    editor._error.setText(unrelated)
    editor._port.setValue(1080)
    assert editor._error.text() == unrelated

    editor._port.setValue(1085)
    assert editor._error.text() == unrelated


def test_port_uniqueness_rejection_logs_warning_and_tracks_validation_metric(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Duplicate-port rejection emits structured warning logs and tracks validation metric."""
    row_a = _workspace_config("srv-a", name="Alpha", port=1080)
    row_b = _proxy_config("srv-b", name="Beta", port=1081)
    previous = AppSettings(mcp_servers=[row_a])
    candidate = AppSettings.model_construct(
        mcp_servers=[row_a, row_b.model_copy(update={"port": 1080})]
    )
    store = MagicMock(spec=CheckedSettingsStore)
    metrics = MagicMock()
    tx = LibraryMcpSaveTransaction(
        store=store,
        previous=previous,
        candidate=candidate,
        overlay={},
        metrics=metrics,
    )

    with caplog.at_level(logging.WARNING):
        with pytest.raises(ValueError, match="1080"):
            tx.commit()

    store.commit.assert_not_called()
    metrics.track_mcp_library_save.assert_called_once()
    outcome, duration = metrics.track_mcp_library_save.call_args.args
    assert outcome == "validation_error"
    assert duration >= 0.0
    messages = [record.getMessage() for record in caplog.records]
    assert any(
        "mcp_port_uniqueness_rejected port=1080 target_id=srv-b conflicting_id=srv-a" in msg
        for msg in messages
    )
    assert any("mcp_library_save_failed outcome=validation_error" in msg for msg in messages)
