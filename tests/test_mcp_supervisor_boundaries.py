"""Isolated error boundaries in worker cleanup and message dispatch."""

from unittest.mock import Mock, patch

import pytest

from pypost.core import mcp_process_supervisor as supervisor

pytestmark = pytest.mark.timeout(10)


class WorkerDefect(Exception):
    """Unexpected programming error in a worker operation."""


def test_escalation_propagates_unexpected_termination_failure():
    process = Mock()
    process.is_alive.return_value = True
    process.terminate.side_effect = WorkerDefect("termination defect")

    with pytest.raises(WorkerDefect, match="termination defect"):
        supervisor._escalate_kill(process)


@pytest.fixture
def manager():
    with patch.object(supervisor.threading.Thread, "start"):
        manager = supervisor.McpProcessSupervisor(on_activity=Mock())
    manager._ctx = Mock()
    manager._ctx.Pipe.return_value = (Mock(), Mock())
    manager._start_reader = Mock()
    manager._send = Mock()
    manager._wait_started = Mock()
    manager._check_admission = Mock()
    return manager


@pytest.fixture
def record(manager):
    spec = supervisor._WorkerSpawnSpec("localhost", 8000, [], {}, set(), set())
    record = supervisor._WorkerRecord("sample", Mock(), Mock(), spec)
    manager._workers["sample"] = record
    return record


@pytest.mark.parametrize("error", [OSError, ValueError])
def test_closed_process_during_escalation(record, error):
    record.process.terminate.side_effect = error
    supervisor._escalate_kill(record.process)
    record.process.terminate.assert_called_once()


def test_reaper_logs_defect_and_releases_waiters(record, caplog):
    record.process.terminate.side_effect = WorkerDefect
    record.reaped.clear()
    supervisor._reap_condemned(record.process, supervisor._ExitSlot(), record.reaped)
    assert record.reaped.is_set()
    assert "mcp_worker_condemned_reap_error" in caplog.text
    assert "WorkerDefect" in caplog.text


@pytest.mark.parametrize("method", ["terminate", "kill"])
@pytest.mark.parametrize("error", [OSError, ValueError, WorkerDefect])
def test_stop_boundaries(manager, record, method, error):
    record.process.is_alive.side_effect = [True, True, True, False, False]
    operation = getattr(record.process, method)
    operation.side_effect = error
    if error is WorkerDefect:
        with pytest.raises(WorkerDefect):
            manager.stop_worker("sample", timeout=0)
    else:
        assert manager.stop_worker("sample", timeout=0)
    operation.assert_called_once()


@pytest.mark.parametrize("restart", [False, True])
@pytest.mark.parametrize("error", [OSError, WorkerDefect])
def test_child_pipe_cleanup(manager, record, restart, error):
    child = manager._ctx.Pipe.return_value[1]
    child.close.side_effect = error

    def start():
        if restart:
            return manager._spawn_restart_process(record, record.spec)
        manager.spawn_worker("new", **vars(record.spec))

    if error is WorkerDefect:
        with pytest.raises(WorkerDefect):
            start()
    else:
        start()
        manager._start_reader.assert_called_once()
    child.close.assert_called_once()


@pytest.mark.parametrize("error", [OSError, TypeError, WorkerDefect])
def test_reader_cleanup(manager, record, error):
    record.parent_conn.close.side_effect = error
    record.reader_thread = Mock()
    if error is WorkerDefect:
        with pytest.raises(WorkerDefect):
            manager._stop_reader(record)
    else:
        manager._stop_reader(record)
        assert record.reader_thread is None
    assert record.reader_stop.is_set()
    record.parent_conn.close.assert_called_once()


@pytest.mark.parametrize("error", [TypeError, ValueError, OverflowError])
def test_bad_entry_warning(manager, record, caplog, error):
    message = supervisor.make_message("ACTIVITY_RECORDED", entry={})
    with patch.object(supervisor, "decode_activity_entry", side_effect=error("CANARY")):
        manager._apply_ipc_message(record.instance_id, message)
    assert "mcp_worker_activity_decode_failed" in caplog.text
    assert "CANARY" not in caplog.text
    manager._on_activity.assert_not_called()


@pytest.mark.parametrize("during_decode", [True, False])
def test_private_activity_failure_allows_next_message(manager, record, caplog, during_decode):
    def fail_dispatch(*args):
        raise WorkerDefect("CANARY_ACTIVITY")

    message = supervisor.make_message("ACTIVITY_RECORDED", entry={})
    with patch.object(supervisor, "decode_activity_entry", return_value="entry") as decode:
        target = decode if during_decode else manager._on_activity
        target.side_effect = fail_dispatch
        manager._apply_ipc_message(record.instance_id, message)
        target.side_effect = None
        manager._apply_ipc_message(record.instance_id, message)
    assert "mcp_worker_activity_callback_failed" in caplog.text
    assert " in fail_dispatch" in caplog.text
    assert "CANARY_ACTIVITY" not in caplog.text
    manager._on_activity.assert_called_with("sample", "entry")
    assert manager._on_activity.call_count == (1 if during_decode else 2)


@pytest.mark.parametrize("during_start", [True, False])
def test_restart_defect_logs_traceback_and_exits_restart(manager, record, caplog, during_start):
    def fail_restart(*args):
        raise WorkerDefect("restart defect")

    record.restarting = True
    record.retry_count = manager._restart_policy.max_retries
    if during_start:
        manager._ctx.Process.return_value.start.side_effect = fail_restart
        expected = "mcp_worker_restart_process_start_failed instance_id=sample error=restart defect"
    else:
        manager._send.side_effect = fail_restart
    manager._attempt_restart(record)
    if not during_start:
        expected = (
            "mcp_worker_restart_start_send_failed instance_id=sample error=restart defect "
            f"execution_id={record.execution_id}"
        )
    assert expected in caplog.messages
    assert " in fail_restart" in caplog.text
    assert "mcp_worker_restart_exhausted" in caplog.text
    assert not record.restarting
    assert record.state == "failed"
