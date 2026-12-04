# PYPOST-1560: Validate unique MCP server ports before persisting configuration

## Research

Investigation of the codebase and Pydantic v2 (`pydantic==2.13.4` in `requirements.txt`) confirmed the exact mechanism behind the duplicate-port persistence defect and the gaps across the persistence and UI layers:

1. **Global Uniqueness Model Validator (`pypost/models/settings.py`)**:
   - `AppSettings` (line 128) defines `validate_mcp_server_ports` (`@model_validator(mode="after")`, lines 174–180), which enforces that all entries in `self.mcp_servers` use globally unique `port` values regardless of `host`, raising `ValueError("MCP server configurations must use unique ports")`.
   - `McpServerConfiguration` (line 70) constrains `port` to `[1024, 65535]`.

2. **Root Cause — `model_copy(update=...)` Bypasses Validation (`pypost/ui/mcp_server_controller.py`)**:
   - In Pydantic v2, `BaseModel.model_copy(update=...)` constructs a shallow/updated copy without running field or model validators (likewise, `AppSettings.model_validate(existing_model)` skips re-validation of an existing `BaseModel` instance by default unless validated from serialized data or fields).
   - `McpServerSettingsController` constructs `candidate` `AppSettings` instances via `previous_settings.model_copy(update={"mcp_servers": ...})` in three places:
     - `save_library_server()` (line 480)
     - `upsert_mcp_server()` — `bundled_library` branch (line 624)
     - `upsert_mcp_server()` — workspace/proxy branch (line 672)
   - In `upsert_mcp_server()` for proxy, workspace, and built-in rows backed by `ConfigManagerSettingsStore` (lines 84–126):
     1. `LibraryMcpSaveTransaction.commit()` calls `ConfigManagerSettingsStore.commit()`.
     2. `commit()` stages a backup journal directory (`.mcp-library-save-<uuid>` and `.mcp-library-save-journal.json`), calls `config_manager.save_config(settings_to_save)` (writing invalid duplicate-port JSON to `settings.json`), and then calls `config_manager.load_config_strict()`.
     3. `load_config_strict()` (`pypost/core/config_manager.py:57–73`) invokes `parse_settings_from_disk()` -> `AppSettings(**payload)`, triggering `validate_mcp_server_ports()` and raising `StrictConfigError(..., "invalid_settings")`.
     4. `ConfigManagerSettingsStore.commit()` catches the exception, recovers from the journal, and returns `SaveResult(False, "persistence_failure", "MCP settings or overlay could not be saved")`, which `upsert_mcp_server()` re-raises as `ValueError("persistence_failure: MCP settings or overlay could not be saved")`.
   - Meanwhile, `LibraryMcpSaveTransaction` (line 276) accepts `candidate: Any` (an `AppSettings` from the controller, or a `dict` in isolated transaction unit tests in `tests/test_mcp_library_collection_pypost_1280_repro.py`) and performs no candidate validation before calling `self.store.commit(...)`.
   - When `self._config_manager` is absent or lacks `load_config_strict`, `_checked_store()` returns `CheckedSettingsStore`, which performs no strict reload validation at all, and `_save_mcp_server_configurations()` / `_replace_mcp_server_configuration()` directly mutate `self._settings.mcp_servers` without running `AppSettings` validators.

3. **Registry vs. Runtime Socket Validation (`pypost/core/mcp_server_registry.py` and `pypost/core/server_bind.py`)**:
   - `MCPServerRegistry._validate_available_port()` (lines 1332–1338) checks in-memory `self._configurations` (ignoring `host`, excluding self by `instance_id != configuration.id`), raising `ValueError(f"MCP server port {configuration.port} is already used by {instance_id}")`. It is called by `upsert()`, `validate_library_candidate()`, and `_reconfigure()`.
   - However, in `upsert_mcp_server()` for stopped/new workspace, proxy, and built-in rows, `self.registry.upsert(configuration)` runs *after* `LibraryMcpSaveTransaction.commit()`. Furthermore, when `registry` is mocked in unit tests or differs from `self._settings.mcp_servers`, controller-level persistence does not validate `AppSettings` on its own.
   - Runtime OS bind conflict detection (`validate_host_and_port` in `pypost/core/server_bind.py:102–142`) probes a real `socket.socket` at `start()` / `_reconfigure()` time and raises `ValueError("Port {port} on {host} is unavailable ({classification.value}): ...")`. Configuration-time uniqueness checks must remain strictly separate from this OS socket probe.

4. **Server Editor Dialog Gaps (`pypost/ui/dialogs/mcp_servers_dialog.py`)**:
   - `McpServersDialog._add()` (line 260) and `_edit()` (line 298) construct `_McpServerEditor` (line 437) without passing existing configured server rows (`self._configurations()`).
   - `_McpServerEditor` initializes `self._port` to `default_port` (`self._legacy_port`, e.g., `1080`) when `configuration is None`, even if another configured row already owns that port.
   - `_McpServerEditor._accept_if_complete()` (lines 1311–1378) validates host, upstream URL, headers, collection, environment, and library drafts, but performs no duplicate-port check before calling `self.accept()`.

## Implementation Plan

1. **Unify Candidate `AppSettings` Validation at the Shared Persistence Boundary (`pypost/ui/mcp_server_controller.py`)**:
   - Introduce a shared candidate-building and validation helper on `McpServerSettingsController` (and module-level validation helper `validate_candidate_app_settings`) that constructs a fresh validated `AppSettings` via `AppSettings.model_validate({...})` (instead of `model_copy(update=...)`) so `validate_mcp_server_ports()` and all `AppSettings` invariants execute before any persistence or registry step.
   - On `ValidationError` caused by duplicate ports, raise a clear, user-facing `ValueError` identifying the conflicting port and configured row (not `persistence_failure`) while preserving `AppSettings.validate_mcp_server_ports()`'s `"unique ports"` error contract on direct `AppSettings(...)` instantiation.
   - Deduplicate the identical transaction/commit/rollback flow shared by the `bundled_library` and workspace/proxy branches of `upsert_mcp_server()` into a shared private helper (`_upsert_persisted_configuration`).
   - Apply the same candidate validation in `save_library_server()`, before `self.registry.reconfigure(...)` in `upsert_mcp_server()` (for running rows), and in `_replace_mcp_server_configuration()` (for reconfiguration completion and start/stop updates).
   - Guard `LibraryMcpSaveTransaction.commit()` so that whenever `isinstance(self.candidate, AppSettings)`, `self.candidate` is re-validated before calling `self.store.commit(...)` — guaranteeing no journal staging, `settings.json` write, or overlay write can ever occur for an invalid candidate.

2. **Enhance Server Editor Port Suggestion and Validation (`pypost/ui/dialogs/mcp_servers_dialog.py`)**:
   - Add a pure helper `suggest_available_port(preferred_port: int, existing_configurations: Iterable[McpServerConfiguration]) -> int` that returns `preferred_port` if unoccupied, otherwise scans `[1024, 65535]` from `preferred_port + 1` (wrapping around) to find the first port not used by any existing row.
   - Add an optional `existing_configurations: Iterable[McpServerConfiguration] | None = None` keyword parameter to `_McpServerEditor.__init__` (preserving full backward compatibility for existing callers/tests).
   - Update `McpServersDialog._add()` and `McpServersDialog._edit()` to pass `existing_configurations=list(self._configurations())` to `_McpServerEditor`.
   - In `_McpServerEditor.__init__`, when `configuration is None`, initialize `self._port` using `suggest_available_port(default_port, self._existing_configurations)`. When `configuration is not None`, preserve `configuration.port`.
   - Add `_conflicting_server_for_port(self, port: int)` on `_McpServerEditor` (excluding `existing.id == self._id` so edits never falsely reject the row's own port) and check it in `_accept_if_complete()` (plus live feedback on `self._port.valueChanged` without clobbering unrelated library errors), displaying a clear validation message in `self._error` and keeping the editor open on conflict.

3. **Automated Verification and Regression Suite**:
   - Add comprehensive unit and integration tests covering:
     - Duplicate ports rejected pre-persistence across `proxy`, `workspace`, `library`, and `builtin` rows, both on same host and different bind hosts (`127.0.0.1` vs `0.0.0.0` vs `::1`).
     - Zero journal creation, zero `settings.json` / overlay writes, and intact previous settings + running registry on rejection.
     - Reconfiguration of running rows preserving running state and invariants on duplicate-port rejection, and succeeding when editing an existing row while retaining its own port or changing to a new unique port.
     - `_McpServerEditor` and `McpServersDialog` avoiding configured legacy ports on add, showing clear duplicate-port validation messages, and allowing self-port retention on edit.
     - Explicit verification that configuration-time duplicate-port rejection does not invoke runtime socket probing (`validate_host_and_port`) and remains distinct from runtime `PORT_IN_USE` bind failures.
   - Run `make check` (`lint`, `test`, `verify-ai-tasks`) and `make typecheck` after implementation.

**Mandatory — Failing Repro (next Step 3):**
- **Test file**: `tests/test_mcp_unique_port_persistence_repro.py` (with module-level `pytestmark` timeout per `do-testing`, `30`s for persistence tests and `60`s for Qt dialog tests).
- **Assertions (desired behavior)**:
  1. **Controller / real persistence boundary**: Given an existing saved server row (e.g., workspace row on `127.0.0.1:1080`) in a `ConfigManager` (`tmp_path`), calling `McpServerSettingsController.upsert_mcp_server()` with a new proxy row on a different bind host (`0.0.0.0:1080`) raises `ValueError` whose message clearly indicates a duplicate/used port (and NOT `"persistence_failure"`), performs **zero** `save_config` writes, leaves **no** `.mcp-library-save-journal.json` or `.mcp-library-save-*` backup directories on disk, and preserves the original `settings.json` and `registry` configurations intact.
  2. **Transaction boundary**: Calling `LibraryMcpSaveTransaction(...).commit()` with a `model_copy`-constructed duplicate-port `AppSettings` candidate rejects before invoking `store.commit()` (asserting `store` write/commit call count is `0`).
  3. **Dialog / editor UX**: Opening `_McpServerEditor` via `McpServersDialog._add()` when `legacy_port` (`1080`) is already configured pre-populates a non-conflicting port (`!= 1080`), and manually setting `editor._port` to `1080` and calling `editor._accept_if_complete()` rejects acceptance (`editor.result() == 0`) with a clear port-conflict message in `editor._error.text()`.
- **Forcing failure without live external deps**: Uses `tmp_path` with real `ConfigManager`, `ConfigManagerSettingsStore`, `MCPServerRegistry`, spy wrappers for `save_config` / `CheckedSettingsStore`, and the Qt `qapp` fixture — no live network or bound sockets needed.
- **Sequencing**: Research (completed) -> write `tests/test_mcp_unique_port_persistence_repro.py` and confirm red failures on current code (Step 3) -> implement controller/transaction/editor fixes until all repro and existing tests are green (Step 4).

## Architecture

### System Module Diagram

```mermaid
flowchart TD
    UI["McpServersDialog & _McpServerEditor (pypost/ui/dialogs/mcp_servers_dialog.py)"]
    CTRL["McpServerSettingsController (pypost/ui/mcp_server_controller.py)"]
    TX["LibraryMcpSaveTransaction & Store (pypost/ui/mcp_server_controller.py)"]
    SETTINGS["AppSettings & McpServerConfiguration (pypost/models/settings.py)"]
    CFG["ConfigManager (pypost/core/config_manager.py)"]
    REG["MCPServerRegistry (pypost/core/mcp_server_registry.py)"]
    BIND["server_bind.validate_host_and_port (pypost/core/server_bind.py)"]

    UI -->|"existing_configurations -> suggest_available_port & port check"| UI
    UI -->|"upsert_mcp_server / save_library_server"| CTRL
    CTRL -->|"_build_validated_candidate -> model_validate"| SETTINGS
    CTRL -->|"commit(validated candidate)"| TX
    TX -->|"re-validate AppSettings before store.commit"| SETTINGS
    TX -->|"stage journal, save_config, load_config_strict"| CFG
    CTRL -->|"upsert / install_library_candidate / reconfigure"| REG
    REG -->|"_validate_available_port (config check)"| REG
    REG -->|"start / reconfigure live bind probe (OS socket)"| BIND
```

### Module Responsibilities

| Module | Responsibility | Changes in PYPOST-1560 |
| --- | --- | --- |
| `pypost/models/settings.py` | Authoritative schema and global `validate_mcp_server_ports` invariant on `AppSettings`. | Keep `validate_mcp_server_ports` invariant intact; optional shared helper or unchanged model validator called via `AppSettings.model_validate(...)`. |
| `pypost/ui/mcp_server_controller.py` | Composition, persistence orchestration (`McpServerSettingsController`), and atomic save transaction (`LibraryMcpSaveTransaction`, `ConfigManagerSettingsStore`). | Replace `model_copy(update=...)` candidate construction with validated `AppSettings` construction; unify duplicated upsert paths; validate `AppSettings` candidates in `LibraryMcpSaveTransaction.commit()`, before `registry.reconfigure`, and in `_replace_mcp_server_configuration`. |
| `pypost/core/mcp_server_registry.py` | In-memory endpoint lifecycle, registry-level `_validate_available_port`, and runtime OS bind probing via `server_bind`. | Unchanged core contract; continues to enforce `_validate_available_port` independently and invoke `validate_host_and_port` only at runtime bind boundaries. |
| `pypost/core/server_bind.py` | OS socket preflight (`validate_host_and_port`) and bind error classification (`BindErrorClassification`). | Unchanged; stays strictly decoupled from configuration-time unique-port validation. |
| `pypost/ui/dialogs/mcp_servers_dialog.py` | Server management table (`McpServersDialog`) and add/edit form (`_McpServerEditor`). | Pass `existing_configurations` to `_McpServerEditor`; suggest an available port on add; validate duplicate ports (excluding self) in `_McpServerEditor` with actionable error messaging. |

### Module Interaction Scheme

1. **Add / Edit Server via UI (`McpServersDialog` -> `_McpServerEditor`)**:
   - `McpServersDialog._add()` / `_edit()` passes `existing_configurations=list(self._configurations())` into `_McpServerEditor`.
   - On Add (`configuration is None`), `_McpServerEditor` sets initial port to `suggest_available_port(default_port, existing_configurations)`. On Edit, it preserves `configuration.port`.
   - When the user clicks Save (`_accept_if_complete()`), `_McpServerEditor` checks `_conflicting_server_for_port(self._port.value())`, ignoring any row with `existing.id == self._id`. On conflict, it sets `self._error` and keeps the dialog open.
   - Once accepted, `McpServersDialog._save_configuration()` delegates to `save_library` (`save_library_server`) or `save` (`upsert_mcp_server`), catching `ValueError` and displaying it via `_show_error()`.

2. **Persistence Boundary (`McpServerSettingsController` -> `LibraryMcpSaveTransaction`)**:
   - For **stopped or new** `proxy`, `workspace`, and `bundled_library` rows, `upsert_mcp_server()` builds the candidate `AppSettings` via `_build_validated_candidate(previous_settings, configuration)`.
   - For **library** rows (`save_library_server`), after resolving library runtime and validating the library candidate, it likewise constructs the validated `AppSettings` candidate via `_build_validated_candidate(previous_settings, configuration)`.
   - If validation fails (e.g., duplicate port across identical or different bind hosts), `_build_validated_candidate` raises a descriptive `ValueError` immediately — **before** `LibraryMcpSaveTransaction.commit()`, `ConfigManagerSettingsStore._stage_journal()`, `ConfigManager.save_config()`, overlay writes, or `self.registry.upsert()`.
   - Inside `LibraryMcpSaveTransaction.commit()`, if `isinstance(self.candidate, AppSettings)`, `validate_candidate_app_settings(self.candidate)` runs **before** `self.store.commit(...)`, providing defense-in-depth at the shared transaction boundary.

3. **Running-Row Reconfiguration (`upsert_mcp_server` -> `MCPServerRegistry.reconfigure`)**:
   - When `previous is not None and self.registry.is_running(configuration.id)`, `upsert_mcp_server()` validates the candidate `AppSettings` via `_build_validated_candidate(self._settings, configuration)` before calling `self.registry.reconfigure(configuration.id, configuration)`.
   - `MCPServerRegistry._reconfigure()` validates `_validate_available_port(replacement)` and references before `_validate_os_port(replacement.host, replacement.port)` and before stopping or replacing the live manager.
   - Only when `reconfiguration_finished(instance_id, committed=True)` fires does `_replace_mcp_server_configuration()` validate the updated `AppSettings` and persist via `_save_mcp_server_configurations("reconfigure")`.

### Selected Architectural Patterns and Justification

- **Fail-Fast Boundary Validation (`AppSettings.model_validate`)**:
  Reconstructing candidate `AppSettings` via `AppSettings.model_validate({...})` instead of `model_copy(update=...)` guarantees Pydantic executes all field and model validators (including `validate_mcp_server_ports`) in memory before any I/O, journal creation, or registry state mutation occurs.
- **Defense-in-Depth at the Shared Transaction Boundary**:
  Validating `AppSettings` both when building candidates in `McpServerSettingsController` and at the entry of `LibraryMcpSaveTransaction.commit()` ensures no caller can accidentally persist an unvalidated `model_copy` snapshot while keeping `LibraryMcpSaveTransaction` compatible with `dict` candidates in existing isolated tests.
- **DRY Unified Persistence Helper**:
  Consolidating the duplicated commit/registry-upsert/rollback blocks of `upsert_mcp_server` (`bundled_library` and workspace/proxy) into a single controller helper removes divergent code paths where future invariants could otherwise be missed.
- **Strict Separation of Configuration Validation vs. Runtime OS Socket Probing**:
  Configuration validation inspects only configured `McpServerConfiguration` rows in memory (`port` uniqueness across all hosts), whereas `server_bind.validate_host_and_port` probes OS sockets during runtime `start()` / `reconfigure()`. This prevents false positives on stopped rows, avoids false negatives when another row is stopped, and preserves clear diagnostic boundaries.

### Main Interfaces Between Modules

1. **Candidate Validation Helpers (`pypost/ui/mcp_server_controller.py`)**:
   - `validate_candidate_app_settings(candidate: AppSettings) -> AppSettings`:
     Re-validates `candidate` via `AppSettings.model_validate(candidate.model_dump())` so `validate_mcp_server_ports` and all model invariants run. Converts port-uniqueness `ValidationError` into a clean, actionable `ValueError` referencing the conflicting port and server label (while re-raising other `ValidationError`s).
   - `McpServerSettingsController._build_validated_candidate(self, previous_settings: AppSettings, configuration: McpServerConfiguration) -> tuple[AppSettings, list[McpServerConfiguration]]`:
     Clones `previous_settings.mcp_servers`, replaces/inserts `configuration` keyed by `configuration.id`, constructs `AppSettings` via `AppSettings.model_validate(...)`, and returns `(validated_candidate, updated_rows)`.
   - `LibraryMcpSaveTransaction.commit(self) -> SaveResult`:
     Calls `validate_candidate_app_settings(self.candidate)` when `isinstance(self.candidate, AppSettings)` prior to `self.store.commit(...)`.

2. **Editor Port Suggestion & Conflict API (`pypost/ui/dialogs/mcp_servers_dialog.py`)**:
   - `suggest_available_port(preferred_port: int, existing_configurations: Iterable[McpServerConfiguration]) -> int`:
     Pure function returning the nearest unoccupied port in `[1024, 65535]` starting at `preferred_port`.
   - `_McpServerEditor.__init__(..., existing_configurations: Iterable[McpServerConfiguration] | None = None)`:
     Accepts existing rows optionally (default `None`), stores them for initial port suggestion (`configuration is None`) and conflict checking.
   - `_McpServerEditor._conflicting_server_for_port(self, port: int) -> McpServerConfiguration | None`:
     Returns the first row in `self._existing_configurations` with `existing.port == port and existing.id != self._id`, or `None`.

## Q&A

- **Why use `AppSettings.model_validate(dict)` instead of `AppSettings.model_validate(model)` or `model_copy(update=...)`?**
  In Pydantic v2 (`pydantic==2.13.4`), `BaseModel.model_copy(update=...)` explicitly skips all validators, and `AppSettings.model_validate(existing_app_settings)` skips re-validation of an existing `AppSettings` instance by default. Validating from a `dict` payload (`model_dump()` with updated `mcp_servers`) guarantees `validate_mcp_server_ports` and all nested validators execute.
- **Why validate in both `McpServerSettingsController` and `LibraryMcpSaveTransaction.commit()`?**
  Validating in `McpServerSettingsController` covers all controller paths including running-row `reconfigure()` (which does not use `LibraryMcpSaveTransaction`) and `_replace_mcp_server_configuration()`. Validating inside `LibraryMcpSaveTransaction.commit()` ensures the shared persistence transaction boundary itself can never stage a journal or write an invalid `AppSettings` candidate even if invoked directly, while still allowing `dict` candidates in isolated unit tests.
- **Why translate the controller-level duplicate-port `ValidationError` into a concise `ValueError`?**
  `McpServersDialog` catches `ValueError` and presents `str(exc)` directly to the user in `QMessageBox.warning`. Translating Pydantic's multi-line `ValidationError` for port collisions into a concise message (e.g. `"MCP server port 1080 is already used by <server>"`) gives users clear feedback without raw Pydantic trace formatting or misleading `"persistence_failure"` prefixes, while `AppSettings(...)` itself retains `"unique ports"` for schema-level callers.
- **Why keep `existing_configurations` optional on `_McpServerEditor.__init__`?**
  Several existing unit and integration tests instantiate `_McpServerEditor` directly without passing `existing_configurations`. Making the parameter optional with default `None` preserves full compatibility while enabling `McpServersDialog._add` and `_edit` (and any future callers) to supply the live configuration list.
