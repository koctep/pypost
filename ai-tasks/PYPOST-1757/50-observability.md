# PYPOST-1757 Observability implementation

## Logging Implementation

### Added Logs

The supervisor extends existing events. Dispatch and restart events identify the worker by
`instance_id`. Activity events also include the resolved execution ID.

| Event | Level | Diagnostic and action |
| --- | --- | --- |
| `mcp_worker_activity_decode_failed` | WARNING | Expected malformed entry. Record only the error type and identifiers, discard the entry and keep reading. |
| `mcp_worker_activity_callback_failed` | ERROR | Unexpected decoder or callback error. Record bounded safe locations and continue delivery. |
| `mcp_worker_restart_start_send_failed` | ERROR | START send failure. Keep the message and execution ID, attach exception information and handle the failed restart. |
| `mcp_worker_restart_process_start_failed` | ERROR | Spawn failure. Preserve the message and optional execution suffix, attach exception information and handle the failed restart. |
| `mcp_worker_condemned_reap_error` | ERROR | Existing PID-based log now receives unexpected termination defects. Release waiters and continue reaping. |

### Log Structure

Activity dispatch appends `traceback=%s` using `safe_traceback(exc)`. It omits
payloads, exception messages, locals and source text. Restart events still
include exception text and now use standard `exc_info=True`. They do not
explicitly log the START envelope, headers or variables. Keep payload data
out of exceptions raised on these paths.

Expected cleanup and certificate fallbacks remain quiet. Unexpected errors
propagate to their callers. No duplicate transport events were added.

## Metrics Implementation

The supervisor retains retry counts, backoff delays and restart exhaustion
events. The work changes failure diagnostics only. It adds no new duration
measurements, metric labels or hardware counters.

## Monitoring Integration

Existing Python logging configuration and event names remain in use. No new
exporter, alert rule or dashboard is required.

## Validation Results

The focused Make run passed the supervisor boundary tests, WebSocket
characterization and AST checks. Captured records verify failing functions,
absence of the activity canary, unchanged restart message text, exhaustion
and the reaper error. Tests also confirm subsequent message delivery and
worker state after failed restarts. No live monitoring service was exercised.
