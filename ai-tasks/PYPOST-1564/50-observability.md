# PYPOST-1564: Observability Implementation

## Logging Implementation

### Added Logs

- **ERR**: `pypost/core/mcp_proxy_server_impl.py` (`MCPProxyServerImpl._record_proxy_failure`) — emits structured `mcp_proxy_<operation>_<log_suffix>` error logs for all 6 proxy operations (`list_tools`, `call_tool`, `list_prompts`, `get_prompt`, `list_resources`, `read_resource`) with `log_suffix` in `{"error", "timeout", "connect_error"}`. Includes `proxy`, optional `tool`, `duration_ms`, and sanitized classification fields from `classify_proxy_exception`: `category`, `stage` (`"initialize"` vs. `"call"`), `error_type`, `http_status`, `mcp_code`, and bounded `causes` formatted by `format_proxy_causes`.
- **INFO**: `pypost/core/mcp_proxy_server_impl.py` (`MCPProxyServerImpl._log_proxy_success`) — emits `mcp_proxy_list_tools_success`, `mcp_proxy_list_prompts_success`, `mcp_proxy_list_resources_success`, `mcp_proxy_call_tool_completed`, `mcp_proxy_get_prompt_completed`, and `mcp_proxy_read_resource_completed` with `proxy`, count/target metadata, `outcome` (for `call_tool`), and `duration_ms`.
- **DEBUG**: `pypost/core/mcp_proxy_server_impl.py` (`MCPProxyServerImpl._dispatch_proxy_operation`) — emits `mcp_proxy_operation_started proxy=<name> operation=<operation>` on operation entry.

### Log Structure

Log format used:
- Structured logs: yes (`key=value` pairs on single-line log records)
- Includes context: yes (`proxy`, `operation`, optional `tool`, `duration_ms`, `category`, `stage`, `error_type`, `http_status`, `mcp_code`, `causes`)
- Log levels: `ERROR`, `INFO`, `DEBUG`
- Secret-free and bounded: `classify_proxy_exception` in `pypost/core/mcp_proxy_error_classifier.py` never reads or logs `str(exc)`, URLs, request headers, or response bodies. Cause traversal is bounded at `MAX_CAUSE_DEPTH = 5` and `MAX_CAUSE_COUNT = 8` with a cycle guard (`visited: set[int]`). Cancellation (`asyncio.CancelledError` or cancellation-only `BaseExceptionGroup`) is re-raised before failure classification/logging.

## Metrics Implementation (if applicable)

### Performance Metrics

Preserved `MetricsTrackerProtocol` (`pypost/core/metrics_protocol.py`) calls in `MCPProxyServerImpl`:
- **Throughput**: `track_mcp_request_received("POST")` on dispatch entry (`_dispatch_proxy_operation`), `track_mcp_response_sent("POST", outcome)` on completion (`"success"` or `"error"`) and on non-cancellation failure (`"error"`).
- **Response time**: `track_mcp_tool_call_duration("POST", outcome, duration_ms / 1000.0)` for `call_tool` on completion and on non-cancellation failure (`_record_proxy_failure`).
- **Error rate**: `track_mcp_response_sent("POST", "error")` and `track_mcp_tool_call_duration("POST", "error", ...)` (for `call_tool`) on non-cancellation failures; cancelled operations do not record error metrics.

### Business Metrics

- None added (existing `McpActivityEntry` tracking in `_record_proxy_activity` preserved without propagating upstream HTTP status codes, per `10-requirements.md` out-of-scope boundary).

### System Health Metrics

- None added (existing `MetricsTrackerProtocol` surface preserved).

## Monitoring Integration

Integration with monitoring systems:
- [x] Prometheus metrics (via `MetricsTrackerProtocol` counters/histograms preserved)
- [ ] Grafana dashboards (N/A — no dashboard changes required)
- [ ] Alerting rules (N/A — no alerting rule changes required)
- [x] Log aggregation / CI log guardrails (`tests/expected_log_allowlist.yaml` updated for `pypost.core.mcp_proxy_server_impl` prefix `mcp_proxy_` and `baseline_error_count: 195`; `tests/test_verify_test_log_guardrails.py` updated to match)

## Validation Results

Validation results:
- [x] Logs are correctly formatted (`category`, `stage`, `error_type`, `http_status`, `mcp_code`, `causes` verified)
- [x] Metrics are collected correctly (`MetricsTrackerProtocol` calls preserved on success and failure)
- [x] Logging works in error scenarios (26 `ERROR` lines in `tests/test_pypost_1564_failing_repro.py` and 4 `ERROR` lines in `tests/test_mcp_proxy_error_classifier.py` verified against `scripts/verify_test_log_guardrails.py`)
- [x] Large data structures and secrets are not logged (bounded `MAX_CAUSE_DEPTH = 5`, `MAX_CAUSE_COUNT = 8`, canary tests pass)
- [x] `make lint`, `make typecheck`, `make check-baseline-metrics`, and `td-log run test` on proxy + guardrail test suites pass

## Notes

- During Step 6 evaluation, `scripts/verify_test_log_guardrails.py` flagged 30 new `ERROR` log lines emitted by `tests/test_pypost_1564_failing_repro.py` (26) and `tests/test_mcp_proxy_error_classifier.py` (4) against `tests/expected_log_allowlist.yaml` (`baseline_error_count: 165`).
- Updated `tests/expected_log_allowlist.yaml` to match `mcp_proxy_` for logger `pypost.core.mcp_proxy_server_impl` and bumped `baseline_error_count` to `195`, and updated the corresponding assertion in `tests/test_verify_test_log_guardrails.py`.
