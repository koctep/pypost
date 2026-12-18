# Roadmap: PYPOST-1750

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Recorded server dialog behavior, scope and acceptance criteria in `10-requirements.md`.
- [x] **STEP 2: High-Level Architecture Design**
  - Designed six typed input groups, test migration and iteration order in `20-architecture.md`.
- [x] **STEP 3: Failing Repro Test**
  - Added red test `tests/test_mcp_dialog_dependencies.py`, run with
    `make test PYTEST_ARGS="tests/test_mcp_dialog_dependencies.py -q"`.
  - Both cases fail on the limit of seven inputs: `McpServersDialog` has 18,
    `_McpServerEditor` has 16.
- [x] **STEP 4: Development**
  - [x] Moved 45 test constructions to flat-name builders and added behavior guards in
    `tests/test_mcp_dialog_wiring.py`, which passed on the old production code.
  - [x] Added six frozen input groups in `pypost/ui/mcp_dialog_inputs.py`.
  - [x] Reduced `_McpServerEditor` from 16 inputs to 7 and updated `_add` and `_edit`.
  - [x] Reduced `McpServersDialog` from 18 inputs to 6, updated the presenter and refreshed the
    metrics snapshot.
  - [x] Ran the gates. Fixed a teardown crash that the full run exposed in
    `tests/test_env_dialog.py` by disposing of its unparented dialogs.
- [x] **STEP 5: Code Cleanup**
  - Added value checks for the presenter's providers and callback checks for four server actions.
    Recorded the cleanup and checks in `40-code-cleanup.md`.
- [x] **STEP 6: Observability**
  - Checked the existing log events and secret safety in `50-observability.md`. No new log or metric
    was needed.
- [x] **STEP 7: Technical Debt Analysis**
  - Recorded test results and classified follow-ups in `60-tech-debt.md`. No blocker was found.
- [x] **STEP 8: Dev Docs**
  - Described the input groups in `doc/dev/predefined_collection_library.md` and the test builders
    and guards in `doc/dev/testing.md`.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1750/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1750/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1750/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1750/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1750/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
