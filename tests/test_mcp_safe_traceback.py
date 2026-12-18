"""Regression coverage for secret-free MCP persistence tracebacks."""

from unittest.mock import Mock, patch

import pytest

from pypost.core.safe_traceback import safe_traceback
from pypost.ui.mcp_persistence_transaction import (
    ConfigManagerSettingsStore,
    LibraryMcpSaveTransaction,
    LocalLibraryOverlay,
    RollbackResult,
    SaveResult,
    classify_persistence_exception,
    log_persistence_stage_failure,
)

pytestmark = pytest.mark.timeout(10)


def test_stage_warning_names_failing_function_without_secret(caplog):
    def fail_settings_write():
        raise OSError("CANARY_SETTINGS_TOKEN")

    try:
        fail_settings_write()
    except OSError as exc:
        log_persistence_stage_failure(classify_persistence_exception(exc, "settings_save"))

    assert "mcp_persistence_stage_failed" in caplog.text
    assert "CANARY_SETTINGS_TOKEN" not in caplog.text
    assert "fail_settings_write" in caplog.text


def test_trace_never_reads_payloads():
    class SensitiveError(Exception):
        def __str__(self):
            raise AssertionError("message was read")

        def __repr__(self):
            raise AssertionError("repr was read")

    def fail():
        token = "CANARY_LOCAL"
        raise SensitiveError("CANARY_SOURCE", token) from ValueError("CANARY_CAUSE")

    with pytest.raises(SensitiveError) as caught:
        fail()
    caught.value.add_note("CANARY_NOTE")
    trace = safe_traceback(caught.value)
    assert "CANARY" not in trace
    assert "SensitiveError at " in trace
    assert " in fail " in trace
    assert "ValueError at <no frames>" in trace
    assert len(trace.splitlines()) == 1


@pytest.mark.parametrize("mode", ["implicit", "explicit", "suppressed"])
def test_visible_cause(mode):
    with pytest.raises(TypeError) as caught:
        try:
            raise OSError("CANARY_CONTEXT")
        except OSError:
            if mode == "explicit":
                raise TypeError from KeyError("CANARY_EXPLICIT")
            if mode == "suppressed":
                raise TypeError from None
            raise TypeError
    trace = safe_traceback(caught.value)
    assert ("OSError" in trace) == (mode == "implicit")
    assert ("KeyError" in trace) == (mode == "explicit")
    assert "CANARY" not in trace


def test_cycle_missing_frames_group_and_depth():
    error = ValueError()
    assert safe_traceback(error) == "ValueError at <no frames>"
    error.__context__ = error
    assert safe_traceback(error) == "ValueError at <no frames>"
    group = ExceptionGroup("CANARY_GROUP", [error])
    assert safe_traceback(group) == "ExceptionGroup at <no frames>"
    error.__context__ = KeyError()
    error.__context__.__context__ = OSError()
    error.__context__.__context__.__context__ = RuntimeError()
    assert safe_traceback(error).endswith("OSError at <no frames>")


def test_trace_keeps_last_twenty_locations():
    def recurse(depth):
        if depth:
            recurse(depth - 1)
        else:
            raise ValueError

    with pytest.raises(ValueError) as caught:
        recurse(25)
    trace = safe_traceback(caught.value)
    assert trace.count(" in recurse") == 20
    assert "test_trace_keeps" not in trace


@pytest.fixture
def store(tmp_path):
    manager = Mock(config_dir=tmp_path)
    manager.load_config_strict.return_value = {}
    adapter = ConfigManagerSettingsStore(manager, Mock())
    adapter._stage_journal = Mock(return_value={})
    adapter.restore = Mock(return_value=RollbackResult(True))
    return adapter


def fail_operation(*args, **kwargs):
    raise OSError("CANARY_OPERATION")


def assert_safe_warning(caplog, event, stage):
    assert "CANARY" not in caplog.text
    assert any(
        f"{event} stage={stage} " in msg and " in fail_operation" in msg
        for msg in caplog.messages
    )


@pytest.mark.parametrize("stage", [
    "journal_staging", "settings_save", "settings_readback",
    "overlay_validation", "overlay_save", "overlay_readback",
])
def test_commit_logs_safe_stage_failure(store, caplog, monkeypatch, stage):
    targets = {
        "journal_staging": (store, "_stage_journal"),
        "settings_save": (store, "_save_settings_strict"),
        "settings_readback": (store.config_manager, "load_config_strict"),
        "overlay_validation": (LocalLibraryOverlay, "model_validate"),
        "overlay_save": (store.overlay_manager, "save_overlay"),
        "overlay_readback": (store.overlay_manager, "get_overlay"),
    }
    monkeypatch.setattr(*targets[stage], fail_operation)
    result = store.commit({}, {"library_id": "sample"}, {})
    assert not result.committed
    assert "fail_operation" not in repr(result)
    assert_safe_warning(caplog, "mcp_persistence_stage_failed", stage)


@pytest.mark.parametrize("outer", [True, False])
def test_store_rollback_failure(store, caplog, outer):
    if outer:
        store.restore = fail_operation
        result = store._rollback_on_commit_failure({}, None, {})
    else:
        store._save_settings_strict = fail_operation
        result = ConfigManagerSettingsStore.restore(store, {})
    assert not result.restored
    assert "fail_operation" not in repr(result)
    assert_safe_warning(caplog, "mcp_library_save_rollback_failed", "rollback_settings")


@pytest.mark.parametrize("rollback", [True, False])
def test_transaction_failure(caplog, rollback):
    adapter = Mock(handles_overlay=False)
    adapter.commit.return_value = SaveResult(True)
    adapter.restore.return_value = RollbackResult(True)
    manager = Mock()
    manager.save_overlay = fail_operation
    transaction = LibraryMcpSaveTransaction(
        store=adapter, previous={}, candidate={}, overlay={"library_id": "sample"},
        overlay_manager=manager, overlay_snapshot={"library_id": "sample"},
    )
    if rollback:
        assert not transaction.rollback().restored
        assert_safe_warning(caplog, "mcp_library_save_rollback_failed", "rollback_overlay")
    else:
        assert not transaction.commit().committed
        assert_safe_warning(caplog, "mcp_persistence_stage_failed", "overlay_save")


@pytest.mark.parametrize("cleanup", [False, True])
def test_journal_error_boundary(store, caplog, cleanup):
    store._journal_path.touch()
    target = "_clear_journal" if cleanup else "_read_journal"

    def run():
        if cleanup:
            store._clear_journal_best_effort({})
        else:
            store._recover_pending()

    setattr(store, target, fail_operation)
    run()
    assert_safe_warning(caplog, "mcp_journal_recovery_failed", "journal_recovery")
    setattr(store, target, Mock(side_effect=RuntimeError))
    with pytest.raises(RuntimeError):
        run()


def test_excessive_journal_nesting_is_recoverable(store, caplog):
    store._journal_path.write_text("[" * 5000 + "]" * 5000, encoding="utf-8")
    store._recover_pending()
    assert store._journal_path.exists()
    assert "mcp_journal_recovery_failed" in caplog.text
    with patch("pypost.ui.mcp_persistence_transaction.json.loads", side_effect=RecursionError):
        store._recover_pending()
    assert "RecursionError" in caplog.text
    assert "failure_type=ValueError" in caplog.text


def test_settings_comparison_error_boundary(store):
    store.config_manager.load_config_strict.side_effect = OSError
    assert not store._settings_match_expected({})
    store.config_manager.load_config_strict.side_effect = RuntimeError
    with pytest.raises(RuntimeError):
        store._settings_match_expected({})
    store._save_settings_strict = fail_operation
    with pytest.raises(RuntimeError):
        store.commit({}, None, {})
    store.restore.assert_called_once_with({}, None)
