# PYPOST-1561: Preserve Safe Diagnostics for Configuration Persistence Failures

## Research

### Codebase & Baseline Inspection

1. **Persistence & Transaction Flow (`pypost/ui/mcp_server_controller.py`, `pypost/core/config_manager.py`)**:
   - Both ordinary upstream proxy / workspace rows (`McpServerSettingsController.upsert_mcp_server` -> `_upsert_persisted_configuration`) and library-backed rows (`save_library_server`) share `LibraryMcpSaveTransaction` and `ConfigManagerSettingsStore`.
   - `ConfigManagerSettingsStore.commit()` (lines 99–131) wraps four distinct stages inside a single `try ... except Exception:` block:
     1. Journal staging (`_stage_journal`)
     2. Settings save & readback (`config_manager.save_config` + `load_config_strict` + equality check)
     3. Overlay validation, save & readback (`LocalLibraryOverlay.model_validate` + `overlay_manager.save_overlay` + `get_overlay` + equality check)
     4. Recovery (`_recover_pending` / `restore`) on failure
   - `ConfigManager.save_config()` (`pypost/core/config_manager.py:75–96`) catches `Exception`, logs `config_save_failed`, and returns `None` without raising. `ConfigManagerSettingsStore.commit()` only detects this indirectly via `persisted != settings_to_save`, losing the underlying exception type/category.
   - `ConfigManagerSettingsStore.commit()`, `restore()`, and `_recover_pending()` discard the caught exception (`except Exception:` without binding or classifying it) and return generic messages (`"MCP settings or overlay could not be saved"`, `"Previous MCP settings and overlay could not be restored"`).
   - `LibraryMcpSaveTransaction.commit()` logs only `mcp_library_save_failed outcome=%s` with `result.category` — no `stage`, `failure_type`, or safe nested cause metadata.
   - `LibraryMcpSaveTransaction.rollback()` (`pypost/ui/mcp_server_controller.py:385`) logs `logger.warning("mcp_library_save_rollback_failed", exc_info=True)`, which can leak sensitive values (tokens, headers, settings payloads) if an exception message or traceback frame includes them.
   - `_upsert_persisted_configuration()` (`pypost/ui/mcp_server_controller.py:759–764`) ignores the `RollbackResult` returned by `store.restore(previous_settings)` if `registry.upsert()` fails.

2. **UI Error Handling (`pypost/ui/dialogs/mcp_servers_dialog.py`)**:
   - `McpServersDialog._add()` (lines 294–301) and `_edit()` (lines 336–343) catch `ValueError as exc`, log `Failed to add/update MCP server %s: %s`, and call `self._show_error(str(exc))` (`QMessageBox.warning`).
   - `save_library_server()` raises `RuntimeError(rollback.safe_message)` when `transaction.rollback()` fails after `install_library_candidate()` raises (line 517), which bypasses `except ValueError` in `McpServersDialog`.

3. **SOLID Baseline & Type-Check Constraints**:
   - `scripts/audit_baseline_metrics.py:41` enforces `FILE_CAPS["pypost/ui/mcp_server_controller.py"] = 795`.
   - `pypost/ui/mcp_server_controller.py` is currently **791 LOC** (only 4 lines of headroom).
   - Adding stage-aware diagnostics, sanitization, and failure classification directly into `mcp_server_controller.py` would exceed the 795 LOC cap. Extracting the persistence store, transaction, and diagnostic helpers into a dedicated module (`pypost/ui/mcp_persistence_transaction.py`) keeps `mcp_server_controller.py` well below its cap while preserving all public symbols via re-exports.
   - Existing tests (`tests/test_mcp_library_collection_pypost_1280_repro.py:835`, `tests/test_mcp_unique_port_persistence_repro.py:93,135`) require `ValueError` with `"persistence_failure"` on persistence failures and `"persistence_failure" not in message` on duplicate-port validation failures.

4. **Existing Sanitization & Metrics Patterns**:
   - `pypost/core/sensitive_text_sanitizer.py` provides heuristic redaction, but persistence diagnostics will go further by **never** logging raw exception strings (`str(exc)`), `exc_info=True`, settings payloads, headers, or token values.
   - `MetricsTrackerProtocol.track_mcp_library_save(outcome, duration_seconds)` (`pypost/core/metrics_protocol.py`, `metrics_registry.py`, `metrics_otel.py`) already tracks bounded-cardinality outcomes (`commit`, `validation_error`, `rollback`, `rollback_failure`, `persistence_failure`).

---

## Root Cause & Failure Model

### Root Cause Summary

1. **Coarse-grained exception swallowing**: A single `except Exception` in `ConfigManagerSettingsStore.commit()`, `restore()`, and `_recover_pending()` collapses all persistence stages into `"persistence_failure"` / `"rollback_failure"` without recording which stage failed, the exception type, or the failure category.
2. **Swallowed write errors in `ConfigManager.save_config()`**: Disk/permission/serialization errors during `save_config()` are swallowed before `commit()` can classify them, causing `commit()` to see only a readback mismatch (`persisted != settings_to_save`).
3. **Masked recovery failures**: When `commit()` fails and its internal `restore()` / `_recover_pending()` also fails, `commit()` still returns `SaveResult(False, "persistence_failure", ...)` instead of surfacing that recovery failed. Similarly, `_upsert_persisted_configuration()` ignores `store.restore()`'s `RollbackResult`.
4. **Unsafe rollback logging**: `LibraryMcpSaveTransaction.rollback()` uses `exc_info=True`, risking secret exposure in logs.
5. **UI exception mismatch**: `McpServersDialog` catches `ValueError`, whereas `save_library_server()` raises `RuntimeError` on rollback failure.

### Transaction Stages

All persistence operations are modeled with explicit stage identifiers:

| Stage ID | Description |
| --- | --- |
| `journal_staging` | Creating backup directory, reading existing settings/overlay bytes, writing `.mcp-library-save-journal.json`. |
| `settings_save` | Writing `AppSettings` to disk via `config_manager.save_config_strict()` (or `save_config()`). |
| `settings_readback` | Reading back via `load_config_strict()` and verifying equality with `settings_to_save`. |
| `overlay_validation` | Validating `candidate_overlay` with `LocalLibraryOverlay.model_validate()`. |
| `overlay_save` | Writing the overlay via `overlay_manager.save_overlay()`. |
| `overlay_readback` | Reading back via `overlay_manager.get_overlay()` and verifying equality. |
| `registry_install` | Installing/upserting the validated configuration into `MCPServerRegistry`. |
| `rollback_settings` | Restoring previous `AppSettings` (via `store.restore()` or `_recover_pending()`). |
| `rollback_overlay` | Restoring previous `LocalLibraryOverlay`. |
| `rollback_registry` | Restoring `registry.restore_snapshot(...)`. |
| `journal_recovery` | Pending journal replay/cleanup during initialization or recovery. |

### Failure Classification

Exceptions are mapped by type (never by parsing secret-bearing message text) to bounded categories:

| Failure Category | Triggering Exception / Condition |
| --- | --- |
| `validation_error` | `pydantic.ValidationError`, `ValueError` during candidate/overlay validation |
| `permission_denied` | `PermissionError`, or `OSError` with `errno in (EACCES, EPERM, EROFS)` |
| `disk_full` | `OSError` with `errno == ENOSPC` |
| `io_error` | Other `OSError` |
| `corrupt_config` | `StrictConfigError`, `json.JSONDecodeError` |
| `serialization_error` | `TypeError` during JSON serialization |
| `verification_mismatch` | Readback equality check failed after write |
| `overlay_unavailable` | `candidate_overlay` provided when `overlay_manager is None` |
| `registry_error` | Failure in `registry.install_library_candidate` / `registry.upsert` / `restore_snapshot` |
| `rollback_failure` | Failure during any `rollback_*` or `journal_recovery` stage |
| `persistence_failure` | Fallback category for primary persistence errors |

---

## Architecture

### Module Decomposition & Dependencies

```
┌─────────────────────────────────────────────────────────────┐
│ McpServersDialog (pypost/ui/dialogs/mcp_servers_dialog.py)  │
│  - Catches McpPersistenceError / ValueError / RuntimeError  │
│  - Displays safe, actionable primary vs rollback message    │
└──────────────────────────┬──────────────────────────────────┘
                           │ calls upsert_mcp_server / save_library_server
                           ▼
┌─────────────────────────────────────────────────────────────┐
│ McpServerSettingsController                                 │
│ (pypost/ui/mcp_server_controller.py, <= 795 LOC)            │
│  - Re-exports CheckedSettingsStore,                         │
│    ConfigManagerSettingsStore, LibraryMcpSaveTransaction,   │
│    SaveResult, RollbackResult, McpPersistenceError          │
│  - Coordinates save_library_server &                        │
│    _upsert_persisted_configuration                          │
└──────────────┬───────────────────────────┬──────────────────┘
               │ delegates transaction     │ uses strict write
               ▼                           ▼
┌──────────────────────────────────┐  ┌───────────────────────┐
│ mcp_persistence_transaction.py   │  │ ConfigManager         │
│ (pypost/ui/                      │  │ (pypost/core/         │
│  mcp_persistence_transaction.py) │  │  config_manager.py)   │
│  - PersistenceDiagnostic         │  │  - save_config_strict │
│  - classify_failure(exc, stage)  │  │  - load_config_strict │
│  - SaveResult / RollbackResult   │  └───────────────────────┘
│  - McpPersistenceError(ValueError│
│  - ConfigManagerSettingsStore    │
│  - CheckedSettingsStore          │
│  - LibraryMcpSaveTransaction     │
└──────────────────────────────────┘
```

### Main Interfaces

1. **`ConfigManager.save_config_strict(self, settings: AppSettings) -> None`** (`pypost/core/config_manager.py`):
   - Performs the atomic write + fsync + replace and raises any exception directly.
   - `save_config()` delegates to `save_config_strict()` inside `try ... except Exception`, preserving existing fire-and-forget callers.
   - `ConfigManagerSettingsStore` calls `save_config_strict()` when available, falling back to `save_config()` for test doubles.

2. **`PersistenceDiagnostic`** (frozen dataclass in `pypost/ui/mcp_persistence_transaction.py`):
   - Fields: `stage: str`, `category: str`, `failure_type: str`, `cause_type: str = ""`, `cause_category: str = ""`, `errno_name: str = ""`.
   - Built by `classify_persistence_exception(exc: BaseException, stage: str) -> PersistenceDiagnostic` which inspects only `type(exc).__name__`, `exc.errno` (mapped via `errno.errorcode`), and bounded `__cause__` / `__context__` chain (max depth 3). **Never** reads `str(exc)` or `repr(exc)`.

3. **`SaveResult` & `RollbackResult`** (frozen dataclasses, backwards-compatible defaults):
   - `SaveResult`: `committed: bool`, `category: str = ""`, `safe_message: str = ""`, `stage: str = ""`, `failure_type: str = ""`, `cause_type: str = ""`, `cause_category: str = ""`, `rollback_failed: bool = False`, `rollback_category: str = ""`, `rollback_stage: str = ""`, `rollback_failure_type: str = ""`.
   - `RollbackResult`: `restored: bool`, `category: str = ""`, `safe_message: str = ""`, `stage: str = ""`, `failure_type: str = ""`, `cause_type: str = ""`, `cause_category: str = ""`.

4. **`McpPersistenceError(ValueError)`**:
   - Subclasses `ValueError` so existing `except ValueError` handlers and `pytest.raises(ValueError, match="persistence_failure")` contracts remain valid.
   - Attributes: `category`, `stage`, `failure_type`, `rollback_failed`.
   - Formatted message:
     - Primary failure (cleanly rolled back): `"<category>: <actionable_safe_message>"` (preserving `"persistence_failure"` prefix when `category == "persistence_failure"` or including `"persistence_failure"` compatibility where required — see UI contract below).
     - Recovery/rollback failure: `"rollback_failure: <actionable_rollback_message>"`.

### Sanitized Structured Logging & Metrics

- **Structured Log Events** (in `mcp_persistence_transaction.py`):
  - `mcp_persistence_stage_failed`:
    `stage=%s category=%s failure_type=%s cause_type=%s cause_category=%s errno=%s`
  - `mcp_library_save_failed`:
    `outcome=%s stage=%s category=%s failure_type=%s cause_type=%s rollback_failed=%s`
  - `mcp_library_save_rollback_failed`:
    `stage=%s category=%s failure_type=%s cause_type=%s` (NO `exc_info=True`!)
  - `mcp_journal_recovery_failed`:
    `stage=%s category=%s failure_type=%s` (NO `exc_info=True`!)
- **Strict Redaction / Exclusion Guarantee**:
  - Logs **never** include `str(exc)`, `repr(exc)`, tracebacks (`exc_info=True`), `AppSettings` / `McpServerConfiguration` / `LocalLibraryOverlay` dicts, `headers`, `secrets`, `tokens`, or `overrides`.
- **Metrics**:
  - `MetricsTrackerProtocol.track_mcp_library_save(outcome, duration_seconds)` records `"commit"`, `"validation_error"`, `"rollback"`, `"rollback_failure"`, or `"persistence_failure"` (low-cardinality outcome strings; when `rollback_failed=True` during `commit()`, records `"rollback_failure"`).

### Safe, Actionable UI Error Contract

- `McpServersDialog._add()` and `_edit()` catch `(ValueError, RuntimeError)` and display `str(exc)` via `QMessageBox.warning`.
- Safe message templates (keyed by `(stage, category, rollback_failed)` — zero dynamic user/exception text):
  - **Primary failure (rollback succeeded)** — e.g.:
    - `permission_denied` at `settings_save`/`overlay_save`/`journal_staging`:
      `"persistence_failure: Could not save MCP configuration at stage '<stage>' because file permissions denied write access. Your previous settings were preserved. Check permissions on the configuration directory and try again."`
    - `disk_full`:
      `"persistence_failure: Could not save MCP configuration at stage '<stage>' because the disk is full. Your previous settings were preserved. Free disk space and try again."`
    - `verification_mismatch` / `corrupt_config` / other primary failures:
      `"persistence_failure: Could not save MCP configuration at stage '<stage>' (<category>). Your previous settings were preserved."`
  - **Recovery / rollback failure** — clearly distinguished:
    - `"rollback_failure: Saving MCP configuration failed at stage '<primary_stage>', and automatic rollback also failed at stage '<rollback_stage>' (<rollback_category>). Configuration files may be inconsistent; check disk permissions/space and restart the application to trigger journal recovery."`

---

## Implementation Plan

1. **Extract `pypost/ui/mcp_persistence_transaction.py`**:
   - Move `SaveResult`, `RollbackResult`, `CheckedSettingsStore`, `ConfigManagerSettingsStore`, and `LibraryMcpSaveTransaction` from `pypost/ui/mcp_server_controller.py` into `pypost/ui/mcp_persistence_transaction.py`.
   - Add `PersistenceDiagnostic`, `McpPersistenceError`, `classify_persistence_exception`, and safe message builders.
   - Add stage-by-stage `try/except` blocks in `ConfigManagerSettingsStore.commit()`, `restore()`, `_recover_pending()`, and `LibraryMcpSaveTransaction.commit()`/`rollback()`.
   - Remove `exc_info=True` from `rollback()` and emit sanitized structured log fields.
   - Propagate rollback failure status out of `commit()` (`rollback_failed=True`) when `restore()` or `_recover_pending()` fails.
2. **Add `ConfigManager.save_config_strict()`** in `pypost/core/config_manager.py` and use it from `ConfigManagerSettingsStore`.
3. **Update `pypost/ui/mcp_server_controller.py`**:
   - Re-export all moved symbols for backwards compatibility.
   - Update `save_library_server()` and `_upsert_persisted_configuration()` to raise `McpPersistenceError` distinguishing primary vs rollback failures, and inspect `store.restore()`'s `RollbackResult` in `_upsert_persisted_configuration()`.
   - Verify `mcp_server_controller.py` stays well under its 795 LOC cap.
4. **Update `pypost/ui/dialogs/mcp_servers_dialog.py`**:
   - Catch `(ValueError, RuntimeError)` in `_add()` and `_edit()` so any rollback or persistence failure renders safely in `QMessageBox.warning`.
5. **Update Developer Docs** (Step 8): document persistence stages, failure categories, and sanitized diagnostics in `doc/dev/`.

### Mandatory — Failing Repro (next Step 3)

- **Test file**: `tests/test_mcp_persistence_diagnostics_repro.py`
- **Timeout mark**: Module-level `pytestmark = pytest.mark.timeout(30)` (per `do-testing` / `lsr-python`).
- **Sequencing**: Write red tests first (before any production edits), run `make test` to confirm all new repro cases fail on current `HEAD`, then implement in Step 4 until green.
- **Fault-injection cases & expected red failure modes**:
  1. **Journal staging failure (`journal_staging`) — proxy & library-backed**:
     - Inject `PermissionError("secret=CANARY_SECRET_123")` in `_stage_journal` (or `Path.mkdir` / `os.replace` on journal).
     - Assert `SaveResult.stage == "journal_staging"`, `SaveResult.category == "permission_denied"`, `SaveResult.failure_type == "PermissionError"`, structured log contains stage/category/type, and `CANARY_SECRET_123` is absent from `caplog.text` and UI error message.
     - *Expected red failure*: `SaveResult` has no `stage`/`failure_type` attributes and `category` is `"persistence_failure"`.
  2. **Settings save/readback failure (`settings_save` / `settings_readback`) — ordinary proxy row**:
     - Inject `OSError(errno.ENOSPC, "disk full token=CANARY_TOKEN_456")` in `ConfigManager.save_config` (or `save_config_strict`), and a separate case where `load_config_strict()` returns stale/mismatched settings.
     - Assert `stage` is `"settings_save"` or `"settings_readback"`, `category` is `"disk_full"` or `"verification_mismatch"`, nested cause metadata is recorded, and `CANARY_TOKEN_456` / proxy headers (`Authorization: Bearer CANARY_BEARER_789`) never appear in `caplog.text` or raised error message.
     - *Expected red failure*: `save_config` swallows the `OSError`, `commit()` only reports `"persistence_failure"` with no stage or `disk_full` category, and `SaveResult` lacks diagnostic fields.
  3. **Overlay verification failure (`overlay_save` / `overlay_readback`) — library-backed row**:
     - Inject `OSError("overlay write failed header=CANARY_HEADER_999")` in `overlay_manager.save_overlay` and a readback mismatch in `overlay_manager.get_overlay`.
     - Assert `stage` is `"overlay_save"` / `"overlay_readback"`, `failure_type` is `"OSError"` / `"VerificationError"`, previous settings and overlay are cleanly restored, and `CANARY_HEADER_999` never appears in logs.
     - *Expected red failure*: `commit()` collapses both into `"persistence_failure"` without `stage` or `failure_type`.
  4. **Recovery / rollback failure (`rollback_settings` / `rollback_overlay`)**:
     - Inject a primary failure (e.g. `overlay_save`) AND a secondary failure in `restore()` / `save_config_strict` during rollback containing `CANARY_ROLLBACK_SECRET`.
     - Assert `SaveResult.rollback_failed is True`, `McpPersistenceError` / raised message clearly indicates `"rollback_failure"` (distinct from clean primary failure), `caplog.text` logs `mcp_library_save_rollback_failed` with `stage`/`category`/`failure_type` and **without** `CANARY_ROLLBACK_SECRET` (currently `exc_info=True` in `rollback()` leaks `CANARY_ROLLBACK_SECRET`!).
     - *Expected red failure*: `commit()` masks rollback failure as `"persistence_failure"`, `_upsert_persisted_configuration` ignores `store.restore()` failure, and `LibraryMcpSaveTransaction.rollback()` logs `exc_info=True` leaking `CANARY_ROLLBACK_SECRET`.
  5. **UI dialog error distinction (`McpServersDialog`)**:
     - Drive `McpServersDialog` add/edit with a controller raising primary failure vs rollback failure; assert `QMessageBox.warning` receives distinct, actionable, secret-free messages for primary vs rollback failure.
     - *Expected red failure*: `RuntimeError` on rollback failure is uncaught by `McpServersDialog`, and primary failure shows only generic `"MCP settings or overlay could not be saved"`.

---

## Q&A

- None. All requirements from `ai-tasks/PYPOST-1561/10-requirements.md` and repository baseline constraints are addressed.
