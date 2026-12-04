"""Comprehensive regression tests for safe MCP persistence diagnostics (PYPOST-1561)."""

from __future__ import annotations

import errno
import json
import logging
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from pypost.core.config_manager import ConfigManager
from pypost.core.local_overlay_manager import LocalOverlayManager
from pypost.core.mcp_server_registry import McpServerStatus
from pypost.models.models import Collection, Environment
from pypost.models.settings import AppSettings, McpServerConfiguration
from pypost.ui.dialogs.mcp_servers_dialog import McpServersDialog
from pypost.ui.mcp_persistence_transaction import (
    McpPersistenceError,
    classify_persistence_exception,
)
from pypost.ui.mcp_server_controller import (
    ConfigManagerSettingsStore,
    LibraryMcpSaveTransaction,
    McpServerSettingsController,
    RollbackResult,
)

pytestmark = pytest.mark.timeout(30)


def _proxy_server(
    instance_id: str = "srv-proxy",
    port: int = 1093,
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
    port: int = 1094,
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


def test_classify_persistence_exception_preserves_nested_cause_without_reading_str() -> None:
    """Exception classification inspects type/errno/cause only, never str(exc)."""

    class _ExplodingStrError(OSError):
        def __str__(self) -> str:
            raise AssertionError("str(exc) must never be called during classification")

    inner = json.JSONDecodeError("secret_payload_canary", "{}", 0)
    outer = _ExplodingStrError(errno.EACCES, "secret_outer_canary")
    outer.__cause__ = inner

    diag = classify_persistence_exception(outer, "settings_save")

    assert diag.stage == "settings_save"
    assert diag.category == "permission_denied"
    assert diag.failure_type == "_ExplodingStrError"
    assert diag.cause_type == "JSONDecodeError"
    assert diag.cause_category == "corrupt_config"
    assert diag.errno_name == "EACCES"


def test_save_config_strict_raises_without_logging_secret_while_save_config_swallows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """save_config_strict raises directly; save_config preserves fire-and-forget behavior."""
    config_manager = ConfigManager(config_dir=tmp_path / "settings")

    def fail_replace(_src, _dst):
        raise PermissionError("CANARY_STRICT_SECRET")

    monkeypatch.setattr("pypost.core.config_manager.os.replace", fail_replace)

    with caplog.at_level(logging.ERROR):
        with pytest.raises(PermissionError):
            config_manager.save_config_strict(AppSettings())
    assert "CANARY_STRICT_SECRET" not in caplog.text

    caplog.clear()
    with caplog.at_level(logging.ERROR):
        config_manager.save_config(AppSettings())
    assert "config_save_failed" in caplog.text


def test_overlay_unavailable_and_validation_errors_are_classified(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Missing overlay_manager or invalid overlay payload records distinct categories."""
    config_manager = ConfigManager(config_dir=tmp_path / "settings")
    previous = AppSettings()
    config_manager.save_config(previous)
    candidate = AppSettings(mcp_servers=[_library_server()])

    store_no_overlay = ConfigManagerSettingsStore(config_manager, overlay_manager=None)
    with caplog.at_level(logging.WARNING):
        res_unavail = store_no_overlay.commit(
            candidate,
            {"library_id": "lib-1", "secrets": {"api_key": "CANARY_OV_SECRET"}},
            previous,
        )
    assert res_unavail.committed is False
    assert res_unavail.stage == "overlay_save"
    assert res_unavail.category == "overlay_unavailable"
    assert "CANARY_OV_SECRET" not in res_unavail.safe_message
    assert "CANARY_OV_SECRET" not in caplog.text

    overlay_manager = LocalOverlayManager(tmp_path / "overlays")
    store_with_overlay = ConfigManagerSettingsStore(config_manager, overlay_manager)
    res_invalid = store_with_overlay.commit(
        candidate,
        {"library_id": 12345, "overrides": "not-a-dict"},
        previous,
    )
    assert res_invalid.committed is False
    assert res_invalid.stage == "overlay_validation"
    assert res_invalid.category == "validation_error"


def test_save_library_server_primary_and_rollback_failures_redact_secrets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """save_library_server surfaces McpPersistenceError for primary & rollback failures."""
    config_manager = ConfigManager(config_dir=tmp_path / "settings")
    config_manager.save_config(AppSettings())
    controller = _make_controller(config_manager)

    overlay_manager = LocalOverlayManager(tmp_path / "overlays")
    controller.registry.library_service.overlay_manager = overlay_manager

    selection = {
        "library_id": "lib-1",
        "manifest_id": "man-1",
        "path": "collections/lib-1.json",
        "index": 0,
    }
    handoff = {
        "overlay": {
            "library_id": "lib-1",
            "active_profile": "dev",
            "secrets": {"token": "CANARY_LIB_SECRET_001"},
        }
    }
    lib_cfg = _library_server()

    monkeypatch.setattr(
        "pypost.core.library_runtime_resolver.LibraryRuntimeResolver.resolve",
        lambda *_args, **_kwargs: handoff,
    )
    monkeypatch.setattr(
        controller.registry,
        "validate_library_candidate",
        lambda *_args, **_kwargs: None,
    )

    # 1. Primary failure in overlay_save (succeeds on rollback)
    original_save_overlay = overlay_manager.save_overlay
    save_calls = 0

    def fail_first_overlay_save(overlay):
        nonlocal save_calls
        save_calls += 1
        if save_calls == 1:
            raise PermissionError("denied CANARY_LIB_ERR_002")
        return original_save_overlay(overlay)

    monkeypatch.setattr(overlay_manager, "save_overlay", fail_first_overlay_save)
    with caplog.at_level(logging.WARNING):
        with pytest.raises(McpPersistenceError, match="persistence_failure") as exc_info:
            controller.save_library_server(lib_cfg, selection, handoff)

    assert exc_info.value.stage == "overlay_save"
    assert exc_info.value.category == "permission_denied"
    assert exc_info.value.rollback_failed is False
    assert "CANARY_LIB_SECRET_001" not in str(exc_info.value)
    assert "CANARY_LIB_ERR_002" not in str(exc_info.value)
    assert "CANARY_LIB_SECRET_001" not in caplog.text
    assert "CANARY_LIB_ERR_002" not in caplog.text

    # 2. Registry install failure + rollback failure
    monkeypatch.setattr(overlay_manager, "save_overlay", original_save_overlay)
    monkeypatch.setattr(
        controller.registry,
        "install_library_candidate",
        MagicMock(side_effect=RuntimeError("install failed CANARY_INSTALL_ERR")),
    )
    monkeypatch.setattr(
        LibraryMcpSaveTransaction,
        "rollback",
        lambda _self: RollbackResult(
            False,
            "rollback_failure",
            "Could not restore state",
            stage="rollback_settings",
            failure_type="OSError",
        ),
    )

    caplog.clear()
    with caplog.at_level(logging.WARNING):
        with pytest.raises(McpPersistenceError, match="rollback_failure") as rb_exc:
            controller.save_library_server(lib_cfg, selection, handoff)

    assert rb_exc.value.rollback_failed is True
    assert rb_exc.value.stage == "rollback_settings"
    assert "CANARY_LIB_SECRET_001" not in str(rb_exc.value)
    assert "CANARY_INSTALL_ERR" not in str(rb_exc.value)


def test_journal_recovery_failure_logs_sanitized_warning(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Corrupt journal during _recover_pending logs sanitized stage/category/type only."""
    config_dir = tmp_path / "settings"
    config_dir.mkdir(parents=True, exist_ok=True)
    journal_path = config_dir / ".mcp-library-save-journal.json"
    journal_path.write_text("{corrupt CANARY_JOURNAL_SECRET", encoding="utf-8")

    config_manager = ConfigManager(config_dir=config_dir)
    with caplog.at_level(logging.WARNING):
        ConfigManagerSettingsStore(config_manager)

    assert "mcp_journal_recovery_failed" in caplog.text
    assert "stage=journal_recovery" in caplog.text
    assert "category=corrupt_config" in caplog.text
    assert "CANARY_JOURNAL_SECRET" not in caplog.text


@pytest.mark.timeout(60)
@pytest.mark.usefixtures("qapp")
def test_dialog_edit_handles_primary_and_rollback_errors_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """McpServersDialog._edit catches both McpPersistenceError and RuntimeError safely."""
    shown_messages: list[str] = []
    monkeypatch.setattr(
        "pypost.ui.dialogs.mcp_servers_dialog.QMessageBox.warning",
        lambda _parent, _title, msg: shown_messages.append(msg) or 0,
    )

    proxy_cfg = _proxy_server()

    class _FakeEditor:
        def exec(self) -> int:
            return 1

        def configuration(self) -> McpServerConfiguration:
            return proxy_cfg

        def library_selection(self):
            return None

    monkeypatch.setattr(
        "pypost.ui.dialogs.mcp_servers_dialog._McpServerEditor",
        lambda **_kwargs: _FakeEditor(),
    )

    def fail_edit(_cfg: McpServerConfiguration) -> None:
        raise McpPersistenceError(
            "rollback_failure: Saving MCP configuration failed at stage 'settings_save'",
            category="rollback_failure",
            stage="rollback_settings",
            failure_type="OSError",
            rollback_failed=True,
        )

    dialog = McpServersDialog(
        configurations=lambda: [proxy_cfg],
        status_for=lambda _id: McpServerStatus(_id, "stopped"),
        save=fail_edit,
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
    dialog._edit()

    assert len(shown_messages) == 1
    assert "rollback_failure" in shown_messages[0]
