# PYPOST-1528: Technical Debt Analysis

## Shortcuts Taken

1. **Global `operation_cancelled(str)` subscription instead of library-scoped filtering (`NON-BLOCKER`)**
   - `LibraryManagerDialog` (`pypost/ui/dialogs/library_dialogs.py`) connects to `presenter.operation_cancelled(str)` rather than `presenter.operation_cancelled_for_library(str, str)`.
   - **Trade-off**: As documented in `ai-tasks/PYPOST-1528/20-architecture.md`, this ensures global operations without a selected library (such as `clone` or `connect`) still display cancellation feedback. However, if an operation is cancelled on a background/unselected library while another library is selected (and potentially running its own operation), the selected library's `detail_panel.progress_label` is overwritten with `"Cancelled <op>."` and cleared 4 seconds later.
2. **Hardcoded transient banner duration (`NON-BLOCKER`)**
   - `LibraryManagerDialog.CANCEL_STATUS_TIMEOUT_MS = 4000` is a hardcoded class constant rather than a user-configurable setting. This is appropriate for a transient status banner and easy to adjust if needed.

## Code Quality Issues

1. **`accept()` dialog dismissal path not guarded (`NON-BLOCKER`)**
   - `LibraryManagerDialog.closeEvent` and `LibraryManagerDialog.reject` set `self._torn_down = True` and call `self._cancel_status_timer.stop()`, but `accept()` is not overridden. Because `LibraryManagerDialog` has no OK/Accept button, normal user dismissal uses `closeEvent` or `reject()` (Escape), so this is low risk. Unifying teardown in `done(int)` or adding `accept()` would cover programmatic `accept()` calls as well.
2. **Disabled palette styling when no library is selected (`NON-BLOCKER`)**
   - `LibraryDetailWidget.clear_details` (`pypost/ui/widgets/library_manager_panel.py`) calls `self.setEnabled(False)`. When a global operation (e.g., `clone`) is cancelled with no library selected, `progress_label` displays `"Cancelled clone."` while `LibraryDetailWidget` is disabled, rendering the label in muted/disabled text styling.

## Missing Tests

All tests in `tests/test_pypost_1528_cancel_status_notification_repro.py` declare explicit timeout markers (`pytestmark = pytest.mark.timeout(30)` and `@pytest.mark.timeout(10)` per test) and pass offline. The following edge cases are not yet covered by dedicated tests (`NON-BLOCKER`):

1. **Empty/whitespace and underscore operation formatting**:
   - Verifying `operation=""` or `"   "` renders `"Operation cancelled."`, and `"switch_branch"` renders `"Cancelled switch branch."`.
2. **Selection change and cross-library operation superseding**:
   - Verifying `_on_library_selected` and `_on_selection_cleared` stop `_cancel_status_timer`, and `_on_operation_state_changed` with `active=True` for a *different* `library_id` stops `_cancel_status_timer` and calls `detail_panel.clear_cancelled_status()`.
3. **`reject()` teardown path**:
   - `test_cancel_during_dialog_close_stops_timer_and_skips_ui_update` exercises `dialog.close()`; `dialog.reject()` is not separately exercised.

## Performance Concerns

- None. The implementation uses a single-shot parented `QTimer(self)` and `QLabel.setText` updates with O(1) cost, bound-method signal connections (preserving garbage collection), and explicit timer stop on dialog teardown.

## Follow-up Tasks

- **Summary**: `0 BLOCKER`, `5 NON-BLOCKER` items identified.
- `NON-BLOCKER`: Consider whether `LibraryManagerDialog` should distinguish global vs. per-library cancellation via `operation_cancelled_for_library` when concurrent operations are active across multiple libraries, and keep `progress_label` enabled/readable when no library is selected. -> [PYPOST-1609](https://pypost.atlassian.net/browse/PYPOST-1609)
- `NON-BLOCKER`: Consider unifying dialog teardown (`_torn_down = True`, `_cancel_status_timer.stop()`, `presenter.teardown()`) across `closeEvent`, `reject`, and `accept` (or `done`). -> [PYPOST-1610](https://pypost.atlassian.net/browse/PYPOST-1610)
- `NON-BLOCKER`: Expand `tests/test_pypost_1528_cancel_status_notification_repro.py` to cover empty-operation fallback, underscore formatting, selection-change timer cancellation, cross-library `operation_state_changed` clearing, and `dialog.reject()`. -> [PYPOST-1611](https://pypost.atlassian.net/browse/PYPOST-1611)
