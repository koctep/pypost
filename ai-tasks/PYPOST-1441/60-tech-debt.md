# PYPOST-1441: Technical Debt Analysis

**Overall Blocker Status**: **0 `BLOCKER` items** (all acceptance criteria in
`ai-tasks/PYPOST-1441/10-requirements.md` are met, and all tests in
`tests/test_ui_library_manager.py` and `tests/test_pypost_1441_failing_repro.py` declare explicit
`pytest.mark.timeout(...)` markers). All items below are `NON-BLOCKER`.

## Shortcuts Taken

1. **`NON-BLOCKER` — `open_library_manager` retains child dialogs on `MainWindow` until window destruction**
   - Location: `pypost/ui/main_window_lifecycle.py` (`open_library_manager`, lines 192–196).
   - Detail: `LibraryManagerDialog(parent=window, metrics=window.metrics).exec()` does not call
     `deleteLater()` or set `Qt.WidgetAttribute.WA_DeleteOnClose` after `exec()` returns, so each
     opening remains a child of `MainWindow` until `MainWindow` is destroyed (recorded in
     `ai-tasks/PYPOST-1441/20-architecture.md`, row 5).
   - Why acceptable for PYPOST-1441: Parent ownership cleans up children on `MainWindow` teardown,
     this path is not exercised by `tests/test_ui_library_manager.py`, and it is not shown to
     crash.

2. **`NON-BLOCKER` — Subprocess-based root audit plugin scoped to `Library*` widgets**
   - Location: `tests/helpers/qt_root_audit_plugin.py` (line 45) and
     `tests/test_pypost_1441_failing_repro.py` (`test_library_manager_ui_file_leaves_no_dialog_roots`).
   - Detail: The teardown audit plugin filters `QApplication.topLevelWidgets()` by
     `type(widget).__name__.startswith("Library")` and runs `tests/test_ui_library_manager.py` in
     a child `pytest` subprocess rather than enabling a repo-wide root audit across all UI suites.
   - Why acceptable for PYPOST-1441: Keeps the original 14 tests in
     `tests/test_ui_library_manager.py` untouched and isolates the audit to the in-scope suite.

3. **`NON-BLOCKER` — `PYTHONFAULTHANDLER=1` not enabled by default in test runner**
   - Location: `scripts/run_parallel_tests.py` / `Makefile` (unchanged by PYPOST-1441).
   - Detail: `pytest` 8.4.2 disables `faulthandler` in `pytest_unconfigure` before running
     `gc.collect()` five times in `unraisableexception` cleanup, unless `PYTHONFAULTHANDLER=1` is
     set in the environment. PYPOST-1441 sets `PYTHONFAULTHANDLER=1` in the repro subprocess test
     and documents it for maintainers rather than altering the runner.

## Code Quality Issues

1. **`NON-BLOCKER` — `# type: ignore[arg-type]` on `LibraryManagerDialog._on_manifest_loaded` and test monkeypatch**
   - Location: `pypost/ui/dialogs/library_dialogs.py` (line 453) and
     `tests/test_pypost_1441_failing_repro.py` (line 107).
   - Detail: `_on_manifest_loaded(self, manifest: object)` forwards to
     `self.collections_panel.update_manifest(manifest)  # type: ignore[arg-type]`, matching the
     existing `# type: ignore[arg-type]` pattern on `_on_entry_updated` (line 441) and
     `_on_status_updated` (line 449). In `test_disposed_manager_dialog_releases_presenter`,
     `orig_teardown(self_presenter, *args, **kwargs)` also uses `# type: ignore[arg-type]`.
   - Impact: Covered by the existing `mypy` baseline; no runtime risk.

2. **`NON-BLOCKER` — `LibraryPresenter.teardown` clears `_workers` unconditionally after join timeout**
   - Location: `pypost/ui/presenters/library_presenter.py` (`teardown`, lines 990–994).
   - Detail: `self.cancel_all_operations(timeout_ms=timeout_ms)` returns `all_joined`, which
     `teardown` ignores before calling `self._workers.clear()`. If a worker `QThread` outlives
     `timeout_ms`, clearing `_workers` drops the Python reference to a potentially still-running
     thread.
   - Why acceptable for PYPOST-1441: Observed by code reading only; `tests/test_ui_library_manager.py`
     starts no workers, and worker join-timeout handling is outside PYPOST-1441's scope.

## Missing Tests

1. **`NON-BLOCKER` — No test for `open_library_manager` repeated open/close child accumulation**
   - Location: `pypost/ui/main_window_lifecycle.py` (`open_library_manager`).
   - Detail: No test currently verifies that repeatedly opening and closing `LibraryManagerDialog`
     via `open_library_manager(window)` releases or deletes dialog instances before `MainWindow`
     destruction.

2. **`NON-BLOCKER` — No test for `LibraryPresenter.teardown` when a worker outlives `timeout_ms`**
   - Location: `pypost/ui/presenters/library_presenter.py` (`teardown`).
   - Detail: No test exercises `LibraryPresenter.teardown(timeout_ms=...)` when
     `cancel_all_operations` returns `False` (unjoined worker thread).

## Performance Concerns

- **`NON-BLOCKER` — Full-suite runtime impact within NFR tolerance**
  - Focused runs (`tests/test_ui_library_manager.py`): Step 4 median `1.05s` (first 5) / `1.02s`
    (20 runs) vs `1.03s` baseline (`+0.02s`, within `<= +1.0s` NFR).
  - Full-suite runs (`make test`): Step 4 standalone median `303.30s` (`[312.19s, 299.28s, 303.30s]`)
    vs `281.60s` baseline (`+7.71%`, within `<= +10%` / `<= 309.76s` NFR). The added overhead comes
    from `test_library_manager_ui_file_leaves_no_dialog_roots` spawning a child `pytest` process
    (`~2.3s`–`5.3s` for `tests/test_pypost_1441_failing_repro.py`). No production performance
    regression.

## Follow-up Tasks

### Code & Tooling Follow-ups (Unticketed)

1. **`NON-BLOCKER` — Priority: Low — Dispose `LibraryManagerDialog` after `exec()` in `open_library_manager`**
   - Jira: [PYPOST-1584](https://pypost.atlassian.net/browse/PYPOST-1584)
   - Summary: In `pypost/ui/main_window_lifecycle.py` (`open_library_manager`), ensure
     `LibraryManagerDialog` is scheduled for deletion (`deleteLater()` in `try/finally` or
     `WA_DeleteOnClose`) after `exec()` returns so repeated openings do not accumulate as children
     of `MainWindow`, and add a focused lifetime test.

2. **`NON-BLOCKER` — Priority: Medium — Guard `_workers.clear()` on unjoined threads in `LibraryPresenter.teardown`**
   - Jira: [PYPOST-1585](https://pypost.atlassian.net/browse/PYPOST-1585)
   - Summary: In `pypost/ui/presenters/library_presenter.py` (`teardown`), handle the case where
     `cancel_all_operations(timeout_ms=timeout_ms)` returns `False` instead of unconditionally
     clearing `_workers` while a `QThread` may still be running, and add a unit test for
     timed-out worker teardown.

3. **`NON-BLOCKER` — Priority: Low — Default `PYTHONFAULTHANDLER=1` in parallel test runner**
   - Jira: [PYPOST-1586](https://pypost.atlassian.net/browse/PYPOST-1586)
   - Summary: Consider setting `PYTHONFAULTHANDLER=1` by default in `scripts/run_parallel_tests.py`
     (or `Makefile`) so native crashes during pytest 8.4.2's post-`pytest_unconfigure`
     `gc.collect()` sweeps always emit Python tracebacks without manual environment setup.

### Pre-existing Test Failures Observed During Full-Suite Runs

All failures below were present at the `ab9f7ee4` baseline and are unrelated to PYPOST-1441:

- **`NON-BLOCKER — pre-existing`** (already ticketed: [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)):
  - `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples`
  - `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory`
- **`NON-BLOCKER — pre-existing`** (already ticketed: [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)):
  - `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates`
- **`NON-BLOCKER — pre-existing`** (already ticketed: [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)):
  - `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart`
- **`NON-BLOCKER — pre-existing`** (already ticketed: [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554)):
  - `tests/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics`
  - `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery`
- **`NON-BLOCKER — pre-existing`** (already ticketed: [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)):
  - `tests/test_hidden_fields_syntax_validation_repro.py` (2 tests)
- **`NON-BLOCKER — pre-existing`** (already ticketed: [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)):
  - `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift`
- **`NON-BLOCKER — pre-existing` — Priority: Medium — Failing test in `test_mcp_process_stress_10x.py`** (tracked: [PYPOST-1587](https://pypost.atlassian.net/browse/PYPOST-1587))
  - Node id: `tests/test_mcp_process_stress_10x.py::test_mcp_process_windows_stop_escalation_simulate_terminate_to_kill`
  - Summary: Pre-existing intermittent/stress failure observed in full-suite baseline runs
    (9th failure in runs where `test_mcp_process_stress_10x.py` failed alongside the 8 ticketed
    failures above); unrelated to PYPOST-1441.
