# PYPOST-1723: Observability Implementation

Test-only task: no log, metric, or level was added, changed, or removed in `pypost/`. This
step records what the new suite pins, so PYPOST-1647 / PYPOST-1724 keep it.

## Logging Implementation

### Added Logs

None. All 12 `_monitor_loop` log sites already exist on logger
`pypost.core.mcp_process_supervisor`. The suite pins the full formatted text, the level, and
the order (C1 exact list per test). The table lists the cases that pin each line. Cases that
pin its absence are in brackets.

| Site | Level | Text (format) | Pinned by |
| --- | --- | --- | --- |
| `:766` | INFO | `mcp_worker_restart_counter_reset instance_id=%s pid=%s uptime_s=%.2f previous_retry_count=%d` | CH-04, CH-06, CH-07 [CH-05] |
| `:800` | ERROR | `mcp_worker_unexpected_exit instance_id=%s pid=%s exitcode=%s prior_state=starting` | CH-12 |
| `:823` | ERROR | `mcp_worker_restart_exhausted instance_id=%s attempts=%d max_retries=%d exitcode=%s` | CH-15, CH-16, CH-35, CH-36, CH-37, CH-39 |
| `:833` | ERROR | `mcp_worker_unexpected_exit instance_id=%s pid=%s exitcode=%s prior_state=running` | CH-17, CH-42, CH-43 |
| `:853` | INFO | `mcp_worker_restart_scheduled instance_id=%s attempt=%d max_retries=%d delay_s=%.2f exitcode=%s` | CH-14, CH-35, CH-36, CH-37 |
| `:895` | WARNING | `mcp_worker_memory_warning instance_id=%s pid=%d rss_mb=%.1f soft_limit_mb=%.1f` | CH-21, CH-23..CH-26 [CH-22] |
| `:914` | ERROR | `mcp_worker_memory_exceeded instance_id=%s pid=%d rss_mb=%.1f hard_limit_mb=%.1f` | CH-23..CH-26, CH-44 |
| `:953` | ERROR | `mcp_worker_heartbeat_timeout instance_id=%s pid=%s timeout_s=%.2f` | CH-31, CH-32, CH-33 [CH-30, CH-34] |
| `:989` | INFO | `mcp_worker_restart_scheduled ... exitcode=%s reason=heartbeat_timeout` | CH-31 |
| `:1017` | ERROR | `mcp_worker_restart_exhausted instance_id=%s attempts=%d max_retries=%d exitcode=%s` | CH-32 [CH-33] |
| `:1058` | ERROR (`exception`) | `mcp_supervisor_restarting_callback_error instance_id=%s` | CH-37 |
| `:1069` | ERROR (`exception`) | `mcp_supervisor_unexpected_exit_callback_error instance_id=%s` | CH-37, CH-41 |

CH-37 also checks that both callback-error lines carry `exc_info` (traceback, `RuntimeError`).
CH-44 pins that a hard-limit kill in the same tick suppresses the heartbeat-timeout line.

### Log Structure

- Structured logs: yes (`event key=value` text, unchanged)
- Includes context: yes (`instance_id`, `pid`, `exitcode`, limits, attempts)
- Log levels: INFO, WARNING, ERROR

## Metrics Implementation (if applicable)

None. FR-13: the module emits no metric (no counter, histogram, or OTel call). The suite
asserts none and pins none. Future metrics belong to PYPOST-1662.

## Monitoring Integration

- [ ] Prometheus metrics (N/A)
- [ ] Grafana dashboards (N/A)
- [ ] Alerting rules (N/A)
- [ ] Log aggregation (N/A; no change)

## Log Guardrail (allowlist)

`tests/expected_log_allowlist.yaml` (Step 3, C2) adds six rules for logger
`pypost.core.mcp_process_supervisor`, one per message prefix:

- `mcp_worker_unexpected_exit`
- `mcp_worker_restart_exhausted`
- `mcp_worker_memory_exceeded`
- `mcp_worker_heartbeat_timeout`
- `mcp_supervisor_restarting_callback_error`
- `mcp_supervisor_unexpected_exit_callback_error`

`baseline_error_count` goes from 195 to 231 (+36 ERROR lines from the suite, measured in
Step 3 with `--log-file-level=WARNING`).

## Validation Results

- [x] Logs are correctly formatted (exact text pinned per case)
- [ ] Metrics are collected correctly (N/A, FR-13)
- [x] Logging works in error scenarios (ERROR / `exception` sites pinned)
- [x] Large data structures are not logged (scalar fields only)
- [ ] Metrics are available for monitoring (N/A)

## Notes

- FR-14 (known defect): an uncaught tick exception goes to `threading.excepthook`, not to the
  module logger. CH-42 / CH-43 pin this behaviour as it is today. The fix is tracked as Step 7
  Debt.
