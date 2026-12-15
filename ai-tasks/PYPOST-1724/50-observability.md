# PYPOST-1724: Observability Implementation

## Decision

No observability change. PYPOST-1724 is a behaviour-preserving refactor of
`McpProcessSupervisor._monitor_loop`. AC-3 / the NFR require every log event of the monitor path
to stay byte-identical (text, level, args, `exc_info`) and to keep its position relative to the
kill, reader stop and callback; no new logging is added. All of this holds, so this step
changes no code. No metrics are added: the supervisor never called the metrics tracker.

## Logging Implementation

### Added Logs

None. `_MonitorTick` and the 19 helpers contain only moved calls. Method: an AST walk extracts
every `logger.<level>(...)` call and every `exit_slot.log = (...)` tuple from `_monitor_loop`
at `c11d6d1a` and from `_monitor_loop` plus its 19 helpers now, and compares the unparsed text.
Result: 12 before, 12 after, multiset equal (10 `logger.*` calls, 2 deferred `exit_slot.log`
lines). The module-level emitters (`_reap_condemned`: `logger.log(level, fmt, *args,
slot.value)` and `mcp_worker_condemned_reap_error`) are untouched. No `print(`.

### Signals Inventory

Location is `pypost/core/mcp_process_supervisor.py`, new line (old line at `c11d6d1a`). "Pinned
by" lists tests that assert the exact `(levelname, getMessage())` via `lines(caplog) == [...]`
or the line builders `restart_line` / `exhausted_line` / `unexpected_line`
(`tests/test_mcp_monitor_loop_characterization.py`, abbreviated CH).

| Event | Level | Helper :new (:old) | Emitted | Pinned by |
| ----- | ----- | ------------------ | ------- | --------- |
| `mcp_worker_restart_counter_reset` | INFO | `_reset_healthy_retry_counter` :906 (:875) | under lock, check 1 | CH counter-reset tests (3) |
| `mcp_worker_unexpected_exit ... prior_state=starting` | ERROR | `_check_unexpected_exit` :945 (:910) | under lock, check 3 | CH `unexpected_line(..., "starting")` |
| `mcp_worker_restart_scheduled` (check 3) | INFO | `_handle_running_exit` :972 (:963) | under lock, at once | CH `restart_line`, CH-46 `exit_scheduled` |
| `mcp_worker_restart_exhausted` (check 3) | ERROR | `_fail_running_exit` :1007 (:933) | under lock | CH `exhausted_line` (exit exhausted) |
| `mcp_worker_unexpected_exit ... prior_state=running` | ERROR | `_fail_running_exit` :1017 (:943) | under lock | CH `unexpected_line(..., "running")` |
| `mcp_worker_memory_warning` | WARNING | `_update_soft_memory_warning` :1083 (:1005) | under lock, check 4 | CH soft-limit warns once / re-arms |
| `mcp_worker_memory_exceeded` | ERROR | `_enforce_hard_memory_limit` :1112 (:1024) | under lock, before kill | CH hard-limit tests, memory-before-heartbeat |
| `mcp_worker_heartbeat_timeout` | ERROR | `_handle_heartbeat_timeout` :1155 (:1054) | under lock, check 5 | CH heartbeat-timeout tests, CH-46 |
| `mcp_worker_restart_scheduled ... reason=heartbeat_timeout` | INFO (deferred) | `_handle_heartbeat_timeout` :1172 (:1081) | after kill, exitcode appended | CH `restart_line(hb=True)`, CH-46 `hb_scheduled` |
| `mcp_worker_restart_exhausted` (check 5) | ERROR (deferred) | `_fail_heartbeat_timeout` :1212 (:1111) | after kill, exitcode appended | CH heartbeat exhausted, CH-46 `hb_exhausted` |
| `mcp_supervisor_restarting_callback_error` | ERROR (`exception`) | `_notify_restarting` :1267 (:1154) | post-lock fan-out | CH callback errors logged, fan-out continues |
| `mcp_supervisor_unexpected_exit_callback_error` | ERROR (`exception`) | `_notify_unexpected` :1280 (:1165) | post-lock fan-out | CH callback errors, threaded watchdog survives |
| deferred line emitter / `mcp_worker_condemned_reap_error` | slot level / ERROR | `_reap_condemned` :182 / :184 (same) | in `_CondemnedProcesses.__exit__` | lock discipline S4-S6 |

Timing relative to the lock, kill, reader stop and callbacks is pinned by CH-45 / CH-46
(lock-held probe for the check-3 immediate line, deferred lines after the kill).

### funcName / lineno

`funcName` changes (`_monitor_loop` -> the helper names above) and every `lineno` changes. This
is harmless: no formatter prints them. `pypost/main.py:38` uses
`"%(asctime)s %(name)s %(levelname)s %(message)s"`; `pyproject.toml:109` `log_format` is
`"%(asctime)s %(levelname)-8s %(name)s: %(message)s"`. `grep` finds no `funcName` /
`%(lineno)` use in `pypost/`. The logger (`getLogger(__name__)`) is the same.

### Broad Catches

Moved with the same `try` extents, as silent or logging as before:

| Catch | Old line | New line | Behaviour |
| ----- | -------- | -------- | --------- |
| HEARTBEAT send (`BrokenPipeError, OSError, EOFError, ValueError`) | :1139 | :1236 | silent `pass` |
| `on_worker_restarting` (`Exception`) | :1153 | :1266 | `logger.exception`, next callback runs |
| `on_unexpected_exit` (`Exception`) | :1164 | :1279 | `logger.exception`, next callback runs |

`_escalate_kill` (`except Exception: pass`) is unchanged (PYPOST-1655 owns narrowing it).

### ERROR Records and Allowlist

- No new ERROR record in production paths: the ERROR-level set (6 event names, 7 immediate
  call sites, plus 1 deferred `restart_exhausted` line; the other deferred line is INFO) is
  the same set, emitted under the same conditions.
- `tests/expected_log_allowlist.yaml`: every monitor ERROR prefix is already a rule
  (`mcp_worker_unexpected_exit`, `_restart_exhausted`, `_memory_exceeded`,
  `_heartbeat_timeout`, `mcp_supervisor_restarting_callback_error`,
  `_unexpected_exit_callback_error`, `mcp_worker_condemned_reap_error`). No rule added.
- `baseline_error_count: 255` (Step 3: 250 + 5 for CH-45 / CH-46 test-only ERROR records,
  comment in the YAML) matches the pin in `tests/test_verify_test_log_guardrails.py`
  (`== 255`). Step 4 and this step add no tests and no ERROR emitters, so the baseline stays
  consistent; `error_margin: 5` unchanged.

### Log Structure

- Structured logs: yes (`event_name key=value` format strings with `%`-style lazy args)
- Includes context: yes (instance id, pid, exitcode, attempt / max retries, delay, RSS, limits)
- Log levels: INFO, WARNING, ERROR (unchanged; no DEBUG in the monitor path)

### Sensitive Data

No secrets are logged. The monitor logs ids, pids, exitcodes, counters, RSS and limits only;
callback errors log the instance id plus the traceback of the callback's exception.

## Recommendation (not implemented)

A DEBUG tick trace is not recommended now: the tick runs every 50 ms per supervisor, so even a
gated DEBUG line would flood DEBUG logs, and the AC-3 freeze forbids new events here. If
diagnosis needs it later (candidate owners PYPOST-1735 monitor-thread survival, PYPOST-1660 log
configuration), prefer one rate-limited DEBUG summary emitted from `_fan_out_tick` only when a
tick decided something (`len(unexpected)`, `len(restarting_events)`, `len(restart_attempts)`,
`len(readers_to_stop)`, condemned count), and a monitor-thread liveness metric under
PYPOST-1661 rather than per-tick logs.

## Metrics Implementation (if applicable)

N/A. No metric calls before or after.

## Monitoring Integration

- [ ] Prometheus metrics (N/A)
- [ ] Grafana dashboards (N/A)
- [ ] Alerting rules (N/A)
- [ ] Log aggregation (N/A: event names and formats did not change, so log queries still work)

## Validation Results

- [x] Logs are correctly formatted (AST multiset comparison equal; 30 exact
  `lines(caplog) == [...]` assertions in the CH suite)
- [x] Metrics are collected correctly (N/A, no metrics)
- [x] Logging works in error scenarios (exit, exhausted, hard limit, heartbeat timeout,
  callback errors, reap error)
- [x] Large data structures are not logged (scalars only)
- [x] Metrics are available for monitoring (N/A)
- [x] `td-log observability --task PYPOST-1724 --agent claude_code`: run before this step (exit 0)
- [x] Test run after Steps 5 and 6: see the roadmap Step 6 entry
