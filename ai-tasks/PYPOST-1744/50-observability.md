# PYPOST-1744: Observability Implementation

`PYPOST-1744` (`EID-3`, child of epic `PYPOST-1663` / `TD-6` / `F-P1-007`) eliminates the final
**Unlinked** operational chain in observability audit § 8.4 by propagating `execution_id`
(`^[0-9a-f]{16}$`) and `instance_id` bidirectionally across the process-mode MCP boundary:

- `pypost/core/mcp_worker_ipc.py` (additive optional `"execution_id"` field on `MSG_V = 1`
  envelopes + `message_execution_id` extractor; zero logger calls),
- `pypost/core/mcp_process_supervisor.py` (**35** updated log sites: 25 uncapped lifecycle /
  control / IPC demux / restart sites + 10 capped monitor-loop sites [8 immediate + 2 deferred
  `exit_slot.log` templates]; zero new functions, `+0 CC / +0 ND` on all 26 capped functions), and
- `pypost/core/mcp_worker_process.py` (**4** updated log sites, including both Epic AC-3 mandated
  failure events `mcp_worker_start_failed` and `mcp_worker_update_tools_failed`; 4 pinned
  characterization/pre-trust sites intentionally unchanged).

This change enriches **39 existing log sites** (35 supervisor + 4 worker) with `execution_id` (and
`instance_id` on all 4 worker sites) while adding **zero new log events**, **zero log-level
changes**, **zero Prometheus metrics**, **zero OpenTelemetry spans**, and **zero edits** to
`tests/expected_log_allowlist.yaml`, `pypost/core/mcp_server_impl.py`, or `doc/dev/logging.md`.

## Logging Implementation

### Added Logs

No new log event names or log levels were introduced; every enriched site preserves its
established syslog-compatible severity across parent supervisor (`pypost.core.mcp_process_supervisor`)
and headless child worker (`pypost.core.mcp_worker_process`):

- **EMERG**: None — application has no emergency-level MCP worker events.
- **ALERT**: None — operator alerting is handled separately by `AlertManager` (untouched).
- **CRIT**: None — no critical system-wide failures in the MCP worker process chain.
- **ERR** (15 enriched sites: 2 Epic AC-3 worker + 13 supervisor):
  - **Worker (2 — Epic AC-3 mandated):**
    - `pypost/core/mcp_worker_process.py:160` (`ERROR` via `logger.exception`) —
      `mcp_worker_start_failed instance_id=%s execution_id=%s`: non-`OSError` startup exception in
      `_run_uvicorn`.
    - `pypost/core/mcp_worker_process.py:379` (`ERROR`) —
      `mcp_worker_update_tools_failed instance_id=%s execution_id=%s error=%s`: exception while
      applying `UPDATE_TOOLS` in `_WorkerSession._handle_update_tools`.
  - **Supervisor (13 — 7 uncapped + 5 capped immediate + 1 capped deferred):**
    - `pypost/core/mcp_process_supervisor.py:831` (`ERROR` via `logger.exception`) —
      `mcp_worker_activity_callback_failed instance_id=%s execution_id=%s`
    - `pypost/core/mcp_process_supervisor.py:859` (`ERROR`) —
      `mcp_worker_start_failed instance_id=%s pid=%s error=%s execution_id=%s`
    - `pypost/core/mcp_process_supervisor.py:877` (`ERROR`) —
      `mcp_worker_ipc_error instance_id=%s pid=%s message=%s execution_id=%s`
    - `pypost/core/mcp_process_supervisor.py:1001` (`ERROR`, capped) —
      `mcp_worker_unexpected_exit instance_id=%s pid=%s exitcode=%s prior_state=starting%s`
    - `pypost/core/mcp_process_supervisor.py:1065` (`ERROR`, capped) —
      `mcp_worker_restart_exhausted instance_id=%s attempts=%d max_retries=%d exitcode=%s%s`
    - `pypost/core/mcp_process_supervisor.py:1076` (`ERROR`, capped) —
      `mcp_worker_unexpected_exit instance_id=%s pid=%s exitcode=%s prior_state=running%s`
    - `pypost/core/mcp_process_supervisor.py:1173` (`ERROR`, capped) —
      `mcp_worker_memory_exceeded instance_id=%s pid=%d rss_mb=%.1f hard_limit_mb=%.1f%s`
    - `pypost/core/mcp_process_supervisor.py:1217` (`ERROR`, capped) —
      `mcp_worker_heartbeat_timeout instance_id=%s pid=%s timeout_s=%.2f%s`
    - `pypost/core/mcp_process_supervisor.py:1276` (`logging.ERROR`, capped deferred `exit_slot.log`,
      emitted via `_reap_condemned:191`) —
      `mcp_worker_restart_exhausted instance_id=%s attempts=%d max_retries=%d exitcode=%s` +
      `execution_id_suffix(record.execution_id).replace("%", "%%")`
    - `pypost/core/mcp_process_supervisor.py:1368` (`ERROR`) —
      `mcp_worker_restart_admission_rejected instance_id=%s reason=%s%s`
    - `pypost/core/mcp_process_supervisor.py:1413` (`ERROR`) —
      `mcp_worker_restart_start_send_failed instance_id=%s error=%s execution_id=%s`
    - `pypost/core/mcp_process_supervisor.py:1511` (`ERROR`) —
      `mcp_worker_restart_process_start_failed instance_id=%s error=%s%s`
    - `pypost/core/mcp_process_supervisor.py:1574` (`ERROR`) —
      `mcp_worker_restart_exhausted instance_id=%s attempts=%d max_retries=%d exitcode=%s%s`
- **WARNING** (7 enriched sites, all supervisor):
  - `pypost/core/mcp_process_supervisor.py:465` — `mcp_worker_update_tools_send_failed`
  - `pypost/core/mcp_process_supervisor.py:507` — `mcp_worker_update_variables_send_failed`
  - `pypost/core/mcp_process_supervisor.py:607` — `mcp_worker_terminate` (`signal=SIGTERM`)
  - `pypost/core/mcp_process_supervisor.py:621` — `mcp_worker_kill` (`signal=SIGKILL`)
  - `pypost/core/mcp_process_supervisor.py:819` — `mcp_worker_activity_decode_failed`
  - `pypost/core/mcp_process_supervisor.py:909` — `mcp_worker_heartbeat_pong_mismatch`
  - `pypost/core/mcp_process_supervisor.py:1143` (capped) — `mcp_worker_memory_warning`
- **NOTICE**: None — Python stdlib `logging` maps operational lifecycle milestones to `INFO`.
- **INFO** (12 enriched sites, all supervisor — 9 uncapped + 2 capped immediate + 1 capped deferred):
  - `pypost/core/mcp_process_supervisor.py:391` — `mcp_worker_spawned` (`spawn_worker`)
  - `pypost/core/mcp_process_supervisor.py:579` — `mcp_worker_restart_cancelled`
    (`reason=operator_stop`)
  - `pypost/core/mcp_process_supervisor.py:591` — `mcp_worker_stop_requested`
  - `pypost/core/mcp_process_supervisor.py:635` — `mcp_worker_stop_finished`
  - `pypost/core/mcp_process_supervisor.py:667` — `mcp_worker_restart_cancelled`
    (`reason=supervisor_shutdown`)
  - `pypost/core/mcp_process_supervisor.py:847` — `mcp_worker_started`
  - `pypost/core/mcp_process_supervisor.py:961` (capped) — `mcp_worker_restart_counter_reset`
  - `pypost/core/mcp_process_supervisor.py:1029` (capped) — `mcp_worker_restart_scheduled`
  - `pypost/core/mcp_process_supervisor.py:1235` (capped deferred `exit_slot.log`, emitted via
    `_reap_condemned:191`) — `mcp_worker_restart_scheduled` (`reason=heartbeat_timeout`)
  - `pypost/core/mcp_process_supervisor.py:1463` — `mcp_worker_restarted`
  - `pypost/core/mcp_process_supervisor.py:1522` — `mcp_worker_spawned` (`_spawn_restart_process`)
  - `pypost/core/mcp_process_supervisor.py:1559` — `mcp_worker_restart_scheduled`
    (`_handle_restart_failure`)
- **DEBUG** (5 enriched sites: 3 supervisor + 2 worker):
  - `pypost/core/mcp_process_supervisor.py:456` — `mcp_worker_update_tools_sent`
  - `pypost/core/mcp_process_supervisor.py:868` — `mcp_worker_ipc_ack`
  - `pypost/core/mcp_process_supervisor.py:900` — `mcp_worker_heartbeat_pong`
  - `pypost/core/mcp_worker_process.py:399` — `mcp_worker_variables_updated`
  - `pypost/core/mcp_worker_process.py:494` — `mcp_worker_template_service_initialized`

**Log-level appropriateness:** Every event retains its pre-existing level (`PYPOST-1659` / `TD-2`
boundary respected). High-frequency control acknowledgements, heartbeat pongs, variable updates, and
template initialization remain at `DEBUG`; worker spawn, start, restart scheduling/completion, and
stop lifecycle milestones remain at `INFO`; send failures, kill escalations, soft memory warnings,
decode failures, and heartbeat nonce mismatches remain at `WARNING`; and crashes, hard memory kills,
heartbeat timeouts, restart exhaustion, startup failures, and tool-update failures remain at
`ERROR`.

### Complete 39-Site Enriched Event Audit

#### Worker Process (`pypost/core/mcp_worker_process.py` — 4 updated sites)

| # | Event Name | Live Line & Function | Level | Exact Format & Correlation Contract | PII / Secret Safety |
| ---: | --- | --- | --- | --- | --- |
| 1 | `mcp_worker_start_failed` (**Epic AC-3**) | `:160` `_run_uvicorn` | `ERROR` (`exception`) | `mcp_worker_start_failed instance_id=%s execution_id=%s` (`_instance_id_label(instance_id)`, `execution_id_or_dash(execution_id)`) | Opaque `instance_id` and 16-hex `execution_id` (`-` when unbound); no variable snapshots or secrets |
| 2 | `mcp_worker_update_tools_failed` (**Epic AC-3**) | `:379` `_WorkerSession._handle_update_tools` | `ERROR` | `mcp_worker_update_tools_failed instance_id=%s execution_id=%s error=%s` (`_instance_id_label(self.instance_id)`, `execution_id_or_dash()`, `err_name`) | Logs `type(exc).__name__` + opaque IDs only; no tool definitions, inputs, or payload dumps |
| 3 | `mcp_worker_variables_updated` | `:399` `_WorkerSession._handle_update_variables` | `DEBUG` | `mcp_worker_variables_updated variable_count=%d hidden_count=%d instance_id=%s execution_id=%s` | Scalar counts + opaque IDs only; **never** logs variable names, hidden keys, or secret values |
| 4 | `mcp_worker_template_service_initialized` | `:494` `_build_impl` | `DEBUG` | `mcp_worker_template_service_initialized server_type=%s instance_id=%s execution_id=%s` | Logs `"proxy"` / `"local"` + opaque IDs only; preserves `test_pypost_1563_failing_repro.py:511` prefix |

#### Process Supervisor (`pypost/core/mcp_process_supervisor.py` — 35 updated sites)

| # | Event Name | Live Line & Function | Level | `execution_id` Contract | Notes & Compatibility |
| ---: | --- | --- | --- | --- | --- |
| 1 | `mcp_worker_spawned` | `:391` `spawn_worker` | `INFO` | `execution_id=%s` (`exec_id` minted 16-hex) | Preserves `instance_id=... ` prefix (`test_mcp_process_proxy_repro.py:94`) |
| 2 | `mcp_worker_update_tools_sent` | `:456` `update_tools` | `DEBUG` | `execution_id=%s` (`get_execution_id() or new_execution_id()`) | Preserves `tool_count=%d` prefix (`test_mcp_process_tool_refresh_repro.py:242`) |
| 3 | `mcp_worker_update_tools_send_failed` | `:465` `update_tools` | `WARNING` | `execution_id=%s` (`exec_id`) | Matches `UPDATE_TOOLS` envelope ID |
| 4 | `mcp_worker_update_variables_send_failed` | `:507` `update_variables` | `WARNING` | `execution_id=%s` (`exec_id`) | Matches `UPDATE_VARIABLES` envelope ID; no variable values logged |
| 5 | `mcp_worker_restart_cancelled` | `:579` `stop_worker` | `INFO` | `%s` (`execution_id_suffix(exec_id)`) | `reason=operator_stop`; omits suffix when unbound |
| 6 | `mcp_worker_stop_requested` | `:591` `stop_worker` | `INFO` | `%s` (`execution_id_suffix(exec_id)`) | Matches `STOP` envelope ID |
| 7 | `mcp_worker_terminate` | `:607` `stop_worker` | `WARNING` | `%s` (`execution_id_suffix(exec_id)`) | `signal=SIGTERM` escalation |
| 8 | `mcp_worker_kill` | `:621` `stop_worker` | `WARNING` | `%s` (`execution_id_suffix(exec_id)`) | `signal=SIGKILL` escalation |
| 9 | `mcp_worker_stop_finished` | `:635` `stop_worker` | `INFO` | `%s` (`execution_id_suffix(exec_id)`) | Scalar `pid`, `alive`, `exitcode` |
| 10 | `mcp_worker_restart_cancelled` | `:667` `shutdown` | `INFO` | `%s` (`execution_id_suffix(record.execution_id)`) | `reason=supervisor_shutdown` |
| 11 | `mcp_worker_activity_decode_failed` | `:819` `_apply_ipc_message` | `WARNING` | `execution_id=%s` (`execution_id_or_dash(activity_eid)`) | Logs `type(exc).__name__` only; no raw activity payload |
| 12 | `mcp_worker_activity_callback_failed` | `:831` `_apply_ipc_message` | `ERROR` (`exception`) | `execution_id=%s` (`execution_id_or_dash(activity_eid)`) | Correlates `on_activity` exception with `msg_eid or record_eid` |
| 13 | `mcp_worker_started` | `:847` `_apply_ipc_message` | `INFO` | `execution_id=%s` (`execution_id_or_dash(resolved_eid)`) | Preserves `instance_id=... ` prefix (`test_mcp_process_proxy_repro.py:95`) |
| 14 | `mcp_worker_start_failed` | `:859` `_apply_ipc_message` | `ERROR` | `execution_id=%s` (`execution_id_or_dash(resolved_eid)`) | Pairs with child worker `:160` via `START_FAILED` `execution_id` |
| 15 | `mcp_worker_ipc_ack` | `:868` `_apply_ipc_message` | `DEBUG` | `execution_id=%s` (`execution_id_or_dash(resolved_eid)`) | Correlates `UPDATE_TOOLS` / `UPDATE_VARIABLES` `ACK` |
| 16 | `mcp_worker_ipc_error` | `:877` `_apply_ipc_message` | `ERROR` | `execution_id=%s` (`execution_id_or_dash(resolved_eid)`) | Pairs with child worker `WORKER_ERROR` `execution_id` |
| 17 | `mcp_worker_heartbeat_pong` | `:900` `_apply_ipc_message` | `DEBUG` | `execution_id=%s` (`execution_id_or_dash(resolved_eid)`) | Scalar `latency_s` + opaque ID |
| 18 | `mcp_worker_heartbeat_pong_mismatch` | `:909` `_apply_ipc_message` | `WARNING` | `execution_id=%s` (`execution_id_or_dash(resolved_eid)`) | Nonce mismatch + opaque ID |
| 19 | `mcp_worker_restart_counter_reset` | `:961` `_reset_healthy_retry_counter` (**capped**) | `INFO` | `%s` (`execution_id_suffix(record.execution_id)`) | `+0 CC / +0 ND`; omits suffix when `record.execution_id is None` |
| 20 | `mcp_worker_unexpected_exit` | `:1001` `_check_unexpected_exit` (**capped**) | `ERROR` | `%s` (`execution_id_suffix(record.execution_id)`) | `prior_state=starting`; `+0 CC / +0 ND`; allowlist prefix preserved |
| 21 | `mcp_worker_restart_scheduled` | `:1029` `_handle_running_exit` (**capped**) | `INFO` | `%s` (`execution_id_suffix(record.execution_id)`) | `+0 CC / +0 ND` |
| 22 | `mcp_worker_restart_exhausted` | `:1065` `_fail_running_exit` (**capped**) | `ERROR` | `%s` (`execution_id_suffix(record.execution_id)`) | `+0 CC / +0 ND`; allowlist prefix preserved |
| 23 | `mcp_worker_unexpected_exit` | `:1076` `_fail_running_exit` (**capped**) | `ERROR` | `%s` (`execution_id_suffix(record.execution_id)`) | `prior_state=running`; `+0 CC / +0 ND`; allowlist prefix preserved |
| 24 | `mcp_worker_memory_warning` | `:1143` `_update_soft_memory_warning` (**capped**) | `WARNING` | `%s` (`execution_id_suffix(record.execution_id)`) | `+0 CC / +0 ND` |
| 25 | `mcp_worker_memory_exceeded` | `:1173` `_enforce_hard_memory_limit` (**capped**) | `ERROR` | `%s` (`execution_id_suffix(record.execution_id)`) | `+0 CC / +0 ND`; allowlist prefix preserved |
| 26 | `mcp_worker_heartbeat_timeout` | `:1217` `_handle_heartbeat_timeout` (**capped**) | `ERROR` | `%s` (`execution_id_suffix(record.execution_id)`) | `+0 CC / +0 ND`; allowlist prefix preserved |
| 27 | `mcp_worker_restart_scheduled` | `:1235` `_handle_heartbeat_timeout` (**capped**, deferred `exit_slot.log`) | `INFO` | `fmt + execution_id_suffix(record.execution_id).replace("%", "%%")` | `reason=heartbeat_timeout`; keeps `exitcode=%s` final for frozen `_reap_condemned:191`; `+0 CC / +0 ND` |
| 28 | `mcp_worker_restart_exhausted` | `:1276` `_fail_heartbeat_timeout` (**capped**, deferred `exit_slot.log`) | `ERROR` | `fmt + execution_id_suffix(record.execution_id).replace("%", "%%")` | Keeps `exitcode=%s` final for frozen `_reap_condemned:191`; `+0 CC / +0 ND`; allowlist prefix preserved |
| 29 | `mcp_worker_restart_admission_rejected` | `:1368` `_attempt_restart` | `ERROR` | `%s` (`execution_id_suffix(record.execution_id)`) | Correlates admission failure with prior generation ID |
| 30 | `mcp_worker_restart_start_send_failed` | `:1413` `_attempt_restart` | `ERROR` | `execution_id=%s` (`execution_id_or_dash(restart_eid)`) | Correlates failed `START` send with newly minted `restart_eid` |
| 31 | `mcp_worker_restarted` | `:1463` `_attempt_restart` | `INFO` | `execution_id=%s` (`execution_id_or_dash(restarted_eid)`) | Correlates restart completion with newly minted `restart_eid` |
| 32 | `mcp_worker_restart_process_start_failed` | `:1511` `_spawn_restart_process` | `ERROR` | `%s` (`execution_id_suffix(record.execution_id)`) | Preserves exact string in `test_mcp_supervisor_lock_discipline.py:352` when `None`; allowlist prefix preserved |
| 33 | `mcp_worker_spawned` | `:1522` `_spawn_restart_process` | `INFO` | `execution_id=%s` (`restart_eid` minted post-`process.start()`) | Distinct 16-hex token (`eid_2 != eid_1`) for replacement worker |
| 34 | `mcp_worker_restart_scheduled` | `:1559` `_handle_restart_failure` | `INFO` | `%s` (`execution_id_suffix(record.execution_id)`) | Omits suffix when unbound |
| 35 | `mcp_worker_restart_exhausted` | `:1574` `_handle_restart_failure` | `ERROR` | `%s` (`execution_id_suffix(record.execution_id)`) | Omits suffix when unbound; allowlist prefix preserved |

#### Intentionally Untouched Log Sites (Verified)

- **`pypost/core/mcp_worker_process.py` (4 sites):** `mcp_worker_fatal` (`:184`, pinned in CH-18 /
  CH-20), `mcp_worker_ipc_version_rejected` (`:315`, pre-trust, pinned in CH-12), and both
  `mcp_worker_debug_opcode_rejected` sites (`:440`, `:450`, pinned in CH-14 / CH-22).
- **`pypost/core/mcp_process_supervisor.py` (13 sites):** frozen `_reap_condemned` dispatch &
  `mcp_worker_condemned_reap_error` (`:191`, `:193`, `PYPOST-1647` kill primitive), pre-mint
  `mcp_worker_spawn_admission_rejected` (`:292`, `:316`), generic `mcp_supervisor_shutdown_error`
  (`:680`), `mcp_ipc_reader_error` (`:771`), pre-trust `mcp_supervisor_ipc_version_rejected` (`:783`,
  pinned by `test_mcp_ipc_protocol_version_repro.py`), and the 6 callback-fault logs without record
  context (`:1338`, `:1351`, `:1384`, `:1476`, `:1595`, `:1603`).

### Log Structure

- **Structured logs**: yes — plain-text `<event_name> <key>=<value> ...` following
  `doc/dev/logging.md`, carrying `instance_id=<id>` and `execution_id=<eid>` (matching the
  observability audit `M-10` identifier pattern `\b([a-z_]*_id|generation|pid)=`).
- **Formatting discipline**: 100% lazy `%` formatting across all 39 sites (including the 2 deferred
  `exit_slot.log` templates where `.replace("%", "%%")` escapes any literal `%` on the appended
  suffix before `_reap_condemned` executes `logger.log(level, fmt, *args, slot.value)`); zero
  f-strings in log calls; zero `print()` statements (`flake8` `T201` clean).
- **Includes context**: yes — every process-mode lifecycle generation mints a distinct 16-hex
  `execution_id` on spawn and on restart, propagates `instance_id` + `execution_id` across `MSG_V = 1`
  IPC envelopes (`START`, `STARTED`, `START_FAILED`, `UPDATE_TOOLS`, `UPDATE_VARIABLES`,
  `HEARTBEAT`, `HEARTBEAT_PONG`, `ACK`, `WORKER_ERROR`, `STOP`, `EXITED`, `ACTIVITY_RECORDED`),
  binds `optional_execution_context` across thread (`_run_uvicorn`) and callback (`on_activity`)
  boundaries with guaranteed `finally` reset, and omits `"execution_id"` on unbound IPC envelopes.
- **Log levels**: `DEBUG`, `INFO`, `WARNING`, `ERROR` (100% preserved from pre-existing sites).
- **Capped monitor helper strategy**: all 10 capped monitor-loop sites use straight-line
  `execution_id_suffix(record.execution_id)` (`+0 CC / +0 ND`), appending `" execution_id=<eid>"`
  when bound and `""` when `record.execution_id is None`, preserving all 30+ exact-string assertions
  in `tests/test_mcp_monitor_loop_characterization.py` and all 26 supervisor complexity caps.

### PII and Secret-Safety Audit

Audited all 39 modified log sites and all modified IPC envelope payloads across
`mcp_worker_ipc.py`, `mcp_process_supervisor.py`, and `mcp_worker_process.py`:

1. **Opaque identifiers only:** `execution_id` is a random 16-character lowercase hex token
   (`uuid.uuid4().hex[:16]`, 64 bits of randomness) and `instance_id` is an opaque MCP server
   instance identifier normalized through `_instance_id_label` (`"-"` when unbound/blank/non-str).
   Neither carries user input, secrets, credentials, or request payloads.
2. **Zero secret variables leaked:** `mcp_worker_variables_updated` (`mcp_worker_process.py:399`)
   logs only scalar `len(store.variables)` and `len(store.hidden_keys)` alongside `instance_id` and
   `execution_id`; `mcp_worker_update_variables_send_failed` (`mcp_process_supervisor.py:507`) logs
   only `instance_id` and `execution_id`. No environment variable names, hidden keys, or secret
   values appear in any log.
3. **Zero tool inputs or activity payload dumps leaked:** `mcp_worker_update_tools_failed` (`:379`)
   logs `type(exc).__name__` only (never tool schemas or arguments); `mcp_worker_activity_decode_failed`
   (`:819`) logs `type(exc).__name__` only (never raw entry dicts); `mcp_worker_start_failed`
   (`:160`) logs `instance_id` and `execution_id` only alongside the exception traceback.
4. **No large data structures logged:** every added log field is a scalar opaque string (16-hex
   `execution_id`, `instance_id`, or `"-"`).
5. **Headless Qt-free boundary intact:** neither `mcp_worker_ipc.py` nor `mcp_worker_process.py`
   imports `PySide6` (verified by AST check in `test_ipc_make_message_optional_execution_id_and_extractor`).

### Test-Log Guardrails and Allowlist Alignment

- **`tests/expected_log_allowlist.yaml` untouched:** `baseline_error_count: 255` and
  `error_margin: 5` remain unchanged, with zero new allowlist rules added.
- **Prefix alignment on all allowlisted supervisor `ERROR` rules (`expected_log_allowlist.yaml:70-88`):**
  every modified supervisor `ERROR` event keeps its exact event-name prefix unchanged:
  - `mcp_worker_unexpected_exit` (`:71`) matches `:1001` and `:1076`,
  - `mcp_worker_restart_exhausted` (`:73`) matches `:1065`, `:1276`, and `:1574`,
  - `mcp_worker_memory_exceeded` (`:75`) matches `:1173`,
  - `mcp_worker_heartbeat_timeout` (`:77`) matches `:1217`,
  - `mcp_worker_restart_process_start_failed` (`:85`) matches `:1511`,
  - untouched callback/reap rules (`:79`, `:81`, `:87`) remain exact matches.
- **Zero root-logger `ERROR` drift (`+0`):** neither `mcp_worker_start_failed` nor
  `mcp_worker_update_tools_failed` on `pypost.core.mcp_worker_process` is listed in
  `tests/expected_log_allowlist.yaml`. Every test in `tests/test_mcp_worker_execution_id_propagation.py`
  that exercises worker or supervisor logs — including forced `mcp_worker_start_failed` (`:987`,
  `:1008`), forced `mcp_worker_update_tools_failed` (`:1079`), and monitor-loop `ERROR` paths
  (`:855`, `:915`) — captures records through `_capture_isolated_logs` (`propagate = False`,
  restoring `propagate`, `level`, and handler list in `finally`), verified at **0 root-logger ERROR
  lines** (`+0` drift) with `--log-file-level=WARNING`.

### Explicit Scope Boundaries

Verified via `git status` and `git diff`:

- **No distributed tracing or OpenTelemetry spans:** zero OTel imports, spans, W3C `traceparent`
  headers, or tracing exporters added (`10-requirements.md` `NFR-7`).
- **No high-cardinality Prometheus metric labels:** zero Prometheus metrics or labels added
  (`execution_id` and `instance_id` must never create unbounded metric series).
- **No `EID-4` (`PYPOST-1746`) edits:** `pypost/core/mcp_server_impl.py`,
  `pypost/core/mcp_activity_log.py`, and `pypost/core/mcp_observability.py` remain untouched.
- **No adjacent MCP observability debt edits:** worker logging setup (`PYPOST-1660` / `TD-3`),
  worker metrics IPC forwarding (`PYPOST-1661` / `TD-4`), and bounded-reason failure counters
  (`PYPOST-1662` / `TD-5`) remain untouched; `MSG_V` remains `1`.
- **No `doc/dev/logging.md` edit in Step 6:** reserved for Step 8 (`td-70-dev-docs`).

## Metrics Implementation (if applicable)

### Performance Metrics

None added in `PYPOST-1744`:

- **Response time**: Existing `latency_s` field on `mcp_worker_heartbeat_pong` (`:900`) and
  `uptime_s` on `mcp_worker_restart_counter_reset` (`:961`) remain unchanged (now correlated with
  `execution_id`).
- **Throughput**: N/A — worker metrics IPC forwarding belongs to `PYPOST-1661` (`TD-4`).
- **Error rate**: N/A — bounded-reason failure counters belong to `PYPOST-1662` (`TD-5`).

### Business Metrics

- None — `execution_id` is a per-operation high-cardinality correlation token and must **never** be
  attached as a Prometheus metric label (would cause unbounded time-series cardinality explosion).

### System Health Metrics

- **Resource usage**: Existing RSS monitoring (`mcp_worker_memory_warning` `:1143`,
  `mcp_worker_memory_exceeded` `:1173`) and heartbeat latency/timeout monitoring remain intact and
  now correlate to the exact worker generation via `execution_id`. Memory overhead is one optional
  16-char `str` on `_WorkerRecord` and `_WorkerSession` plus bounded `ContextVar` tokens reset in
  `finally`.
- **Component status**: Existing worker lifecycle state transitions (`starting`, `running`,
  `failed`, `restarting`) remain unchanged; no new threads, queues, or daemons introduced.

## Monitoring Integration

Integration with monitoring systems:

- [ ] Prometheus metrics — N/A for `PYPOST-1744` (high-cardinality `execution_id` excluded from
  metric labels; worker metrics IPC forwarding tracked in `PYPOST-1661` / `TD-4`).
- [ ] Grafana dashboards — N/A directly in `PYPOST-1744` (log queries can now filter a complete
  process-mode MCP worker spawn, restart, update, heartbeat, failure, and stop lifecycle by
  `execution_id=<16-hex>` alongside `instance_id=<id>`).
- [ ] Alerting rules — N/A (existing supervisor callbacks and `AlertManager` unchanged).
- [x] Log aggregation / grep correlation — all 39 enriched supervisor and worker events now emit
  parseable `execution_id=<16-hex>` (with `instance_id=<id>` on all worker events, `-` fallback on
  standard sites, and optional `execution_id_suffix` on characterization-sensitive/capped monitor
  sites), eliminating audit § 8.4's sole **Unlinked** operational chain.
- Distributed tracing / OpenTelemetry spans (`traceparent`, exporters) remain explicitly out of
  scope (`NFR-7`).

## Validation Results

Validation results:

- [x] All 39 updated supervisor (35) and worker (4) log events audited for exact event names,
  levels, lazy `%` formatting, `instance_id` / `execution_id` fields, and `execution_id_suffix` on
  capped monitor helpers (including `.replace("%", "%%")` on deferred `exit_slot.log` templates).
- [x] Epic AC-3 mandated worker failure logs (`mcp_worker_start_failed` `:160` and
  `mcp_worker_update_tools_failed` `:379`) verified to emit both `instance_id=<id>` and
  `execution_id=<eid>` (`-` when unbound) with dedicated automated tests.
- [x] PII and secret-safety audit passed (opaque 16-hex `execution_id` and `instance_id` only;
  zero secret variables, tool inputs, or payload dumps leaked; Qt-free worker boundary verified).
- [x] Large data structures are not logged (scalar fields only).
- [x] `tests/expected_log_allowlist.yaml` prefix alignment verified and file untouched
  (`baseline_error_count: 255`, `error_margin: 5`), with `+0` root-logger `ERROR` drift via
  isolated capture (`propagate = False`, restored in `finally`).
- [x] Scope boundaries verified: zero OTel spans, zero high-cardinality Prometheus labels, zero
  edits to `mcp_server_impl.py`, `tests/expected_log_allowlist.yaml`, or `doc/dev/logging.md`.
- [x] `make verify-ai-tasks` and `make lint` pass after creating this artifact.

## Notes

- **Zero code, test, allowlist, or `doc/dev/logging.md` modifications in Step 6:** the Step 4/5
  implementation satisfied every observability, Epic AC-3, PII-safety, allowlist, and boundary
  requirement on audit, so Step 6 required no production or test edits.
- **Downstream readiness (`PYPOST-1746` / `EID-4`):** `ACTIVITY_RECORDED` already forwards
  `get_execution_id()` from the child worker and `_apply_ipc_message` binds
  `optional_execution_context(msg_eid or record_eid)` around `on_activity`, so `PYPOST-1746` can
  bind per-tool-call `execution_id` in `MCPServerImpl.call_tool` without touching
  `mcp_worker_ipc.py`, `mcp_process_supervisor.py`, or `mcp_worker_process.py`.
- **Next steps:** Step 7 (`td-60-tech-debt` → `ai-tasks/PYPOST-1744/60-tech-debt.md`) and Step 8
  (`td-70-dev-docs` → document process-mode MCP worker correlation and updated catalog rows in
  `doc/dev/logging.md`).
