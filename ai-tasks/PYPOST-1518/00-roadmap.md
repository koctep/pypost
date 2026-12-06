# Roadmap: PYPOST-1518

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] Created `ai-tasks/PYPOST-1518/00-roadmap.md` and `ai-tasks/PYPOST-1518/10-requirements.md`
- [x] **STEP 2: High-Level Architecture Design**
  - [x] Created `ai-tasks/PYPOST-1518/20-architecture.md`
- [x] **STEP 3: Failing Repro Test**
  - [x] Added red repro test `tests/test_library_manager_protocol_repro.py` (4 failed as expected)
- [x] **STEP 4: Development**
  - [x] Created `pypost/core/library_manager_protocol.py` (`@runtime_checkable class LibraryManagerProtocol(Protocol)`), typed `LibraryCollectionImportService.library_manager` and replaced `getattr` lookups in `_connections`/`_find_connection` with direct protocol method access via `call_with_cancellation_token`, and updated `CollectionImportActions.__init__` and `CollectionsPresenter.__init__` to accept `LibraryManagerProtocol | None = None`.
- [x] **STEP 5: Code Cleanup**
  - [x] Verified formatting, imports, docstrings, type annotations, and cleanliness across all PYPOST-1518 files; ran `make lint`, `make typecheck`, `make verify-ai-tasks`, and `make test`; created `ai-tasks/PYPOST-1518/40-code-cleanup.md`
- [x] **STEP 6: Observability**
  - [x] Assessed observability impact (N/A — pure static typing / `Protocol` addition with unchanged runtime logging and metrics); created `ai-tasks/PYPOST-1518/50-observability.md`
- [x] **STEP 7: Technical Debt Analysis**
  - [x] Analyzed PYPOST-1518 implementation for shortcuts, code quality, missing tests, and performance concerns; created `ai-tasks/PYPOST-1518/60-tech-debt.md` (0 BLOCKERs, 3 unticketed NON-BLOCKERs, plus pre-existing baseline keys referenced)
- [x] **STEP 8: Dev Docs**
  - [x] Documented `LibraryManagerProtocol` and static typing updates in `doc/dev/collection_import.md` under `### Library manager protocol and static typing (PYPOST-1518)`
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1518/00-roadmap.md`
- `ai-tasks/PYPOST-1518/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1518/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1518/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1518/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1518/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
