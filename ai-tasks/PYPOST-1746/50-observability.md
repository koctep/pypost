# PYPOST-1746 — MCP tool-call observability

## Logging implementation

Each inbound `MCPServerImpl.call_tool` binds a fresh 16-character lowercase hexadecimal
`execution_id` before waiting for a concurrency slot. Search for that ID to follow one call
through the server, thread pool, request service, HTTP client and activity log. The caller's
context returns on success, rejection, exception or cancellation.

### Added and enriched events

`mcp_observability.py` adds one DEBUG event, `mcp_tool_call_started`. It reports the registered
tool name, transport, method and argument count. For an unknown tool, the first three fields
use `-` so the supplied name stays private. An unknown tool or a call cancelled while queued can
have a start event without an activity record.

Six existing events retain their levels and append `execution_id=%s` using lazy formatting.

| Module | Level | Event and diagnostic purpose |
| --- | --- | --- |
| `mcp_server_impl` | DEBUG | `mcp_execution_variables_merged` reports counts |
| `mcp_server_impl` | INFO | `mcp_param_default_applied` identifies the parameter and type |
| `mcp_server_impl` | DEBUG | `MCPServerImpl: creating RequestService for MCP call` marks setup |
| `mcp_server_impl` | DEBUG | `mcp_response_masking_applied` reports selector count |
| `mcp_observability` | WARNING | `mcp_argument_validation_failed` gives stage and expected type |
| `mcp_activity_log` | INFO | `mcp_activity_recorded` gives outcome, HTTP status and duration |

### Log structure and process boundaries

The seven events use scalar key-value fields. Their new fields exclude argument values,
environment values, defaults, headers and bodies. Unbound helpers render `execution_id=-`.
Server initialization and `mcp_activity_cleared` keep their original messages.

`McpActivityEntry` carries the call ID across `ACTIVITY_RECORDED` IPC. The parent activity log
prefers the entry ID, then the active context, then `-`. Missing, blank or non-string IDs in
old payloads deserialize to `None`. The worker startup ID remains distinct from each call ID.

## Metrics and monitoring integration

The existing metrics cover throughput, duration and failures. The HTTP path counts accepted
requests with `track_mcp_request_received`. Outcome recording calls `track_mcp_response_sent`
and `track_mcp_tool_call_duration` by method and outcome, converting activity milliseconds to
seconds. The timer starts after admission, so it excludes the queue wait. Validation failures
also call `track_mcp_argument_validation_failure` by stage, transport and expected type.

The tracker and OpenTelemetry integration retain their current dimensions. A unique ID per
call would create unbounded metric cardinality, so IDs stay in logs and activity records.
This change needs no new resource gauges, dashboards, alerts or exporters. Worker metric
forwarding remains with PYPOST-1661.

## Validation results

All six focused MCP modules passed under `make test` in Step 4.

- `tests/test_mcp_tool_call_execution_id_propagation.py` verifies shared IDs through loopback
  HTTP, separate IDs under concurrency, masking and default events, validation warnings,
  redaction, unbound fallback, cancellation, unknown tools and activity serialization.
- The spawn test verifies the same call ID in the child and parent activity logs. Only the
  test installs a DEBUG file handler before worker startup. Production worker logging still
  defaults to WARNING, so child DEBUG and INFO visibility depends on logging configuration
  (PYPOST-1660).
- `tests/test_mcp_validation_observability.py` checks validation counters, response outcomes,
  duration tracking and the in-memory OpenTelemetry reader. No new ERROR events or changes
  to the expected-log allowlist were needed.
