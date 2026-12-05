# PYPOST-1480: Add negative control for incomplete Qt dispose of EnvironmentListWidget

## Research

### Current Disposal & Test Structure

1. **Shared Disposal Helper (`tests/helpers/qt_widget_dispose.py`)**:
   - `dispose_qt_root(widget: QWidget | None, qapp: QApplication) -> None` implements the
     complete top-level widget teardown sequence:
     1. Guard: return early if `widget is None` or `not shiboken6.isValid(widget)`.
     2. `widget.close()` followed by `qapp.processEvents()`.
     3. Guard: return early if `not shiboken6.isValid(widget)`.
     4. `widget.deleteLater()`, then `QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)`,
        then `qapp.processEvents()`.
   - The docstring explicitly notes that `processEvents()` alone does not process
     `DeferredDelete` for roots such as `EnvironmentListWidget`, and that
     `sendPostedEvents(None, QEvent.Type.DeferredDelete)` is required for
     `shiboken6.isValid(widget)` to become `False` before process exit.

2. **Environment Export UI Suite (`tests/test_environment_export_ui.py`)**:
   - Uses `pytestmark = pytest.mark.timeout(60)`.
   - Tracks widgets created via `_make_widget(...)` in `_created_widgets: list[EnvironmentListWidget]`.
   - An autouse fixture `_cleanup_widgets(qapp)` drains `_created_widgets` after each test using
     `dispose_qt_root(_created_widgets.pop(), qapp)`.

3. **Environment Export Teardown Contract Suite (`tests/test_environment_export_ui_teardown_repro.py`)**:
   - Uses `pytestmark = pytest.mark.timeout(60)`.
   - Contains `test_incomplete_env_dispose_leaves_no_live_environment_list_widget(qapp)`, which
     constructs an `EnvironmentListWidget`, calls `dispose_qt_root(widget, qapp)`, and asserts:
     - `not shiboken6.isValid(widget)`
     - `_leftover_environment_list_roots(qapp) == []`
   - Note: despite its legacy name (tracked separately for rename in PYPOST-1484 / TD-7), this test
     only verifies the **positive** complete-disposal path (`dispose_qt_root`).
   - Also contains `test_bounded_env_export_ui_subprocess_evidence_matrix()` for isolated
     subprocess crash checks.

4. **Sibling Pattern (`tests/test_environment_list_widget_teardown_repro.py`, PYPOST-1358)**:
   - Establishes the repository pattern for a green negative control in
     `test_a_incomplete_environment_list_close_only_leaves_residual_liveness(qapp)`:
     creates `EnvironmentListWidget`, executes the incomplete teardown, asserts liveness
     (`shiboken6.isValid(widget)` and non-empty `_leftover_environment_list_roots(qapp)`), and
     cleans up in `finally: dispose_qt_root(widget, qapp)`.
   - However, PYPOST-1358's negative control only calls `widget.close()`. It does **not** exercise
     the `close() -> processEvents() -> deleteLater() -> processEvents()` sequence (without
     `sendPostedEvents(None, QEvent.Type.DeferredDelete)`) that caused the PYPOST-1315 defect.

### Why Incomplete Disposal Leaves `EnvironmentListWidget` Alive

- `EnvironmentListWidget` (`pypost/ui/widgets/environments/environment_list_widget.py`) is a
  `QWidget` subclass constructed without `Qt.WidgetAttribute.WA_DeleteOnClose`.
- Calling `widget.close()` hides the widget and dispatches `QCloseEvent`, leaving the C++ object
  and its top-level widget entry intact.
- Calling `widget.deleteLater()` posts a `QEvent.Type.DeferredDelete` event to the thread's event
  queue rather than destroying the C++ object synchronously.
- Calling `qapp.processEvents()` once at top-level loop depth 0 does not dispatch `DeferredDelete`
  events posted at the same loop level; Qt defers their delivery until returning to the owning
  event loop or until `QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)`
  explicitly flushes them.
- Consequently, executing `close() -> processEvents() -> deleteLater() -> processEvents()` without
  `sendPostedEvents(None, QEvent.Type.DeferredDelete)` leaves `shiboken6.isValid(widget) == True`
  and leaves the widget in `qapp.topLevelWidgets()`.

## Implementation Plan

1. **Add Negative-Control Helper & Test in `tests/test_environment_export_ui_teardown_repro.py`**:
   - Add a small local helper (e.g., `_incomplete_dispose_without_deferred_delete_drain(widget, qapp)`)
     that runs the exact incomplete teardown sequence:
     `widget.close()` -> `qapp.processEvents()` -> `widget.deleteLater()` -> `qapp.processEvents()`
     (explicitly omitting `QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)`).
   - Add a new test function (e.g.,
     `test_incomplete_env_dispose_without_deferred_delete_drain_leaves_live_widget(qapp: QApplication) -> None`)
     in `tests/test_environment_export_ui_teardown_repro.py` (which already declares
     `pytestmark = pytest.mark.timeout(60)`):
     - Construct an `EnvironmentListWidget` instance.
     - Assert initial validity (`shiboken6.isValid(widget)`).
     - Inside `try:`:
       - Run the incomplete disposal sequence.
       - Assert `shiboken6.isValid(widget)` is still `True`.
       - Assert `_leftover_environment_list_roots(qapp)` is non-empty and contains `widget`.
     - Inside `finally:`:
       - Call `dispose_qt_root(widget, qapp)` to guarantee the widget is destroyed before the test
         exits, preventing worker leaks or post-PASS native crashes.
2. **Preserve Existing Contracts**:
   - Keep `test_incomplete_env_dispose_leaves_no_live_environment_list_widget` and
     `test_bounded_env_export_ui_subprocess_evidence_matrix` untouched (renaming is out of scope,
     tracked in PYPOST-1484).
   - Keep `pypost/` and `tests/helpers/qt_widget_dispose.py` untouched.
3. **Verify via Make Gates**:
   - Run `make test` (targeted and full) and `make check` (`lint`, `test`, `verify-ai-tasks`).

**Mandatory — Failing Repro (next Step 3):** `N/A — no behavioral change`.  
This task is strictly a test-only addition (no changes to production `pypost/` code or to
`tests/helpers/qt_widget_dispose.py`). The new negative-control test asserts the *current* Qt
runtime behavior—that `close() -> processEvents() -> deleteLater() -> processEvents()` without
`sendPostedEvents(None, QEvent.Type.DeferredDelete)` leaves `EnvironmentListWidget` alive—so it
would pass immediately (green) on the current codebase rather than failing red before Step 4. Per
`td-25-failing-repro`, Step 3 records `N/A — no behavioral change` and Step 4 implements and
verifies the negative-control test.

## Architecture

### Module Diagram

```mermaid
flowchart TD
    ReproSuite["tests/test_environment_export_ui_teardown_repro.py"]
    EnvWidget["pypost/ui/widgets/environments/environment_list_widget.py (EnvironmentListWidget)"]
    DisposeHelper["tests/helpers/qt_widget_dispose.py (dispose_qt_root)"]
    QtRuntime["PySide6 / shiboken6 (QApplication, isValid)"]

    ReproSuite -->|"instantiates & exercises"| EnvWidget
    ReproSuite -->|"positive control + finally cleanup"| DisposeHelper
    ReproSuite -->|"negative control: close/deleteLater/processEvents"| QtRuntime
    DisposeHelper -->|"drains DeferredDelete"| QtRuntime
```

### Module & Component Responsibilities

| Module | Role in PYPOST-1480 | Status |
| --- | --- | --- |
| `tests/test_environment_export_ui_teardown_repro.py` | Hosts both the positive `dispose_qt_root` contract test and the new negative-control test for incomplete disposal without `DeferredDelete` drain. | Modified (Step 4) |
| `tests/helpers/qt_widget_dispose.py` | Provides `dispose_qt_root(widget, qapp)` used for positive control and `finally` cleanup in the negative control. | Unchanged |
| `pypost/ui/widgets/environments/environment_list_widget.py` | Provides `EnvironmentListWidget` under test. | Unchanged |
| `tests/test_environment_export_ui.py` | Existing export UI tests using `_cleanup_widgets` -> `dispose_qt_root`. | Unchanged |

### Interfaces

- **Negative-Control Helper (module-local in `tests/test_environment_export_ui_teardown_repro.py`)**:
  - `_incomplete_dispose_without_deferred_delete_drain(widget: EnvironmentListWidget, qapp: QApplication) -> None`
    - Executes `widget.close()`, `qapp.processEvents()`, `widget.deleteLater()`, `qapp.processEvents()`.
- **Existing Helpers Reused**:
  - `_leftover_environment_list_roots(qapp: QApplication) -> list[EnvironmentListWidget]`
  - `dispose_qt_root(widget: QWidget | None, qapp: QApplication) -> None`

### Architectural Patterns & Justification

- **Paired Positive/Negative Control Contract**: Mirrors the polarity split in
  `tests/test_environment_list_widget_teardown_repro.py` (PYPOST-1358), pairing a positive
  complete-disposal guard (`dispose_qt_root` destroys the root) with a green negative control
  proving that omitting the `DeferredDelete` drain leaves the root live.
- **Try/Finally Resource Fencing**: Guarantees that the intentionally leaked widget in the
  negative-control assertion is deterministically destroyed via `dispose_qt_root(widget, qapp)`
  before test exit, satisfying FR2 and NFR2 (no cross-test pollution or post-PASS worker crashes).
- **Locality & Minimal Scope**: Placing the test in `tests/test_environment_export_ui_teardown_repro.py`
  reuses its existing `pytestmark = pytest.mark.timeout(60)`, `_leftover_environment_list_roots`,
  and `EnvironmentListWidget` imports without introducing new test files or touching production code.

## Q&A

- **Q1: Why not reuse `test_environment_list_widget_teardown_repro.py`'s `_suite_close_only` helper?**  
  A: `_suite_close_only` only calls `widget.close()`. PYPOST-1315 TD-3 specifically calls for a
  negative control of the `close -> deleteLater -> single processEvents` sequence (without
  `sendPostedEvents(DeferredDelete)`), which is the exact incomplete pattern that `dispose_qt_root`
  replaced.
- **Q2: Why does `processEvents()` after `deleteLater()` not destroy `EnvironmentListWidget`?**  
  A: In Qt, `deleteLater()` posts a `QEvent.Type.DeferredDelete` event that is held until control
  returns to the event loop level where `deleteLater()` was invoked (or higher). Calling
  `qapp.processEvents()` at top-level loop depth 0 does not flush that `DeferredDelete` unless
  `QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)` is called explicitly. See
  [Qt QCoreApplication documentation](https://doc.qt.io/qt-6/qcoreapplication.html#sendPostedEvents).
- **Q3: Should the existing `test_incomplete_env_dispose_leaves_no_live_environment_list_widget` be renamed here?**  
  A: No. Renaming that test is explicitly tracked in PYPOST-1484 (TD-7) and marked out of scope in
  `ai-tasks/PYPOST-1480/10-requirements.md`.
