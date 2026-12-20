# Roadmap: PYPOST-1759

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Defined the 24-message compatibility contract and test sequencing.
- [x] **STEP 2: High-Level Architecture Design**
  - Mapped message ownership and pre-change verification in `20-architecture.md`.
- [x] **STEP 3: Failing Repro Test**
  - Before production edits at `843f4b99`, `make test PYTEST_ARGS=tests/test_library_dialog_messages.py`
    passed all 24 sites, both replies for each confirmation and extra branch/silence checks.
  - `make test PYTEST_ARGS=tests/test_library_dialog_ownership.py` failed as intended on
    31 direct reference lines (one import, 24 calls and six button references).
- [x] **STEP 4: Development**
  - [x] Added shared notices, operation text templates and confirmation helpers.
  - [x] Delegated the 24 sites and removed the local message box import. Both
    unchanged Step 3 files and `tests/test_ui_library_manager.py` passed.
  - [x] Preserved all four broad catches, existing logging and action dispatch.
  - Full `make test` passed 528 files, skipped seven and failed 12. Thirteen tests
    failed at `843f4b99` too. Three intermittent port collisions passed at base
    and twice on unchanged code. See `40-code-cleanup.md`.
- [x] **STEP 5: Code Cleanup**
  - Checked lint, formatting, timeouts, conflict markers and static gates.
- [x] **STEP 6: Observability**
  - Confirmed logging and metrics stay with existing operation owners.
- [x] **STEP 7: Technical Debt Analysis**
  - Recorded message coverage and linked 16 failing test cases to Jira.
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/maintainability_audit.md` with 65 calls across three modules
    and documented helper usage and troubleshooting in `doc/dev/library_manager_ui.md`.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1759/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1759/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1759/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1759/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1759/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.

## Jira constraints at base `843f4b99`

- Before any production edits, characterize all 24 sites in
  `pypost/ui/dialogs/library_dialogs.py` and demonstrate they pass at base.
  Run a separate failing AST guard for the current `QMessageBox` import and calls.
  The same characterization tests must pass unchanged after migration.
- Three validation warnings are in the commit/push and clone dialogs. The manager
  has ten completion cases, five operation failures, one copied path, three
  unavailable actions and two confirmations. Cover all variants, including
  `_open_commit_push_dialog` and both deletion restrictions.
- Move presentation to `pypost/ui/collection_item_dialogs.py`. Remove every
  `QMessageBox` import and call from the library dialogs. Preserve all four broad
  handlers and their logs for PYPOST-1654. Add no broad catch and retain
  PYPOST-1623 changes if present.
- Update counts in `doc/dev/maintainability_audit.md`. Run `make lint`,
  `make typecheck`, `make check-complexity`, `make check-baseline-metrics`
  and `make test`. Use explicit timeouts, bounded waits and asserted or
  allowlisted ERROR events.
