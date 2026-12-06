# Roadmap: PYPOST-1519

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - `ai-tasks/PYPOST-1519/10-requirements.md`
- [x] **STEP 2: High-Level Architecture Design**
  - `ai-tasks/PYPOST-1519/20-architecture.md`
- [x] **STEP 3: Failing Repro Test**
  - [x] `tests/test_pypost_1519_failing_repro.py` (2 red tests confirmed failing for expected reasons)
- [x] **STEP 4: Development**
  - [x] Updated `LibraryCollectionImportService._find_connection` (`pypost/core/library_collection_import.py`) to query `get_connection` first via `call_with_cancellation_token` with single-pass `LibraryConnectionRecord`/`None` handling and fallback to `_connections()`, replaced bare `assert record is not None` in `LibraryManagerService.read_collection` (`pypost/core/library_manager_service.py`) with `ValueError("library_invalid: selected library is no longer connected")`, and expanded `tests/test_pypost_1519_failing_repro.py` with hit/fallback coverage.
- [x] **STEP 5: Code Cleanup**
  - `ai-tasks/PYPOST-1519/40-code-cleanup.md`
- [x] **STEP 6: Observability**
  - `ai-tasks/PYPOST-1519/50-observability.md` (existing structured logging and descriptive `ValueError("library_invalid: ...")` assessed as sufficient; no new production logging/metrics needed)
- [x] **STEP 7: Technical Debt Analysis**
  - `ai-tasks/PYPOST-1519/60-tech-debt.md`
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/collection_import.md` with PYPOST-1519 single-pass `_find_connection` and `LibraryManagerService.read_collection` `ValueError("library_invalid: ...")` contract.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1519/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1519/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1519/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1519/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1519/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
