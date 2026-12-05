# PYPOST-1441: Stabilize library manager UI tests that crash after all tests pass

## Research

All observations were made on `ab9f7ee4`, with no product or test source changes.

### Environment

| Item | Value |
| --- | --- |
| OS | Linux 6.8.0-117-generic |
| CPU / memory | 6 CPUs, 5.8 GiB RAM, no swap |
| Python | 3.13.5 (`.venv`) |
| PySide6 / shiboken6 | 6.11.1 / 6.11.1 |
| pytest | 8.4.2 |
| pytest-timeout / pytest-cov / coverage | 2.4.0 / 6.3.0 / 7.16.2 |
| Qt platform | `offscreen` |

### Minimum investigation effort

Every run went through Make, wrapped in `td-log run test` and `timeout`, with
`PYTHONFAULTHANDLER=1` (the parallel runner passes the environment on to its workers).

| Condition | Command | Runs | Outcome for `tests/test_ui_library_manager.py` | Crashes / Signals |
| --- | --- | --- | --- | --- |
| Idle machine, single worker | `make test WORKERS=1 PYTEST_ARGS='tests/test_ui_library_manager.py'` | 100 | 100/100 passed (exit 0; wall-clock min 0.99s, median 1.01s, max 1.30s) | None (0) |
| Concurrent with full suite, single worker | `make test WORKERS=1 PYTEST_ARGS='tests/test_ui_library_manager.py'` | 50 | 50/50 passed (exit 0; wall-clock min 1.10s, median 2.71s, max 11.84s) | None (0) |
| Full suite, parallel workers (8 workers) | `make test` | 5 (1 concurrent + 4 standalone) | 5/5 passed (`exit_code=0`, 2.27s–2.50s per run); 487–488/503 files passed, 8–9 unrelated `exit_code=1` failures, 7 skipped | None (0) |

No crash or abnormal signal exit was observed across all 150 focused runs and 5 full suite runs; Outcome B (shown weakness) remains unchanged.

### How the worker ends (corrects the working hypothesis)

- `scripts/run_parallel_tests.py` runs each file as `pytest.main(...)`, flushes, then calls
  `os._exit(code)` (present since PYPOST-1149). Interpreter finalization and `atexit` hooks
  therefore never run in a Make worker. The shiboken `atexit` noise reported for a direct
  `python -m pytest` run belongs to a different exit path.
- A signal exit after the last PASSED line must come from the window between that line and the
  return of `pytest.main`: last fixture teardown, session finish, unconfigure, and pytest's
  cleanup stack, or from native state running during that window.
- pytest 8.4.2 runs `gc.collect()` five times in the `unraisableexception` cleanup, after
  `pytest_unconfigure` has disabled `faulthandler`. A scratch plugin confirmed
  `faulthandler.is_enabled()` is false during that collection. A crash there prints no Python
  traceback unless `PYTHONFAULTHANDLER=1` is set, which makes pytest re-enable it.
- The signal pair -11 (`SIGSEGV`) / -7 (`SIGBUS`) is not explained. `SIGBUS` is also typical of
  a mapped file being changed under a running process, so an environment cause (for example a
  virtual environment being rewritten during the original sighting) is possible and unproven.

### Observed Qt lifetime behavior in a run of this file

Collected with scratch pytest plugins outside the repository.

| # | Observation | Result |
| --- | --- | --- |
| 1 | `LibraryManagerDialog` after the integration test | Alive, presenter not torn down |
| 2 | Unreferenced dialog and presenter after 3 `gc.collect()` | Both alive, C++ valid |
| 3 | Same after `dispose_qt_root` | C++ destroyed, wrapper and presenter alive |
| 4 | Self-capturing `manifest_loaded` lambda replaced by a bound slot | Both released |
| 5 | Open, reject, three times under a parent widget | 3 dialogs retained as children |
| 6 | `LibraryCommitPushDialog` after its test | Alive; destroyed later by cyclic GC |

- **Shown weakness (rows 1-4)**: `LibraryManagerDialog.__init__` connects
  `presenter.manifest_loaded` to `lambda m: self.collections_panel.update_manifest(m)`. The
  presenter is owned by the dialog, and the connection holds the closure, which holds the
  dialog. The reference held by the Qt connection is invisible to Python's garbage collector, so
  the dialog and presenter can never be released. All other dialog connections are bound
  methods; row 4 shows this one connection is what pins the objects.
- **Test-side gap (rows 1 and 6)**: the file never disposes its dialogs, unlike the suites
  hardened by PYPOST-1315, PYPOST-1357 and PYPOST-1358 with `dispose_qt_root`. The manager
  dialog is never closed or torn down, and the commit dialog (held by the cyclic
  `QMessageBox.warning` mock call record) is destroyed at an arbitrary later collection.
- **Not linked to the crash**: no run crashed, so no evidence connects any row to exit -11/-7.
  A leaked object that is never destroyed is in itself an unlikely source of a segfault.

### External reference

Public reports describe the same pattern (a `connect` lambda capturing `self` keeps a widget
alive) and recommend bound methods; behavior varies between PySide releases, so row 4 was
checked on 6.11.1. See [PYSIDE-2299](https://bugreports.qt.io/browse/PYSIDE-2299) and a
[PyQt mailing list thread](https://riverbankcomputing.com/pipermail/pyqt/2022-March/044534.html).

## Implementation Plan

Expected outcome: **B (shown weakness)**. Fix the weakness, and do not claim the crash is
proven fixed. If a crash with a diagnostic appears at any later point, re-evaluate: outcome A
if evidence links it to a cause, otherwise B stays with the diagnostic recorded.

1. Step 3: add the red tests described below.
2. Step 4, product: in `pypost/ui/dialogs/library_dialogs.py`, replace the `manifest_loaded`
   lambda with a bound method `LibraryManagerDialog._on_manifest_loaded`.
3. Step 4, tests: in `tests/test_ui_library_manager.py`, register every dialog the file creates
   and dispose it in fixture teardown with the existing `dispose_qt_root`, while `qapp` is
   alive. Test count (14), assertions and time limits stay unchanged.
4. Step 4, verification:
   - at least 20 focused runs on the final state with `PYTHONFAULTHANDLER=1`;
   - one full suite run in which this file exits normally;
   - performance against the baseline below.
5. Step 8: document the dialog lifetime rule and the `PYTHONFAULTHANDLER=1` capture procedure.

Performance baseline at `ab9f7ee4`: median of 5 idle focused runs = **1.03s** (`[1.03, 1.03, 1.01, 1.02, 1.05]`; 100-run idle median 1.01s); median of 3 standalone full suite runs = **281.60s** (`[281.60, 280.62, 283.28]`; 4-run standalone median 282.44s).

**Mandatory — Failing Repro (next Step 3):**

The crash itself is not reproducible, so the red tests target the shown weakness and are
deterministic, offline and Git-free. New file: `tests/test_pypost_1441_failing_repro.py`
(a separate file keeps the original file at 14 tests). The dialog is built over
`LibraryPresenter(service=MagicMock(spec=GitLibraryService))` with `service.base_dir` set to
`tmp_path`.

| Test | Asserts (desired behavior) | Now |
| --- | --- | --- |
| `test_unreferenced_manager_dialog_is_released` | After `del` and `gc.collect()`, weakrefs to dialog and presenter are dead | Red |
| `test_disposed_manager_dialog_releases_presenter` | After `dispose_qt_root`, presenter is torn down and both weakrefs die | Red |
| `test_manifest_loaded_updates_collections_panel` | Emitting `manifest_loaded` still fills the collections panel | Green guard |
| `test_library_manager_ui_file_leaves_no_dialog_roots` | No `Library*` top-level widget survives any test's teardown | Red |

The last test runs `tests/test_ui_library_manager.py` in a child pytest (`sys.executable`,
`offscreen`, 60 s subprocess timeout, `pytest.mark.timeout(90)`), following the PYPOST-1357
subprocess pattern. A small plugin, `tests/helpers/qt_root_audit_plugin.py`, wraps
`pytest_runtest_teardown`, and after fixture teardown records surviving `Library*` top-level
widgets; any record fails the child session and names the test and widget class. The test must
also fail if the child dies by signal or does not report 14 passes, so a crash stays a failure.

Sequencing: research (this document) → red tests → product slot (turns rows 1 and 2 green) →
test disposal (turns row 4 green) → repeated verification.

## Architecture

### Module diagram

```mermaid
flowchart LR
    Runner[scripts/run_parallel_tests.py] -->|pytest.main, os._exit| Tests
    Tests[tests/test_ui_library_manager.py] -->|dispose in teardown| Helper
    Helper[tests/helpers/qt_widget_dispose.py]
    Tests -->|constructs| Dialog[LibraryManagerDialog]
    Helper -->|close, deferred delete| Dialog
    Dialog -->|owns| Presenter[LibraryPresenter]
    Presenter -.->|manifest_loaded to bound slot| Dialog
    Repro[tests/test_pypost_1441_failing_repro.py] -->|child pytest| Tests
    Repro -->|loads| Audit[tests/helpers/qt_root_audit_plugin.py]
```

### Modules and responsibilities

| Module | Responsibility | Change |
| --- | --- | --- |
| `pypost/ui/dialogs/library_dialogs.py` | Library dialogs and signal wiring | Bound slot |
| `pypost/ui/presenters/library_presenter.py` | Operations, workers, `teardown` | None |
| `tests/test_ui_library_manager.py` | The 14 library manager checks | Dispose dialogs |
| `tests/helpers/qt_widget_dispose.py` | Destroy a Qt root while `qapp` lives | None, reused |
| `tests/helpers/qt_root_audit_plugin.py` | Report dialog roots surviving a test | New (Step 3) |
| `tests/test_pypost_1441_failing_repro.py` | Lifetime contract tests | New (Step 3) |
| `scripts/run_parallel_tests.py` | Worker execution and honest verdict | None |

### Interfaces

```python
class LibraryManagerDialog(QDialog):
    def _on_manifest_loaded(self, manifest: object) -> None:
        """Show the manifest's collections; bound slot, so it does not pin the dialog."""
```

```python
# tests/test_ui_library_manager.py
@pytest.fixture
def qt_roots(qapp: QApplication) -> Iterator[list[QWidget]]:
    """Collect dialogs created by a test and dispose them (newest first) on teardown."""
```

Dispose order per dialog is the existing `dispose_qt_root` contract: `close()` (for the manager
dialog this runs `closeEvent`, then `presenter.teardown()`), `processEvents`, `deleteLater`,
`DeferredDelete` drain.

### Patterns and justification

- **Qt-managed bound slot instead of a self-capturing closure**: matches every other connection
  in the dialog and lets normal reference counting and collection work.
- **Explicit fixture-owned disposal**: reuses the repository's established teardown helper, so
  destruction happens at a known point instead of during a late cyclic collection.
- **Unchanged runner verdict**: no retries, skips or tolerated exit codes. Crash capture uses the
  `PYTHONFAULTHANDLER` environment variable, so no tooling change is needed.

### Deliberately not changed (candidates for Step 7)

- `open_library_manager` in `pypost/ui/main_window_lifecycle.py` never deletes the dialog after
  `exec()`, so each opening stays a child of `MainWindow` until the window is destroyed (row 5).
  It is parent ownership in the product, is not exercised by this file, and is not shown to
  crash.
- `LibraryPresenter.teardown` clears `_workers` even when a worker outlived the join timeout,
  which drops the reference to a possibly running `QThread`. Seen by code reading only; this
  file starts no workers.
- pytest's late `gc.collect()` runs without `faulthandler` unless the variable is set.

## Q&A

- **Q: Does the fix remove the crash?** A: Unknown. The cause is unproven; the change removes a
  shown lifetime weakness and nondeterministic destruction in this file.
- **Q: Why not delete the integration test's dialog only?** A: Disposal alone leaves the wrapper
  and presenter pinned (row 3); the product connection must change too.
- **Q: Why not call `gc.collect()` in the tests?** A: It cannot see the Qt-held reference and
  would only move destruction of the other garbage.
- **Q: Does this apply to PYPOST-1442?** A: No shared cause was found. The capture notes
  (`os._exit`, late collection, `PYTHONFAULTHANDLER=1`) are useful there.

Links: [PYPOST-1441](https://pypost.atlassian.net/browse/PYPOST-1441),
`ai-tasks/PYPOST-1441/10-requirements.md`, `ai-tasks/PYPOST-1419/60-tech-debt.md` (item 6).
