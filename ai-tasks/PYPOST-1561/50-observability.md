# PYPOST-1561: Observability Implementation

## Logging Implementation

### Added Logs

- **WARNING**: `pypost/ui/mcp_persistence_transaction.py` (`log_persistence_stage_failure`) — emits structured, secret-free `mcp_persistence_stage_failed stage=%s category=%s failure_type=%s cause_type=%s cause_category=%s errno=%s` on persistence stage failures (`journal_staging`, `settings_save`, `settings_readback`, `overlay_validation`, `overlay_save`, `overlay_readback`) without calling `str(exc)`, `repr(exc)`, or `exc_info=True`.
- **WARNING**: `pypost/ui/mcp_persistence_transaction.py` (`LibraryMcpSaveTransaction.commit`) — emits `mcp_library_save_failed` with `outcome`, `stage`, `category`, `failure_type`, `cause_type`, and `rollback_failed` (or `outcome=validation_error` on candidate validation failure).
- **WARNING**: `pypost/ui/mcp_persistence_transaction.py` (`ConfigManagerSettingsStore._rollback_on_commit_failure`, `ConfigManagerSettingsStore.restore`, `LibraryMcpSaveTransaction.rollback`) — emits `mcp_library_save_rollback_failed stage=%s category=%s failure_type=%s cause_type=%s` when rollback fails, and `mcp_library_save_rolled_back` when rollback succeeds.
- **WARNING**: `pypost/ui/mcp_persistence_transaction.py` (`ConfigManagerSettingsStore._recover_pending`, `_clear_journal_best_effort`) — emits `mcp_journal_recovery_failed stage=%s category=%s failure_type=%s` when pending journal recovery or cleanup fails.
- **WARNING**: `pypost/ui/mcp_server_controller.py` (`McpServerSettingsController.save_library_server`, `McpServerSettingsController._upsert_persisted_configuration`) — emits `mcp_library_registry_install_failed` and `mcp_server_registry_upsert_failed` with `server_id`, `failure_type=type(error).__name__`, and `rollback_restored` when registry installation/upsert fails after settings persistence.
- **WARNING**: `pypost/ui/dialogs/mcp_servers_dialog.py` (`McpServersDialog._log_save_failure`, called from `_add` and `_edit`) — emits `mcp_server_save_failed action=%s server_id=%s error_type=%s category=%s stage=%s` instead of logging raw `exc` text.
- **INFO**: `pypost/ui/mcp_persistence_transaction.py` (`LibraryMcpSaveTransaction.commit`) — emits `mcp_library_save_committed` on successful commit.

### Log Structure

Log format used:
- Structured logs: yes (`key=value` tokens)
- Includes context: yes (`stage`, `category`, `failure_type`, `cause_type`, `cause_category`, `errno`, `rollback_failed`, `server_id`, `action`, `outcome`)
- Log levels: `WARNING`, `INFO` (plus existing `DEBUG`/`ERROR` in surrounding controller/config methods)

## Metrics Implementation (if applicable)

### Performance Metrics

Added performance metrics:
- **Response time**: `track_mcp_library_save(outcome, duration_seconds)` — `pypost/ui/mcp_persistence_transaction.py` (`LibraryMcpSaveTransaction.commit` and `LibraryMcpSaveTransaction.rollback`) via `MetricsTrackerProtocol`.
- **Error rate**: Tracked by `outcome` label in `track_mcp_library_save` (`commit`, `rollback`, `rollback_failure`, `validation_error`, `permission_denied`, `disk_full`, `verification_mismatch`, `overlay_unavailable`, `corrupt_config`, `io_error`, `persistence_failure`).

### Business Metrics

Business metrics:
- `track_mcp_library_save`: Counts and times MCP library/settings save transactions and rollbacks by outcome — `pypost/ui/mcp_persistence_transaction.py`.

### System Health Metrics

System health metrics:
- Not applicable beyond transaction outcome and duration tracking above.

## Monitoring Integration

Integration with monitoring systems:
- [x] Prometheus metrics / OpenTelemetry (`MetricsTrackerProtocol` -> `pypost/core/metrics_otel.py` and `pypost/core/metrics_registry.py`)
- [ ] Grafana dashboards (not applicable in repository scope)
- [ ] Alerting rules (not applicable in repository scope)
- [x] Log aggregation (structured `key=value` Python `logging` records)

## Validation Results

Validation results:
- [x] Logs are correctly formatted (`make lint` passed, including flake8 and markdown lint)
- [x] Metrics are collected correctly (`LibraryMcpSaveTransaction` invokes `track_mcp_library_save` across all commit/rollback outcomes)
- [x] Logging works in error scenarios (`tests/test_mcp_persistence_diagnostics_repro.py` and `tests/test_mcp_persistence_diagnostics.py` passed)
- [x] Large data structures and secrets are not logged (verified no `str(exc)`, `repr(exc)`, or `exc_info=True` in persistence diagnostics; canary secrets absent from `caplog`)
- [x] Baseline metrics and typecheck pass (`make typecheck` and `make check-baseline-metrics` passed; `pypost/ui/mcp_server_controller.py` remains within 795 LOC cap)

## Notes

- `pypost/core/config_manager.py` `save_config_strict()` and `load_config_strict()` raise structured/typed errors without logging raw exception strings; `ConfigManagerSettingsStore` classifies them without reading `str(exc)`.
- `McpServersDialog._add` and `_edit` now route `(ValueError, RuntimeError)` logging through `_log_save_failure` so even non-`McpPersistenceError` exceptions cannot leak raw exception strings into logs.
