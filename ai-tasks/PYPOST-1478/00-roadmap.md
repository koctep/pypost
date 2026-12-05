# Roadmap: PYPOST-1478

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] `ai-tasks/PYPOST-1478/10-requirements.md` created with business goals, user stories, DoD, scope, NFRs, and Q&A
- [x] **STEP 2: High-Level Architecture Design**
  - [x] `ai-tasks/PYPOST-1478/20-architecture.md` created with research, failing-repro plan, module diagram, interfaces, and Q&A
- [x] **STEP 3: Failing Repro Test**
  - [x] `tests/test_qt_activation_helper.py::test_activated_window_exit_destroys_window_and_children` — red repro verifying `ActivatedWindow.__exit__` destroys `window` and child `line_edit` (`shiboken6.isValid(...)` is `False`, `destroyed` signal emitted)
- [x] **STEP 4: Development**
  - [x] Updated `tests/helpers/qt_activation.py` (`ActivatedWindow.__exit__`) to delegate teardown to `dispose_qt_root(self.window, app)` when `isinstance(app, QApplication)` (with `shiboken6.isValid` fallback)
  - [x] Added `test_activated_window_exit_is_idempotent_when_already_disposed` in `tests/test_qt_activation_helper.py` and verified Step 3 repro + hotkey tests pass
- [x] **STEP 5: Code Cleanup**
  - [x] Inspected `tests/helpers/qt_activation.py` and `tests/test_qt_activation_helper.py` for `lsr-python` compliance, formatting, line lengths, unused imports/variables, type annotations, docstrings, and timeout markers (no edits required)
  - [x] Verified `make lint`, `make typecheck`, and targeted `make test` (`tests/test_qt_activation_helper.py`, `tests/test_hotkeys.py`, `tests/test_main_window_hotkeys.py`) all pass
  - [x] Created `ai-tasks/PYPOST-1478/40-code-cleanup.md`
- [x] **STEP 6: Observability**
  - [x] Assessed observability for `ActivatedWindow.__exit__` (`tests/helpers/qt_activation.py`) delegating to `dispose_qt_root` (`tests/helpers/qt_widget_dispose.py`) — N/A for production logging/metrics (test-only helper; teardown errors propagate directly and are asserted via `shiboken6.isValid` and `destroyed` signal)
  - [x] Created `ai-tasks/PYPOST-1478/50-observability.md` (no production or test code edits needed)
- [x] **STEP 7: Technical Debt Analysis**
  - [x] Analyzed `tests/helpers/qt_activation.py` (`ActivatedWindow.__exit__`) and `tests/test_qt_activation_helper.py` against `ai-tasks/PYPOST-1478/10-requirements.md`, `ai-tasks/PYPOST-1478/20-architecture.md`, and `do-testing` timeout rules (0 `BLOCKER`s, 0 follow-up tasks)
  - [x] Created `ai-tasks/PYPOST-1478/60-tech-debt.md`
- [x] **STEP 8: Dev Docs**
  - [x] Updated `doc/dev/gui_testing.md` to document that `ActivatedWindow.__exit__` (`tests/helpers/qt_activation.py`) delegates teardown to `dispose_qt_root` for synchronous `DeferredDelete` draining (PYPOST-1478)
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1478/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1478/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1478/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1478/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1478/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
