# Roadmap: PYPOST-1480

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - `ai-tasks/PYPOST-1480/00-roadmap.md` — task roadmap initialized with Python implementation language
  - `ai-tasks/PYPOST-1480/10-requirements.md` — business goals, user stories, DoD, functional/non-functional requirements, scope, entities, and Q&A
- [x] **STEP 2: High-Level Architecture Design**
  - [x] `ai-tasks/PYPOST-1480/20-architecture.md` — research on `dispose_qt_root` vs. incomplete disposal, implementation plan (`N/A — no behavioral change` for Step 3), module diagram, interfaces, patterns, and Q&A
- [x] **STEP 3: Failing Repro Test**
  - [x] `N/A — no behavioral change` (test-only addition asserting current Qt runtime behavior)
- [x] **STEP 4: Development**
  - [x] Added `_incomplete_dispose_without_deferred_delete_drain` helper and `test_incomplete_env_dispose_without_deferred_delete_drain_leaves_live_widget` negative-control test (with `try/finally` `dispose_qt_root` cleanup and module `pytestmark = pytest.mark.timeout(60)`) in `tests/test_environment_export_ui_teardown_repro.py`
- [x] **STEP 5: Code Cleanup**
  - `ai-tasks/PYPOST-1480/40-code-cleanup.md` — static analysis, formatting/cleanup inspection of `tests/test_environment_export_ui_teardown_repro.py`, and verification results
- [x] **STEP 6: Observability**
  - `ai-tasks/PYPOST-1480/50-observability.md` — observability assessment for test-only negative-control addition in `tests/test_environment_export_ui_teardown_repro.py`
- [x] **STEP 7: Technical Debt Analysis**
  - `ai-tasks/PYPOST-1480/60-tech-debt.md` — technical debt analysis (0 blockers, 0 new follow-ups)
- [x] **STEP 8: Dev Docs**
  - `doc/dev/export_ui_qt_dispose.md` — documented `test_incomplete_env_dispose_without_deferred_delete_drain_leaves_live_widget` and `_incomplete_dispose_without_deferred_delete_drain` in the env export teardown repro contract (`PYPOST-1480`)
  - `doc/dev/gui_testing.md` — noted the `PYPOST-1480` negative control in `tests/test_environment_export_ui_teardown_repro.py` alongside the `dispose_qt_root` reference
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1480/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1480/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1480/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1480/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1480/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
