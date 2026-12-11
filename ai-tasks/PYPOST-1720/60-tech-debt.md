# PYPOST-1720: Technical Debt Analysis

## Scope and Method

[PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720) splits `worker_main` (CC 45 /
ND 5) into `worker_main` (4 / 2), the private `_WorkerSession` (locked `send`, `run` / `_step`
loop, `_handle` version gate, 7 bound `_handle_<type>` handlers) and the module helpers
`_snapshot_fields`, `_build_impl`, `_proxy_settings`. Changed:
`pypost/core/mcp_worker_process.py`, the PYPOST-1720 keys in `function-complexity-caps.toml`
(`worker_main` lowered, `_send_ipc` removed, 16 keys added). New:
`tests/test_mcp_worker_main_characterization.py` (CH-1..CH-22, 67 items) and
`tests/test_mcp_worker_main_complexity.py` (3 items).

Evidence was collected read-only on 2026-12-11 at detached HEAD `3632f8e5` plus the working tree:

- Artifacts `10-requirements.md` .. `50-observability.md` (AC-1..AC-6, NFRs, risks, Step 3
  mutation list, Step 4 pre-existing failure, Step 6 log-site lines).
- The working-tree diff of both changed files and the two new test files.
- `scripts/audit_baseline_metrics.py`: no `FILE_CAPS` entry for `mcp_worker_process.py`.
- Jira reads only: keys PYPOST-1553, PYPOST-1636, PYPOST-1654, PYPOST-1655, PYPOST-1660,
  PYPOST-1661, PYPOST-1723, PYPOST-1727, PYPOST-1729, PYPOST-1731 (all To Do), and open-issue
  JQL for `mcp_worker_process` / `worker_main` / `EADDRINUSE` / `autorestart` / `FILE_CAPS`
  (no further owner found).

## Shortcuts Taken

- **`return True` after `os._exit(1)`** (TD-1). `_handle_debug_abort` returns `True` after
  `os._exit(1)` so every handler keeps the `bool` contract; the line runs only when tests patch
  `os._exit` to return (comment at `mcp_worker_process.py:352`). No production effect.
- **Log and catch sites moved verbatim** (TD-2, TD-3). NFR-1 forbids a behaviour change, so the
  `mcp_worker_update_tools_failed` ERROR keeps no `exc_info` (now `:298`), the 4 broad catches
  keep their `try` extents, and `logging.basicConfig(level=logging.WARNING)` stays first in
  `worker_main` (`:151`).

## Code Quality Issues

- **Module length 363 -> 430 lines** (TD-5): class, handler signatures and docstrings. No
  `FILE_CAPS` entry for the module, so NFR-3 is not at risk.
- **Version gate keyed on `store`** (TD-6). `_reject_version` treats "before START" as
  `self.store is None` (`:249`), as the original did. Step 3 left one equivalent mutation
  alive (`impl` vs `store`): `_handle_start` sets both, and a failing `_build_impl` raises out
  of `run` into the fatal path, so no message is ever handled with `store` set and `impl` unset.
  The keying matters only if a later change catches START failures.
- **Dead `hang_mode` guard in `_handle_stop`** (TD-7). `_step` sleeps before `recv` once
  `hang_mode` is set, so `_handle_stop` never sees `hang_mode is True`. The guard was already
  unreachable in the original (`3632f8e5` `:317`) and was kept verbatim.

## Missing Tests

- **Timeout markers:** both new files set `pytestmark = pytest.mark.timeout(30)`; the
  characterization suite uses fakes, patched `time.sleep(3600)` and `os._exit`, no real waits.
  No `do-testing` blocker.
- **Caps equal measured is not asserted** (TD-8). The complexity test and
  `make check-complexity` check measured `<=` cap only; cap == measured (AC-1) was verified by
  hand in the Step 4 review.
- No in-process test for metrics, because the worker emits none (TD-4).

## Performance Concerns

- None. One bound-method dispatch per IPC message instead of an `if / elif` chain; the loop
  still polls at 0.2 s.

## Technical Debt Items

Blocker means one of PYPOST-1720's own Jira acceptance criteria is broken. Deferred work owned
by another issue, or outside the task scope, is never a blocker for this task.

| ID | Item | Severity | Blocker for PYPOST-1720 | Owner / Jira |
| -- | ---- | -------- | ----------------------- | ------------ |
| TD-1 | `return True` after `os._exit(1)` in `_handle_debug_abort` (`:352`), reached only in tests | Low | NON-BLOCKER | None needed (accepted) |
| TD-2 | `mcp_worker_update_tools_failed` ERROR without `exc_info` (`:298`) | Medium | NON-BLOCKER (kept per NFR-1; line recorded) | [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654) `TD-9` (Medium, To Do) |
| TD-3 | `logging.basicConfig` in `worker_main` (`:151`) instead of shared setup | Medium | NON-BLOCKER (AC-6 coordination recorded) | [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660) (High, To Do) |
| TD-4 | Worker metric increments not forwarded over IPC | Medium | NON-BLOCKER (AC-6 coordination recorded) | [PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661) (High, To Do) |
| TD-5 | `mcp_worker_process.py` grew 363 -> 430 lines; no `FILE_CAPS` entry | Low | NON-BLOCKER | None needed (accepted) |
| TD-6 | Version gate keyed on `store`; `impl` mutation is equivalent | Low | NON-BLOCKER | None needed (accepted; risk note) |
| TD-7 | Unreachable `hang_mode` guard in `_handle_stop` (kept verbatim) | Low | NON-BLOCKER | None needed (accepted) |
| TD-8 | Complexity test and gate check measured `<=` cap, not cap `==` measured | Low | NON-BLOCKER | [PYPOST-1731](https://pypost.atlassian.net/browse/PYPOST-1731) (Low, To Do) |
| TD-9 | `test_initial_start_failure_does_not_trigger_auto_restart` EADDRINUSE at `:939` | Medium | NON-BLOCKER — pre-existing | [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553) (Medium, To Do) |
| TD-10 | Load-dependent native Qt crashes / timeouts in the parallel full suite | High | NON-BLOCKER — pre-existing | [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) (Highest, To Do) |

**Blocker verdict: 0 BLOCKER items.** AC-1: `worker_main` 4 / 2, every helper `CC <= 6`,
`ND <= 2`, caps equal measured, `_send_ipc` removed (`make check-complexity` 47 entries, 0
violations). AC-2: 67 characterization items green before and after; the 2 covering files and
the supervisor suites pass (except TD-9, baseline). AC-3: no public signature, log event or IPC
message change. AC-4: lint, typecheck, check-baseline-metrics exit 0; mypy baseline unchanged.
AC-5: timeouts present. AC-6: PYPOST-1717 met; PYPOST-1660 / PYPOST-1661 coordination recorded.

New Jira issues proposed: **0**. This step created none.

### TD-1: `return True` after `os._exit`

- **Description:** Keeps the handler `bool` contract and lets CH tests that patch `os._exit`
  to return observe "keep running". Production never reaches it.
- **Owner:** none needed.

### TD-2: UPDATE_TOOLS ERROR without traceback (PYPOST-1654)

- **Description:** `logger.error("mcp_worker_update_tools_failed error=%s", err_name)` in a
  broad `except Exception` logs the class name only. Kept per NFR-1.
- **Owner:** [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654) `TD-9`; use line
  `:298` (was inside `worker_main` before). Adding `exc_info` must keep NFR-6 (no secrets).

### TD-3 / TD-4: Logging setup and metrics (PYPOST-1660, PYPOST-1661)

- **Description:** `basicConfig` stays in `worker_main`; the worker has no metric path to the
  parent registry. Both issues now edit `worker_main` (setup) and `_WorkerSession` handlers
  (metric points) instead of one 209-line function; whichever lands second rebases.
- **Owner:** [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660),
  [PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661).

### TD-5: Module length

- **Owner:** none needed. If the module later gets a `FILE_CAPS` entry, seed it at 430 or below.

### TD-6: Version gate keyed on `store`

- **Description:** Equivalent survivor documented in Step 3; the risk note in
  `10-requirements.md` requires the `store` keying to stay.
- **Owner:** none needed. A change that catches START failures must add a CH case for
  "store set, impl unset".

### TD-7: Dead `hang_mode` guard

- **Owner:** none needed. Removable in any later edit of `_handle_stop`; no behaviour change.

### TD-8: Caps equal to measured is unchecked

- **Owner:** [PYPOST-1731](https://pypost.atlassian.net/browse/PYPOST-1731) (cap slack; not
  covered by PYPOST-1727). No action here.

### TD-9: Autorestart test port contention

- **Description:** Setup binds a port still held by `reserve_ephemeral_ports`; fails 3 / 3
  identically with the `3632f8e5` module (Step 4).
- **Owner:** [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553). NON-BLOCKER —
  pre-existing.

### TD-10: Load-dependent suite failures

- **Description:** This task changes no Qt code; the orchestrator's `make check` may still hit
  the known native crashes and GUI batch timeouts under load.
- **Owner:** [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636). NON-BLOCKER —
  pre-existing.

### Note: PYPOST-1723 depends on worker reply shapes

[PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723) (High, To Do) characterizes
`_monitor_loop` through `HEARTBEAT_PONG`, `EXITED` and `DEBUG_HANG` behaviour. NFR-1 keeps those
shapes and the CH suite pins them; no debt, no action.

## Follow-up Tasks

- Pre-existing test failures, `NON-BLOCKER — pre-existing`:
  `test_initial_start_failure_does_not_trigger_auto_restart` in
  `tests/test_mcp_process_autorestart_repro.py` (PYPOST-1553); full-suite load failures
  (PYPOST-1636).
- Existing owners, no action here: PYPOST-1654 (TD-2), PYPOST-1660 (TD-3), PYPOST-1661 (TD-4),
  PYPOST-1731 (TD-8), PYPOST-1553 (TD-9), PYPOST-1636 (TD-10).
- Accepted, no issue: TD-1, TD-5, TD-6, TD-7.
