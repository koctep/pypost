"""PYPOST-1560 Step 3 failing reproduction tests for unique MCP server port validation."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from pypost.core.config_manager import ConfigManager
from pypost.core.mcp_server_registry import McpServerStatus
from pypost.models.models import Collection, Environment
from pypost.models.settings import AppSettings, McpServerConfiguration
from pypost.ui.dialogs.mcp_servers_dialog import _McpServerEditor
from pypost.ui.mcp_server_controller import (
    CheckedSettingsStore,
    LibraryMcpSaveTransaction,
    McpServerSettingsController,
)
from tests.helpers.mcp_dialogs import make_servers_dialog

pytestmark = pytest.mark.timeout(30)


def _workspace_server(
    instance_id: str = "srv-workspace",
    host: str = "127.0.0.1",
    port: int = 1080,
) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=instance_id,
        name="Workspace Server",
        collection_id="col-1",
        environment_id="env-1",
        host=host,
        port=port,
        enabled=False,
    )


def _proxy_server(
    instance_id: str = "srv-proxy",
    host: str = "0.0.0.0",
    port: int = 1080,
) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=instance_id,
        name="Proxy Server",
        server_type="proxy",
        upstream_url="http://127.0.0.1:8080/mcp",
        host=host,
        port=port,
        enabled=False,
    )


def test_controller_rejects_duplicate_port_across_hosts_before_persisting(
    tmp_path: Path,
) -> None:
    """Duplicate port across different bind hosts must fail before any disk write."""
    config_manager = ConfigManager(config_dir=tmp_path)
    existing = _workspace_server(instance_id="srv-workspace", host="127.0.0.1", port=1080)
    config_manager.save_config(AppSettings(mcp_servers=[existing]))
    initial_bytes = config_manager.config_path.read_bytes()

    save_calls: list[AppSettings] = []
    original_save_config = config_manager.save_config

    def spy_save_config(settings: AppSettings) -> None:
        save_calls.append(settings)
        original_save_config(settings)

    config_manager.save_config = spy_save_config  # type: ignore[method-assign]

    controller = McpServerSettingsController(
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
        library_service=MagicMock(),
    )

    duplicate_proxy = _proxy_server(instance_id="srv-proxy", host="0.0.0.0", port=1080)
    with pytest.raises(ValueError) as exc_info:
        controller.upsert_mcp_server(duplicate_proxy)

    message = str(exc_info.value)
    assert "persistence_failure" not in message
    assert "1080" in message
    assert "port" in message.lower()
    assert save_calls == []
    assert not (tmp_path / ".mcp-library-save-journal.json").exists()
    assert list(tmp_path.glob(".mcp-library-save-*")) == []
    assert config_manager.config_path.read_bytes() == initial_bytes
    assert [cfg.id for cfg in controller.mcp_server_configurations()] == ["srv-workspace"]
    assert [cfg.id for cfg in controller.registry.list_configurations()] == ["srv-workspace"]


def test_save_transaction_rejects_unvalidated_duplicate_port_candidate_before_store_commit() -> (
    None
):
    """LibraryMcpSaveTransaction.commit rejects duplicate-port AppSettings before store.commit."""
    existing = _workspace_server(instance_id="srv-workspace", host="127.0.0.1", port=1080)
    duplicate = _proxy_server(instance_id="srv-proxy", host="0.0.0.0", port=1080)
    previous = AppSettings(mcp_servers=[existing])
    candidate = previous.model_copy(update={"mcp_servers": [existing, duplicate]})

    store = CheckedSettingsStore()
    commit_calls = 0
    original_commit = store.commit

    def spy_commit(*args, **kwargs):
        nonlocal commit_calls
        commit_calls += 1
        return original_commit(*args, **kwargs)

    store.commit = spy_commit  # type: ignore[method-assign]

    transaction = LibraryMcpSaveTransaction(
        store=store,
        previous=previous,
        candidate=candidate,
        overlay={},
    )

    with pytest.raises(ValueError) as exc_info:
        transaction.commit()

    message = str(exc_info.value)
    assert "persistence_failure" not in message
    assert "1080" in message
    assert "port" in message.lower()
    assert commit_calls == 0


@pytest.mark.timeout(60)
@pytest.mark.usefixtures("qapp")
def test_dialog_add_suggests_available_port_and_editor_rejects_duplicate_port(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Add dialog avoids occupied legacy_port and editor blocks duplicate-port acceptance."""
    existing = _workspace_server(instance_id="srv-workspace", host="127.0.0.1", port=1080)
    dialog = make_servers_dialog(
        configurations=lambda: [existing],
        status_for=lambda _id: McpServerStatus(_id, "stopped"),
        save=lambda _configuration: None,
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

    observed: dict[str, object] = {}

    def fake_exec(editor: _McpServerEditor) -> int:
        observed["initial_port"] = editor._port.value()
        editor._port.setValue(1080)
        editor._accept_if_complete()
        observed["result_after_duplicate"] = editor.result()
        observed["error_text"] = editor._error.text()
        return 0

    monkeypatch.setattr(_McpServerEditor, "exec", fake_exec)

    dialog._add()

    assert observed["initial_port"] != 1080
    assert observed["result_after_duplicate"] == 0
    error_text = str(observed["error_text"])
    assert "1080" in error_text
    assert "port" in error_text.lower()
