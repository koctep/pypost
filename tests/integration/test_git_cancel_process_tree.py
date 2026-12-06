"""Live child-process Git clone cancellation integration tests (PYPOST-1529).

Verifies that cancelling an in-flight ``git clone`` (both directly via
``GitLibraryService.clone`` and end-to-end via ``LibraryPresenter``) terminates
the entire OS process tree (``git`` and spawned helper processes such as
``git-remote-http``) within a bounded deadline and leaves no orphaned processes.
"""
from __future__ import annotations

import os
import shutil
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from pypost.core.cancellation import CancellationTokenSource, OperationCancelledError
from pypost.core.git_service import GitLibraryService
from pypost.ui.presenters.library_presenter import LibraryPresenter

pytestmark = [pytest.mark.slow, pytest.mark.timeout(30)]


class _StallingGitServer:
    """Offline HTTP server that stalls ``git clone`` after connection is observed."""

    def __init__(self, hold_timeout: float = 15.0) -> None:
        self.clone_in_flight = threading.Event()
        self.release_server = threading.Event()
        self._hold_timeout = hold_timeout
        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                parent.clone_in_flight.set()
                parent.release_server.wait(timeout=parent._hold_timeout)
                try:
                    self.send_response(503)
                    self.end_headers()
                except OSError:
                    pass

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            name="stalling-git-http-server",
            daemon=True,
        )

    @property
    def port(self) -> int:
        return int(self._server.server_address[1])

    def url_for(self, repo_name: str = "slow-lib.git") -> str:
        return f"http://127.0.0.1:{self.port}/{repo_name}"

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self.release_server.set()
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)


def _read_proc_children() -> dict[int, list[int]]:
    """Build a mapping of parent PID -> child PIDs from ``/proc``."""
    children_by_ppid: dict[int, list[int]] = {}
    proc_root = Path("/proc")
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        try:
            stat_text = (entry / "stat").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rparen = stat_text.rfind(")")
        if rparen == -1:
            continue
        tail_start = rparen + 2
        fields = stat_text[tail_start:].split()
        if len(fields) < 2:
            continue
        try:
            ppid = int(fields[1])
        except ValueError:
            continue
        children_by_ppid.setdefault(ppid, []).append(pid)
    return children_by_ppid


def _find_git_clone_pids(marker: str) -> list[int]:
    """Return PIDs whose ``/proc/<pid>/cmdline`` invokes git with ``marker``."""
    matched: list[int] = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        try:
            raw_cmd = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        if not raw_cmd:
            continue
        parts = [part.decode("utf-8", errors="replace") for part in raw_cmd.split(b"\x00") if part]
        if not parts:
            continue
        exe_name = Path(parts[0]).name
        if exe_name == "git" and any(marker in arg for arg in parts):
            matched.append(pid)
    return matched


def _collect_process_tree(root_pids: list[int]) -> set[int]:
    """Collect ``root_pids`` and all descendant PIDs currently visible in ``/proc``."""
    children_by_ppid = _read_proc_children()
    tree: set[int] = set()
    stack = list(root_pids)
    while stack:
        pid = stack.pop()
        if pid in tree:
            continue
        tree.add(pid)
        stack.extend(children_by_ppid.get(pid, ()))
    return tree


def _is_pid_alive(pid: int) -> bool:
    """Return True if ``pid`` exists in ``/proc`` and is not a zombie."""
    status_path = Path(f"/proc/{pid}/status")
    try:
        status_text = status_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    for line in status_text.splitlines():
        if line.startswith("State:"):
            state_val = line.split(":", 1)[1].strip()
            return not state_val.startswith("Z")
    return True


def _wait_for_tree_exit(pids: set[int], timeout: float) -> set[int]:
    """Poll until all ``pids`` exit or ``timeout`` expires; return any survivors."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        alive = {pid for pid in pids if _is_pid_alive(pid)}
        if not alive:
            return set()
        time.sleep(0.05)
    return {pid for pid in pids if _is_pid_alive(pid)}


def _force_kill_pids(pids: set[int]) -> None:
    """Best-effort SIGKILL cleanup for any lingering test subprocesses."""
    for pid in sorted(pids, reverse=True):
        if _is_pid_alive(pid):
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass


def _wait_for_clone_process_tree(
    marker: str,
    timeout: float = 5.0,
) -> tuple[list[int], set[int]]:
    """Wait until a ``git`` clone process and at least one child helper are visible."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        root_pids = _find_git_clone_pids(marker)
        if root_pids:
            tree_pids = _collect_process_tree(root_pids)
            if len(tree_pids) > len(root_pids):
                return root_pids, tree_pids
        time.sleep(0.05)
    root_pids = _find_git_clone_pids(marker)
    return root_pids, _collect_process_tree(root_pids)


@pytest.mark.skipif(shutil.which("git") is None, reason="git executable not available")
@pytest.mark.timeout(30)
def test_git_service_clone_cancel_terminates_process_tree(tmp_path: Path) -> None:
    """Cancelling GitLibraryService.clone mid-flight aborts and kills git + child helpers."""
    server = _StallingGitServer()
    server.start()
    cts = CancellationTokenSource()
    service = GitLibraryService(base_dir=tmp_path, default_timeout=20.0)
    dest_dir = service.get_library_dir("slow-lib-direct")
    url = server.url_for("slow-lib-direct.git")

    errors: list[BaseException] = []
    finished = threading.Event()
    observed_tree: set[int] = set()

    def _run_clone() -> None:
        try:
            service.clone(
                url,
                library_id="slow-lib-direct",
                timeout=20.0,
                cancellation_token=cts.token,
            )
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)
        finally:
            finished.set()

    worker = threading.Thread(target=_run_clone, name="direct-git-clone-test", daemon=True)
    try:
        worker.start()
        assert server.clone_in_flight.wait(timeout=5.0), (
            f"git clone did not reach stalling server; errors={errors}"
        )

        root_pids, observed_tree = _wait_for_clone_process_tree(str(dest_dir), timeout=5.0)
        assert root_pids, "Expected live git clone process in /proc"
        assert len(observed_tree) > len(root_pids), (
            f"Expected git child helper process(es) under {root_pids}, found {observed_tree}"
        )

        cts.cancel("test direct git clone cancellation")
        assert finished.wait(timeout=5.0), "GitLibraryService.clone did not abort within 5s"
        assert errors and isinstance(errors[0], OperationCancelledError), (
            f"Expected OperationCancelledError, got {errors}"
        )

        survivors = _wait_for_tree_exit(observed_tree, timeout=5.0)
        assert not survivors, f"Orphaned git process tree PIDs survived cancellation: {survivors}"
        assert not dest_dir.exists(), "Partial clone directory should be cleaned up on cancel"
    finally:
        cts.cancel("cleanup")
        server.stop()
        worker.join(timeout=2.0)
        _force_kill_pids(observed_tree)


@pytest.mark.skipif(shutil.which("git") is None, reason="git executable not available")
@pytest.mark.timeout(30)
def test_presenter_clone_cancel_terminates_process_tree(qapp: Any, tmp_path: Path) -> None:
    """Cancelling LibraryPresenter.clone_library_async kills git and all child processes."""
    server = _StallingGitServer()
    server.start()
    service = GitLibraryService(base_dir=tmp_path, default_timeout=20.0)
    presenter = LibraryPresenter(service=service)
    dest_dir = service.get_library_dir("slow-lib-presenter")
    url = server.url_for("slow-lib-presenter.git")

    cancelled_events: list[tuple[str, str]] = []
    cancelled_done = threading.Event()
    observed_tree: set[int] = set()

    def _on_cancelled(lib_id: str, op: str) -> None:
        cancelled_events.append((lib_id, op))
        cancelled_done.set()

    presenter.operation_cancelled_for_library.connect(_on_cancelled)

    try:
        started = presenter.clone_library_async(url, library_id="slow-lib-presenter")
        assert started is True

        assert server.clone_in_flight.wait(timeout=5.0), "git clone did not reach stalling server"

        root_pids, observed_tree = _wait_for_clone_process_tree(str(dest_dir), timeout=5.0)
        assert root_pids, "Expected live git clone process in /proc"
        assert len(observed_tree) > len(root_pids), (
            f"Expected git child helper process(es) under {root_pids}, found {observed_tree}"
        )

        cancelled = presenter.cancel_operation("slow-lib-presenter", "clone")
        assert cancelled is True

        deadline = time.monotonic() + 5.0
        while not cancelled_done.is_set() and time.monotonic() < deadline:
            qapp.processEvents()
            cancelled_done.wait(timeout=0.05)
        qapp.processEvents()

        assert ("slow-lib-presenter", "clone") in cancelled_events, (
            "Expected operation_cancelled_for_library signal within 5s"
        )

        survivors = _wait_for_tree_exit(observed_tree, timeout=5.0)
        assert not survivors, f"Orphaned git process tree PIDs survived cancellation: {survivors}"
        assert ("slow-lib-presenter", "clone") not in presenter._active_operations
        assert not dest_dir.exists(), "Partial clone directory should be cleaned up on cancel"
    finally:
        server.stop()
        presenter.teardown(timeout_ms=2000)
        _force_kill_pids(observed_tree)
