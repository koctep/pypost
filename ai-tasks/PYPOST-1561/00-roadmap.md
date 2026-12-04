# Roadmap: PYPOST-1561

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] `ai-tasks/PYPOST-1561/00-roadmap.md`
  - [x] `ai-tasks/PYPOST-1561/10-requirements.md`
- [x] **STEP 2: High-Level Architecture Design**
  - [/] `ai-tasks/PYPOST-1561/20-architecture.md`
- [x] **STEP 3: Failing Repro Test**
  - [/] `tests/test_mcp_persistence_diagnostics_repro.py`
    - `journal_staging` permission failure loses stage/category/type
    - `settings_save` ENOSPC / `settings_readback` mismatch swallowed without stage or `disk_full`/`verification_mismatch` category
    - `overlay_save` / `overlay_readback` failure collapsed into generic `persistence_failure` without stage or `failure_type`
    - `rollback_settings` / `rollback_overlay` secondary failure masked as `persistence_failure` and `rollback()` logs `exc_info=True` leaking secrets
    - `McpServersDialog` uncaught `RuntimeError` on rollback failure and generic primary failure message
- [x] **STEP 4: Development**
  - [x] Iteration 1: Added `ConfigManager.save_config_strict()`, extracted `pypost/ui/mcp_persistence_transaction.py` with stage-aware diagnostics (`PersistenceDiagnostic`, `McpPersistenceError`, `SaveResult`, `RollbackResult`), and re-exported in `pypost/ui/mcp_server_controller.py`
  - [x] Iteration 2: Updated `McpServerSettingsController` and `McpServersDialog`, made `tests/test_mcp_persistence_diagnostics_repro.py` green, and added regression tests in `tests/test_mcp_persistence_diagnostics.py`
- [x] **STEP 5: Code Cleanup**
  - [/] `ai-tasks/PYPOST-1561/40-code-cleanup.md`
- [x] **STEP 6: Observability**
  - [x] `ai-tasks/PYPOST-1561/50-observability.md`
- [x] **STEP 7: Technical Debt Analysis**
  - [x] `ai-tasks/PYPOST-1561/60-tech-debt.md`
- [x] **STEP 8: Dev Docs**
  - [x] `doc/dev/mcp_persistence_diagnostics.md`
  - [x] `doc/dev/mcp_integration.md`
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1561/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1561/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1561/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1561/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1561/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/mcp_persistence_diagnostics.md`
- `doc/dev/mcp_integration.md`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
