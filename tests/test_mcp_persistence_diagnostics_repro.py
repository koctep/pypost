"""PYPOST-1561 Step 3 failing reproduction tests for safe MCP persistence diagnostics."""

from __future__ import annotations

import errno
import logging
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from pypost.core.config_manager import ConfigManager
from pypost.core.local_overlay_manager import LocalOverlayManager
from pypost.core.mcp_server_registry import McpServerStatus
from pypost.models.library_manifest import LocalLibraryOverlay
from pypost.models.models import Collection, Environment
from pypost.models.settings import AppSettings, McpServerConfiguration
from pypost.ui.dialogs.mcp_servers_dialog import McpServersDialog
from pypost.ui.mcp_server_controller import (
    CheckedSettingsStore,
    ConfigManagerSettingsStore,
    LibraryMcpSaveTransaction,
    McpServerSettingsController,
    RollbackResult,
)

pytestmark = pytest.mark.timeout(30)


def _proxy_server(
    instance_id: str = "srv-proxy",
    port: int = 1091,
    headers: dict[str, str] | None = None,
) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=instance_id,
        name="Proxy Server",
        server_type="proxy",
        upstream_url="http://127.0.0.1:8080/mcp",
        headers=headers or {},
        host="127.0.0.1",
        port=port,
        enabled=False,
    )


def _library_server(
    instance_id: str = "srv-lib",
    port: int = 1092,
) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=instance_id,
        name="Library Server",
        collection_id="col-1",
        environment_id="env-1",
        library_id="lib-1",
        manifest_id="man-1",
        library_collection_path="collections/lib-1.json",
        host="127.0.0.1",
        port=port,
        enabled=False,
    )


def _make_controller(config_manager: ConfigManager) -> McpServerSettingsController:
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
        library_service=MagicMock(),
    )


def test_journal_staging_permission_failure_preserves_stage_and_redacts_secret(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Journal staging PermissionError records stage/category/type without leaking secrets."""
    config_manager = ConfigManager(config_dir=tmp_path / "settings")
    previous = AppSettings()
    config_manager.save_config(previous)
    candidate = AppSettings(mcp_servers=[_proxy_server()])
    store = ConfigManagerSettingsStore(config_manager)

    def fail_stage_journal(_candidate_overlay=None):
        raise PermissionError("secret=CANARY_SECRET_123")

    monkeypatch.setattr(store, "_stage_journal", fail_stage_journal)
    tx = LibraryMcpSaveTransaction(
        store=store,
        previous=previous,
        candidate=candidate,
        overlay={},
    )

    with caplog.at_level(logging.WARNING):
        result = tx.commit()

    assert result.committed is False
    assert result.stage == "journal_staging"
    assert result.category == "permission_denied"
    assert result.failure_type == "PermissionError"
    assert "CANARY_SECRET_123" not in result.safe_message
    assert "CANARY_SECRET_123" not in caplog.text
    assert "stage=journal_staging" in caplog.text
    assert "category=permission_denied" in caplog.text
    assert "failure_type=PermissionError" in caplog.text


def test_proxy_settings_save_disk_full_preserves_stage_and_redacts_tokens(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Disk-full OSError during settings_save surfaces disk_full without leaking tokens/headers."""
    config_manager = ConfigManager(config_dir=tmp_path / "settings")
    config_manager.save_config(AppSettings())
    controller = _make_controller(config_manager)

    real_replace = __import__("os").replace

    def fail_config_replace(src, dst):
        if Path(dst) == config_manager.config_path:
            raise OSError(errno.ENOSPC, "disk full token=CANARY_TOKEN_456")
        return real_replace(src, dst)

    monkeypatch.setattr("pypost.core.config_manager.os.replace", fail_config_replace)

    proxy_cfg = _proxy_server(
        headers={"Authorization": "Bearer CANARY_BEARER_789"},
    )

    with caplog.at_level(logging.WARNING):
        with pytest.raises(ValueError, match="persistence_failure") as exc_info:
            controller.upsert_mcp_server(proxy_cfg)

    exc = exc_info.value
    assert getattr(exc, "stage", "") == "settings_save"
    assert getattr(exc, "category", "") == "disk_full"
    assert getattr(exc, "failure_type", "") == "OSError"
    assert "CANARY_TOKEN_456" not in str(exc)
    assert "CANARY_BEARER_789" not in str(exc)
    assert "CANARY_TOKEN_456" not in caplog.text
    assert "CANARY_BEARER_789" not in caplog.text


def test_settings_readback_mismatch_records_verification_mismatch_stage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Stale readback after settings_save classifies as verification_mismatch."""
    config_manager = ConfigManager(config_dir=tmp_path / "settings")
    previous = AppSettings()
    config_manager.save_config(previous)
    candidate = AppSettings(mcp_servers=[_proxy_server()])
    store = ConfigManagerSettingsStore(config_manager)

    monkeypatch.setattr(config_manager, "load_config_strict", lambda: previous)

    result = store.commit(candidate, {}, previous)

    assert result.committed is False
    assert result.stage == "settings_readback"
    assert result.category == "verification_mismatch"


def test_overlay_save_and_readback_failures_preserve_stage_and_redact_secrets(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Overlay save and readback failures report overlay_save / overlay_readback and restore."""
    config_manager = ConfigManager(config_dir=tmp_path / "settings")
    previous = AppSettings()
    config_manager.save_config(previous)
    candidate = AppSettings(mcp_servers=[_library_server()])

    overlay_manager = LocalOverlayManager(tmp_path / "overlays")
    previous_overlay = LocalLibraryOverlay(
        library_id="lib-1",
        active_profile="dev",
        overrides={"host": "old"},
        secrets={"token": "old-secret"},
    )
    overlay_manager.save_overlay(previous_overlay)
    candidate_overlay = LocalLibraryOverlay(
        library_id="lib-1",
        active_profile="dev",
        overrides={"host": "new"},
        secrets={"token": "new-secret"},
    ).model_dump(mode="json")

    store = ConfigManagerSettingsStore(config_manager, overlay_manager)
    original_save_overlay = overlay_manager.save_overlay
    save_calls = 0

    def fail_first_overlay_save(overlay):
        nonlocal save_calls
        save_calls += 1
        if save_calls == 1:
            raise OSError("overlay write failed header=CANARY_HEADER_999")
        return original_save_overlay(overlay)

    overlay_manager.save_overlay = fail_first_overlay_save  # type: ignore[method-assign]

    with caplog.at_level(logging.WARNING):
        save_result = store.commit(
            candidate,
            candidate_overlay,
            previous,
            expected_previous_overlay=previous_overlay,
        )

    assert save_result.committed is False
    assert save_result.stage == "overlay_save"
    assert save_result.failure_type == "OSError"
    assert "CANARY_HEADER_999" not in save_result.safe_message
    assert "CANARY_HEADER_999" not in caplog.text
    assert config_manager.load_config_strict().mcp_servers == []
    assert overlay_manager.get_overlay("lib-1").model_dump(mode="json") == (
        previous_overlay.model_dump(mode="json")
    )

    # Now test overlay_readback verification mismatch
    overlay_manager.save_overlay = original_save_overlay  # type: ignore[method-assign]
    original_get_overlay = overlay_manager.get_overlay
    get_calls = 0

    def stale_first_get_overlay(library_id: str):
        nonlocal get_calls
        get_calls += 1
        if get_calls == 1:
            return previous_overlay
        return original_get_overlay(library_id)

    overlay_manager.get_overlay = stale_first_get_overlay  # type: ignore[method-assign]

    readback_result = store.commit(
        candidate,
        candidate_overlay,
        previous,
        expected_previous_overlay=previous_overlay,
    )

    assert readback_result.committed is False
    assert readback_result.stage == "overlay_readback"
    assert readback_result.category == "verification_mismatch"


def test_rollback_failure_is_surfaced_and_never_leaks_secrets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Secondary failure during rollback sets rollback_failed and omits exc_info/secrets."""
    config_manager = ConfigManager(config_dir=tmp_path / "settings")
    previous = AppSettings()
    config_manager.save_config(previous)
    candidate = AppSettings(mcp_servers=[_library_server()])

    overlay_manager = LocalOverlayManager(tmp_path / "overlays")
    previous_overlay = LocalLibraryOverlay(library_id="lib-1", active_profile="dev")
    overlay_manager.save_overlay(previous_overlay)
    candidate_overlay = LocalLibraryOverlay(
        library_id="lib-1", active_profile="prod"
    ).model_dump(mode="json")

    store = ConfigManagerSettingsStore(config_manager, overlay_manager)

    def fail_overlay_save(_overlay):
        raise OSError("primary overlay failure")

    def fail_restore(_snapshot, _overlay_snapshot=None):
        return RollbackResult(
            False,
            "permission_denied",
            "rollback failed",
        )

    monkeypatch.setattr(overlay_manager, "save_overlay", fail_overlay_save)
    monkeypatch.setattr(store, "restore", fail_restore)

    commit_result = store.commit(
        candidate,
        candidate_overlay,
        previous,
        expected_previous_overlay=previous_overlay,
    )

    assert commit_result.committed is False
    assert commit_result.rollback_failed is True

    # Verify LibraryMcpSaveTransaction.rollback() does not leak exc_info / secret message
    registry = MagicMock()
    registry.restore_snapshot.side_effect = RuntimeError("CANARY_ROLLBACK_SECRET")
    tx = LibraryMcpSaveTransaction(
        store=CheckedSettingsStore(),
        previous=previous,
        candidate=candidate,
        overlay={},
        registry=registry,
        registry_snapshot={"servers": {}},
    )

    caplog.clear()
    with caplog.at_level(logging.WARNING):
        rollback_result = tx.rollback()

    assert rollback_result.restored is False
    assert rollback_result.category == "rollback_failure"
    assert "mcp_library_save_rollback_failed" in caplog.text
    assert "CANARY_ROLLBACK_SECRET" not in caplog.text


def test_upsert_persisted_configuration_surfaces_rollback_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """_upsert_persisted_configuration raises rollback_failure when store.restore fails."""
    config_manager = ConfigManager(config_dir=tmp_path / "settings")
    config_manager.save_config(AppSettings())
    controller = _make_controller(config_manager)

    store = CheckedSettingsStore()
    monkeypatch.setattr(controller, "_checked_store", lambda **_kwargs: store)
    monkeypatch.setattr(
        controller.registry,
        "upsert",
        MagicMock(side_effect=RuntimeError("registry install failed")),
    )
    monkeypatch.setattr(
        store,
        "restore",
        lambda *_args, **_kwargs: RollbackResult(
            False,
            "permission_denied",
            "Could not restore previous MCP settings",
        ),
    )

    with pytest.raises(ValueError, match="rollback_failure") as exc_info:
        controller.upsert_mcp_server(_proxy_server())

    assert getattr(exc_info.value, "rollback_failed", False) is True


@pytest.mark.timeout(60)
@pytest.mark.usefixtures("qapp")
def test_dialog_displays_distinct_safe_messages_for_primary_and_rollback_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """McpServersDialog catches both primary and rollback failures and shows distinct messages."""
    shown_messages: list[str] = []

    def fake_warning(_parent, _title: str, message: str) -> int:
        shown_messages.append(message)
        return 0

    monkeypatch.setattr(
        "pypost.ui.dialogs.mcp_servers_dialog.QMessageBox.warning",
        fake_warning,
    )

    class _FakeEditor:
        def __init__(self, config: McpServerConfiguration) -> None:
            self._config = config

        def exec(self) -> int:
            return 1

        def configuration(self) -> McpServerConfiguration:
            return self._config

        def library_selection(self):
            return None

    proxy_cfg = _proxy_server()
    monkeypatch.setattr(
        "pypost.ui.dialogs.mcp_servers_dialog._McpServerEditor",
        lambda **_kwargs: _FakeEditor(proxy_cfg),
    )

    # 1. Primary failure
    def save_primary_failure(_cfg: McpServerConfiguration) -> None:
        raise ValueError(
            "persistence_failure: Could not save MCP configuration at stage 'settings_save' "
            "because file permissions denied write access. Your previous settings were preserved."
        )

    dialog_primary = McpServersDialog(
        configurations=lambda: [],
        status_for=lambda _id: McpServerStatus(_id, "stopped"),
        save=save_primary_failure,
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
    dialog_primary._add()

    # 2. Rollback failure (RuntimeError must be caught by dialog without crashing)
    def save_rollback_failure(_cfg: McpServerConfiguration) -> None:
        raise RuntimeError(
            "rollback_failure: Saving MCP configuration failed at stage 'overlay_save', "
            "and automatic rollback also failed at stage 'rollback_settings'."
        )

    dialog_rollback = McpServersDialog(
        configurations=lambda: [],
        status_for=lambda _id: McpServerStatus(_id, "stopped"),
        save=save_rollback_failure,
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
    dialog_rollback._add()

    assert len(shown_messages) == 2
    assert "persistence_failure" in shown_messages[0]
    assert "rollback_failure" in shown_messages[1]
    assert shown_messages[0] != shown_messages[1]
