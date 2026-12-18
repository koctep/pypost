# MCP Configuration Persistence Diagnostics (PYPOST-1561)

## Overview

When adding or updating MCP server configurations—both ordinary upstream proxy / workspace rows (`McpServerSettingsController.upsert_mcp_server`) and library-backed rows (`McpServerSettingsController.save_library_server`)—persistence runs through a multi-stage transactional boundary (`LibraryMcpSaveTransaction` and `ConfigManagerSettingsStore`).

PYPOST-1561 replaces generic `persistence_failure` errors with stage-aware, secret-free diagnostics:

- **Stage-aware classification**: Every persistence and recovery step records the exact stage, bounded failure category, exception type name, optional `errno` name, and bounded nested cause metadata.
- **Secret-free diagnostics** include classification and bounded code locations. Messages, source lines, settings, headers and overlay values stay out of logs.
- **Primary vs. rollback distinction**: Cleanly rolled-back primary failures (`persistence_failure: ...`) are distinguished in both logs and UI messages from secondary recovery failures (`rollback_failure: ...`).

## Architecture

```mermaid
flowchart TD
    UI["McpServersDialog (_add / _edit)"] -->|"catches (ValueError, RuntimeError)"| UILOG["_log_save_failure + QMessageBox.warning"]
    UI -->|"upsert_mcp_server / save_library_server"| CTRL["McpServerSettingsController"]
    CTRL -->|"commit / rollback"| TX["LibraryMcpSaveTransaction"]
    TX -->|"stage-by-stage persistence"| STORE["ConfigManagerSettingsStore"]
    STORE -->|"settings_save / rollback_settings"| CFG["ConfigManager.save_config_strict / load_config_strict"]
    STORE -->|"overlay_save / overlay_readback"| OVL["OverlayManager"]
    TX -->|"on failure"| DIAG["classify_persistence_exception -> PersistenceDiagnostic"]
    DIAG -->|"logs & UI error"| SAFE["log_persistence_stage_failure / raise_persistence_error_from_save_result"]
```

### Key Components

| Component | Module | Responsibility |
| --- | --- | --- |
| Persistence transaction & diagnostics | `pypost/ui/mcp_persistence_transaction.py` | `PersistenceDiagnostic`, `SaveResult`, `RollbackResult`, `McpPersistenceError`, `classify_persistence_exception`, `ConfigManagerSettingsStore`, `CheckedSettingsStore`, `LibraryMcpSaveTransaction`. |
| Controller & compatibility re-exports | `pypost/ui/mcp_server_controller.py` | Coordinates `save_library_server` and `_upsert_persisted_configuration`, inspects `RollbackResult` on registry failures, and re-exports transaction symbols. |
| Strict config writer | `pypost/core/config_manager.py` | `ConfigManager.save_config_strict` writes atomically and raises serialization/I/O errors directly to callers instead of swallowing them. |
| UI error boundary | `pypost/ui/dialogs/mcp_servers_dialog.py` | `_add` and `_edit` catch `(ValueError, RuntimeError)`, log structured metadata via `_log_save_failure`, and display the safe message in `QMessageBox.warning`. |

## Persistence Stages and Rollback Behavior

### Transaction Stages

| Stage ID | Operation | Rollback Triggered on Failure |
| --- | --- | --- |
| `journal_staging` | Creates `.mcp-library-save-<uuid>` backup directory, copies existing `settings.json` and overlay bytes, and writes `.mcp-library-save-journal.json`. | No (nothing written to target files yet). |
| `settings_save` | Writes `AppSettings` via `ConfigManager.save_config_strict()` (or `save_config()` fallback for test doubles). | Only if on-disk settings no longer match `expected_previous`. |
| `settings_readback` | Reads back via `load_config_strict()` and verifies equality with the saved `AppSettings`. | Yes (`_rollback_on_commit_failure`). |
| `overlay_validation` | Validates `candidate_overlay` via `LocalLibraryOverlay.model_validate()`. | Yes. |
| `overlay_save` | Persists overlay via `overlay_manager.save_overlay()`. | Yes. |
| `overlay_readback` | Reads back via `overlay_manager.get_overlay()` and compares JSON dumps. | Yes. |
| `registry_install` | Installs or upserts the validated configuration into `MCPServerRegistry`. | Yes (`transaction.rollback()` or `store.restore()` + `registry.restore_snapshot()`). |
| `rollback_settings` | Restores previous `AppSettings` and verifies readback during `restore()`. | Leaves journal in place and invokes `_recover_pending()`. |
| `rollback_overlay` | Restores previous `LocalLibraryOverlay` and verifies readback. | Leaves journal in place and invokes `_recover_pending()`. |
| `rollback_registry` | Restores `MCPServerRegistry` snapshot during `LibraryMcpSaveTransaction.rollback()`. | Marks `RollbackResult(restored=False, category="rollback_failure")`. |
| `journal_recovery` | Replays or cleans up `.mcp-library-save-journal.json` when the store is constructed (`ConfigManagerSettingsStore.__init__`) or after a failed rollback. | Keeps journal on disk for next initialization. |

### Rollback and Recovery Guarantees

1. **Pre-write failure (`journal_staging` or `settings_save` where on-disk settings still match `expected_previous`)**: No rollback is needed; any staged journal is cleaned up best-effort and `SaveResult(committed=False, rollback_failed=False, ...)` is returned.
2. **Post-write failure (`settings_readback`, `overlay_*`, `registry_install`)**: `ConfigManagerSettingsStore._rollback_on_commit_failure()` or `LibraryMcpSaveTransaction.rollback()` restores previous settings, overlay, and registry state.
   - If rollback succeeds, `SaveResult.rollback_failed` is `False` and the UI message confirms previous settings were preserved.
   - If rollback fails, `SaveResult.rollback_failed` is `True` (with `rollback_stage`, `rollback_category`, `rollback_failure_type`), `_recover_pending()` is attempted, and `raise_persistence_error_from_save_result()` raises `McpPersistenceError` with `category="rollback_failure"` and a `"rollback_failure: ..."` prefix.

## Failure Classification and Secret-Safe Guarantees

### Failure Categories

`classify_persistence_exception(exc, stage)` maps exceptions deterministically by class, `errno`, and stage:

| Category | Triggering Exception / Condition |
| --- | --- |
| `verification_mismatch` | `VerificationError` (post-write readback mismatch). |
| `overlay_unavailable` | `OverlayUnavailableError` (`candidate_overlay` provided when `overlay_manager is None`). |
| `corrupt_config` | `StrictConfigError` or `json.JSONDecodeError`. |
| `permission_denied` | `PermissionError`, or `OSError` with `errno` in `EACCES`, `EPERM`, `EROFS`. |
| `disk_full` | `OSError` with `errno == ENOSPC`. |
| `io_error` | Any other `OSError`. |
| `validation_error` | `pydantic.ValidationError`, or `ValueError` in `overlay_validation` / `validation` stages. |
| `serialization_error` | `TypeError` during `journal_staging`, `settings_save`, `overlay_save`, `rollback_settings`, or `rollback_overlay`. |
| `registry_error` | Any exception in `registry_install` or `rollback_registry`. |
| `rollback_failure` | Fallback category for exceptions in `rollback_*` or `journal_recovery` stages. |
| `persistence_failure` | Fallback category for primary persistence stages. |

### Secret-Free Diagnostics Contract

- `classify_persistence_exception` preserves type, errno and cause classification. It fills `PersistenceDiagnostic.traceback` via [`safe_traceback(exc)`](logging.md#secret-safe-tracebacks). The trace respects `raise ... from None` even when classification retains the context type. Neither `SaveResult` nor `RollbackResult` carries a traceback.
- Persistence and rollback loggers **never** pass `exc_info=True`, `str(exc)`, `repr(exc)`, `AppSettings` dictionaries, MCP `headers`, tokens, or `LocalLibraryOverlay` payloads.
- User-facing messages are constructed exclusively from fixed templates in `build_safe_persistence_message` and `build_safe_rollback_message` parameterized only by `stage`, `category`, `rollback_stage`, and `rollback_category`.

## API / Usage

### `PersistenceDiagnostic` and `McpPersistenceError`

- `PersistenceDiagnostic(stage, category, failure_type, cause_type="", cause_category="", errno_name="", traceback="")`: Frozen dataclass produced by `classify_persistence_exception(exc, stage)`.
- `McpPersistenceError(ValueError)`: Raised by `raise_persistence_error_from_save_result(result)` and controller rollback-failure paths. Subclasses `ValueError` for backward compatibility with `except ValueError` handlers while exposing `.category`, `.stage`, `.failure_type`, and `.rollback_failed`.

### `ConfigManager.save_config_strict(settings)`

Writes `settings` to a temporary file, calls `fsync`, atomically replaces `settings.json`, and fsyncs the config directory, raising any exception directly. `ConfigManager.save_config(settings)` delegates to `save_config_strict` inside `try ... except Exception` for existing fire-and-forget callers.

## Observability

### Structured Log Events

| Event | Level | Fields | Emitted By |
| --- | --- | --- | --- |
| `mcp_persistence_stage_failed` | `WARNING` | `stage`, `category`, `failure_type`, `cause_type`, `cause_category`, `errno`, `traceback` | `log_persistence_stage_failure` |
| `mcp_library_save_failed` | `WARNING` | `outcome`, `stage`, `category`, `failure_type`, `cause_type`, `rollback_failed` | `LibraryMcpSaveTransaction.commit` |
| `mcp_library_save_rollback_failed` | `WARNING` | `stage`, `category`, `failure_type`, `cause_type`, `traceback` when a diagnostic exists | `ConfigManagerSettingsStore`, `LibraryMcpSaveTransaction.rollback` |
| `mcp_library_save_rolled_back` | `WARNING` | — | `LibraryMcpSaveTransaction.rollback` |
| `mcp_journal_recovery_failed` | `WARNING` | `stage`, `category`, `failure_type`, `traceback` | `ConfigManagerSettingsStore._recover_pending`, `_clear_journal_best_effort` |
| `mcp_library_registry_install_failed` | `WARNING` | `server_id`, `failure_type`, `rollback_restored` | `McpServerSettingsController.save_library_server` |
| `mcp_server_registry_upsert_failed` | `WARNING` | `server_id`, `failure_type`, `rollback_restored` | `McpServerSettingsController._upsert_persisted_configuration` |
| `mcp_server_save_failed` | `WARNING` | `action`, `server_id`, `error_type`, `category`, `stage` | `McpServersDialog._log_save_failure` |
| `mcp_library_save_committed` | `INFO` | — | `LibraryMcpSaveTransaction.commit` |

### Metrics

`MetricsTrackerProtocol.track_mcp_library_save(outcome, duration_seconds)` records bounded-cardinality outcome counts and durations (`commit`, `rollback`, `rollback_failure`, `validation_error`, or the failure `category`).

## Configuration

Safe tracebacks require no settings or environment variables.

## Troubleshooting

### Finding the failing call

Find the stage, rollback or journal warning. Read the last location before
`caused by` to locate the primary failure. A summary with only a result has no
traceback, so check the preceding warning. `<no frames>` means the diagnostic
was built from an exception that was never raised.

### `permission_denied` at `journal_staging`, `settings_save`, or `overlay_save`

- **Symptom**: Log shows `category=permission_denied` (`failure_type=PermissionError` or `OSError` with `errno=EACCES`/`EPERM`/`EROFS`); UI states file permissions denied write access and previous settings were preserved.
- **Resolution**: Verify write permissions and ownership on the PyPost configuration directory (`ConfigManager.config_dir`) and library overlay directory, and ensure the filesystem is not mounted read-only.

### `disk_full` at `settings_save` or `overlay_save`

- **Symptom**: Log shows `category=disk_full` (`errno=ENOSPC`); UI states the disk is full and previous settings were preserved.
- **Resolution**: Free disk space on the volume hosting the configuration directory and retry saving.

### `verification_mismatch` at `settings_readback` or `overlay_readback`

- **Symptom**: Log shows `category=verification_mismatch failure_type=VerificationError`.
- **Resolution**: Check for concurrent external writers modifying `settings.json` or `overlay.json`, or storage/sync-tool interference (cloud sync locking files immediately after `os.replace`).

### `corrupt_config` at `settings_readback` or `journal_recovery`

- **Symptom**: Log shows `category=corrupt_config` (`failure_type=StrictConfigError` or `JSONDecodeError`, often with `cause_type` indicating the underlying parse/validation error).
- **Resolution**: Inspect `settings.json` or `.mcp-library-save-journal.json` for syntax or schema corruption. If `.mcp-library-save-journal.json` exists alongside a `.mcp-library-save-<uuid>` backup directory, creating the next settings store will re-run `_recover_pending()`.

### `overlay_unavailable` at `overlay_save`

- **Symptom**: Log shows `category=overlay_unavailable failure_type=OverlayUnavailableError`.
- **Resolution**: A library-backed MCP server save supplied an overlay payload without a configured `overlay_manager`. Ensure the controller was initialized with a valid library overlay manager.

### `rollback_failure` (UI shows `"rollback_failure: ..."`)

- **Symptom**: Log shows `mcp_library_save_failed ... rollback_failed=true` and `mcp_library_save_rollback_failed stage=<rb_stage> category=<rb_category> failure_type=<type>`.
- **Resolution**: Both the primary write and automatic rollback failed, so on-disk `settings.json` and `overlay.json` may be out of sync. Resolve the underlying filesystem issue (permissions or disk space) indicated by `<rb_category>`, then check journal recovery when the next save creates a `ConfigManagerSettingsStore`.

## Related Documentation

- [MCP Integration (Developer Guide)](mcp_integration.md)
- [MCP Server Port Uniqueness Validation](mcp_port_validation.md)
- [Multiple MCP Servers](mcp_server_registry.md)
