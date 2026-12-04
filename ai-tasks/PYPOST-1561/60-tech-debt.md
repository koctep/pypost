# PYPOST-1561: Technical Debt Analysis

## Shortcuts Taken

1. **Omitted `metrics=self._metrics` in `_upsert_persisted_configuration`**:
   - In `pypost/ui/mcp_server_controller.py:425-427`, `McpServerSettingsController._upsert_persisted_configuration()` constructs `LibraryMcpSaveTransaction(store=store, previous=previous_settings, candidate=candidate, overlay={})` without passing `metrics=self._metrics` (unlike `save_library_server()` at lines 152-158).
   - As a result, `LibraryMcpSaveTransaction.__init__` falls back to `resolve_metrics(None)`, so ordinary proxy/workspace server saves do not emit `track_mcp_library_save` metrics to the controller's injected `self._metrics` tracker.
2. **Scoped strict persistence only to add/update paths**:
   - `remove_mcp_server()`, `start_mcp_server()`, `stop_mcp_server()`, and `_replace_mcp_server_configuration()` in `pypost/ui/mcp_server_controller.py` still delegate to `_save_mcp_server_configurations()`, which calls the legacy fire-and-forget `ConfigManager.save_config()` (`pypost/core/config_manager.py:97-101`).
   - `ConfigManager.save_config()` continues to log `error=%s` with raw exception text for legacy callers outside `ConfigManagerSettingsStore`.

## Code Quality Issues

1. **Duplicated durable write / fsync helpers**:
   - `ConfigManagerSettingsStore._write_durable()` and `_fsync_directory()` (`pypost/ui/mcp_persistence_transaction.py:630-652`) duplicate the `_fsync()` and `_fsync_directory()` helpers in `pypost/core/config_manager.py:104-120`.
2. **Module size of `pypost/ui/mcp_persistence_transaction.py`**:
   - Extracted from `pypost/ui/mcp_server_controller.py` to keep `mcp_server_controller.py` (484 LOC) well below its 795 LOC baseline cap, `mcp_persistence_transaction.py` is now 857 LOC and combines diagnostic classification, safe message templates, `CheckedSettingsStore`, `ConfigManagerSettingsStore` (with file journaling/recovery), and `LibraryMcpSaveTransaction`. If further persistence stages or diagnostic features are added, splitting classification/formatting from the journaled store and transaction coordinator would improve cohesion.
3. **Inconsistent error logging in `McpServersDialog._operate()`**:
   - `McpServersDialog._add()` and `_edit()` (`pypost/ui/dialogs/mcp_servers_dialog.py:296-298,335-337`) catch `(ValueError, RuntimeError)` and log via `_log_save_failure()`, whereas `_operate()` (lines 341-349) catches `(KeyError, ValueError)` and calls `_show_error(str(exc))` without structured logging.

## Missing Tests

1. **Timeout markers**:
   - Both new test files (`tests/test_mcp_persistence_diagnostics.py` and `tests/test_mcp_persistence_diagnostics_repro.py`) include module-level `pytestmark = pytest.mark.timeout(30)` (no missing timeout blockers).
2. **Uncovered scenarios**:
   - No test verifies that `McpServerSettingsController.upsert_mcp_server()` for an ordinary proxy row forwards `self._metrics` to `LibraryMcpSaveTransaction` and records `track_mcp_library_save` on the controller's metrics tracker.
   - No end-to-end test exercises `serialization_error` (`TypeError` during `settings_save` or `overlay_save`) through `ConfigManagerSettingsStore.commit()`.

## Performance Concerns

- No significant performance regressions introduced. `ConfigManagerSettingsStore` performs a `deepcopy` of `previous_settings`, `candidate_settings`, and `overlay_snapshot` plus readback verification (`load_config_strict()` / `get_overlay()`) per save transaction, which is appropriate for low-frequency user configuration edits.

## Follow-up Tasks

1. **Pass `metrics=self._metrics` in `McpServerSettingsController._upsert_persisted_configuration` and add regression test**:
   - Update `pypost/ui/mcp_server_controller.py:425` to pass `metrics=self._metrics` to `LibraryMcpSaveTransaction(...)` and add a test in `tests/test_mcp_persistence_diagnostics.py` asserting `track_mcp_library_save` is called on the controller's `metrics` instance for proxy server upserts.
   - Jira: [PYPOST-1571](https://pypost.atlassian.net/browse/PYPOST-1571)
2. **Unify remaining MCP config mutations (`remove`, `start`, `stop`) onto strict, secret-safe persistence**:
   - Migrate `_save_mcp_server_configurations()` callers in `pypost/ui/mcp_server_controller.py` to use `save_config_strict()` and sanitized failure logging, and sanitize `ConfigManager.save_config()`'s `config_save_failed` log.
   - Jira: [PYPOST-1573](https://pypost.atlassian.net/browse/PYPOST-1573)
3. **Deduplicate `_fsync_directory` helper**:
   - Share a single fsync/directory-fsync utility between `pypost/core/config_manager.py` and `pypost/ui/mcp_persistence_transaction.py`.
   - Jira: [PYPOST-1572](https://pypost.atlassian.net/browse/PYPOST-1572)
4. **Pre-existing full-suite test failures observed during Phase F (`NON-BLOCKER — pre-existing`, reproduced at base commit `e01b7479`)**:
   - `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples`, `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory` — Jira: [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
   - `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates`, `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery` — Jira: [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
   - `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` — Jira: [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)
   - `tests/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics` — Jira: [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554)
   - `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles`, `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip` — Jira: [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
   - `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift` — Jira: [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
