# PYPOST-1718: Observability Implementation

## Decision

No observability change. PYPOST-1718 is a behaviour-preserving refactor, and FR-7 requires the 3
log call sites in `LibraryVariableResolver.resolve` to stay verbatim. They do, so no code was
changed in this step. No metrics are added: the resolver never called the metrics tracker, and
`ai-tasks/PYPOST-1672/50-observability.md` § PYPOST-1718 lists 0 metric calls.

## Logging Implementation

### Added Logs

None. The new helpers (`_CollectionScope`, `_LayerAccumulator`, and the 14 module helpers) contain
no `logger.*`, `logging.*`, or `print(` calls. The module still has 4 `logger.*` calls, the same
as at `024814c4`. The 4th call is the `resolve_detailed_variables` DEBUG site, which is outside
this task's scope and byte-identical to `024814c4`.

### Signals Inventory

Locations are `pypost/core/variable_resolver.py`, new line (old line at `024814c4`).

| Site | Level | Fields | Pinned by | Unchanged evidence |
| ---- | ----- | ------ | --------- | ------------------ |
| `variable_resolution_completed`, `resolve` :80 (:261) | DEBUG | `total_resolved`, `default_count`, `profile_count`, `override_count`, `secret_count`, `missing_required_count`, `error_count` | `test_ch14_log_records_exact_order_level_and_redaction`, `test_ch14_logs_emitted_before_strict_raise`, `test_ch14_clean_resolution_logs_only_completed` (exact level and message); `test_library_manifest_observability.py::test_variable_resolver_logging_and_provenance_counts` (name) | `diff` of the old :261-288 block against the new :80-107 block is empty |
| `variable_resolution_missing_required`, `resolve` :94 (:275) | WARNING | `missing_count`, `missing_names` (variable names only) | the first 2 CH-14 tests (exact); `test_variable_resolver_logging_and_provenance_counts` (name) | same empty `diff`; still guarded by `if missing_required:` |
| `variable_resolution_validation_failed`, `resolve` :101 (:282) | WARNING | `error_count`, `errors` (secret-schema values `[REDACTED]`) | the first 2 CH-14 tests (exact, including the `[REDACTED]` text) | same empty `diff`; still guarded by `if errors:` |

Order and position: all 3 calls run in `resolve` itself (CH-14 asserts `funcName == "resolve"`),
in the order completed → missing_required → validation_failed. They run after `_validate` and
`_provenance_counts`, before `VariableResolutionResult` is built, and before
`_raise_if_strict`. `test_ch14_logs_emitted_before_strict_raise` asserts that all 3 records are
emitted when `strict_required=True` raises.

Correction to `ai-tasks/PYPOST-1672/50-observability.md`: that file says
`test_library_manifest_and_overlay_repro.py` pins `variable_resolution_missing_required`. It does
not. That file asserts `result.missing_required` and has no `caplog` check. The CH-14 tests pin
this site exactly.

### Log Structure

- Structured logs: yes (`event_name key=value` format strings with `%`-style lazy args)
- Includes context: yes (counts, missing names, redacted error strings)
- Log levels: DEBUG, WARNING (unchanged; the brief's guess that `completed` is INFO was wrong,
  because the code and the tests have it at DEBUG)

### Secret Redaction

`_validate` (:363) keeps `"[REDACTED]" if schema.secret else repr(val)`, which is
identical to old :237 apart from indentation. `test_ch11_type_errors_redact_secret_schemas_and_skip_none` and
`test_ch14_log_records_exact_order_level_and_redaction` check that `SECRET_VALUE` (987654)
never appears in a log message. `missing_names` logs only variable names. Variable values are
never logged.

## Metrics Implementation (if applicable)

N/A. There were no metric calls before and none after. The resolver is a pure in-process
function.

## Monitoring Integration

- [ ] Prometheus metrics (N/A)
- [ ] Grafana dashboards (N/A)
- [ ] Alerting rules (N/A)
- [ ] Log aggregation (N/A: the event names did not change, so existing log queries still work)

## Validation Results

- [x] Logs are correctly formatted (exact messages asserted by CH-14)
- [x] Metrics are collected correctly (N/A, no metrics)
- [x] Logging works in error scenarios (strict raise path, CH-14)
- [x] Large data structures are not logged (only counts, names, and redacted error strings)
- [x] Metrics are available for monitoring (N/A)

## Notes

Pre-existing behaviour, not changed and outside scope: redaction depends on the schema's
`secret` flag. A value from `overlay.secrets` for a variable with no secret schema is not
type-validated, so it never reaches `errors`.
