# PYPOST-1759 Shared library message boxes

## Research

At `843f4b99`, 22 notifications use the three-argument static form of
[Qt QMessageBox](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QMessageBox.html).
They implicitly use OK and no explicit default button. Two questions supply
Yes and No with No as default. The shared module already provides boolean
confirmation helpers. Existing library tests patch the Qt class directly,
which remains a stable observation point after migration.

## Implementation Plan

**Before any production edit**, add `tests/test_library_dialog_messages.py`.
Intercept the four static Qt methods and record parent, method, title, exact
text, button mask and default. Preserve omitted arguments as implicit OK and
NoButton. Drive the existing dialog methods with a Qt application, controlled
presenter, accepted child dialog fakes and stub directory choices. Avoid modal
waits. Keep expected strings independent of production constants.

| Messages | Cases |
| --- | --- |
| 3 warnings | Empty commit message for either action and missing clone URL |
| 10 completions | Pull, switch branch, connect, disconnect, delete, clone, editable copy, commit, push, commit and push |
| 5 critical errors | Async error, clone, connect, editable copy and commit controls |
| 1 path | Copied local path including newline |
| 3 unavailable | Missing disconnect record, missing delete record and registered directory |
| 2 questions | Disconnect and delete with dynamic name, source and path. Verify both replies and resulting presenter calls. |

Run these cases first and retain the passing result. Separately run a red AST
test in `tests/test_library_dialog_ownership.py` checking the production
module for direct imports and uses, including qualified Qt access. Confirm the
existing direct usage causes the failure. Only after review migrate the calls,
run both files unchanged and update the audit figures from current sources.

## Architecture

```text
LibraryCommitPushDialog / LibraryCloneDialog -> validation helpers
LibraryManagerDialog -> presenter diagnostics and operation outcomes
                     -> collection_item_dialogs -> QMessageBox
                     <- confirmation boolean -> presenter action
```

- `pypost.ui.collection_item_dialogs` owns text, titles, button flags and reply
  interpretation. Stateless `show_library_*` functions take the parent widget
  and only the data the message needs. Use separate validation helpers for URL
  and commit message. A completion helper selects text by operation, library ID
  and branch, preserving the branch fallback and silence for unknown events.
- Keep error mapping in the presenter. Pass only its safe title and description
  to a shared critical helper. Use dedicated helpers for copied paths and
  unavailable actions. Keep the four existing exception boundaries unchanged.
- `confirm_library_disconnect` and `confirm_library_delete` take parent, name,
  source and path and return true only for Yes. The manager retains selection,
  eligibility checks, clipboard writes and presenter calls. No presenter imports
  in the shared helper module and no new configuration.

## Q&A

**Why capture Qt calls directly?** The same independent assertions cover the
original and migrated implementations without binding the tests to helper names.
