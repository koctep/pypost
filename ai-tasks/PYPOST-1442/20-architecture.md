# PYPOST-1442: Stabilize delete open tabs integration tests that crash after all tests pass

## Research

All observations were made on `d65b2f05`, with no product or test source changes.

### Environment

| Item | Value |
| --- | --- |
| OS | Linux 6.8.0-117-generic (aarch64, glibc 2.41) |
| CPU / memory | 6 CPUs, ~5.8 GiB RAM |
| Python | 3.13.5 (`.venv`) |
| PySide6 / shiboken6 | 6.11.1 / 6.11.1 |
| pytest | 8.4.2 |
| pytest-timeout / pytest-cov / coverage | 2.4.0 / 6.3.0 / 7.16.2 |
| Qt platform | `offscreen` |

### Minimum investigation effort

Every run went through Make, wrapped in `td-log run test --task PYPOST-1442`, with
`PYTHONFAULTHANDLER=1` (passed on to workers by `scripts/run_parallel_tests.py`).

| Condition | Command | Runs | Outcome for `tests/test_delete_open_tabs_integration.py` | Crashes / Signals |
| --- | --- | --- | --- | --- |
| Idle machine, single worker | `make test WORKERS=1 PYTEST_ARGS='tests/test_delete_open_tabs_integration.py'` | 100 | 100/100 passed (exit 0; wall-clock min 1.99s, median 2.03s, max 2.55s) | None (0) |
| Concurrent with full suite, single worker | `make test WORKERS=1 PYTEST_ARGS='tests/test_delete_open_tabs_integration.py'` | 50 | 50/50 passed (exit 0; reported duration min 1.11s, median 2.76s, max 18.03s; wall-clock min 2.18s, median 5.57s, max 29.87s) | None (0) |
| Full suite, parallel workers (8 workers) | `make test` | 5 (1 concurrent + 4 standalone) | 5/5 passed (`exit_code=0`, 2.32s–2.77s per run); 487–489/504 files passed, 8–10 unrelated `exit_code=1` failures, 7 skipped | None (0) |

No crash or abnormal signal exit was observed across all 150 focused runs and 5 full suite runs
(nor in the 20 Step 1 runs). Outcome **C** is ruled out by the shown Qt lifetime and teardown
defects below; **Outcome B (shown weakness)** applies.

### How the worker ends

- `scripts/run_parallel_tests.py` runs each file via `pytest.main(...)`, flushes output, and calls
  `os._exit(code)`. Python interpreter finalization and `atexit` hooks (such as Shiboken's
  `__moduleShutdown`) therefore do not run in Make workers.
- A signal exit (`-11` `SIGSEGV` / `-7` `SIGBUS`) after the last `PASSED` line in a Make worker
  must occur between that line and `pytest.main` returning (last fixture teardown, session finish,
  `pytest_unconfigure`, or pytest's `unraisableexception` cleanup which runs `gc.collect()` after
  `pytest_unconfigure` disables `faulthandler` unless `PYTHONFAULTHANDLER=1` is set).

### Observed Qt lifetime behavior in a run of this file

Collected with `.venv/bin/python` under `QT_QPA_PLATFORM=offscreen` on `d65b2f05`:

| # | Observation | Result |
| --- | --- | --- |
| 1 | `del cp, tp` + 3x `gc.collect()` (no `dispose_qt_root`) | `CollectionsPresenter` and `_panel` released; `TabsPresenter` and `QTabWidget` remain alive |
| 2 | Removed `RequestTab` after `handle_delete` (`close_tabs_for_request_ids`) | `parent()` is `qt_tabwidget_stackedwidget`, `shiboken6.isValid == True`, weakref alive |
| 3 | Disconnect `_header.new_tab_requested` and all `RequestTab.request_editor` lambdas + 3x `gc.collect()` | `TabsPresenter`, `QTabWidget`, and `RequestTab` all released |
| 4 | `dispose_qt_root(tp.widget, app)` after `handle_delete` | Raises `RuntimeError: libshiboken: Internal C++ object (FoldableCodeView) already deleted.` in `ResponseMaskController.eventFilter` |
| 5 | `TestDeleteOpenTabsIntegration` teardown | Never calls `teardown()` or `dispose_qt_root` on `CollectionsPresenter._panel` or `TabsPresenter.widget` |

Analysis of the shown weaknesses:

1. **Self-capturing signal lambdas in `TabsPresenter` (`pypost/ui/presenters/tabs_presenter.py`)**:
   - `TabsPresenter.__init__` connects `self._header.new_tab_requested` to
     `lambda: self.handle_new_tab("plus_button")` (lines 202–204).
   - `TabsPresenter._wire_tab_signals` connects `tab.request_editor.send_requested`,
     `save_requested`, and `save_as_requested` to `lambda data, t=tab: self._handle_*(t, data)`
     (lines 773–781).
   - Because PySide6 holds a strong reference to the Python closure inside the Qt signal connection
     on `self._header` / `tab.request_editor` (both owned by `TabsPresenter` / `QTabWidget`),
     Python's cyclic GC cannot see the Qt-held reference. `TabsPresenter`, `QTabWidget`, and
     every `RequestTab` remain pinned in memory (row 1; released in row 3 once disconnected).
2. **Removed `RequestTab` never scheduled for deletion (`pypost/ui/presenters/tabs_presenter_request_close.py`)**:
   - `close_tabs_for_request_ids` calls `presenter._tabs.removeTab(index)` (line 39). In Qt,
     `QTabWidget.removeTab()` removes the page from the tab bar without deleting it, leaving the
     `RequestTab` parented to `qt_tabwidget_stackedwidget` (`isValid == True`, row 2) with its
     widgets and signal connections intact.
3. **`ResponseMaskController.eventFilter` dereferences deleted `FoldableCodeView` (`pypost/ui/widgets/response_mask_controller.py`)**:
   - `ResponseMaskController.__init__` parents itself to `code_view` (`FoldableCodeView`) and
     installs itself as an event filter on `self.code_view.viewport()`.
   - During `QTabWidget` destruction (`dispose_qt_root(tp.widget, qapp)` or `atexit` teardown),
     `viewport()` delivers teardown events to `eventFilter` after `FoldableCodeView`'s C++ wrapper
     is invalidated. Because `bool(self.code_view)` remains `True` when
     `shiboken6.isValid(self.code_view)` is `False`, `self.code_view.viewport()` on line 503
     raises `RuntimeError: libshiboken: Internal C++ object (FoldableCodeView) already deleted.`
     (row 4).
4. **Test-side teardown gap (`tests/test_delete_open_tabs_integration.py`)**:
   - `TestDeleteOpenTabsIntegration` creates 4 pairs of unparented `CollectionsPresenter`
     (`_panel`) and `TabsPresenter` (`_tabs`) instances across its 4 tests without calling
     `teardown()` or `dispose_qt_root(..., qapp)`. All 4 `TabsPresenter` roots survive until
     process exit.
5. **Not linked to the crash**: no run crashed across 155 runs, so no evidence connects these
   weaknesses to exit `-11` / `-7`.

### External reference

- PySide6 closure-capturing `self` in `connect(lambda: ...)` keeping QObjects alive:
  [PYSIDE-2299](https://bugreports.qt.io/browse/PYSIDE-2299).
- Qt `QTabWidget::removeTab(int index)`: explicitly documents that removing a tab does not
  delete the page widget.

## Implementation Plan

Expected outcome: **B (shown weakness)**. Fix the shown Qt lifetime and teardown weaknesses in
both the exercised product modules and `tests/test_delete_open_tabs_integration.py`, without
claiming the original intermittent crash is proven fixed.

1. **Step 3**: add the deterministic, offline red tests in `tests/test_pypost_1442_failing_repro.py`
   described below.
2. **Step 4 (product)**:
   - `pypost/ui/presenters/tabs_presenter.py`: replace the `self._header.new_tab_requested`
     lambda with a bound slot `TabsPresenter._on_new_tab_requested`, and replace the
     `RequestTab` `request_editor` signal lambdas in `_wire_tab_signals` with bound-slot /
     relay-free routing (e.g., `RequestTab` helper signals or a `sender()`-free bound slot on a
     `RequestTab`-owned relay / `RequestTab` method) so `TabsPresenter` is not pinned by Qt
     signal closures.
   - `pypost/ui/presenters/tabs_presenter_request_close.py`: after
     `presenter._tabs.removeTab(index)`, detach and schedule deletion (`tab.setParent(None)` and
     `tab.deleteLater()` when `isinstance(tab, RequestTab)` and `shiboken6.isValid(tab)`).
   - `pypost/ui/widgets/response_mask_controller.py`: guard `eventFilter` (and `clear` /
     `clear_spans`) with `shiboken6.isValid(self)` and `shiboken6.isValid(self.code_view)` before
     accessing `self.code_view.viewport()`.
3. **Step 4 (tests)**:
   - `tests/test_delete_open_tabs_integration.py`: register created `(collections_presenter,
     tabs_presenter)` pairs and tear them down in `tearDown` / `addCleanup` while `qapp` is
     alive (`presenter.teardown()` + `dispose_qt_root(root, qapp)`). Keep all 4 tests, assertions,
     and `pytestmark = pytest.mark.timeout(120)` unchanged.
4. **Step 4 (verification)**:
   - At least 20 focused runs (`PYTHONFAULTHANDLER=1 td-log run test --task PYPOST-1442 -- make test WORKERS=1 PYTEST_ARGS='tests/test_delete_open_tabs_integration.py'`).
   - One full suite run (`make test`) in which `tests/test_delete_open_tabs_integration.py` exits normally.
   - Performance comparison against the `d65b2f05` baseline below (focused median <= +1s, full suite median <= +10%).
5. **Step 8**: document the `ResponseMaskController` `shiboken6.isValid` guard, `removeTab`
   `deleteLater()` rule, and `TabsPresenter` slot lifetime rule in `doc/dev/`.

Performance baseline at `d65b2f05`:
- Median of 5 idle focused runs: **1.03s** (`[1.03, 1.06, 1.02, 1.01, 1.04]`; 100-run idle wall-clock median 2.03s).
- Median of 3 standalone full suite runs: **285.28s** (`[285.28, 283.50, 303.30]`; 4-run standalone median 288.00s).

**Mandatory — Failing Repro (next Step 3):**

Because the `-11` / `-7` crash did not reproduce in 155 runs, the Step 3 red tests target the
shown lifetime and teardown weaknesses deterministically and offline in a separate file
`tests/test_pypost_1442_failing_repro.py` (keeping `tests/test_delete_open_tabs_integration.py` at
4 tests). Fakes from `tests/test_delete_open_tabs_integration.py` (or local minimal fakes) are
used with `qapp`.

| Test | Asserts (desired behavior) | Expected now |
| --- | --- | --- |
| `test_unreferenced_tabs_presenter_is_released` | After `del` and `gc.collect()`, weakrefs to `TabsPresenter` and its `QTabWidget` are dead | Red |
| `test_closed_request_tab_is_deleted_on_collection_delete` | After `close_tabs_for_request_ids` and `DeferredDelete` drain, the removed `RequestTab` is invalid (`not shiboken6.isValid`) and its weakref is dead | Red |
| `test_dispose_qt_root_on_tabs_presenter_widget_does_not_raise` | `dispose_qt_root(tabs_presenter.widget, qapp)` completes without `RuntimeError` from `ResponseMaskController.eventFilter` | Red |
| `test_delete_open_tabs_integration_leaves_no_qt_roots` | Child pytest (`sys.executable`, `offscreen`, 60s timeout, `pytest.mark.timeout(90)`) running `tests/test_delete_open_tabs_integration.py` with `tests/helpers/qt_root_audit_plugin.py` (extended or configured to audit `QTabWidget` / `QWidget` top-level roots) reports 4 passes, normal exit, and 0 surviving top-level roots | Red |
| `test_plus_tab_and_request_signals_still_work` | Emitting `new_tab_requested` and `request_editor.send_requested` / `save_requested` still routes to `TabsPresenter` | Green guard |

Sequencing: research (this document) → red tests in Step 3 → product fixes + test disposal in
Step 4 → repeated focused and full-suite verification.

## Architecture

### Module diagram

```mermaid
flowchart LR
    Runner["scripts/run_parallel_tests.py"] -->|"pytest.main, os._exit"| Tests["tests/test_delete_open_tabs_integration.py"]
    Tests -->|"teardown + dispose_qt_root"| Helper["tests/helpers/qt_widget_dispose.py"]
    Tests -->|"constructs"| ColPres["pypost/ui/presenters/collections_presenter.py"]
    Tests -->|"constructs"| TabsPres["pypost/ui/presenters/tabs_presenter.py"]
    ColPres -->|"requests_deleted"| TabsPres
    TabsPres -->|"close_tabs_for_request_ids + deleteLater"| ReqClose["pypost/ui/presenters/tabs_presenter_request_close.py"]
    TabsPres -->|"owns QTabWidget / RequestTab"| MaskCtrl["pypost/ui/widgets/response_mask_controller.py"]
    Repro["tests/test_pypost_1442_failing_repro.py"] -->|"child pytest"| Tests
    Repro -->|"loads"| Audit["tests/helpers/qt_root_audit_plugin.py"]
```

### Modules and responsibilities

| Module | Responsibility | Change |
| --- | --- | --- |
| `pypost/ui/presenters/tabs_presenter.py` | Tab bar/header and `RequestTab` signal wiring | Replace self-capturing lambdas in `__init__` and `_wire_tab_signals` with bound slots |
| `pypost/ui/presenters/tabs_presenter_request_close.py` | Close request tabs when collection items are deleted | Call `setParent(None)` + `deleteLater()` on removed `RequestTab` |
| `pypost/ui/widgets/response_mask_controller.py` | Viewport event filter for masked response tokens | Guard `code_view` access with `shiboken6.isValid` |
| `tests/test_delete_open_tabs_integration.py` | 4 integration checks for delete-open-tabs wiring | Add `teardown()` + `dispose_qt_root` cleanup per test |
| `tests/helpers/qt_widget_dispose.py` | Shared Qt root disposal helper | None, reused |
| `tests/helpers/qt_root_audit_plugin.py` | Child-session audit of surviving Qt roots | Extend/reuse for `QTabWidget` / `QWidget` roots (Step 3) |
| `tests/test_pypost_1442_failing_repro.py` | Deterministic lifetime and teardown repro tests | New (Step 3) |

### Interfaces

```python
# pypost/ui/presenters/tabs_presenter.py
class TabsPresenter(QObject, TabsPresenterWorkerHandlers):
    def _on_new_tab_requested(self) -> None:
        """Open a new tab from the trailing plus button without a self-capturing lambda."""
        self.handle_new_tab("plus_button")
```

For `RequestTab` signals in `_wire_tab_signals(self, tab: RequestTab)`, route `send_requested`,
`save_requested`, and `save_as_requested` without closures capturing `self` (e.g., via bound
methods on `RequestTab` or a `RequestTab`-owned relay signal carrying `(tab, data)` connected to a
bound slot on `TabsPresenter`).

```python
# pypost/ui/widgets/response_mask_controller.py
def eventFilter(self, watched: QObject, event: QEvent) -> bool:
    if not shiboken6.isValid(self) or not shiboken6.isValid(self.code_view):
        return False
    ...
```

### Patterns and justification

- **Bound Qt slots instead of self-capturing closures**: avoids Qt-held strong references that
  hide reference cycles from Python's GC (`PYSIDE-2299`).
- **Explicit `deleteLater()` after `QTabWidget.removeTab()`**: matches Qt's ownership contract so
  closed tabs are destroyed rather than retained inside `qt_tabwidget_stackedwidget`.
- **`shiboken6.isValid` guard in `eventFilter`**: prevents `RuntimeError` during C++ child
  destruction when `viewport()` emits teardown events after `FoldableCodeView` is invalidated.
- **Fixture/test-owned `dispose_qt_root`**: ensures deterministic destruction while `qapp` is
  alive instead of deferring to process exit.

### Deliberately not changed (candidates for Step 7)

- `_wire_websocket_tab_signals`, `_wire_mcp_client_tab_signals`, and `connect_tab` in
  `pypost/ui/presenters/tabs_presenter.py` also use `lambda ..., t=tab: self._handle_*(t, ...)`
  closures (not exercised by `tests/test_delete_open_tabs_integration.py`).
- `close_workspace_tab` in `pypost/ui/presenters/tabs_presenter_close.py` calls
  `presenter._tabs.removeTab(index)` for non-WebSocket tabs without `deleteLater()`.

## Q&A

- **Q: Does fixing these weaknesses prove the `-11` / `-7` crash is fixed?**
  A: No. The crash did not reproduce in 155 runs, so no causal link to `-11` / `-7` is proven
  (Outcome B).
- **Q: Why not only add `dispose_qt_root` in `tests/test_delete_open_tabs_integration.py`?**
  A: Calling `dispose_qt_root(tp.widget, qapp)` currently raises `RuntimeError` in
  `ResponseMaskController.eventFilter` (row 4), and `TabsPresenter` + closed `RequestTab`s still
  leak in production without the product fixes (rows 1–3).
- **Q: Why did `tests/test_delete_open_tabs_integration.py` pass in `make test` despite `ResponseMaskController.eventFilter` raising during `atexit`?**
  A: `scripts/run_parallel_tests.py` exits workers with `os._exit(code)`, skipping `atexit`
  `__moduleShutdown`.

Links: [PYPOST-1442](https://pypost.atlassian.net/browse/PYPOST-1442),
`ai-tasks/PYPOST-1442/10-requirements.md`, `ai-tasks/PYPOST-1441/20-architecture.md`.
