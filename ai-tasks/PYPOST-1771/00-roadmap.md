# Roadmap: PYPOST-1771

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Recorded bounded wait and conditional skip criteria in `10-requirements.md`.
- [x] **STEP 2: High-Level Architecture Design**
  - Documented wait boundaries, teardown and regression checks in `20-architecture.md`.
- [x] **STEP 3: Failing Repro Test**
  - Existing red module at `2e1527c5` ran via `make test WORKERS=2` with
    `PYTEST_ARGS='tests/test_tabs_presenter_response_display.py -m "not slow"'`.
  - First three cases passed. `test_error_discards_pending_chunk_flush` crashed at line 105
    during `QTest.qWait` with SIGBUS (exit -7) in the ordered module.
- [x] **STEP 4: Development**
  - Replaced all nine Qt waits and migrated discovery, attach, server and websocket polling.
  - Repeated ordered tabs regression with explicit teardown. Added listener timeout and success.
  - Recorded retained delays in `30-development.md` and all six skip gates in `doc/dev/testing.md`.
- [x] **STEP 5: Code Cleanup**
  - Recorded import review, marker checks and targeted results in `40-code-cleanup.md`.
- [x] **STEP 6: Observability**
  - Recorded focused Make commands and timeout diagnostics in `50-observability.md`.
- [x] **STEP 7: Technical Debt Analysis**
  - Recorded baseline, process-exit and intermittent failures in `60-tech-debt.md`.
- [x] **STEP 8: Dev Docs**
  - Added wait verification commands and timeout diagnostics to `doc/dev/testing.md`.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1771/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1771/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1771/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1771/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1771/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
