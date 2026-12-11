# PYPOST-1720: Observability Implementation

## Decision

No observability change. PYPOST-1720 is a behaviour-preserving refactor of `worker_main`. The
requirement is that its 7 log call sites and `logging.basicConfig(level=logging.WARNING)` stay
verbatim (text, level, args, `exc_info`) and keep their position relative to the related send or
action, and that no new logging is added. All of this holds, so this step changes no code. No
metrics are added: the module never called the metrics tracker.

## Logging Implementation

### Added Logs

None. `_WorkerSession`, `_snapshot_fields`, `_build_impl` and `_proxy_settings` contain only the
moved calls. The module has 8 `logger.*` calls before (`3632f8e5`) and after: the 7 sites below
plus `mcp_worker_start_failed` in `_run_uvicorn` (:140, outside scope, unchanged). By level: 3
WARNING, 2 DEBUG, 1 ERROR, 2 `exception` (ERROR with `exc_info`). No `print(` before or after.

### Signals Inventory

Location is `pypost/core/mcp_worker_process.py`, new line (old line at `3632f8e5`). Each call's
text, level, args and `exc_info` were compared old vs new (ignoring indentation); all equal.

| Site | Level | Args / exc_info | Position (unchanged) | Pinned by (CH tests) |
| ---- | ----- | --------------- | -------------------- | -------------------- |
| `logging.basicConfig` :151 (:151) | WARNING | `level=logging.WARNING` | first statement of `worker_main` | `test_ch21_basic_config_first` (exact kwargs, first event) |
| `mcp_worker_ipc_version_rejected` `_reject_version` :243 (:186) | WARNING | `received_v`, `supported_versions` via `getattr(..., None)`, `exc`; no exc_info | before `START_FAILED` / `WORKER_ERROR` send | `test_ch12_version_rejected_before_start`, `test_ch12_version_rejected_after_start_continues` (exact text) |
| `mcp_worker_template_service_initialized` `_build_impl` :399 (:247) | DEBUG | `server_type` `proxy` / `local` | after `McpActivityLog`, before impl ctor | `test_ch1_start_local_full_payload_order_and_thread`, `test_ch3_start_proxy_settings_order_and_no_register` (exact records, `_start_events` order) |
| `mcp_worker_update_tools_failed` `_handle_update_tools` :298 (:282) | ERROR | `err_name` (type name only); `exc_info is None` | after failing step, before `WORKER_ERROR` send | `test_ch8_update_tools_failure_logs_and_continues` (order, level, exc_info), `test_ch9_update_tools_ack_send_failure_inside_try` |
| `mcp_worker_variables_updated` `_handle_update_variables` :315 (:301) | DEBUG | `len(variables)`, `len(hidden_keys)` | after `store.update`, before ACK send | `test_ch5_update_variables_late_bound_suppliers` (event order, no `SECRET`) |
| `mcp_worker_debug_opcode_rejected opcode=DEBUG_ABORT` `_handle_debug_abort` :346 (:330) | WARNING | none | instead of `os._exit(1)` | `test_ch14_debug_opcode_rejected_without_env`, `test_ch22_debug_env_read_per_message_abort` |
| `mcp_worker_debug_opcode_rejected opcode=DEBUG_HANG` `_handle_debug_hang` :356 (:339) | WARNING | none | instead of setting hang mode | `test_ch14_debug_opcode_rejected_without_env`, `test_ch22_debug_env_read_per_message_hang` |
| `mcp_worker_fatal` `worker_main` :156 (:347) | ERROR (`exception`) | none; `exc_info` = active exception | before fatal `WORKER_ERROR` send and `close` | `test_ch18_fatal_receive_error` (level, `exc_info[1] is boom`, order), `test_ch18_fatal_impl_constructor_error` |

Records with no log are also pinned (`_records(caplog) == []`): CH-6, CH-10, CH-11, CH-13,
CH-15, CH-17; CH-16 asserts only the START DEBUG record.

### funcName / lineno

`funcName` changes (for example `worker_main` -> `_handle_update_tools`) and every `lineno`
changes. This is harmless: no formatter prints them. `pypost/main.py:36-39` uses
`"%(asctime)s %(name)s %(levelname)s %(message)s"`; `pyproject.toml:109` `log_format` is
`"%(asctime)s %(levelname)-8s %(name)s: %(message)s"`; the worker's `basicConfig` (:151) sets only
`level`, so it uses the default `%(levelname)s:%(name)s:%(message)s`. `grep` finds no
`funcName` / `%(lineno)` use in `pypost/`. The logger name (`getLogger(__name__)`, :36) is the
same.

### Broad Catches

The 4 `except Exception` blocks of `worker_main` moved with the same `try` extents and stay as
silent or logging as before:

| Catch | Old line | New line | Behaviour |
| ----- | -------- | -------- | --------- |
| UPDATE_TOOLS failure | :280 | :296 | logs ERROR (:298), sends `WORKER_ERROR`, continues |
| outer fatal | :346 | :155 | logs `mcp_worker_fatal` with traceback, re-raises |
| fatal `WORKER_ERROR` send | :350 | :159 | silent `pass` |
| `conn.close()` in `finally` | :356 | :165 | silent `pass` |

Owners of future changes:

- PYPOST-1654 `TD-9`: the `mcp_worker_update_tools_failed` ERROR is now at
  `mcp_worker_process.py:298` (was :282). Step 4 recorded :291; the Step 5 docstrings above it
  moved it to :298.
- PYPOST-1660: worker `basicConfig` (:151) and log configuration.
- PYPOST-1661: worker metrics (none today).

### Log Structure

- Structured logs: yes (`event_name key=value` format strings with `%`-style lazy args)
- Includes context: yes (version fields, server type, counts, exception type name, opcode)
- Log levels: DEBUG, WARNING, ERROR (unchanged)

### Sensitive Data

No secrets are newly logged. Variable values and hidden keys are never logged; only counts are.
The UPDATE_TOOLS error logs only `type(exc).__name__`. CH-5 asserts no `SECRET` in any record;
CH-8 raises `ValueError("bad tool SECRET")` and asserts the exact message
`error=ValueError`.

## Metrics Implementation (if applicable)

N/A. No metric calls before or after; PYPOST-1661 owns adding them.

## Monitoring Integration

- [ ] Prometheus metrics (N/A)
- [ ] Grafana dashboards (N/A)
- [ ] Alerting rules (N/A)
- [ ] Log aggregation (N/A: event names and formats did not change, so log queries still work)

## Validation Results

- [x] Logs are correctly formatted (exact messages asserted by CH-1, CH-3, CH-5, CH-8, CH-12,
  CH-14, CH-18, CH-22)
- [x] Metrics are collected correctly (N/A, no metrics)
- [x] Logging works in error scenarios (version reject, UPDATE_TOOLS failure, DEBUG gating,
  fatal path)
- [x] Large data structures are not logged (counts, type names and short fields only)
- [x] Metrics are available for monitoring (N/A)
- [x] `td-log run test --task PYPOST-1720 -- make test
  PYTEST_ARGS="tests/test_mcp_worker_main_characterization.py"`: 1 / 1 file passed
- [x] `make lint`, `make verify-ai-tasks`: OK

## Notes

Pre-existing behaviour, not changed and outside scope: `mcp_worker_ipc_version_rejected` logs
`exc` text, which comes from `validate_message_version` (version numbers only, no payload).
