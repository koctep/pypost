# Roadmap: PYPOST-1442

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] `ai-tasks/PYPOST-1442/00-roadmap.md` created from template; implementation language set to Python
  - [x] `ai-tasks/PYPOST-1442/10-requirements.md` created (business requirements, Outcomes A/B/C/D, minimum investigation effort bar, NFRs)
  - [x] Baseline observation at `d65b2f05`: 20/20 focused runs (`PYTHONFAULTHANDLER=1 td-log run test --task PYPOST-1442 -- make test WORKERS=1 PYTEST_ARGS='tests/test_delete_open_tabs_integration.py'`) passed; not reproduced
- [x] **STEP 2: High-Level Architecture Design**
  - [x] `ai-tasks/PYPOST-1442/20-architecture.md` created (Outcome **B — Shown weakness**: 4 Qt lifetime/teardown defects identified across `TabsPresenter`, `close_tabs_for_request_ids`, `ResponseMaskController`, and `tests/test_delete_open_tabs_integration.py`)
  - [x] Minimum investigation effort at `d65b2f05`: 100/100 idle focused runs passed, 50/50 concurrent focused runs passed, 5/5 full suite runs passed `tests/test_delete_open_tabs_integration.py` (0 crashes/signals)
  - [x] Performance baseline at `d65b2f05`: 5-run idle focused median = 1.03s; 3-run standalone full suite median = 285.28s (4-run median = 288.00s)
- [x] **STEP 3: Failing Repro Test**
  - [x] `tests/test_pypost_1442_failing_repro.py` created (4 red lifetime/teardown repro tests + 1 green signal-routing guard)
  - [x] `tests/helpers/qt_root_audit_plugin.py` extended with `QT_ROOT_AUDIT_PREFIXES` (default `Library`) for `QTabWidget,QWidget` root auditing
  - [x] Confirmed 4 failed (intended defects) and 1 passed via `td-log run test --task PYPOST-1442 -- make test WORKERS=1 PYTEST_ARGS='tests/test_pypost_1442_failing_repro.py'`
- [x] **STEP 4: Development**
  - [x] `pypost/ui/presenters/tabs_presenter.py`: replaced self-capturing lambdas (`_header.new_tab_requested`, `_wire_tab_signals` for `send_requested`, `save_requested`, `save_as_requested`) with bound slots and `RequestTab` relay signals
  - [x] `pypost/ui/presenters/tabs_presenter_request_close.py`: detached (`setParent(None)`) and scheduled deletion (`deleteLater()`) on removed `RequestTab` widgets in `close_tabs_for_request_ids`
  - [x] `pypost/ui/widgets/response_mask_controller.py`: guarded `eventFilter`, `clear`, `clear_spans`, and `update_visual_formats` with `shiboken6.isValid(...)` before accessing `code_view` / `viewport()`
  - [x] `tests/test_delete_open_tabs_integration.py`: added `setUp`/`tearDown` calling `teardown()` and `dispose_qt_root(..., qapp)` on `CollectionsPresenter._panel` and `TabsPresenter.widget` while `qapp` is alive (4 tests, assertions, and 120s timeout unchanged)
  - [x] Verified: `tests/test_pypost_1442_failing_repro.py` 5/5 passed; 20/20 focused runs of `tests/test_delete_open_tabs_integration.py` passed (wall-clock min 2.01s, median 2.09s, max 2.26s; 5-run reported median 1.03s vs 1.03s baseline); 3/3 standalone full-suite runs passed both files with `exit_code=0` (reported durations `[287.11s, 297.32s, 292.85s]`, median 292.85s vs 285.28s baseline, +2.65%); `make lint` and `make typecheck` passed
- [x] **STEP 5: Code Cleanup**
  - [x] Inspected all 6 modified/added files for formatting, line lengths (0 lines >100 chars), unused imports/variables, type annotations, docstrings, comments, and `lsr-python` compliance (no code edits needed)
  - [x] `ai-tasks/PYPOST-1442/40-code-cleanup.md` created
  - [x] Verified: `make lint` passed, `make typecheck` passed, `td-log run test --task PYPOST-1442 -- make test WORKERS=1 PYTEST_ARGS='tests/test_delete_open_tabs_integration.py tests/test_pypost_1442_failing_repro.py tests/test_pypost_1441_failing_repro.py'` passed (3/3 files, 5.97s); no leftover `.coverage.*` or `pytest-of-il/` files
- [x] **STEP 6: Observability**
  - [x] Assessed observability for `TabsPresenter` bound slots, `close_tabs_for_request_ids` `deleteLater()`, `ResponseMaskController` `shiboken6.isValid` guards, `qt_root_audit_plugin.py` (`QT_ROOT_AUDIT_PREFIXES` / `SURVIVING_QT_ROOTS`), and `PYTHONFAULTHANDLER=1` crash capture; confirmed existing logging + audit/crash hooks are sufficient with no secrets or large payloads logged (no production code edits needed)
  - [x] `ai-tasks/PYPOST-1442/50-observability.md` created
- [x] **STEP 7: Technical Debt Analysis**
  - [x] Analyzed all 6 modified/added files (`pypost/ui/presenters/tabs_presenter.py`, `pypost/ui/presenters/tabs_presenter_request_close.py`, `pypost/ui/widgets/response_mask_controller.py`, `tests/test_delete_open_tabs_integration.py`, `tests/test_pypost_1442_failing_repro.py`, `tests/helpers/qt_root_audit_plugin.py`) and NFR runtime baselines: **0 `BLOCKER` items**, all items `NON-BLOCKER`
  - [x] `ai-tasks/PYPOST-1442/60-tech-debt.md` created (3 unticketed code/test follow-ups, `PYPOST-1586` runner `PYTHONFAULTHANDLER=1` follow-up, and 7 pre-existing baseline failure Jira references)
- [x] **STEP 8: Dev Docs**
  - [x] Updated `doc/dev/gui_testing.md` with PYPOST-1442 Qt lifetime rules (`TabsPresenter` bound slots / `RequestTab` relay signals, `close_tabs_for_request_ids` `setParent(None)` + `deleteLater()`, `ResponseMaskController` `shiboken6.isValid(...)` guards, and `QT_ROOT_AUDIT_PREFIXES` in `tests/helpers/qt_root_audit_plugin.py`)
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1442/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1442/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1442/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1442/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1442/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
