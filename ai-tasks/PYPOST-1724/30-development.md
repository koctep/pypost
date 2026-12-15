# PYPOST-1724: Development (Step 4)

Behaviour-preserving split of `McpProcessSupervisor._monitor_loop` into a per-tick value
type and 19 private helpers, per `20-architecture.md`. Base: detached HEAD `c11d6d1a`
(no newer commit on the module; PYPOST-1626 / 1735 / 1739 / 1637 not landed).

## Changes

- `pypost/core/mcp_process_supervisor.py` (1412 → 1518 lines):
  - `_MonitorTick` `@dataclass` added directly after `_reap_condemned` (`now`, `condemned`,
    four per-tick lists). No `def`, so no registry key.
  - `_monitor_loop` is now `while not self._monitor_stop.wait(0.05):
    self._monitor_tick(time.monotonic())`; name, signature and docstring kept.
  - 19 helpers placed directly after `_monitor_loop`, before `_attempt_restart`, in the
    design order; each has a docstring and full type hints. All return `None` except
    `_schedule_restart` (`float`) and `_running_and_alive` (`bool`, `@staticmethod`).
  - `_monitor_tick` keeps the line
    `with _CondemnedProcesses() as condemned, self._lock:` verbatim and its comment;
    `_fan_out_tick` runs after the block.
- `function-complexity-caps.toml`: `_monitor_loop` lowered 59 / 8 → 2 / 1; 19 helper keys
  added after it, before `_escalate_kill`, at measured values. No cap raised; the
  PYPOST-1647 primitives' keys untouched.
- No test edited in this step (CH suite, lock discipline suite and
  `tests/test_mcp_monitor_loop_complexity.py` pass unchanged).

## Measured complexity

`make complexity-report MODULE=pypost/core/mcp_process_supervisor.py`, LOC / CC / ND.

| Qualname (`McpProcessSupervisor.`) | Before | After | Cap |
| --- | --- | --- | --- |
| `_monitor_loop` | 328 / 59 / 8 | 4 / 2 / 1 | 2 / 1 |
| `_monitor_tick` | — | 8 / 2 / 2 | 2 / 2 |
| `_inspect_worker` | — | 12 / 1 / 0 | 1 / 0 |
| `_reset_healthy_retry_counter` | — | 24 / 6 / 1 | 6 / 1 |
| `_queue_due_restart` | — | 11 / 5 / 1 | 5 / 1 |
| `_check_unexpected_exit` | — | 28 / 7 / 1 | 7 / 1 |
| `_handle_running_exit` | — | 35 / 3 / 1 | 3 / 1 |
| `_fail_running_exit` | — | 35 / 3 / 1 | 3 / 1 |
| `_schedule_restart` | — | 14 / 1 / 0 | 1 / 0 |
| `_running_and_alive` | — | 8 / 4 / 0 | 4 / 0 |
| `_check_memory` | — | 20 / 5 / 1 | 5 / 1 |
| `_update_soft_memory_warning` | — | 23 / 6 / 2 | 6 / 2 |
| `_enforce_hard_memory_limit` | — | 30 / 3 / 1 | 3 / 1 |
| `_check_heartbeat` | — | 21 / 8 / 1 | 8 / 1 |
| `_handle_heartbeat_timeout` | — | 44 / 3 / 1 | 3 / 1 |
| `_fail_heartbeat_timeout` | — | 28 / 3 / 1 | 3 / 1 |
| `_send_heartbeat_probe` | — | 13 / 2 / 1 | 2 / 1 |
| `_fan_out_tick` | — | 18 / 3 / 1 | 3 / 1 |
| `_notify_restarting` | — | 14 / 4 / 3 | 4 / 3 |
| `_notify_unexpected` | — | 12 / 4 / 3 | 4 / 3 |

Every helper measured exactly its design estimate. Max CC 8 (`_check_heartbeat`), max ND 3
(the two notify loops, moved verbatim). The kill primitives re-measure unchanged
(`_escalate_kill` 4 / 3, `_CondemnedProcesses.*` 1 / 0 and 3 / 2, `_reap_condemned` 3 / 2).
Other members of the module are unchanged.

## Invariants kept

- Guards moved verbatim and inverted as `if not (...): return` (operand order and short
  circuit kept, so `is_alive()` / `pid` / `exitcode` / `is_set()` call counts are equal).
- `_inspect_worker` runs checks 1–5 in order with no early return.
- Record writes in the same order; the three failure-marking blocks stay separate
  (`_fail_running_exit`, `_enforce_hard_memory_limit`, `_fail_heartbeat_timeout`).
- `_schedule_restart` holds only the seven writes; the immediate check-3
  `mcp_worker_restart_scheduled` line is in `_handle_running_exit`, the deferred check-5
  `exit_slot.log` in `_handle_heartbeat_timeout`. All format strings and argument tuples
  are byte-identical.
- Catches: `_send_heartbeat_probe` keeps `(BrokenPipeError, OSError, EOFError, ValueError)`;
  `_notify_restarting` / `_notify_unexpected` keep `except Exception` + `logger.exception`;
  the broad catch stays in `_escalate_kill` (PYPOST-1655). No catch added.
- Fan-out order: reader stops (loop inline) → restarting callbacks → unexpected callbacks →
  daemon threads `mcp-restart-<id>` targeting `self._attempt_restart`.
- Lock-phase helpers (`_inspect_worker` and below, `_schedule_restart`,
  `_running_and_alive`): `grep` for `self.is_alive(`, `self.state(`, `self.last_error(`,
  `_read_reaped`, `self._send(` over the helper block returns nothing.
- Collaborators are read via `self.<attr>` at the point of use; `_MonitorTick` caches only
  `now`, `condemned` and the lists.

## Deviations from the design

None. The optional `continue` form of the notify loops (§ Totals) was not used: ND 3 is
within the cap and the verbatim move is the smaller diff.

## Gates and tests

All test runs: `td-log run test --task PYPOST-1724 -- make test PYTEST_ARGS="<files> -q"`
(`--report-json=<scratch>` for item counts).

| File | Result |
| --- | --- |
| `test_mcp_monitor_loop_complexity.py` | 5 passed (red at Step 3: 3 failed, 2 passed) |
| `test_mcp_monitor_loop_characterization.py` | 66 passed |
| `test_mcp_supervisor_lock_discipline.py` | 7 passed |
| `test_mcp_process_reconfigure_repro.py` | 12 passed |
| `test_mcp_registry_lock_discipline.py` | 27 passed |
| `test_mcp_process_autorestart_repro.py` | 6 passed, 1 failed (`FT-6`, known baseline) |
| `test_mcp_ipc_heartbeat_watchdog_repro.py` | 6 passed |
| `test_mcp_process_resource_limits_repro.py` | 7 passed |
| `test_mcp_process_isolation_repro.py` | 6 passed (see load note) |
| `test_mcp_process_tool_refresh_repro.py` | 5 passed |
| `test_mcp_process_proxy_repro.py` | 4 passed |
| `test_mcp_ipc_protocol_version_repro.py` | 7 passed |
| `test_pypost_1563_failing_repro.py` | 9 passed |
| `test_mcp_process_stress_10x.py` | 5 passed (see load note) |

- Same as the Step 3 before-state: the only failure is `FT-6`
  (`test_initial_start_failure_does_not_trigger_auto_restart`, `Address already in use`;
  PYPOST-1620).
- Load note: in 12- and 13-file parallel runs, one `*_under_concurrent_load` case timed
  out waiting for a worker start (`stress_10x::..._variable_namespace_isolation_...` once,
  `isolation_repro::test_process_mode_variable_isolation_...` once; ~37 s,
  `mcp_process_runner_start_failed ... TimeoutError`). Both files passed alone twice in a
  row (6 / 6, 5 / 5). This matches the load flakes recorded in `10-requirements.md`
  (PYPOST-1723); the start path is not in the changed code.
- `make check-complexity`: 111 entries checked, 0 violations.
- `make lint`: OK (flake8, test lint, Markdown, links).
- `make typecheck`: mypy baseline OK (175 known errors; no new error).
- `make check-baseline-metrics`: exit 0.
