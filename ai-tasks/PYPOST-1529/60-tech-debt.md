# PYPOST-1529: Technical Debt Analysis

## Summary

No **BLOCKER** technical debt items were identified in the PYPOST-1529 implementation:
- `tests/integration/test_git_cancel_process_tree.py` declares both module-level `pytestmark = [pytest.mark.slow, pytest.mark.timeout(30)]` and per-test `@pytest.mark.timeout(30)` markers.
- `GitLibraryService._run_git()`, `GitLibraryService.clone()`, `LibraryManagerService.clone()`, and `LibraryPresenter._clone_worker()` cleanly wire `CancellationToken` and terminate the POSIX process group (`SIGTERM` -> `SIGKILL`) with partial-clone cleanup.

All findings below are **NON-BLOCKER** follow-ups or pre-existing baseline items.

## Shortcuts Taken

1. **`NON-BLOCKER` — Cancellation wiring limited to `clone` path**:
   - `GitLibraryService._run_git()` now supports `cancellation_token` and process-tree termination, but only `GitLibraryService.clone()`, `LibraryManagerService.clone()`, and `LibraryPresenter._clone_worker()` forward `cancellation_token`.
   - Other network-bound or long-running Git operations in `pypost/core/git_service.py` (`fetch`, `pull`, `pull_at`, `push`, `push_at`, `list_branches`, `checkout`) and their `LibraryPresenter` worker methods (`_pull_worker`, `_push_worker`, `_commit_and_push_worker`, `_refresh_status_worker`, `_list_branches_worker`, `_switch_branch_worker`) do not yet accept or forward `cancellation_token` to `_run_git()`.
2. **`NON-BLOCKER` — Windows process-tree termination fallback**:
   - In `GitLibraryService._terminate_process_tree()` (`pypost/core/git_service.py`), POSIX uses `start_new_session=True` + `os.killpg(proc.pid, ...)` to terminate `git` and all child helpers (e.g., `git-remote-http`).
   - On `win32`, `CREATE_NEW_PROCESS_GROUP` is passed to `subprocess.Popen`, but `_terminate_process_tree()` falls back to `proc.terminate()` / `proc.kill()`, which terminates only the direct `git` process rather than descendant helper processes (Windows Job Objects or `taskkill /T /F /PID` would be needed for full tree termination).
3. **`NON-BLOCKER` — Linux `/proc` dependency in integration test**:
   - `tests/integration/test_git_cancel_process_tree.py` inspects `/proc/<pid>/stat`, `/proc/<pid>/cmdline`, and `/proc/<pid>/status` and sends `os.kill(pid, signal.SIGKILL)` during cleanup, which assumes a Linux host.

## Code Quality Issues

1. **`NON-BLOCKER` — Post-clone cancellation window in `LibraryManagerService.clone()`**:
   - In `pypost/core/library_manager_service.py` (lines 373-374), `cancellation_token.throw_if_cancellation_requested()` is checked *before* the `try ... except Exception:` block that calls `delete_library_at(path, clone_id)` on failure. If cancellation arrives in the narrow window right after `self.git_service.clone(...)` returns and before `try:` enters, the cloned directory on disk is not cleaned up.
2. **`NON-BLOCKER` — Hardcoded grace period & `cleaned_up` logging detail**:
   - `GitLibraryService._terminate_process_tree()` uses a hardcoded `grace_s: float = 0.5` default before escalating from `SIGTERM` to `SIGKILL`.
   - In `GitLibraryService.clone()`, `cleaned_up = dest_dir.exists()` records whether `dest_dir` existed prior to `shutil.rmtree(dest_dir, ignore_errors=True)` rather than verifying `not dest_dir.exists()` afterward.

## Missing Tests

1. **`NON-BLOCKER` — Escalation (`SIGKILL`) and Windows/non-Linux coverage**:
   - `tests/integration/test_git_cancel_process_tree.py` verifies live `git` + `git-remote-http` process-tree termination on `SIGTERM` (happy cancellation path) and partial directory cleanup. It does not explicitly simulate a `SIGTERM`-ignoring child helper to exercise the `SIGKILL` escalation branch in `_terminate_process_tree()`, nor does it cover `pull`/`fetch`/`push` cancellation (which are not yet wired).

## Performance Concerns

- None identified. `Popen.communicate()` + `CancellationToken.register_callback()` avoids busy-polling during normal execution and bounds cancellation escalation to `grace_s=0.5`s.

## Follow-up Tasks

1. **`NON-BLOCKER` — Wire `cancellation_token` to remaining `GitLibraryService` & `LibraryPresenter` operations** (`fetch`, `pull`, `pull_at`, `push`, `push_at`, `list_branches`, `checkout` and corresponding presenter workers). -> [PYPOST-1603](https://pypost.atlassian.net/browse/PYPOST-1603)
2. **`NON-BLOCKER` — Move post-clone `cancellation_token.throw_if_cancellation_requested()` inside the cleanup `try` block** in `LibraryManagerService.clone()` so post-clone cancellation also removes the un-registered directory. -> [PYPOST-1604](https://pypost.atlassian.net/browse/PYPOST-1604)
3. **`NON-BLOCKER` — Windows process-tree termination & `SIGKILL` escalation unit/integration test** (if Windows support for mid-flight git cancellation is required). -> [PYPOST-1605](https://pypost.atlassian.net/browse/PYPOST-1605)
4. **`NON-BLOCKER — pre-existing` — Baseline suite failures (already ticketed; no new Jira issues needed)**:
   - Packaging / install-seed inventory drift: [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
   - Dialog audit / LOC inventory drift: [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
   - MCP process autorestart repro: [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)
   - SOLID audit baseline markdown snapshot: [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554)
   - Hidden fields syntax validation repro: [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
   - Lockfile dev drift check: [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
   - Pre-existing baseline/stress failures: [PYPOST-1586](https://pypost.atlassian.net/browse/PYPOST-1586), [PYPOST-1587](https://pypost.atlassian.net/browse/PYPOST-1587)
