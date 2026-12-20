# PYPOST-1758 Observability implementation

## Logging Implementation

### Added Logs

Each event below includes a bounded `traceback` field. Registry events identify
the affected server by `instance_id`.

| Event | Level | Context and outcome |
| --- | --- | --- |
| `mcp_registry_refresh_collection_variables_failed` | ERROR | Port and error type. Mark this server failed and continue the refresh. |
| `mcp_registry_reconfigure_failed` | WARNING | Phase where replacement failed. Begin reclaim and restoration. |
| `mcp_registry_restore_failed` | WARNING | Starting or checking the previous configuration failed. |
| `mcp_registry_reclaim_failed` | WARNING | Stopping the candidate failed. Retain the runner for cleanup. |
| `mcp_registry_process_start_failed` | WARNING | Initial worker start failed. Preserve the existing status text. |
| `library_status_refresh_failed` | WARNING | Safe library identifier and error type. Publish a stale status. |

### Log Structure

`safe_traceback` supplies code locations without exception text, source, locals
or payload values. The existing reconfiguration summary records the final outcome.
YAML parse warnings report only the exception type in `reason` because malformed
tags can quote sensitive input. Domain exceptions retain details for their callers.
Avoid forwarding their messages to logs. No new fields enter user-facing statuses.

## Metrics Implementation

The registry publishes instance counts on status updates. The presenter retains
`track_gui_library_operation` for operations and outcomes. These diagnostic changes
introduce no new performance measurements or labels.

## Monitoring Integration

Events use the existing Python logger and metric providers. No added configuration,
dashboard or alert changes are needed.

## Validation Results

Focused registry and presenter tests captured each of the six events and verified
function names and absence of canary values. The reader tests verified both YAML
warnings exclude malformed input. Manifest observability and unchanged process
reconfiguration tests passed. Metrics wiring was inspected locally. No live
monitoring backend was exercised.
