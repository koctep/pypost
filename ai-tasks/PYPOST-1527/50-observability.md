# PYPOST-1527: Observability Implementation

## Logging Implementation

### Added and Verified Logs

All presenter cancellation and teardown logs live in `pypost/ui/presenters/library_presenter.py` (logger `pypost.ui.presenters.library_presenter`) and redact library identifiers via `self._safe_operation_id(library_id)`:

- **WARNING**:
  - `LibraryPresenter.cancel_all_operations` — `library_presenter_operation_cancel_timeout library_id=%s operation=%s timeout_ms=%d` emitted when a running worker with a positive resolved grace period (`resolved_ms > 0`) fails to join before its deadline expires.
- **INFO**:
  - `LibraryPresenter.cancel_all_operations` — `library_presenter_operation_cancelling library_id=%s operation=%s timeout_ms=%d` (refined to include the resolved per-operation `timeout_ms`) emitted for each active worker when cooperative cancellation is requested.
  - `LibraryPresenter.teardown` — `library_presenter_teardown_started timeout_ms=%d active_ops=%d` emitted with `effective_timeout_ms` (`timeout_ms` if provided, otherwise `self._settings.cancel_timeout_ms`) and the count of active operations.
  - `LibraryPresenter.teardown` — `library_presenter_teardown_completed all_joined=%s` (refined to include `all_joined` from `cancel_all_operations`) emitted after admission state and worker references are cleared.
  - `LibraryPresenter._operation_cancelled` — `library_presenter_operation_cancelled library_id=%s operation=%s` emitted when a worker completes cooperative cancellation.

### Log Structure

- Structured logs: Yes (key=value fields with stable event prefixes)
- Includes context: Yes (`library_id` via `_safe_operation_id`, `operation`, `timeout_ms`, `active_ops`, `all_joined`)
- Log levels: `INFO`, `WARNING` (syslog-compatible)
- Large data structures: Excluded (only scalar identifiers, operation names, counts, booleans, and millisecond budgets are logged)

## Metrics Implementation (if applicable)

### Performance Metrics

- Not applicable for grace-period configuration itself; existing operation lifecycle metrics remain active.

### Business Metrics

- `track_gui_library_operation(operation, "cancelled")` in `LibraryPresenter._operation_cancelled` (`pypost/ui/presenters/library_presenter.py`) — tracks cancelled library operations by operation name.

### System Health Metrics

- Not applicable (no new system resource collectors required; `all_joined` and `library_presenter_operation_cancel_timeout` provide join-health visibility in logs).

## Monitoring Integration

- [ ] Prometheus metrics (not applicable — desktop GUI presenter layer)
- [ ] Grafana dashboards (not applicable)
- [ ] Alerting rules (not applicable)
- [x] Log aggregation ready (structured `key=value` log lines on `pypost.ui.presenters.library_presenter`)

## Validation Results

- [x] Logs are correctly formatted (`key=value`, stable event names)
- [x] Metrics are collected correctly (`track_gui_library_operation(operation, "cancelled")` verified in `tests/test_library_presenter_cancel_repro.py`)
- [x] Logging works in timeout/error scenarios (`library_presenter_operation_cancel_timeout` WARNING verified in `tests/test_pypost_1527_cancel_grace_period_repro.py`)
- [x] Large data structures are not logged
- [x] Existing and new observability contracts verified via `make lint`, `make typecheck`, `make verify-ai-tasks`, and targeted pytest suites

## Notes

- Asynchronous cancellations (`resolved_ms <= 0`) intentionally do not wait for worker exit and therefore do not emit `library_presenter_operation_cancel_timeout` warnings when the worker is still unwinding immediately after `worker.cancel()`.
