# Roadmap: PYPOST-1441

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] `ai-tasks/PYPOST-1441/10-requirements.md` — requirements drafted
  - [x] Language determined: Python
  - [x] Baseline observation at `ab9f7ee4`: focused single-worker Make run passed 30/30;
    the reported crash was not reproduced during Step 1
  - [x] Review fixes: closing outcomes, minimum investigation effort, measurable performance
    tolerance
- [x] **STEP 2: High-Level Architecture Design**
  - [x] `ai-tasks/PYPOST-1441/20-architecture.md` — design and Step 3 failing-repro plan
  - [x] Minimum investigation effort (100 idle focused, 50 concurrent focused, 5 full suite runs) and performance baseline recorded at `ab9f7ee4` (0 crashes)
- [x] **STEP 3: Failing Repro Test**
  - [x] `tests/helpers/qt_root_audit_plugin.py` — pytest teardown audit plugin for surviving `Library*` top-level widgets
  - [x] `tests/test_pypost_1441_failing_repro.py` — 4 lifetime contract tests (3 red, 1 green guard)
- [x] **STEP 4: Development**
  - [x] `pypost/ui/dialogs/library_dialogs.py` — replaced `manifest_loaded` lambda with bound slot `LibraryManagerDialog._on_manifest_loaded`
  - [x] `tests/test_pypost_1441_failing_repro.py` — fixed test-side bound-method reference leak in `test_disposed_manager_dialog_releases_presenter` (patched `LibraryPresenter.teardown` on class)
  - [x] `tests/test_ui_library_manager.py` — added `qt_roots` fixture using `dispose_qt_root` (newest first) and registered all 5 dialog tests; all 14 tests, assertions, and timeouts unchanged
  - [x] Verification: 4/4 repro tests passed; 20/20 focused runs passed (`PYTHONFAULTHANDLER=1`, min 1.00s, median 1.02s, max 1.36s, first-5 median 1.05s vs 1.03s baseline); full suite passed both target files (`test_ui_library_manager.py` 2.47s, `test_pypost_1441_failing_repro.py` 5.44s; 488/504 passed, 7 skipped, 9 pre-existing unrelated failures, 322.87s vs 281.60s baseline); `make lint` and `make typecheck` passed
  - [x] Full-suite performance NFR verification (3 standalone `PYTHONFAULTHANDLER=1 td-log run test --task PYPOST-1441 -- make test` runs on idle machine): Run 1 `312.19s` (`test_ui_library_manager.py` 2.21s PASSED, `test_pypost_1441_failing_repro.py` 5.15s PASSED), Run 2 `299.28s` (`test_ui_library_manager.py` 2.15s PASSED, `test_pypost_1441_failing_repro.py` 5.33s PASSED), Run 3 `303.30s` (`test_ui_library_manager.py` 2.41s PASSED, `test_pypost_1441_failing_repro.py` 5.27s PASSED); median `303.30s` vs `281.60s` baseline (`+7.71%`, within `<= +10%` / `<= 309.76s` tolerance; all 3 runs 489/504 passed, 7 skipped, 8 pre-existing unrelated failures)
- [x] **STEP 5: Code Cleanup**
  - [x] `ai-tasks/PYPOST-1441/40-code-cleanup.md` — inspected `pypost/ui/dialogs/library_dialogs.py`, `tests/test_ui_library_manager.py`, `tests/helpers/qt_root_audit_plugin.py`, and `tests/test_pypost_1441_failing_repro.py` (0 edits needed; all lines <= 100 chars, no unused imports/variables, no leftover `.coverage.*` or `pytest-of-il/` files)
  - [x] Verification: `make lint` passed, `make typecheck` passed, `td-log run test --task PYPOST-1441 -- make test WORKERS=1 PYTEST_ARGS='tests/test_ui_library_manager.py tests/test_pypost_1441_failing_repro.py'` passed (2/2 files, 3.37s)
- [x] **STEP 6: Observability**
  - [x] `ai-tasks/PYPOST-1441/50-observability.md` — assessed `LibraryManagerDialog._on_manifest_loaded`, `tests/helpers/qt_root_audit_plugin.py` (`SURVIVING_QT_ROOTS` stderr diagnostics), and `PYTHONFAULTHANDLER=1` crash capture in `tests/test_pypost_1441_failing_repro.py`; confirmed existing observability is sufficient with no secrets or large `manifest` payloads logged (0 code edits needed)
  - [x] Cleanup check: confirmed no leftover `.coverage.*` or `pytest-of-il/` files
- [x] **STEP 7: Technical Debt Analysis**
  - [x] `ai-tasks/PYPOST-1441/60-tech-debt.md` — technical debt analysis recorded (0 `BLOCKER` items; 3 unticketed code/tooling `NON-BLOCKER` follow-ups + 1 unticketed pre-existing failing test + 6 already-ticketed pre-existing failing-test groups)
- [x] **STEP 8: Dev Docs**
  - [x] `doc/dev/gui_testing.md` — documented the Qt bound-slot dialog lifetime rule (`LibraryManagerDialog._on_manifest_loaded`, `qt_roots` + `dispose_qt_root`, and `tests/helpers/qt_root_audit_plugin.py`) and the `PYTHONFAULTHANDLER=1` crash capture procedure for pytest 8.4.2 post-`pytest_unconfigure` `gc.collect()` sweeps
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1441/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1441/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1441/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1441/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1441/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
