# PYPOST-1756 Observability implementation

## Logging Implementation

### Added Logs

The persistence transaction extends existing WARNING records where a diagnostic exists.

| Event | Failure context | Additional fields beyond stage, category, failure_type and traceback |
| --- | --- | --- |
| `mcp_persistence_stage_failed` | Staging, writing, validation or readback | cause_type, cause_category, errno |
| `mcp_library_save_rollback_failed` | Restoring settings, overlay or registry | cause_type |
| `mcp_journal_recovery_failed` | Recovery or cleanup | None |

### Log Structure

The final `traceback` field holds a single line with error type and up to 20 trailing
module, line and function locations for each of the error and two visible causes.
Missing frames appear as `<no frames>`. Messages, arguments, notes, source text,
locals, group members and suppressed contexts are excluded. Existing classification
fields retain their own cause semantics.

Save and rollback results, user messages and result-only summaries carry no trace.
Use the earlier stage or rollback warning for location details. Successful commits
still use INFO.

## Metrics Implementation

The transaction already passes outcome and elapsed seconds to
`track_mcp_library_save` for saves and rollbacks. This change adds no metric,
label or payload. Function names and locations remain confined to logs.

## Monitoring Integration

The existing logger and injected metrics tracker retain their configured destinations.
No dashboard, exporter or alert changes are required.

## Validation Results

The focused Make run passed `test_mcp_safe_traceback.py`, `test_metrics_otel.py`
and `test_mcp_unique_port_validation.py`. Coverage includes failing function names,
secret exclusion, bounded chains, rollback and journal errors, metric normalization
and the validation outcome with duration. Both original diagnostics suites also
passed unchanged during development. Live monitoring was outside this issue.
