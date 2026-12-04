# PYPOST-1565: Observability Implementation

## Logging Implementation

### Added Logs

Existing structured logging was evaluated and verified across the proxy, activity log, worker IPC, supervisor, and registry paths for `PYPOST-1565`:

- **ERR**: `pypost/core/mcp_proxy_server_impl.py` (`_record_proxy_failure`) — `mcp_proxy_<operation>_<log_suffix>` logs `proxy`, `tool` (when present), `duration_ms`, `category`, `stage`, `error_type`, `http_status`, `mcp_code`, and bounded sanitized `causes` via `format_proxy_causes()`.
- **WARNING**: `pypost/core/mcp_process_supervisor.py` (`_handle_worker_message`) — `mcp_worker_activity_decode_failed` logs `instance_id` and `type(exc).__name__` if an `ACTIVITY_RECORDED` IPC payload fails to decode.
- **ERR (exception)**: `pypost/core/mcp_process_supervisor.py` (`_handle_worker_message`) — `mcp_worker_activity_callback_failed` logs callback dispatch failures for `ACTIVITY_RECORDED` events.
- **INFO**: `pypost/core/mcp_activity_log.py` (`McpActivityLog.append`) — `mcp_activity_recorded` logs `operation`, `outcome`, `tool_name`, `tool_count`, `mcp_arg_count`, `http_status`, and `duration_ms` whenever an activity entry is recorded (in-process thread mode, worker process, and supervisor-forwarded main process).
- **INFO**: `pypost/core/mcp_proxy_server_impl.py` (`_log_proxy_success`) — `mcp_proxy_<operation>_success` / `mcp_proxy_<operation>_completed` logs `proxy`, `tool`/`prompt`/`uri`, `outcome`, counts, and `duration_ms`.
- **DEBUG**: `pypost/core/mcp_worker_process.py` — `mcp_worker_template_service_initialized` logs `server_type` (`proxy` or `local`) during worker startup.

No new `ERROR` log prefixes were introduced by `PYPOST-1565`. The existing `pypost.core.mcp_proxy_server_impl` (`mcp_proxy_`) rule in `tests/expected_log_allowlist.yaml` covers all proxy failure `ERROR` logs, and `scripts/verify_test_log_guardrails.py` / `tests/test_verify_test_log_guardrails.py` remain aligned (`baseline_error_count: 195`, `error_margin: 5`).

### Log Structure

Log format used:

- Structured logs: yes (`key=value` structured fields)
- Includes context: yes (`proxy`, `operation`, `outcome`, `tool_name`, `http_status`, `category`, `stage`, `error_type`, `mcp_code`, `duration_ms`, `instance_id`)
- Log levels: `ERROR`, `WARNING`, `INFO`, `DEBUG`
- Secret & body redaction: `McpActivityEntry._sanitize_detail()` applies `sanitize_text()` on construction, `to_dict()`, and `from_dict()`; `_map_proxy_failure()` emits generic static detail strings; `mcp_activity_recorded` logs only scalar metadata and never logs `detail`, secret headers, or raw upstream response bodies.

## Metrics Implementation (if applicable)

### Performance Metrics

Existing proxy metrics verified in `pypost/core/mcp_proxy_server_impl.py`:

- **Response time**: `track_mcp_tool_call_duration("POST", outcome, duration_ms / 1000.0)` — `_dispatch_proxy_operation()` / `_record_proxy_failure()`
- **Throughput**: `track_mcp_request_received("POST")` and `track_mcp_response_sent("POST", outcome)` — `_dispatch_proxy_operation()` / `_record_proxy_failure()`
- **Error rate**: `track_mcp_response_sent("POST", "error")` — `_record_proxy_failure()`

### Business Metrics

- None added for `PYPOST-1565`; `McpActivityLog` and `McpActivityEntry.http_status` provide per-operation outcome and upstream HTTP status visibility in both thread and process execution modes.

### System Health Metrics

- **Component status**: `set_mcp_server_instance_counts(counts)` — `pypost/core/mcp_server_registry.py` (`_publish_instance_metrics()`)

## Monitoring Integration

Integration with monitoring systems:

- [x] Prometheus / OpenTelemetry metrics (`MetricsTrackerProtocol` / `metrics_otel.py` / `metrics_registry.py`)
- [ ] Grafana dashboards (not applicable to desktop client scope)
- [ ] Alerting rules (not applicable to desktop client scope)
- [x] Log aggregation / CI log guardrails (`scripts/verify_test_log_guardrails.py`, `tests/expected_log_allowlist.yaml`)

## Validation Results

Validation results:

- [x] Logs are correctly formatted (`mcp_activity_recorded` includes `http_status=%s` and structured `key=value` fields)
- [x] Metrics are collected correctly (`track_mcp_request_received`, `track_mcp_response_sent`, `track_mcp_tool_call_duration`)
- [x] Logging works in error scenarios (`_record_proxy_failure` propagates `classification.http_status` to `logger.error` and `McpActivityEntry.http_status`)
- [x] Large data structures, secrets, and raw upstream response bodies are not logged or stored in telemetry
- [x] `make lint`, `make typecheck`, `make check-baseline-metrics`, and `td-log run test --task PYPOST-1565` passed across `test_pypost_1565_failing_repro.py`, `test_mcp_proxy_error_classifier.py`, `test_mcp_activity_log.py`, and `test_verify_test_log_guardrails.py` (4/4 files passed)

## Notes

- In process execution mode, `pypost/core/mcp_worker_process.py` attaches a worker-local `McpActivityLog(on_append=...)` that forwards `ACTIVITY_RECORDED` IPC messages containing `encode_activity_entry(entry)` (with `http_status` and sanitized `detail`) to `McpProcessSupervisor`, which dispatches to `MCPServerRegistry._on_worker_activity()` and appends into the per-instance `McpActivityLog`.
- No code changes were required in Step 6 because production logging, metrics, `http_status` propagation, secret sanitization, and log guardrail alignment were already complete and verified.
