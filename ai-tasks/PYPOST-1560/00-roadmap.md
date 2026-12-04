# Roadmap: PYPOST-1560

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] `ai-tasks/PYPOST-1560/00-roadmap.md` — initialized task roadmap and language metadata
  - [x] `ai-tasks/PYPOST-1560/10-requirements.md` — documented business requirements and scope
- [x] **STEP 2: High-Level Architecture Design**
  - [x] `ai-tasks/PYPOST-1560/20-architecture.md` — documented root cause, pre-persistence validation boundary, editor port suggestion/validation, and Step 3 failing repro design
- [x] **STEP 3: Failing Repro Test**
  - [ ] `tests/test_mcp_unique_port_persistence_repro.py` — red repro tests covering:
    - `test_controller_rejects_duplicate_port_across_hosts_before_persisting`: fails on current code because `upsert_mcp_server()` builds an unvalidated `model_copy` candidate, writes to `ConfigManager`, fails strict reload, and raises `ValueError: persistence_failure: MCP settings or overlay could not be saved` instead of a pre-persistence duplicate-port error.
    - `test_save_transaction_rejects_unvalidated_duplicate_port_candidate_before_store_commit`: fails on current code because `LibraryMcpSaveTransaction.commit()` does not re-validate `AppSettings` candidates and commits to the store without raising `ValueError`.
    - `test_dialog_add_suggests_available_port_and_editor_rejects_duplicate_port`: fails on current code because `McpServersDialog._add()` opens `_McpServerEditor` pre-populated with the occupied `legacy_port` (`1080 != 1080`).
- [x] **STEP 4: Development**
  - [x] Iteration 1 (`pypost/ui/mcp_port_validation.py`, `pypost/ui/mcp_server_controller.py`): Added shared `validate_candidate_app_settings`, `validate_app_settings_payload`, `find_duplicate_port_conflict`, `infer_changed_server_id`, and `format_server_label` helpers using `AppSettings.model_validate` instead of `model_copy(update=...)`; guarded `LibraryMcpSaveTransaction.commit()`, `save_library_server()`, `upsert_mcp_server()` (including running-row `reconfigure`), and `_replace_mcp_server_configuration()`; unified duplicated persistence logic into `_upsert_persisted_configuration()` while keeping `mcp_server_controller.py` under its SOLID baseline LOC cap.
  - [x] Iteration 2 (`pypost/ui/mcp_port_validation.py`, `pypost/ui/dialogs/mcp_servers_dialog.py`): Added `suggest_available_port()`, passed `existing_configurations` from `McpServersDialog._add()` and `_edit()` into `_McpServerEditor`, pre-populated free ports on add while preserving self-port on edit, and added duplicate-port conflict validation on `_accept_if_complete()` and live `_port.valueChanged` without clobbering unrelated errors.
  - [x] Iteration 3 (`tests/test_mcp_unique_port_persistence_repro.py`, `tests/test_mcp_unique_port_validation.py`): Verified all Step 3 repro tests pass and added comprehensive tests covering proxy, workspace, built-in, and library rows across same/different bind hosts, running-row reconfiguration, rollback/no-write safety, dialog port suggestion/self-port preservation, and separation from runtime OS socket bind conflicts.
- [x] **STEP 5: Code Cleanup**
  - [x] `ai-tasks/PYPOST-1560/40-code-cleanup.md` — verified zero lint/typecheck/baseline-metric/formatting/timeout-marker defects across all 5 changed files (`make lint`, `make typecheck`, `make check-baseline-metrics`, and 6/6 targeted MCP test files passed via `td-log run test`).
- [x] **STEP 6: Observability**
  - [ ] `ai-tasks/PYPOST-1560/50-observability.md` — observability analysis, logging/metrics implementation, and validation
- [x] **STEP 7: Technical Debt Analysis**
  - [/] `ai-tasks/PYPOST-1560/60-tech-debt.md` — technical debt analysis and follow-up tasks
- [x] **STEP 8: Dev Docs**
  - [x] `doc/dev/mcp_port_validation.md` — documented pre-persistence MCP port uniqueness validation, `pypost/ui/mcp_port_validation.py` helpers, `LibraryMcpSaveTransaction` validation boundary, `McpServersDialog` / `_McpServerEditor` port suggestion and self-port preservation, observability signals, and troubleshooting
  - [x] `doc/dev/mcp_integration.md` — linked `doc/dev/mcp_port_validation.md` under `McpServerSettingsController`
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1560/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1560/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1560/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1560/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1560/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
