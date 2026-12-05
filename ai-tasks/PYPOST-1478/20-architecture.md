# PYPOST-1478: Align GUI Window Activation Teardown with Complete Widget Disposal

## Research

### Current Implementation vs. Complete Disposal Standard

1. **`tests/helpers/qt_activation.py` (`ActivatedWindow.__exit__`)**:
   - `ActivatedWindow.__init__(self, *, timeout_ms: int = 2000)` creates an unparented top-level `QWidget` (`self.window = QWidget()`) containing a child `QLineEdit` (`self.line_edit = QLineEdit(self.window)`) inside a `QVBoxLayout(self.window)`.
   - Currently, `ActivatedWindow.__exit__` executes:
     ```python
     self.window.close()
     QApplication.processEvents()
     self.window.deleteLater()
     QApplication.processEvents()
     ```
   - This sequence does **not** check `shiboken6.isValid(self.window)` before calling Qt methods and does **not** drain `QEvent.Type.DeferredDelete` via `QCoreApplication.sendPostedEvents`.

2. **`tests/helpers/qt_widget_dispose.py` (`dispose_qt_root`)**:
   - `dispose_qt_root(widget: QWidget | None, qapp: QApplication) -> None` implements the repository's complete disposal sequence established in PYPOST-1315:
     ```python
     if widget is None or not shiboken6.isValid(widget):
         return
     widget.close()
     qapp.processEvents()
     if not shiboken6.isValid(widget):
         return
     widget.deleteLater()
     QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
     qapp.processEvents()
     ```
   - It is idempotent if `widget` is `None` or its underlying C++ object has already been deleted (`not shiboken6.isValid(widget)`).

3. **Qt `DeferredDelete` Drain Behavior**:
   - Calling `QObject.deleteLater()` posts a `QEvent.Type.DeferredDelete` event to the Qt event queue rather than destroying the C++ object synchronously.
   - When tests run without an active `QCoreApplication.exec()` loop (e.g., synchronous pytest tests calling `QApplication.processEvents()`), Qt does not automatically dispatch `DeferredDelete` events. As a result, `shiboken6.isValid(widget)` remains `True` and the C++ `QWidget` stays alive until process exit, risking sporadic native teardown crashes.
   - Calling `QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)` while `QApplication` is still alive forces immediate dispatch of pending `DeferredDelete` events, destroying the C++ widget and its parented children (`self.line_edit`) synchronously so `shiboken6.isValid(...)` becomes `False` before the test exits.

4. **Callers in `tests/`**:
   - `tests/test_qt_activation_helper.py`: imports `ACTIVATION_SKIP`, `ActivatedWindow`, `activate_window`, `click_key`; exercises `with ActivatedWindow(timeout_ms=2000) as harness:` in `test_activated_window_context_manager`.
   - `tests/test_hotkeys.py`: imports `ActivatedWindow as _ActivatedWindow`; exercises `with _ActivatedWindow() as ctx:` in `test_documentation_row_does_not_make_bound_shortcut_ambiguous` and `test_focus_url_ctrl_l_not_ambiguous_with_protocol_doc_rows`.
   - `tests/test_main_window_hotkeys.py`: imports `ACTIVATION_SKIP`, `activate_window`, `click_key` only (does not use `ActivatedWindow`).
   - None of the callers pass `qapp` to `ActivatedWindow(...)`; they rely on the active `QApplication` singleton provided by the `qapp` fixture in `tests/conftest.py`.

## Implementation Plan

1. **Delegate `ActivatedWindow.__exit__` to `dispose_qt_root`**:
   - In `tests/helpers/qt_activation.py`, import `dispose_qt_root` from `tests.helpers.qt_widget_dispose`.
   - In `ActivatedWindow.__exit__(self, *_exc: object) -> None`, obtain `app = QApplication.instance()`.
   - When `isinstance(app, QApplication)` (the standard case in all GUI tests), call `dispose_qt_root(self.window, app)`.
   - If no `QApplication` instance exists (defensive fallback), guard with `shiboken6.isValid(self.window)` before calling `close()` and `deleteLater()` so `__exit__` never raises on a missing app or already-deleted widget.
   - Preserve `ActivatedWindow.__init__`, `__enter__`, `activate`, and `click` signatures for 100% backward compatibility with existing callers.

2. **Add Automated Contract Tests**:
   - Add deterministic contract tests in `tests/test_qt_activation_helper.py` verifying:
     - Exiting `ActivatedWindow` destroys both `window` and its child `line_edit` (`not shiboken6.isValid(window)`, `not shiboken6.isValid(line_edit)`, `destroyed` signal emitted).
     - Exiting `ActivatedWindow` remains safe and idempotent when the window was already closed/disposed or when activation was not performed (or skipped).

3. **Verify Quality Gates**:
   - Run `make check` (`lint`, `test`, `verify-ai-tasks`) and `make typecheck` to confirm all existing GUI tests and new contract tests pass with zero production changes.

**Mandatory — Failing Repro (next Step 3):**
- **Location**: `tests/test_qt_activation_helper.py` (module already declares `pytestmark = pytest.mark.timeout(30)`).
- **Test**: `test_activated_window_exit_destroys_window_and_children(qapp: QApplication) -> None`.
- **Desired behavior asserted**:
  - Enter `with ActivatedWindow(timeout_ms=2000) as harness:` without calling `harness.activate()` (so the test is deterministic and never skipped by offscreen QPA activation limits).
  - Record `window = harness.window`, `line_edit = harness.line_edit`, and connect `window.destroyed` to append to a local list `destroyed_events: list[bool]`.
  - Exit the `with` block.
  - Assert `destroyed_events == [True]`, `not shiboken6.isValid(window)`, and `not shiboken6.isValid(line_edit)`.
- **Why it fails before Step 4**: `ActivatedWindow.__exit__` currently runs `close()` → `processEvents()` → `deleteLater()` → `processEvents()` without `QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)`, leaving `shiboken6.isValid(window)` as `True` and `destroyed_events` empty after `__exit__` returns.
- **Sequencing**: Research (Step 2, complete) → write red test in `tests/test_qt_activation_helper.py` and confirm failure via `make test` (Step 3) → update `ActivatedWindow.__exit__` to delegate to `dispose_qt_root` and verify green via `make check` (Step 4).

## Architecture

### Module Diagram

```mermaid
flowchart LR
    T1["tests/test_hotkeys.py"] --> QA["tests/helpers/qt_activation.py<br/>(ActivatedWindow)"]
    T2["tests/test_qt_activation_helper.py"] --> QA
    T3["tests/test_main_window_hotkeys.py"] --> QA
    QA -- "ActivatedWindow.__exit__ delegates" --> QD["tests/helpers/qt_widget_dispose.py<br/>(dispose_qt_root)"]
    QD -- "sendPostedEvents(DeferredDelete)" --> QT["PySide6 / shiboken6"]
```

### Module Responsibilities

| Module | Role | Change in PYPOST-1478 |
| --- | --- | --- |
| `tests/helpers/qt_activation.py` | Shared window-activation and key-simulation helper (`ActivatedWindow`, `activate_window`, `click_key`) | Update `ActivatedWindow.__exit__` to delegate cleanup to `dispose_qt_root` |
| `tests/helpers/qt_widget_dispose.py` | Single source of truth for complete Qt top-level root disposal (`dispose_qt_root`) | None (reused as-is) |
| `tests/test_qt_activation_helper.py` | Unit and contract tests for `qt_activation` | Add teardown completeness & idempotency contract tests |
| `tests/test_hotkeys.py` | Hotkey routing tests using `ActivatedWindow` | None (unchanged caller) |
| `tests/test_main_window_hotkeys.py` | Main-window hotkey tests using `activate_window` / `click_key` | None (unchanged caller) |
| `pypost/` | Production application package | None (strictly out of scope) |

### Main Interfaces

- **`ActivatedWindow.__exit__(self, *_exc: object) -> None`** (`tests/helpers/qt_activation.py`):
  - Signature unchanged.
  - Resolves `app = QApplication.instance()`; if `isinstance(app, QApplication)`, calls `dispose_qt_root(self.window, app)`.
- **`dispose_qt_root(widget: QWidget | None, qapp: QApplication) -> None`** (`tests/helpers/qt_widget_dispose.py`):
  - Existing interface; performs idempotent `shiboken6.isValid` check, `close()`, `processEvents()`, `deleteLater()`, `QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)`, and `processEvents()`.

### Patterns & Justification

- **Delegation / Reuse of Single Source of Truth**: Delegating `ActivatedWindow.__exit__` to `dispose_qt_root` avoids duplicating the `DeferredDelete` drain sequence across helpers and guarantees identical teardown semantics across all GUI test suites.
- **Type-Safe Singleton Narrowing**: Checking `isinstance(app, QApplication)` on `QApplication.instance()` satisfies `mypy` (which types `QApplication.instance()` as `QCoreApplication | None`) while safely handling edge cases where no `QApplication` is active.
- **Context Manager Lifecycle**: Keeping `ActivatedWindow.__init__` free of a required `qapp` parameter preserves backward compatibility for all existing callers.

## Q&A

- **Q: Why delegate to `dispose_qt_root` instead of adding `QCoreApplication.sendPostedEvents` directly in `ActivatedWindow.__exit__`?**  
  **A:** Delegating to `dispose_qt_root` prevents duplicated teardown logic and ensures `ActivatedWindow` automatically stays aligned with the repository's canonical Qt root-disposal sequence and `shiboken6.isValid` guards.
- **Q: Why does `ActivatedWindow.__exit__` use `QApplication.instance()` instead of adding a `qapp` parameter to `ActivatedWindow.__init__`?**  
  **A:** Existing callers (`tests/test_hotkeys.py`, `tests/test_qt_activation_helper.py`) instantiate `ActivatedWindow()` without `qapp`. Resolving `QApplication.instance()` inside `__exit__` keeps all existing call sites unchanged while still passing a typed `QApplication` to `dispose_qt_root`.
- **Q: Will the Step 3 failing repro skip on headless CI?**  
  **A:** No. The repro enters `ActivatedWindow` without calling `activate()`, so `QTest.qWaitForWindowActive` is not invoked and the test deterministically exercises `ActivatedWindow.__exit__` on any QPA platform (including `offscreen`).
