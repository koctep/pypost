# PYPOST-1724: Step 3 — Failing Repro

Base: detached HEAD `c11d6d1a`. No production code (`pypost/`) or
`function-complexity-caps.toml` edits.

Behavioural red test: `N/A — no behavioral change` (pure refactor, NFR-1; see
`20-architecture.md` § Implementation Plan). Characterization cases are added green; the only
red element is the AC-1 complexity gate (sibling precedent PYPOST-1720 / PYPOST-1721).

## Files

- `tests/test_mcp_monitor_loop_characterization.py` — CH-45 / CH-46 appended (6 items); no
  existing case edited. The file now has 66 items (60 + 6), all green on `c11d6d1a`; it must
  pass unchanged after Step 4.
- `tests/test_mcp_monitor_loop_complexity.py` — red AC-1 gate (5 items, 3 red).

Both: module `pytestmark = pytest.mark.timeout(30)`. CH-45 / CH-46 reuse the existing harness
(`make_harness`, `run_ticks`, `NowProbe`, `stale`, `crashed`, `hard_harness`, `Journal`,
`lock_acquirable`, line builders); the only new wait is the existing bounded 1 s
`lock_acquirable` probe (one per lock-held line, ~1 s per CH-46 case).

- **CH-45** `test_reaped_cleared_during_lock_phase_only_for_condemned[memory|heartbeat|exit]`:
  `w1` hits the hard limit (CH-23 shape) / a heartbeat timeout (CH-31 shape) / a crash while
  running (CH-14 shape); a `NowProbe` worker inserted after `w1` records
  `(w1.reaped.is_set(), w1.state)` from its sampler callback (same tick, under `_lock`).
  Asserts `(False, "failed")` / `(False, "starting")` / `(True, "starting")`, `reaped` set
  after the tick, and a `terminate` only for memory / heartbeat.
- **CH-46** `test_log_timing_vs_kill_and_fan_out[hb_scheduled|hb_exhausted|exit_scheduled]`:
  `LockProbeLogHandler` on the module logger journals `("log", level, message, lock_held)`
  into the shared `Journal`; each case asserts the exact journal (log lines interleaved with
  `terminate` / `join` / `kill`, reader `close` and callbacks), with the check-3 and
  `heartbeat_timeout` lines lock-held and the deferred check-5 lines lock-free, as designed.

Complexity gate: gate script loaded in-process (same `_gate()` as the siblings); frozen
35-name baseline of the module at `c11d6d1a`; asserts `_monitor_loop` measured and capped at
`CC < 15` / `ND <= 3`, every new qualname within the epic caps, registered and within its
cap, at least one new qualname, and the six PYPOST-1647 primitives keep their caps (registry
equal to the `c11d6d1a` values, measured `<=` cap). Out-of-scope over-limit functions
(`_check_admission`, `stop_worker`, `_apply_ipc_message`, `_attempt_restart`,
`get_process_rss_mb`) are not asserted.

## Commands and results

All test runs: `td-log run test --task PYPOST-1724 -- make test PYTEST_ARGS="<args>"`
(`--report-json=<scratch>` used to read item counts).

- `tests/test_mcp_monitor_loop_characterization.py` → `66 passed` (run 3 times, stable;
  plus a 4th run after the lint fix, passed).
- `tests/test_mcp_monitor_loop_complexity.py` → `3 failed, 2 passed` (below).
- `tests/test_mcp_supervisor_lock_discipline.py` + 9 covering files (one parallel run):

| File | Result |
| --- | --- |
| `test_mcp_supervisor_lock_discipline.py` | 7 passed |
| `test_mcp_process_autorestart_repro.py` | 6 passed, 1 failed (`FT-6`) |
| `test_mcp_ipc_heartbeat_watchdog_repro.py` | 6 passed |
| `test_mcp_process_resource_limits_repro.py` | 7 passed |
| `test_mcp_process_isolation_repro.py` | 6 passed |
| `test_mcp_process_tool_refresh_repro.py` | 5 passed |
| `test_mcp_process_proxy_repro.py` | 4 passed |
| `test_mcp_ipc_protocol_version_repro.py` | 7 passed |
| `test_pypost_1563_failing_repro.py` | 9 passed |
| `test_mcp_process_stress_10x.py` | 5 passed |

- Covering files: 56 items, 55 passed. The one failure is the known baseline `FT-6`
  (`test_initial_start_failure_does_not_trigger_auto_restart`, `OSError: [Errno 98] Address
  already in use` at `blocker.bind`, `:939`; PYPOST-1620, owner PYPOST-1553). It also fails
  alone (re-run: `1 failed, 6 passed`), as recorded by PYPOST-1723. Unrelated to this task;
  Step 4 compares against this before-state.
- `make complexity-report MODULE=pypost/core/mcp_process_supervisor.py` → 35 qualnames;
  `_monitor_loop` 328 / 59 / 8.
- `make lint` → OK (one E501 in the new parametrize list fixed); `make verify-ai-tasks` → OK.

Red output (intended reason only: `_monitor_loop` measures and is capped at 59 / 8; no helper
extracted yet):

```text
test_target_measures_within_epic_caps:
  McpProcessSupervisor._monitor_loop: CC 59 (need < 15), ND 8 (need <= 3)
test_registry_lowers_target_cap: McpProcessSupervisor._monitor_loop: registry cap still 59 / 8
test_registry_registers_extracted_helpers_within_caps: registry not updated for PYPOST-1724:
  no helper extracted from McpProcessSupervisor._monitor_loop (measures (59, 8))
```

Green in the red file: `test_baseline_is_frozen_at_35_names`,
`test_kill_primitives_keep_their_caps`.

## Mutation sanity (reasoned, not applied; no `pypost/` edits in this step)

- **Check-5 line moved into the fan-out** (logged after `_stop_reader`): CH-46
  `hb_scheduled` / `hb_exhausted` fail, the `("log", ...)` entry lands after `("w1",
  "close")`. Logged under the lock instead: entry precedes `terminate` and is lock-held, and
  the exitcode becomes `None`.
- **Check-3 line deferred through `_ExitSlot.log`**: CH-46 `exit_scheduled` fails
  (`lock_held` becomes `False`).
- **`condemned.add(record.process, threading.Event())`** (fresh event): `w1.reaped` is never
  cleared, CH-45 `memory` / `heartbeat` see `True` instead of `False`.
- **Check 3 condemns its record** (`condemned.add` on a dead process): `reaped` is cleared
  under the lock, CH-45 `exit` sees `False` instead of `True`.
- **Fan-out before `__exit__`** (`with` order swapped): CH-46 sees `close` / callback before
  `terminate` and the deferred line; the callback exitcode is `None`.

## Log guardrail

The new cases emit 5 ERROR records, all with allowlisted prefixes
(`mcp_worker_memory_exceeded` 1, `mcp_worker_heartbeat_timeout` 3,
`mcp_worker_restart_exhausted` 1). +5 would use the whole `error_margin: 5`, so after the
Step 3 review the orchestrator raised `baseline_error_count` 250 → 255 in
`tests/expected_log_allowlist.yaml` (PYPOST-1724 comment) and moved the pin in
`tests/test_verify_test_log_guardrails.py` to 255 (PYPOST-1723 precedent).
