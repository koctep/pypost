"""Offline Git library & subprocess execution_id propagation tests (PYPOST-1745)."""

from __future__ import annotations

import logging
import os
import re
import select
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from pypost.core.cancellation import CancellationTokenSource, OperationCancelledError
from pypost.core.execution_context import execution_context, get_execution_id
from pypost.core.git_service import GitLibraryService
from pypost.core.library_connection_store import LibraryConnectionStore
from pypost.core.library_manager_service import LibraryManagerService
from pypost.core.local_overlay_manager import LocalOverlayManager
from pypost.models.git_library import GitDiagnosticError, GitDiagnosticErrorCode

pytestmark = pytest.mark.timeout(30)

_require_git = pytest.mark.skipif(
    shutil.which("git") is None,
    reason="git executable not available",
)
_require_posix = pytest.mark.skipif(
    sys.platform == "win32",
    reason="POSIX FIFO and process-group cancellation semantics required",
)

_LOGGER_LMS = "pypost.core.library_manager_service"
_LOGGER_GIT = "pypost.core.git_service"

_HEX_EID_RE = re.compile(r"(?:^|\s)execution_id=([0-9a-f]{16})(?:\s|$)")
_RAW_EID_RE = re.compile(r"(?:^|\s)execution_id=(\S+)")
_SPAWN_RE = re.compile(
    r"git_subprocess_spawned subcommand=(\S+) pid=(\d+) execution_id=([0-9a-f]{16})(?:\s|$)"
)
_TERMINATED_RE = re.compile(
    r"git_process_tree_terminated pid=(\d+) escalated=(True|False) "
    r"execution_id=([0-9a-f]{16})(?:\s|$)"
)
_ESCALATED_RE = re.compile(
    r"git_process_tree_kill_escalated pid=(\d+) grace_s=\S+ "
    r"execution_id=([0-9a-f]{16})(?:\s|$)"
)


class _IsolatedLogCaptureHandler(logging.Handler):
    """In-memory handler that captures formatted records without propagating to root."""

    def __init__(self, level: int) -> None:
        super().__init__(level)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        record.message = record.getMessage()
        self.records.append(record)


@contextmanager
def _capture_isolated_logs(
    logger_name: str,
    *,
    level: int = logging.DEBUG,
) -> Iterator[list[logging.LogRecord]]:
    """Capture logs on one logger with propagation disabled to avoid root ERROR drift."""
    target_logger = logging.getLogger(logger_name)
    handler = _IsolatedLogCaptureHandler(level)
    previous_propagate = target_logger.propagate
    previous_level = target_logger.level
    target_logger.addHandler(handler)
    target_logger.propagate = False
    if previous_level == logging.NOTSET or previous_level > level:
        target_logger.setLevel(level)
    try:
        yield handler.records
    finally:
        target_logger.removeHandler(handler)
        target_logger.propagate = previous_propagate
        target_logger.setLevel(previous_level)


def _run_git_cmd(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run a local git command during offline test fixture setup."""
    env = dict(os.environ)
    env["GIT_AUTHOR_NAME"] = "PyPost Test"
    env["GIT_AUTHOR_EMAIL"] = "test@pypost.local"
    env["GIT_COMMITTER_NAME"] = "PyPost Test"
    env["GIT_COMMITTER_EMAIL"] = "test@pypost.local"
    return subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
        env=env,
        timeout=15.0,
    )


def _push_upstream_commit(
    seed_worktree: Path,
    relative_file: str,
    content: str,
    message: str,
) -> None:
    """Create and push a real commit from the seed worktree into the local bare remote."""
    target = seed_worktree / relative_file
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    _run_git_cmd(["add", "."], cwd=seed_worktree)
    _run_git_cmd(["commit", "-m", message], cwd=seed_worktree)
    _run_git_cmd(["push", "origin", "main"], cwd=seed_worktree)


@pytest.fixture
def local_bare_git_remote(tmp_path: Path) -> tuple[Path, Path]:
    """Create an offline local bare remote and a seeded worktree with a valid manifest."""
    bare_origin = tmp_path / "origin.git"
    bare_origin.mkdir(parents=True)
    _run_git_cmd(["init", "--bare", "-b", "main"], cwd=bare_origin)

    seed_worktree = tmp_path / "seed_worktree"
    seed_worktree.mkdir(parents=True)
    _run_git_cmd(["init", "-b", "main"], cwd=seed_worktree)
    _run_git_cmd(["remote", "add", "origin", str(bare_origin)], cwd=seed_worktree)

    (seed_worktree / "pypost-library.yaml").write_text(
        (
            "id: sample-corr-lib\n"
            "name: Sample Correlation Library\n"
            "version: 1.0.0\n"
            "collections:\n"
            "  - collections/payments.yaml\n"
        ),
        encoding="utf-8",
    )
    collections_dir = seed_worktree / "collections"
    collections_dir.mkdir(parents=True)
    (collections_dir / "payments.yaml").write_text(
        "id: col-payments\nname: Payments\nrequests: []\n",
        encoding="utf-8",
    )
    _run_git_cmd(["add", "."], cwd=seed_worktree)
    _run_git_cmd(["commit", "-m", "Initial manifest commit"], cwd=seed_worktree)
    _run_git_cmd(["push", "-u", "origin", "main"], cwd=seed_worktree)

    return bare_origin, seed_worktree


def _make_library_manager(tmp_path: Path) -> LibraryManagerService:
    """Build a real offline LibraryManagerService rooted under tmp_path."""
    git_service = GitLibraryService(base_dir=tmp_path / "libraries")
    connection_store = LibraryConnectionStore(
        path=tmp_path / "library_connections.json",
    )
    overlay_manager = LocalOverlayManager(base_dir=tmp_path / "overlays")
    manager = LibraryManagerService(
        git_service=git_service,
        connection_store=connection_store,
        overlay_manager=overlay_manager,
        include_predefined=False,
    )
    # Pre-existing LibraryConnectionStore.add() calls load() with legacy_base_dir,
    # which discovers the just-cloned directory and raises "already connected".
    # Clearing legacy_base_dir avoids that unrelated store bug while list_connections()
    # still passes legacy_base_dir explicitly.
    manager.connection_store.legacy_base_dir = None
    return manager


def _extract_hex_execution_id(message: str) -> str | None:
    """Extract a 16-hex execution_id token from a log message, if present."""
    match = _HEX_EID_RE.search(message)
    return match.group(1) if match else None


def _extract_raw_execution_id(message: str) -> str | None:
    """Extract the raw execution_id token value (including '-') from a log message."""
    match = _RAW_EID_RE.search(message)
    return match.group(1) if match else None


def _assert_correlated_events(
    records: list[logging.LogRecord],
    expected_events: list[tuple[str, str]],
) -> str:
    """Assert every expected event exists and all share one identical 16-hex execution_id."""
    extracted_ids: set[str] = set()
    for logger_name, fragment in expected_events:
        matched = [
            record
            for record in records
            if record.name == logger_name and fragment in record.message
        ]
        assert matched, f"Expected log event {fragment!r} on logger {logger_name!r}"
        for record in matched:
            eid = _extract_hex_execution_id(record.message)
            assert eid is not None, (
                f"Expected 16-hex execution_id on {logger_name} {fragment!r}; "
                f"got: {record.message!r}"
            )
            extracted_ids.add(eid)

    assert len(extracted_ids) == 1, (
        f"Expected identical execution_id across all events, got: {sorted(extracted_ids)}"
    )
    single_eid = next(iter(extracted_ids))
    assert re.fullmatch(r"[0-9a-f]{16}", single_eid) is not None
    return single_eid


def _assert_spawn_records(
    records: list[logging.LogRecord],
    expected_eid: str,
    required_subcommands: set[str],
) -> list[tuple[str, int]]:
    """Verify every git_subprocess_spawned log has valid subcommand, integer pid, and eid."""
    spawn_records = [
        record
        for record in records
        if record.name == _LOGGER_GIT and "git_subprocess_spawned" in record.message
    ]
    assert spawn_records, "Expected at least one git_subprocess_spawned log record"
    parsed: list[tuple[str, int]] = []
    for record in spawn_records:
        match = _SPAWN_RE.search(record.message)
        assert match is not None, f"Malformed git_subprocess_spawned log: {record.message!r}"
        subcommand, pid_str, eid = match.group(1), match.group(2), match.group(3)
        pid = int(pid_str)
        assert pid > 0
        assert eid == expected_eid, (
            f"Expected git_subprocess_spawned execution_id={expected_eid}, "
            f"got {eid!r} in {record.message!r}"
        )
        parsed.append((subcommand, pid))

    seen_subcommands = {sub for sub, _pid in parsed}
    missing = required_subcommands - seen_subcommands
    assert not missing, (
        f"Expected spawned subcommands {sorted(required_subcommands)}, "
        f"missing {sorted(missing)} (seen {sorted(seen_subcommands)})"
    )
    return parsed


def _write_blocking_stub(
    script_path: Path,
    fifo_path: Path,
    *,
    ignore_sigterm: bool = False,
) -> Path:
    """Write a tiny executable Python stub that reports its PID to a FIFO then blocks."""
    sig_line = "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n" if ignore_sigterm else ""
    script_path.write_text(
        (
            f"#!{sys.executable}\n"
            "import os\n"
            "import signal\n"
            "import threading\n"
            f"{sig_line}"
            f"with open({str(fifo_path)!r}, 'w', encoding='utf-8') as handle:\n"
            "    handle.write(f'{os.getpid()}\\n')\n"
            "    handle.flush()\n"
            "threading.Event().wait(10.0)\n"
        ),
        encoding="utf-8",
    )
    script_path.chmod(0o755)
    return script_path


def _read_pid_from_fifo(fifo_fd: int, *, timeout: float = 5.0) -> int:
    """Wait bounded via select() for a child stub to write its PID into a FIFO."""
    ready, _, _ = select.select([fifo_fd], [], [], timeout)
    assert ready, f"Timed out after {timeout}s waiting for child stub PID on FIFO"
    raw = os.read(fifo_fd, 64).decode("utf-8").strip()
    assert raw, "Received empty PID payload from child stub FIFO"
    return int(raw.splitlines()[0])


@_require_git
def test_library_manager_clone_and_pull_share_single_execution_id_across_subprocesses(
    tmp_path: Path,
    local_bare_git_remote: tuple[Path, Path],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Managed clone and pull each share one 16-hex execution_id across all nested hops."""
    bare_origin, seed_worktree = local_bare_git_remote
    manager = _make_library_manager(tmp_path)
    assert get_execution_id() is None

    with caplog.at_level(logging.DEBUG, logger="pypost"):
        clone_result = manager.clone(url=str(bare_origin), library_id="lib-corr")

    assert clone_result.success is True
    assert get_execution_id() is None

    eid_clone = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_LMS, "library_operation_started operation=clone library_id=lib-corr"),
            (_LOGGER_GIT, "git_clone_started"),
            (_LOGGER_GIT, "git_subprocess_spawned"),
            (_LOGGER_GIT, "git_manifest_discovery_started"),
            (_LOGGER_GIT, "git_manifest_discovered"),
            (_LOGGER_GIT, "git_clone_success"),
        ],
    )
    _assert_spawn_records(caplog.records, eid_clone, {"clone"})

    _push_upstream_commit(
        seed_worktree,
        "collections/refunds.yaml",
        "id: col-refunds\nname: Refunds\nrequests: []\n",
        "Add refunds collection",
    )
    record = manager.get_connection("lib-corr")
    assert record is not None
    caplog.clear()

    with caplog.at_level(logging.DEBUG, logger="pypost"):
        pull_result = manager.pull(record)

    assert pull_result.success is True
    assert get_execution_id() is None

    eid_pull = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_LMS, "library_operation_started operation=pull library_id=lib-corr"),
            (_LOGGER_GIT, "git_pull_started"),
            (_LOGGER_GIT, "git_check_dirty_started"),
            (_LOGGER_GIT, "git_dirty_tree_clean"),
            (_LOGGER_GIT, "git_subprocess_spawned"),
            (_LOGGER_GIT, "git_pull_success"),
        ],
    )
    _assert_spawn_records(caplog.records, eid_pull, {"status", "pull"})
    assert eid_clone != eid_pull


@_require_git
def test_consecutive_library_manager_operations_mint_distinct_ids_and_correlate_nested_calls(
    tmp_path: Path,
    local_bare_git_remote: tuple[Path, Path],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Consecutive clone, status, pull, and delete mint distinct IDs and correlate nesting."""
    bare_origin, seed_worktree = local_bare_git_remote
    manager = _make_library_manager(tmp_path)

    with caplog.at_level(logging.DEBUG, logger="pypost"):
        clone_res = manager.clone(url=str(bare_origin), library_id="lib-seq")
    assert clone_res.success is True
    assert get_execution_id() is None
    eid_clone = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_LMS, "library_operation_started operation=clone library_id=lib-seq"),
            (_LOGGER_GIT, "git_clone_started"),
            (_LOGGER_GIT, "git_subprocess_spawned"),
            (_LOGGER_GIT, "git_clone_success"),
        ],
    )

    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger="pypost"):
        snapshot = manager.status("lib-seq")
    assert snapshot.library_id == "lib-seq"
    assert get_execution_id() is None
    eid_status = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_LMS, "library_operation_started operation=status library_id=lib-seq"),
            (_LOGGER_LMS, "library_manager_get_connection_lookup stable_id=lib-seq"),
            (_LOGGER_LMS, "library_operation_started operation=inspect library_id=lib-seq"),
            (_LOGGER_GIT, "git_status_started"),
            (_LOGGER_GIT, "git_subprocess_spawned"),
            (_LOGGER_GIT, "git_status_completed"),
        ],
    )

    _push_upstream_commit(
        seed_worktree,
        "collections/invoices.yaml",
        "id: col-invoices\nname: Invoices\nrequests: []\n",
        "Add invoices collection",
    )
    record = manager.get_connection("lib-seq")
    assert record is not None

    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger="pypost"):
        pull_res = manager.pull(record)
    assert pull_res.success is True
    assert get_execution_id() is None
    eid_pull = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_LMS, "library_operation_started operation=pull library_id=lib-seq"),
            (_LOGGER_GIT, "git_pull_started"),
            (_LOGGER_GIT, "git_check_dirty_started"),
            (_LOGGER_GIT, "git_subprocess_spawned"),
            (_LOGGER_GIT, "git_pull_success"),
        ],
    )

    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger="pypost"):
        deleted = manager.delete(record, confirmed=True)
    assert deleted is True
    assert get_execution_id() is None
    eid_delete = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_LMS, "library_operation_started operation=delete library_id=lib-seq"),
            (_LOGGER_LMS, "library_manager_get_connection_lookup stable_id=lib-seq"),
            (_LOGGER_GIT, "git_library_deleted"),
        ],
    )

    assert len({eid_clone, eid_status, eid_pull, eid_delete}) == 4


@_require_git
def test_direct_git_service_calls_mint_distinct_ids_and_inherit_outer_context(
    tmp_path: Path,
    local_bare_git_remote: tuple[Path, Path],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Direct *_at calls mint distinct IDs, reset on error, and inherit outer context."""
    bare_origin, seed_worktree = local_bare_git_remote
    service = GitLibraryService(base_dir=tmp_path / "libraries")
    clone_res = service.clone(url=str(bare_origin), library_id="lib-direct")
    assert clone_res.success is True
    repo_path = clone_res.repo_path

    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=_LOGGER_GIT):
        is_dirty, _files = service.check_dirty_at(repo_path, "lib-direct")
    assert is_dirty is False
    assert get_execution_id() is None
    eid_dirty = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_GIT, "git_check_dirty_started"),
            (_LOGGER_GIT, "git_subprocess_spawned"),
            (_LOGGER_GIT, "git_dirty_tree_clean"),
        ],
    )
    _assert_spawn_records(caplog.records, eid_dirty, {"status"})

    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=_LOGGER_GIT):
        branches = service.list_branches_at(repo_path, "lib-direct")
    assert any(branch.short_name == "main" for branch in branches)
    assert get_execution_id() is None
    eid_branches = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_GIT, "git_list_branches_started"),
            (_LOGGER_GIT, "git_subprocess_spawned"),
            (_LOGGER_GIT, "git_list_branches_completed"),
        ],
    )
    _assert_spawn_records(caplog.records, eid_branches, {"branch"})

    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=_LOGGER_GIT):
        status = service.status_at(repo_path, "lib-direct")
    assert status.current_branch == "main"
    assert get_execution_id() is None
    eid_status = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_GIT, "git_status_started"),
            (_LOGGER_GIT, "git_subprocess_spawned"),
            (_LOGGER_GIT, "git_status_completed"),
        ],
    )
    _assert_spawn_records(caplog.records, eid_status, {"rev-parse", "status"})

    _push_upstream_commit(
        seed_worktree,
        "collections/webhooks.yaml",
        "id: col-webhooks\nname: Webhooks\nrequests: []\n",
        "Add webhooks collection",
    )
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=_LOGGER_GIT):
        pull_res = service.pull_at(repo_path, "lib-direct")
    assert pull_res.success is True
    assert get_execution_id() is None
    eid_pull = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_GIT, "git_pull_started"),
            (_LOGGER_GIT, "git_check_dirty_started"),
            (_LOGGER_GIT, "git_dirty_tree_clean"),
            (_LOGGER_GIT, "git_subprocess_spawned"),
            (_LOGGER_GIT, "git_pull_success"),
        ],
    )
    _assert_spawn_records(caplog.records, eid_pull, {"status", "pull"})

    assert len({eid_dirty, eid_branches, eid_status, eid_pull}) == 4

    # Dirty working tree forces GitDiagnosticError and must still reset context cleanly.
    tracked_file = repo_path / "collections" / "payments.yaml"
    original_content = tracked_file.read_text(encoding="utf-8")
    tracked_file.write_text("id: col-payments\nname: Dirty\nrequests: []\n", encoding="utf-8")
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=_LOGGER_GIT):
        with pytest.raises(GitDiagnosticError) as exc_info:
            service.pull_at(repo_path, "lib-direct")
    assert exc_info.value.code == GitDiagnosticErrorCode.DIRTY_WORKING_TREE
    assert get_execution_id() is None
    eid_dirty_pull = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_GIT, "git_pull_started"),
            (_LOGGER_GIT, "git_check_dirty_started"),
            (_LOGGER_GIT, "git_dirty_tree_detected"),
            (_LOGGER_GIT, "git_pull_blocked_dirty_tree"),
            (_LOGGER_GIT, "git_subprocess_spawned"),
        ],
    )
    assert eid_dirty_pull not in {eid_dirty, eid_branches, eid_status, eid_pull}

    tracked_file.write_text(original_content, encoding="utf-8")

    # Outer execution_context must be inherited across multiple *_at operations.
    outer_eid = "0123456789abcdef"
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger=_LOGGER_GIT):
        with execution_context(outer_eid):
            service.check_dirty_at(repo_path, "lib-direct")
            service.list_branches_at(repo_path, "lib-direct")
            service.status_at(repo_path, "lib-direct")
    assert get_execution_id() is None

    inherited_eid = _assert_correlated_events(
        caplog.records,
        [
            (_LOGGER_GIT, "git_check_dirty_started"),
            (_LOGGER_GIT, "git_dirty_tree_clean"),
            (_LOGGER_GIT, "git_list_branches_started"),
            (_LOGGER_GIT, "git_list_branches_completed"),
            (_LOGGER_GIT, "git_status_started"),
            (_LOGGER_GIT, "git_status_completed"),
            (_LOGGER_GIT, "git_subprocess_spawned"),
        ],
    )
    assert inherited_eid == outer_eid
    _assert_spawn_records(caplog.records, outer_eid, {"status", "branch"})


@_require_posix
def test_cross_thread_cancellation_correlates_process_tree_termination(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Cross-thread cancel and escalation carry the spawning operation's execution_id."""
    op_eid = "a1b2c3d4e5f60718"
    other_eid = "deadbeefcafebabe"

    fifo_path = tmp_path / "cancel_ready.fifo"
    os.mkfifo(fifo_path)
    stub_path = _write_blocking_stub(tmp_path / "fake_git.py", fifo_path)
    service = GitLibraryService(base_dir=tmp_path / "libraries", git_binary=str(stub_path))

    cts = CancellationTokenSource()
    callback_registered = threading.Event()
    original_register = cts.token.register_callback

    def _tracked_register(callback: Callable[[], None]) -> Callable[[], None]:
        unregister = original_register(callback)
        callback_registered.set()
        return unregister

    cts.token.register_callback = _tracked_register  # type: ignore[method-assign]

    worker_errors: list[BaseException] = []

    def _run_clone() -> None:
        try:
            with execution_context(op_eid):
                service.clone(
                    url="https://example.invalid/repo.git",
                    library_id="lib-cancel",
                    cancellation_token=cts.token,
                )
        except BaseException as exc:  # noqa: BLE001
            worker_errors.append(exc)

    def _cancel_from_other_thread() -> None:
        with execution_context(other_eid):
            cts.cancel("cross_thread_cancel")

    fifo_fd = os.open(fifo_path, os.O_RDWR | os.O_NONBLOCK)
    worker_thread = threading.Thread(target=_run_clone, daemon=True)
    cancel_thread = threading.Thread(target=_cancel_from_other_thread, daemon=True)
    try:
        with caplog.at_level(logging.DEBUG, logger=_LOGGER_GIT):
            worker_thread.start()
            assert callback_registered.wait(timeout=5.0), "_on_cancel was not registered"
            child_pid = _read_pid_from_fifo(fifo_fd, timeout=5.0)

            cancel_thread.start()
            cancel_thread.join(timeout=5.0)
            worker_thread.join(timeout=5.0)
    finally:
        os.close(fifo_fd)
        if not cts.is_cancellation_requested:
            cts.cancel("test_cleanup")
        if worker_thread.is_alive():
            worker_thread.join(timeout=5.0)

    assert not cancel_thread.is_alive()
    assert not worker_thread.is_alive()
    assert len(worker_errors) == 1
    assert isinstance(worker_errors[0], OperationCancelledError)

    spawned = _assert_spawn_records(caplog.records, op_eid, {"clone"})
    assert spawned == [("clone", child_pid)]

    term_records = [
        record
        for record in caplog.records
        if record.name == _LOGGER_GIT and "git_process_tree_terminated" in record.message
    ]
    assert len(term_records) == 1, f"Expected 1 termination record, got {term_records!r}"
    term_match = _TERMINATED_RE.search(term_records[0].message)
    assert term_match is not None, (
        f"Expected execution_id on git_process_tree_terminated; got {term_records[0].message!r}"
    )
    assert int(term_match.group(1)) == child_pid
    assert term_match.group(2) == "False"
    assert term_match.group(3) == op_eid
    assert other_eid not in term_records[0].message
    assert "execution_id=-" not in term_records[0].message

    for td12_event in ("git_command_cancelled", "git_clone_cancelled"):
        td12_records = [
            record
            for record in caplog.records
            if record.name == _LOGGER_GIT and td12_event in record.message
        ]
        assert td12_records, f"Expected TD-12 event {td12_event!r} to be emitted"
        for record in td12_records:
            assert "execution_id=" not in record.message, (
                f"TD-12 event {td12_event!r} must remain untouched; got {record.message!r}"
            )

    # Verify kill escalation (SIGTERM ignored -> SIGKILL after grace_s=0.1) carries op_eid.
    esc_fifo_path = tmp_path / "escalate_ready.fifo"
    os.mkfifo(esc_fifo_path)
    esc_stub = _write_blocking_stub(
        tmp_path / "ignore_sigterm.py",
        esc_fifo_path,
        ignore_sigterm=True,
    )
    esc_fifo_fd = os.open(esc_fifo_path, os.O_RDWR | os.O_NONBLOCK)
    proc = subprocess.Popen(
        [sys.executable, str(esc_stub)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        esc_pid = _read_pid_from_fifo(esc_fifo_fd, timeout=5.0)
        assert esc_pid == proc.pid
        caplog.clear()
        with caplog.at_level(logging.DEBUG, logger=_LOGGER_GIT):
            with execution_context(op_eid):
                service._terminate_process_tree(proc, grace_s=0.1)
        proc.wait(timeout=5.0)
    finally:
        os.close(esc_fifo_fd)
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5.0)
        if proc.stdout is not None:
            proc.stdout.close()
        if proc.stderr is not None:
            proc.stderr.close()

    esc_records = [
        record
        for record in caplog.records
        if record.name == _LOGGER_GIT and "git_process_tree_kill_escalated" in record.message
    ]
    assert len(esc_records) == 1
    esc_match = _ESCALATED_RE.search(esc_records[0].message)
    assert esc_match is not None, (
        f"Expected execution_id on git_process_tree_kill_escalated; got {esc_records[0].message!r}"
    )
    assert int(esc_match.group(1)) == proc.pid
    assert esc_match.group(2) == op_eid

    esc_term_records = [
        record
        for record in caplog.records
        if record.name == _LOGGER_GIT and "git_process_tree_terminated" in record.message
    ]
    assert len(esc_term_records) == 1
    esc_term_match = _TERMINATED_RE.search(esc_term_records[0].message)
    assert esc_term_match is not None, (
        "Expected execution_id on escalated git_process_tree_terminated; "
        f"got {esc_term_records[0].message!r}"
    )
    assert int(esc_term_match.group(1)) == proc.pid
    assert esc_term_match.group(2) == "True"
    assert esc_term_match.group(3) == op_eid


def test_git_binary_not_found_emits_execution_id_isolated(tmp_path: Path) -> None:
    """TD-6-retained git_binary_not_found emits bound eid or '-' with zero root ERROR drift."""
    base_dir = tmp_path / "libraries"
    (base_dir / "lib-missing").mkdir(parents=True)
    service = GitLibraryService(
        base_dir=base_dir,
        git_binary=str(tmp_path / "missing-git-binary"),
    )
    bound_eid = "fedcba9876543210"

    with _capture_isolated_logs(_LOGGER_GIT, level=logging.DEBUG) as bound_records:
        with execution_context(bound_eid):
            with pytest.raises(GitDiagnosticError) as bound_exc:
                service.fetch("lib-missing")
    assert bound_exc.value.code == GitDiagnosticErrorCode.GIT_NOT_INSTALLED
    assert get_execution_id() is None

    bound_not_found = [
        record
        for record in bound_records
        if record.name == _LOGGER_GIT and "git_binary_not_found" in record.message
    ]
    assert len(bound_not_found) == 1
    assert _extract_hex_execution_id(bound_not_found[0].message) == bound_eid

    with _capture_isolated_logs(_LOGGER_GIT, level=logging.DEBUG) as unbound_records:
        with pytest.raises(GitDiagnosticError) as unbound_exc:
            service._run_git(["status"])
    assert unbound_exc.value.code == GitDiagnosticErrorCode.GIT_NOT_INSTALLED
    assert get_execution_id() is None

    unbound_not_found = [
        record
        for record in unbound_records
        if record.name == _LOGGER_GIT and "git_binary_not_found" in record.message
    ]
    assert len(unbound_not_found) == 1
    assert _extract_raw_execution_id(unbound_not_found[0].message) == "-"


@_require_git
def test_td12_excluded_failure_and_cancel_events_remain_untouched(tmp_path: Path) -> None:
    """In-scope events carry execution_id while TD-12 failure/cancel events stay untouched."""
    bound_eid = "1234567890abcdef"
    manager = _make_library_manager(tmp_path)
    missing_remote = tmp_path / "nonexistent-origin-repo"

    cts = CancellationTokenSource()
    cts.cancel("pre_cancelled_boundary_check")

    with (
        _capture_isolated_logs(_LOGGER_GIT, level=logging.DEBUG) as git_records,
        _capture_isolated_logs(_LOGGER_LMS, level=logging.DEBUG) as lms_records,
    ):
        with execution_context(bound_eid):
            with pytest.raises(GitDiagnosticError):
                manager.git_service.clone(
                    url=str(missing_remote),
                    library_id="lib-bad-clone",
                )

            assert manager.get_connection("lib-not-present") is None

            with pytest.raises(OperationCancelledError):
                manager.list_connections(cancellation_token=cts.token)
            with pytest.raises(OperationCancelledError):
                manager.get_connection("lib-x", cancellation_token=cts.token)
            with pytest.raises(OperationCancelledError):
                manager.read_manifest("lib-x", cancellation_token=cts.token)

    assert get_execution_id() is None

    # Positive checks in the same operations confirm active propagation on in-scope events.
    clone_started = [
        record
        for record in git_records
        if record.name == _LOGGER_GIT and "git_clone_started" in record.message
    ]
    assert len(clone_started) == 1
    assert _extract_hex_execution_id(clone_started[0].message) == bound_eid

    lookup_records = [
        record
        for record in lms_records
        if record.name == _LOGGER_LMS
        and "library_manager_get_connection_lookup stable_id=lib-not-present" in record.message
    ]
    assert len(lookup_records) == 1
    assert _extract_hex_execution_id(lookup_records[0].message) == bound_eid

    # Negative checks confirm TD-12 (PYPOST-1669) failure/cancel events remain untouched.
    td12_expectations = [
        (git_records, _LOGGER_GIT, "git_clone_failed"),
        (lms_records, _LOGGER_LMS, "library_manager_list_connections_cancelled"),
        (lms_records, _LOGGER_LMS, "library_manager_get_connection_cancelled"),
        (lms_records, _LOGGER_LMS, "library_manager_read_manifest_cancelled"),
    ]
    for records, logger_name, event_name in td12_expectations:
        matched = [
            record
            for record in records
            if record.name == logger_name and event_name in record.message
        ]
        assert matched, f"Expected TD-12 event {event_name!r} on {logger_name!r}"
        for record in matched:
            assert "execution_id=" not in record.message, (
                f"TD-12 event {event_name!r} must remain untouched; got {record.message!r}"
            )
