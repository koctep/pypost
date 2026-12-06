# PYPOST-1529: Live child process Git cancel integration test

## Research

### Existing Production Cancellation & Git Execution Path

Inspection of the current codebase reveals a gap between cooperative UI/worker cancellation (implemented in PYPOST-1497) and OS-level `git` subprocess execution:

1. **`LibraryPresenter` (`pypost/ui/presenters/library_presenter.py`)**:
   - `clone_library_async()` dispatches `self._clone_worker` via `run_operation_async(target_id, "clone", ...)`, which creates a `LibraryOperationWorker`.
   - `cancel_operation(library_id, operation)`, `cancel_all_operations(timeout_ms)`, and `teardown(timeout_ms)` call `worker.cancel()`.
   - `_clone_worker()` does **not** currently accept `cancellation_token`.
2. **`LibraryOperationWorker` (`pypost/core/qt/library_operation_worker.py`)**:
   - Owns a `CancellationTokenSource` (`self._cts`) and invokes the target callable via `call_with_cancellation_token(self._operation, ..., cancellation_token=self._cts.token)`.
   - `worker.cancel()` sets `self._cancelled = True`, calls `self.requestInterruption()`, and calls `self._cts.cancel(...)`.
   - If the operation raises `OperationCancelledError`, `worker.run()` emits `operation_cancelled`.
3. **`LibraryManagerService.clone()` (`pypost/core/library_manager_service.py`)**:
   - Delegates to `self.git_service.clone(...)`, validates the manifest, and registers the connection. Does **not** currently accept or forward `cancellation_token`.
4. **`GitLibraryService` (`pypost/core/git_service.py`)**:
   - `clone()` builds `["clone", url, str(dest_dir)]` and calls `_run_git()`.
   - `_run_git()` currently calls blocking `subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace", env=env, timeout=t)` without `start_new_session=True`, without `Popen`, and without any `CancellationToken` hook.
   - **Expected Production Gap**: Because `subprocess.run` blocks until `git` exits or `timeout` (default 30s) expires, calling `LibraryPresenter.cancel_operation()` or `teardown()` mid-clone does **not** terminate the live `git` process or its child helper processes, causing `cancel_all_operations(timeout_ms=1000)` to time out and leaving orphaned `git` processes running.

### Process-Tree Termination & Offline Slow Git Clone Research

- **Process-Group Isolation & Termination (POSIX)**:
  - Launching `subprocess.Popen(..., start_new_session=True)` on POSIX places the `git` process in its own new session and process group (`pgid == proc.pid`), inherited by all child helper processes spawned by `git` (e.g., `git-remote-http`, `git-upload-pack`, `ssh`).
  - Calling `os.killpg(proc.pid, signal.SIGTERM)` followed by a bounded wait and escalation to `os.killpg(proc.pid, signal.SIGKILL)` terminates the entire process tree rather than leaving child helpers orphaned (a pattern already used in `tests/makefile_test_helpers.py` and `scripts/run_parallel_tests.py`).
  - On Windows (`sys.platform == "win32"`), `CREATE_NEW_PROCESS_GROUP` / `proc.terminate()` + `proc.kill()` provides the fallback path.
- **Deterministic Offline Slow `git clone`**:
  - Running a local `http.server.ThreadingHTTPServer` bound to `127.0.0.1:0` (ephemeral port) and cloning `http://127.0.0.1:<port>/slow-lib.git` causes real `git clone` to spawn a real child helper process (`git-remote-http`) without any external network dependency or `GIT_CONFIG_*` overrides.
  - When `git-remote-http` sends `GET /slow-lib.git/info/refs?service=git-upload-pack`, the test's HTTP handler sets a `threading.Event` (`clone_in_flight`) and blocks on a `release_server` event (with a bounded timeout).
  - This guarantees deterministic synchronization: the test observes `clone_in_flight.wait(timeout=...)` to know the live `git` + `git-remote-http` process tree is actively running before issuing cancellation.

---

## Implementation Plan

1. **Wire `CancellationToken` through the clone & `_run_git` path**:
   - Update `GitLibraryService._run_git()` and `GitLibraryService.clone()` in `pypost/core/git_service.py` to accept `cancellation_token: Optional[CancellationToken] = None`.
   - Replace `subprocess.run` in `_run_git()` (or when `cancellation_token` is provided / unconditionally) with `subprocess.Popen(..., start_new_session=True)` (on POSIX) and register a `cancellation_token.register_callback(...)` that terminates the process group (`SIGTERM` -> bounded grace -> `SIGKILL`), raising `OperationCancelledError` when cancelled.
   - Clean up any partial clone directory in `GitLibraryService.clone()` when `OperationCancelledError` is raised.
   - Update `LibraryManagerService.clone()` in `pypost/core/library_manager_service.py` to accept `cancellation_token: Optional[CancellationToken] = None` and forward it via `call_with_cancellation_token`.
   - Update `LibraryPresenter._clone_worker()` in `pypost/ui/presenters/library_presenter.py` to accept `cancellation_token: Optional[CancellationToken] = None` and forward it via `call_with_cancellation_token`.
2. **Add Live Process-Tree Integration Test**:
   - Create `tests/integration/test_git_cancel_process_tree.py` marked with `pytestmark = [pytest.mark.slow, pytest.mark.timeout(30)]`.
   - Test both:
     1. Direct `GitLibraryService.clone(..., cancellation_token=cts.token)` cancellation mid-flight.
     2. End-to-end `LibraryPresenter.clone_library_async(...)` + `cancel_operation()` / `teardown()` mid-flight.
   - Verify active `git` + child helper (`git-remote-http`) PIDs are alive while in-flight, cancel mid-flight, and verify all recorded PIDs in the process tree have exited within a bounded deadline, with no lingering processes or partial destination directories.
3. **Quality Gates**:
   - Run `make lint`, `make typecheck`, `make test`, and `make test-slow PYTEST_ARGS="tests/integration/test_git_cancel_process_tree.py"`.

**Mandatory — Failing Repro (next Step 3):**
- **File**: `tests/integration/test_git_cancel_process_tree.py`
- **What it asserts**:
  - Starts a local offline `ThreadingHTTPServer` on `127.0.0.1:0` that stalls `/info/refs?service=git-upload-pack` after signaling `clone_in_flight`.
  - Triggers a real `git clone` via `LibraryPresenter.clone_library_async(...)` (and `GitLibraryService.clone(..., cancellation_token=...)`).
  - Waits for `clone_in_flight` (bounded) and inspects `/proc` (or `ps`) to record the live `git` parent PID and its descendant child PID(s) (e.g., `git-remote-http`), asserting at least one child process is active.
  - Invokes `presenter.cancel_operation(library_id, "clone")` (or `cts.cancel()`) and asserts:
    - Operation completes as cancelled (`operation_cancelled` signal / `OperationCancelledError`) within a bounded timeout (e.g. `<= 5s`).
    - Every recorded PID in the `git` process tree is terminated (no longer exists).
- **Why it will be red before production fix**: Currently `GitLibraryService.clone()` / `_run_git()` ignore `cancellation_token` and block in `subprocess.run(...)`, so cancelling mid-flight neither aborts the clone promptly nor terminates the `git` + `git-remote-http` process tree.
- **Sequencing**: Write red integration test in Step 3 -> confirm failure -> implement process-group cancellation in `GitLibraryService`, `LibraryManagerService`, and `LibraryPresenter` in Step 4 until green.

---

## Architecture

### Module Interaction Diagram

```mermaid
flowchart LR
    Test["tests/integration/test_git_cancel_process_tree.py"] -->|"starts"| HTTP["Local Stalling HTTP Server (127.0.0.1:0)"]
    Test -->|"clone_library_async / cancel_operation"| Presenter["LibraryPresenter"]
    Presenter -->|"spawns & cancels"| Worker["LibraryOperationWorker (QThread + CTS)"]
    Worker -->|"passes CancellationToken"| Manager["LibraryManagerService.clone"]
    Manager -->|"forwards CancellationToken"| GitSvc["GitLibraryService.clone / _run_git"]
    GitSvc -->|"Popen(start_new_session=True)"| GitProc["git clone -> git-remote-http (PGID)"]
    GitProc -->|"HTTP GET /info/refs"| HTTP
    Worker -->|"CTS.cancel() -> os.killpg(SIGTERM/SIGKILL)"| GitProc
```

### Components & Responsibilities

| Component | Module | Responsibility |
| --- | --- | --- |
| `LibraryPresenter` | `pypost/ui/presenters/library_presenter.py` | Accepts `cancel_operation` / `teardown`, delegates to `LibraryOperationWorker.cancel()`, forwards `cancellation_token` from `_clone_worker`. |
| `LibraryOperationWorker` | `pypost/core/qt/library_operation_worker.py` | Owns `CancellationTokenSource`, injects `cancellation_token`, emits `operation_cancelled` on `OperationCancelledError`. |
| `LibraryManagerService` | `pypost/core/library_manager_service.py` | Forwards `cancellation_token` into `GitLibraryService.clone()`. |
| `GitLibraryService` | `pypost/core/git_service.py` | Launches `git` in an isolated process group (`start_new_session=True`), registers `CancellationToken` callback to terminate the process group (`SIGTERM` -> `SIGKILL`), raises `OperationCancelledError`, and cleans up partial clone directories. |
| Integration Test | `tests/integration/test_git_cancel_process_tree.py` | Runs offline stalling HTTP server, triggers real `git clone`, observes live `git` + `git-remote-http` PIDs, cancels mid-flight, and asserts complete process-tree termination and cleanup. |

### Architectural Patterns & Justification

- **Process-Group Isolation (`start_new_session=True` + `os.killpg`)**: Ensures `git` and all spawned child helpers (`git-remote-http`, `git-upload-pack`) share a single PGID so cancellation terminates the entire tree atomically without orphaned helpers.
- **Cooperative Token Callback + Bounded Escalation**: Using `CancellationToken.register_callback()` avoids busy-polling while reacting immediately to `cancel()`, escalating from `SIGTERM` to `SIGKILL` after a short grace period so hung/unresponsive helpers cannot block teardown.
- **Test Isolation (`@pytest.mark.slow`)**: Keeps real-subprocess integration tests out of the fast `make test` suite while remaining executable via `make test-slow`.

### Main Interfaces

- `GitLibraryService._run_git(self, args, cwd=None, auth=None, timeout=None, cancellation_token: Optional[CancellationToken] = None) -> tuple[int, str, str]`
- `GitLibraryService.clone(self, url, library_id, branch=None, auth=None, force=False, timeout=None, cancellation_token: Optional[CancellationToken] = None) -> GitOperationResult`
- `LibraryManagerService.clone(self, url, library_id, branch=None, auth=None, cancellation_token: Optional[CancellationToken] = None) -> GitOperationResult`
- `LibraryPresenter._clone_worker(self, url, library_id, branch, auth, cancellation_token: Optional[CancellationToken] = None) -> GitOperationResult`

---

## Q&A

- **Q**: Is a production code change expected, or is this purely an integration test?
  **A**: A targeted production fix is required. `LibraryPresenter` and `LibraryOperationWorker` already propagate `CancellationToken`, but `LibraryPresenter._clone_worker()`, `LibraryManagerService.clone()`, and `GitLibraryService._run_git()`/`clone()` do not yet accept `cancellation_token` or terminate the `git` process group on cancellation.
- **Q**: Why use a local `ThreadingHTTPServer` instead of `file://` or `ext::`?
  **A**: `git clone http://127.0.0.1:<port>/...` naturally spawns `git-remote-http` as a real child helper process without requiring `GIT_CONFIG_*` overrides or shell wrapper scripts, and `ThreadingHTTPServer` provides deterministic `threading.Event` synchronization for in-flight observation.
