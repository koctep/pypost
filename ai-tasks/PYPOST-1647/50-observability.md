# PYPOST-1647: Observability Implementation

## Logging Implementation

### Inventory of events added, changed or moved by this task

| Event | Level | Logger | Fields | Change |
| --- | --- | --- | --- | --- |
| `mcp_worker_condemned_reap_error` | ERROR (`exception`) | `pypost.core.mcp_process_supervisor` | `pid`, traceback | New (Step 4 fix loop): a contained fault in one deferred reap |
| `mcp_worker_restart_scheduled … reason=heartbeat_timeout` | INFO | supervisor | `instance_id`, `attempt`, `max_retries`, `delay_s`, `exitcode` | Same text; now logged after the kill, with the real exitcode (`_ExitSlot.log`, FR-S3) |
| `mcp_worker_restart_exhausted` (heartbeat path) | ERROR | supervisor | `instance_id`, `attempts`, `max_retries`, `exitcode` | Same text; logged after the kill (FR-S3) |
| `mcp_worker_restart_process_start_failed` | ERROR | supervisor | `instance_id`, `error` | Moved into `_spawn_restart_process`, still under L1; text unchanged |
| `mcp_worker_spawned` | INFO | supervisor | `instance_id`, `pid`, `host`, `port`, `tool_count` | Moved with the spawn block; unchanged |
| `mcp_registry_deferred_worker_event_error` | ERROR (`exception`) | `pypost.core.mcp_server_registry` | `instance_id`, traceback | New: a deferred worker-event effect raised; the batch goes on |
| `mcp_registry_worker_event_deferred` | DEBUG | registry | `instance_id`, `queued` | New (Step 6), logged with L2 released |
| `mcp_registry_deferred_worker_events_applied` | DEBUG | registry | `instance_id`, `count` | New (Step 6), logged with L2 released before the drain |
| `mcp_registry_reconfigure_rolled_back`, `mcp_registry_process_reconfigure_rejected`, `mcp_registry_process_reconfigured` | WARNING / WARNING / INFO | registry | unchanged | Same text; now logged with L2 released |
| `environment_storage_gateway_worker_finish_wait_timeout` | WARNING | `pypost.core.qt.environment_storage_gateway` | `wait_ms`, `pending_save`, `pending_load` | Logged without L4; flags taken at detach (deviation 4) |
| `environment_storage_gateway_load_queued` | DEBUG | gateway | — | Also fires while a finish is in progress (`_finishing`, G3) |
| `environment_load_rejected`, `environment_save_rejected`, `environment_update_rejected`, `environment_storage_async_load_dispatched`, `environment_storage_async_save_dispatched`, `env_variables_updated_from_script`, `environment_updated_emitted` | INFO (last: DEBUG) | `pypost.ui.presenters.env_presenter` | unchanged | Moved to `env_presenter_lifecycle.py` on `presenter_logger`; the logger name is kept |
| `lifecycle_late_delivery_ignored` | INFO | `pypost.ui.presenters.env_presenter_lifecycle` | `owner`, `kind`, `teardown_id` | Same text, logger and metric, through `_ignore_late_delivery` |
| `storage_load_failed`, `storage_save_failed` | ERROR | lifecycle logger | `error` | Same logger as at HEAD; the slot work now runs after L3 is released |

### Secret safety

- No new field carries variable values, credentials or payloads.
- The new events log only `pid`, `instance_id`, counters and a traceback of an internal
  effect.
- `env_variables_updated_from_script` still logs only the variable count, never the values.
- The `error=` fields (`storage_*_failed`, `mcp_worker_restart_process_start_failed`) are the
  same exception or storage messages as at HEAD.

### Decision on gate diagnostics

- **Deferred callback (added, DEBUG).** Deferral is the one new non-obvious reordering. A
  worker event from the monitor or restart thread is applied later, on the thread that owns
  the operation. Without a record, a "status changed late" report cannot be told apart from a
  lost event. One DEBUG line when an event is queued, and one when the owner drains it, makes
  the order visible. It costs nothing at INFO. Both lines are logged with L2 released, so a
  handler's I/O never stalls the registry lock.
- **Gate wait (no log).** A wait is the designed behaviour for two user operations on the
  same instance, which is rare and bounded by the other operation. A log in the `Condition`
  loop would run under L2 and could repeat on every `notify_all`.
- **Deferred reap / `_read_reaped` wait (no log).** It is bounded by two 0.2 s joins. The kill
  decision is already logged (`mcp_heartbeat_timeout`, `mcp_worker_*`), and the per-entry
  fault has its own ERROR.

### Log Structure

- Structured logs: yes (`event key=value`, as in the existing registry and supervisor events)
- Includes context: yes (`instance_id` / `pid` / counters)
- Log levels: DEBUG, INFO, WARNING, ERROR

## Metrics Implementation (if applicable)

- No metric was added or changed. The deferral count is not something an operator can act on:
  it reflects normal contention, and the DEBUG lines cover diagnosis.
- `_publish_instance_metrics` keeps its gauge. It now counts over a snapshot,
  `tuple(self._statuses.values())`, because other instances' operations write statuses
  concurrently. The values are unchanged.
- `late_signal_suppressed` is unchanged (`_ignore_late_delivery`).

## Monitoring Integration

- [ ] Prometheus metrics: N/A (no metric change)
- [ ] Grafana dashboards: N/A
- [ ] Alerting rules: N/A
- [x] Log aggregation: the CI ERROR-log guardrail (`tests/expected_log_allowlist.yaml`)

## Validation Results

- [x] Logs are correctly formatted. The new test
  `test_gate_defers_logs_and_contains_effect_error` (`tests/test_mcp_registry_lock_discipline.py`)
  pins the exact DEBUG / ERROR sequence and checks that the deferral line is logged with L2
  free.
  - It also covers what deviation 7 left unpinned: `run_or_defer` returns without waiting,
    effects run in arrival order, a failing effect does not skip the next one, and ownership
    is dropped afterwards.
- [x] Metrics are collected correctly (unchanged)
- [x] Logging works in error scenarios: S6 pins `mcp_worker_condemned_reap_error`, and the new
  gate test pins `mcp_registry_deferred_worker_event_error`.
- [x] Large data structures are not logged
- [x] Allowlist coverage:
  - Every ERROR the task's tests emit has a rule: the supervisor's `restart_process_start_failed`
    and `condemned_reap_error`; the registry's `unexpected_child_exit` and (new)
    `deferred_worker_event_error`; the lifecycle logger's `storage_save_failed` and
    `storage_load_failed`.
  - `baseline_error_count` went from 249 to 250 (+1, the new gate test). The pin in
    `tests/test_verify_test_log_guardrails.py` was updated.
  - `make test` passes on the registry file and the guardrail file.

## Notes

- The change is DEBUG lines plus one test. Production behaviour at INFO and above is
  unchanged.
- `mcp_registry_unexpected_child_exit` (ERROR, `pypost.core.mcp_server_registry`): text and
  fields unchanged. When the worker event is deferred (FR-R5), the line is now logged on the
  thread that finishes the owning operation instead of the monitor or restart thread.
