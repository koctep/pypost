# PYPOST-1528: Cancel status notification in Collection Libraries Manager details panel

## Research

Inspection of the existing Collection Libraries Manager UI and presenter revealed the following facts:

1. **Presenter Signal (`pypost/ui/presenters/library_presenter.py`)**:
   - `LibraryPresenter` already defines:
     - `operation_cancelled = Signal(str)` (argument: `operation: str`, e.g., `"pull"`, `"refresh"`, `"switch_branch"`, `"clone"`).
     - `operation_cancelled_for_library = Signal(str, str)` (arguments: `library_id: str`, `operation: str`).
   - In `LibraryPresenter._worker_cancelled(key: tuple[str, str])`:
     1. `self.finish_operation(*key)` runs first, emitting `operation_state_changed.emit(library_id, operation, False)`.
     2. `self._operation_cancelled(library_id, operation)` records metrics and logs `library_presenter_operation_cancelled`.
     3. `self.operation_cancelled.emit(operation)` and `self.operation_cancelled_for_library.emit(library_id, operation)` are emitted.
   - `LibraryPresenter.teardown(timeout_ms)` sets `self._torn_down = True` and calls `self.cancel_all_operations()`, which can cause `operation_cancelled` to be emitted during dialog teardown.

2. **Dialog Signal Wiring & Teardown (`pypost/ui/dialogs/library_dialogs.py`)**:
   - `LibraryManagerDialog` connects `self.presenter` signals (`libraries_loaded`, `entries_loaded`, `entry_updated`, `status_updated`, `operation_state_changed`, `operation_completed_for_library`, `operation_failed_for_library`, `operation_blocked`, `branches_loaded`, `dirty_files_loaded`, `manifest_loaded`) using **bound method slots** (not lambdas) so Python reference cycles do not pin the dialog or presenter in memory (enforced by `tests/test_pypost_1441_failing_repro.py`).
   - `LibraryManagerDialog` currently has **no connection** to `self.presenter.operation_cancelled` (or `operation_cancelled_for_library`).
   - `LibraryManagerDialog.closeEvent` and `LibraryManagerDialog.reject` call `self.presenter.teardown()` using a temporary `self._closing` re-entrancy guard, which resets to `False` in `finally`. There is no persistent `_torn_down` flag on the dialog yet.

3. **Details Panel Status Display (`pypost/ui/widgets/library_manager_panel.py`)**:
   - `LibraryDetailWidget` (`self.detail_panel`) already has `self.progress_label = QLabel("", self)` with `setWordWrap(True)` positioned directly above the Git Status badge group.
   - `LibraryDetailWidget.set_operation_state(operation, active)` sets `self.progress_label.setText(f"{operation.replace('_', ' ').title()} in progress...")` when `active=True`, and clears `self.progress_label.setText("")` when `active=False`.
   - `LibraryDetailWidget.clear_details()` also clears `self.progress_label.setText("")`.
   - Note that in unit tests (e.g., `tests/test_ui_library_manager.py`, `tests/test_pypost_1441_failing_repro.py`), `LibraryManagerDialog` is often instantiated without calling `dialog.show()`, so `isVisible()` is `False` even while the dialog is active in tests. Lifecycle checks must therefore use an explicit `_torn_down` flag and `shiboken6.isValid(...)` rather than `isVisible()`.

4. **Testing Conventions (`tests/test_ui_library_manager.py`, `tests/test_pypost_1441_failing_repro.py`)**:
   - Tests use `pytestmark = pytest.mark.timeout(30)`, `qapp` / `qtbot`, `MagicMock(spec=GitLibraryService)` for offline execution, and `dispose_qt_root` for clean Qt widget teardown.

## Implementation Plan

1. **Extend `LibraryDetailWidget` (`pypost/ui/widgets/library_manager_panel.py`)**:
   - Add two small helper methods on `LibraryDetailWidget`:
     - `show_cancelled_status(self, message: str) -> None`: sets `self.progress_label.setText(message)`.
     - `clear_cancelled_status(self) -> None`: clears `self.progress_label.setText("")`.
   - Keep `progress_label` as the single inline status/progress banner in the details panel so no extra layout clutter is introduced and existing `set_operation_state` / `clear_details` paths naturally supersede it.

2. **Wire `operation_cancelled` and Transient `QTimer` in `LibraryManagerDialog` (`pypost/ui/dialogs/library_dialogs.py`)**:
   - Define `CANCEL_STATUS_TIMEOUT_MS = 4000` on `LibraryManagerDialog`.
   - Initialize `self._torn_down = False` and `self._cancel_status_timer = QTimer(self)` with `setSingleShot(True)`, connecting `self._cancel_status_timer.timeout.connect(self._clear_cancel_status)` (bound method slot).
   - Connect `self.presenter.operation_cancelled.connect(self._on_operation_cancelled)` (bound method slot).
   - Implement `_on_operation_cancelled(self, operation: str) -> None`:
     - Return early if `self._torn_down` or `not shiboken6.isValid(self)`.
     - Format a clear non-blocking message: `f"Cancelled {op_label}."` when `operation` is non-empty (with underscores replaced by spaces), or `"Operation cancelled."` if empty/whitespace.
     - Call `self.detail_panel.show_cancelled_status(message)`.
     - (Re)start `self._cancel_status_timer.start(self.CANCEL_STATUS_TIMEOUT_MS)`.
   - Implement `_clear_cancel_status(self) -> None`:
     - Return early if `self._torn_down` or `not shiboken6.isValid(self)`.
     - Call `self.detail_panel.clear_cancelled_status()`.
   - Stop `self._cancel_status_timer.stop()` whenever a new operation starts (`_on_operation_state_changed` with `active=True`) or library selection changes/clears (`_on_library_selected`, `_on_selection_cleared`), so a prior cancellation timer cannot clear a newly started operation's progress text.
   - Update `closeEvent` and `reject` to set `self._torn_down = True` and call `self._cancel_status_timer.stop()` before `self.presenter.teardown()`.

3. **Mandatory — Failing Repro (next Step 3)**:
   - **File**: `tests/test_pypost_1528_cancel_status_notification_repro.py`
   - **Test configuration**: Module-level `pytestmark = pytest.mark.timeout(30)`, using `qapp` / `qtbot`, offline `MagicMock(spec=GitLibraryService)`, and `dispose_qt_root` cleanup.
   - **Assertions (Red before fix, Green after)**:
     1. `test_operation_cancelled_displays_transient_status_in_detail_panel`:
        - Instantiate `LibraryManagerDialog` with an offline `LibraryPresenter`.
        - Emit `presenter.operation_cancelled.emit("pull")`.
        - Assert `dialog.detail_panel.progress_label.text()` is non-empty and clearly indicates cancellation of `"pull"` (e.g., `"Cancelled pull."`), and no `QMessageBox` modal is shown.
        - Assert `dialog._cancel_status_timer.isActive()` is `True` with `isSingleShot()` `True`.
     2. `test_cancel_status_auto_clears_after_timer_or_new_operation`:
        - Emit `presenter.operation_cancelled.emit("refresh")`.
        - Verify text is set, then either shorten/trigger the single-shot timer (e.g., `qtbot.waitUntil(...)` or `dialog._cancel_status_timer.timeout` / `setInterval(20)` + `start()`) and assert `progress_label.text() == ""`.
        - Also verify that starting a new operation (`presenter.operation_state_changed.emit("lib1", "pull", True)`) stops the pending cancel timer and replaces the label with `"Pull in progress..."`.
     3. `test_cancel_during_dialog_close_stops_timer_and_skips_ui_update`:
        - Emit `presenter.operation_cancelled.emit("pull")` while open, then close/reject the dialog (`dialog.close()` / `dialog.reject()`).
        - Assert `dialog._cancel_status_timer.isActive()` is `False` and `dialog._torn_down` is `True`.
        - Emit `presenter.operation_cancelled.emit("pull")` after close/teardown and process Qt events; assert no exception is raised, no modal is opened, and `progress_label` is not updated after teardown.
   - **Sequencing**: Write red test in Step 3 and verify it fails on the current codebase (`make test`), then implement the fix in Step 4 until all tests and `make check` pass.

## Architecture

### Module Interaction Diagram

```mermaid
sequenceDiagram
    participant Presenter as LibraryPresenter
    participant Dialog as LibraryManagerDialog
    participant Timer as QTimer (single-shot, 4000ms)
    participant Detail as LibraryDetailWidget

    Presenter->>Dialog: operation_state_changed(lib_id, op, False)
    Dialog->>Detail: set_operation_state(op, False)
    Detail-->>Detail: progress_label.setText("")

    Presenter->>Dialog: operation_cancelled(op)
    alt not _torn_down and shiboken6.isValid(self)
        Dialog->>Detail: show_cancelled_status("Cancelled <op>.")
        Detail-->>Detail: progress_label.setText("Cancelled <op>.")
        Dialog->>Timer: start(4000)
        Timer-->>Dialog: timeout()
        Dialog->>Detail: clear_cancelled_status()
        Detail-->>Detail: progress_label.setText("")
    else _torn_down or closed
        Dialog-->>Dialog: ignore signal safely
    end
```

### Component Responsibilities

| Component | Responsibility |
| --- | --- |
| `LibraryPresenter` (`pypost/ui/presenters/library_presenter.py`) | Emits `operation_cancelled(str)` when a background library operation is cooperatively cancelled. No changes required. |
| `LibraryManagerDialog` (`pypost/ui/dialogs/library_dialogs.py`) | Subscribes to `presenter.operation_cancelled` via a bound slot; manages the single-shot `QTimer` (`CANCEL_STATUS_TIMEOUT_MS = 4000`), stops the timer on new operations/selection changes/teardown, and guards against post-close updates via `_torn_down` and `shiboken6.isValid`. |
| `LibraryDetailWidget` (`pypost/ui/widgets/library_manager_panel.py`) | Displays the inline cancellation message in `progress_label` via `show_cancelled_status(message)` and clears it via `clear_cancelled_status()`. |

### Architectural Patterns & Justification

1. **MVP with Bound-Slot Signal Wiring**:
   - Connecting `self.presenter.operation_cancelled.connect(self._on_operation_cancelled)` and `self._cancel_status_timer.timeout.connect(self._clear_cancel_status)` using bound methods (rather than lambdas) preserves garbage collection of `LibraryManagerDialog` and `LibraryPresenter` (required by PYPOST-1441).
2. **Parented Single-Shot `QTimer` with Explicit Teardown Stop**:
   - `QTimer(self)` with `setSingleShot(True)` ensures transient non-blocking auto-clear without manual thread management, and stopping it in `closeEvent`/`reject` (plus setting `_torn_down = True`) guarantees no timer callback or signal handler mutates widgets during or after dialog teardown.
3. **Reuse of `progress_label` in `LibraryDetailWidget`**:
   - Reusing `progress_label` keeps the details panel layout clean and guarantees natural mutual exclusion between `"<Operation> in progress..."` and `"Cancelled <operation>."`.

### Main Interfaces

- `LibraryManagerDialog.CANCEL_STATUS_TIMEOUT_MS: int = 4000`
- `LibraryManagerDialog._on_operation_cancelled(self, operation: str) -> None`
- `LibraryManagerDialog._clear_cancel_status(self) -> None`
- `LibraryDetailWidget.show_cancelled_status(self, message: str) -> None`
- `LibraryDetailWidget.clear_cancelled_status(self) -> None`

## Q&A

1. **Why use `operation_cancelled(str)` instead of `operation_cancelled_for_library(str, str)`?**
   - **Answer**: Any cancelled library operation (including global ones like `clone` or `connect` when no row is selected, as well as selected-library operations like `pull` or `refresh`) should give visible confirmation in the details panel. `operation_cancelled(str)` provides the operation name directly and covers all cases uniformly.
2. **Why not gate `_on_operation_cancelled` on `self.isVisible()`?**
   - **Answer**: Unit tests frequently instantiate `LibraryManagerDialog` without calling `.show()`, where `isVisible()` is `False`. Using an explicit `self._torn_down` flag set in `closeEvent`/`reject` plus `shiboken6.isValid(self)` works reliably in both headless tests and live GUI sessions.
