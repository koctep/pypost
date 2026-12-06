# Roadmap: PYPOST-1522

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] `ai-tasks/PYPOST-1522/10-requirements.md`
- [x] **STEP 2: High-Level Architecture Design**
  - [x] `ai-tasks/PYPOST-1522/20-architecture.md`
- [x] **STEP 3: Failing Repro Test**
  - [x] N/A — no behavioral change (additive native `QThread` integration test suite)
- [x] **STEP 4: Development**
  - [x] Created native PySide6 `QThread` integration and lifecycle test suite in `tests/test_qthread_lifecycle_integration.py` covering `QThread` subclassing, `moveToThread`, `CancellationTokenSource`, `adaptive_thread_join` / `AdaptiveJoinPolicy` (fast exit, slow drain, timeout boundary, `objectName()` diagnostics, not-started/finished states), cross-thread signal delivery, stale signal suppression, and `ManifestDiscoveryWorker` / `CollectionFetchWorker` / `ImportCollectionVariablesDialog` teardown with `dispose_qt_root`.
- [x] **STEP 5: Code Cleanup**
  - [x] `ai-tasks/PYPOST-1522/40-code-cleanup.md`
- [x] **STEP 6: Observability**
  - [x] `ai-tasks/PYPOST-1522/50-observability.md` — assessed no new production logging/metrics needed (additive test-only suite; existing `adaptive_thread_join` structured logs in `pypost/core/cancellation.py` already verified via `caplog`)
- [x] **STEP 7: Technical Debt Analysis**
  - [x] `ai-tasks/PYPOST-1522/60-tech-debt.md`
- [x] **STEP 8: Dev Docs**
  - [x] Updated `doc/dev/workspace_environment_variable_import.md` and `doc/dev/gui_testing.md` with `tests/test_qthread_lifecycle_integration.py` (PYPOST-1522) references
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1522/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1522/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1522/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1522/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1522/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
