"""Reference resolution and process recovery at MCP registry boundaries."""

from unittest.mock import Mock, patch

import pytest

from pypost.core.mcp_server_registry import MCPServerRegistry, ProcessServerRunner
from pypost.models.settings import McpServerConfiguration
from tests.helpers.mcp_dialogs import make_servers_dialog

pytestmark = pytest.mark.timeout(15)


def config(key="first"):
    return McpServerConfiguration(
        id=key, port=8100 if key == "first" else 8101, library_id=key, manifest_id="sample",
        library_collection_path="items.yaml", library_collection_index=0,
    )


@pytest.fixture
def registry(tmp_path):
    service = Mock()
    service.get_connection.side_effect = lambda key: tmp_path / key
    service.resolve_path.side_effect = lambda root: root
    registry = MCPServerRegistry(library_service=service)
    for key in ("first", "second"):
        root = tmp_path / key
        root.mkdir()
        (root / "pypost-library.yaml").write_text(
            "id: sample\nname: Sample\ncollections: [items.yaml]\n", encoding="utf-8"
        )
        (root / "items.yaml").write_text("id: sample\nname: Sample\n", encoding="utf-8")
        registry.upsert(config(key))
    return registry


@pytest.mark.parametrize("filename", ["pypost-library.yaml", "items.yaml"])
@pytest.mark.parametrize("data", [b"!!bool maybe", b"\xff"])
def test_bad_first_library_does_not_interrupt_reconciliation(registry, tmp_path, filename, data):
    (tmp_path / "first" / filename).write_bytes(data)
    registry.library_service.resolve_path.reset_mock()
    assert registry.reconcile_references()
    assert registry.status("first").state == "failed"
    assert "library collection" in registry.status("first").message
    assert registry.status("second").state != "failed"
    assert registry.library_service.resolve_path.call_count == 2


@pytest.mark.parametrize("target", [
    "pypost.core.library_manifest.find_and_read_manifest",
    "pypost.core.collection_serializer.read_collection_file",
])
def test_unexpected_library_failure_propagates(registry, target):
    with patch(target, side_effect=RuntimeError("defect")), pytest.raises(RuntimeError):
        registry._ordinary_library_collection_resolves(config())


@pytest.mark.parametrize("source", ["missing", "manifest", "collection"])
def test_server_table_retains_library_row(qapp, registry, tmp_path, source):
    from pypost.core.collection_serializer import read_collection_file
    from pypost.core.library_manifest import find_and_read_manifest

    root = tmp_path / "first"
    manifest = root / "pypost-library.yaml"
    if source == "missing":
        manifest.unlink()
    else:
        target = manifest if source == "manifest" else root / "items.yaml"
        target.write_text("!!bool maybe", encoding="utf-8")

    def read_entries(key):
        find_and_read_manifest(root)
        read_collection_file(root / "items.yaml")
        return []

    service = Mock()
    service.list_manifest_collections.side_effect = read_entries
    dialog = make_servers_dialog(
        configurations=lambda: [config()], status_for=registry.status, library_service=service,
        save=Mock(), remove=Mock(), start=Mock(), stop=Mock(), activity=Mock(),
        collections=list, environments=list, legacy_environment=lambda: None,
        legacy_host="localhost", legacy_port=8100,
    )
    try:
        assert "items.yaml" in dialog._table.item(0, 4).text()
        service.list_manifest_collections.assert_called_once_with("first")
    finally:
        dialog.close()


def fail_operation(*args):
    raise RuntimeError("CANARY_REGISTRY")


def assert_diagnostic(caplog, event):
    assert "CANARY_REGISTRY" not in caplog.text
    assert any(msg.startswith(event) and " in fail_operation" in msg for msg in caplog.messages)


def test_failed_start_reports_location(registry, caplog):
    runner = Mock()
    runner.start.side_effect = fail_operation
    registry._install_process_runner = Mock(return_value=runner)
    registry._start_process_runner("first", config(), ([], {}, set(), set()))
    assert registry.status("first").state == "failed"
    assert_diagnostic(caplog, "mcp_registry_process_start_failed")


def test_failed_reclaim_queues_cleanup(registry, caplog):
    runner = Mock()
    runner.stop.side_effect = fail_operation
    assert not registry._reclaim_process_candidate("first", runner)
    assert runner in registry._process_cleanup["first"]
    assert_diagnostic(caplog, "mcp_registry_reclaim_failed")


def test_failed_reconfiguration_attempts_recovery(registry, caplog):
    previous, candidate, recovery = Mock(), Mock(), Mock()
    previous.start_snapshot.configuration = config()
    previous.is_running.return_value = previous.worker_is_alive.return_value = False
    candidate.start.side_effect = recovery.start.side_effect = fail_operation
    registry._active_process_runner = Mock(return_value=previous)
    registry._new_process_runner = Mock(side_effect=[candidate, recovery])
    registry._reconfigure_process("first", config(), ([], {}, set(), set()))
    recovery.start.assert_called_once_with(previous.start_snapshot)
    candidate.stop.assert_called_once()
    recovery.stop.assert_called_once()
    assert registry.status("first").state == "failed"
    assert_diagnostic(caplog, "mcp_registry_reconfigure_failed")
    assert_diagnostic(caplog, "mcp_registry_restore_failed")


def test_failed_refresh_leaves_peer_available(registry, caplog):
    registry._runtime_inputs = Mock(return_value=([], {}, set(), set()))
    first, second = Mock(spec=ProcessServerRunner), Mock(spec=ProcessServerRunner)
    first.update_variables.side_effect = fail_operation
    registry._runners.update(first=first, second=second)
    for key in ("first", "second"):
        registry._set_status(key, "running")
    registry.refresh_collection("items.yaml")
    second.update_variables.assert_called_once()
    assert registry.status("first").state == "failed"
    assert_diagnostic(caplog, "mcp_registry_refresh_collection_variables_failed")
