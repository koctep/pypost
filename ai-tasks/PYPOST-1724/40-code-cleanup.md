# PYPOST-1724: Code Cleanup Report

## Scope

Files added or changed by this task (diff vs `c11d6d1a`):

- `pypost/core/mcp_process_supervisor.py` (`_MonitorTick`, `_monitor_loop` and its 19 helpers)
- `function-complexity-caps.toml` (PYPOST-1724 entries only)
- `tests/test_mcp_monitor_loop_complexity.py`, `tests/test_mcp_monitor_loop_characterization.py`
  (CH-45, CH-46), `tests/expected_log_allowlist.yaml`, `tests/test_verify_test_log_guardrails.py`

## Linter Fixes

- `make lint` (test-lint baseline, flake8 on `pypost/`, Markdown lint, relative links): exit 0,
  no findings before or after cleanup.
- `make typecheck`: exit 0, mypy baseline unchanged (175 known errors, none new).
- No linter tool was invoked outside `make` in this step.

## Code Formatting

- [x] Formatting checked by reading (PEP 8, hanging indents consistent with the module)
- [x] Indentation and alignment verified
- [x] Line length verified: no line over 100 columns in the module or the two monitor test
  files. Registry TOML headers over 100 columns are full `[functions."<path>::<qualname>"]`
  keys and cannot be wrapped (same as PYPOST-1717 / PYPOST-1720).

## Code Cleanup

Changes made (three one-line docstrings; no statement, log string or catch changed; no line
added or removed, so no line number moved):

- `_monitor_tick`: "then kill, release, and notify" was ambiguous (nothing is "released" after
  the kill). Now: "decide under ``_lock``, kill after its release, then fan out", which is the
  `with _CondemnedProcesses() as condemned, self._lock:` exit order.
- `_running_and_alive`: "(the process's ``is_alive``, never ours)" was cryptic. Now names both
  calls: ``process.is_alive()``, not ``self.is_alive``. The public `is_alive` goes through
  `_read_reaped`, which takes `_lock` and must not run on the monitor thread inside a tick.
- `_fan_out_tick`: "after ``_lock`` and the condemned kills are released" now reads "once
  ``_lock`` is released and the condemned kills ran".

Checked, nothing to change:

- Placement: `_MonitorTick` sits after `_reap_condemned` (module-level primitives). The 19
  helpers follow `_monitor_loop` directly, in call order (lock phase, checks 1-5 with their
  sub-helpers, shared `_schedule_restart` / `_running_and_alive`, then the fan-out), and end
  before `_attempt_restart`.
- Dead code: none. Each helper has exactly one definition and at least one caller
  (`_schedule_restart` and `_running_and_alive` two each). `_MonitorTick` fields are all read
  in `_fan_out_tick` / `_notify_*`. No leftover local of the old loop body.
- Unused imports: 0 (flake8 clean; `uuid`, `logging`, `field` still used). Unused variables: 0.
  `exit_slot` built in `_check_unexpected_exit` before the `starting` branch is unused there,
  as at `c11d6d1a` (moved verbatim; `_ExitSlot(exitcode)` has no side effect).
- Commented-out code: none. Debug prints: none (`print(` / `breakpoint` / `pdb`: 0 hits).
- "Check N" wording: docstrings number the checks 1-5 exactly as the old inline comments at
  `c11d6d1a` (`# 1. Reset window` ... `# 5. Active HEARTBEAT watchdog`). `_schedule_restart`
  says "immediate for check 3, deferred for check 5", which is true. The moved comments
  ("Initial start failure (FR7)", "Crashed from running state", "Logged after the kill, with
  the exitcode appended (FR-S3)", "Kills decided under the lock run in __exit__ ...", "Stop
  dead readers outside the lock", "Callbacks outside the lock", "Launch restart attempts
  asynchronously") are still accurate.
- `_monitor_loop` docstring ("Watch child liveness, reset windows, and backoff retries.") is
  kept verbatim: still true, and AC-3 keeps the target's surface unchanged.
- Naming: unchanged, so no registry key renamed. `_stop_reader` (existing) has no near-twin:
  the reader list is `readers_to_stop`, stopped inline in `_fan_out_tick`.
- Type hints: complete on all 19 helpers and `_MonitorTick`, in module style (`X | None`,
  `list[tuple[...]]`). `pid: int` / `rss: float` match the narrowed values in `_check_memory`
  (`_memory_sampler: Callable[[int], float | None]`, `None` returned early).
- Code moved verbatim from `_monitor_loop` was left as moved: 10 log call sites, 2
  `exit_slot.log` deferred lines, 3 catches (`_send_heartbeat_probe` pipe errors, two
  `except Exception` in `_notify_*`). This keeps the Step 4 equivalence audit valid.
- Tests: no assertion, parameter table or id changed. `tests/test_mcp_monitor_loop_complexity.py`
  has `pytestmark = pytest.mark.timeout(30)`; the characterization file is unchanged since
  Step 3.
- `function-complexity-caps.toml`: PYPOST-1724 entries consistent (`Target`, measured values);
  no value changed in this step.

## Validation Results

All runs via `td-log run test --task PYPOST-1724 -- make <target>`:

- [x] `make complexity-report MODULE=pypost/core/mcp_process_supervisor.py` (CC / ND):
  `_monitor_loop` 2 / 1, `_monitor_tick` 2 / 2, `_inspect_worker` 1 / 0,
  `_reset_healthy_retry_counter` 6 / 1, `_queue_due_restart` 5 / 1, `_check_unexpected_exit`
  7 / 1, `_handle_running_exit` 3 / 1, `_fail_running_exit` 3 / 1, `_schedule_restart` 1 / 0,
  `_running_and_alive` 4 / 0, `_check_memory` 5 / 1, `_update_soft_memory_warning` 6 / 2,
  `_enforce_hard_memory_limit` 3 / 1, `_check_heartbeat` 8 / 1, `_handle_heartbeat_timeout`
  3 / 1, `_fail_heartbeat_timeout` 3 / 1, `_send_heartbeat_probe` 2 / 1, `_fan_out_tick` 3 / 1,
  `_notify_restarting` 4 / 3, `_notify_unexpected` 4 / 3 (all equal to Step 4 and the registry)
- [x] `make check-complexity`: exit 0, `111 entries checked, 0 violations`
- [x] `make lint`: exit 0
- [x] `make typecheck`: exit 0 (175 known, none new)
- [x] `make test PYTEST_ARGS="tests/test_mcp_monitor_loop_complexity.py
  tests/test_mcp_monitor_loop_characterization.py tests/test_mcp_supervisor_lock_discipline.py"`:
  see the roadmap Step 5 entry for the run after Steps 5 and 6
- [x] `make verify-ai-tasks`: exit 0
- [x] All tests have explicit timeout markers (`pytestmark` in the new / changed files)
- [x] No merge conflicts
- [x] Syntax is valid
- [x] Types are correct (mypy baseline gate)

## Notes

- Only docstrings changed. Every measured CC / ND value equals its Step 4 value, so no cap
  changed. Line count unchanged (module 1518 lines).
