# Library Manager UI & Two-Way Git Flow

## Overview

As part of parent epic [PYPOST-1219](https://pypost.atlassian.net/browse/PYPOST-1219) (*Git-based
Collection Libraries & Self-Contained Collection Format*), **PYPOST-1223** delivers the desktop
UI library manager panel, dirty check guards, and two-way Git commit/push workflow for connected
collection libraries.

The UI provides an interactive desktop experience for discovering, inspecting, synchronizing,
committing, and pushing collection libraries directly from the PyPost application. PYPOST-1278
extends this flow with durable connection records, local-directory registration, source-aware
lifecycle actions, stale status handling, and a manageable model/view list. PYPOST-1497 adds
cooperative worker cancellation, dialog close-path lifecycle teardown, and stale result
suppression to ensure clean dialog disposal without orphaned background processes. PYPOST-1527 adds
`LibraryPresenterSettings` for configurable default and per-operation cancellation/teardown join
grace periods. PYPOST-1528 adds a transient, non-blocking cancellation status notification in the
details panel when `LibraryPresenter.operation_cancelled` is emitted.

### Core Capabilities

1. **Library Manager Dialog (`LibraryManagerDialog`)**:
   - Master-detail interface listing all connected collection libraries, including local
     directories without a remote.
   - Git status header showing current branch, clean/dirty/unavailable working tree state, and
     commit ahead/behind sync counts.
   - Bundled collections viewer displaying all collections declared in the library manifest.
   - Close-path lifecycle hook cooperatively cancelling background operations upon window
     close (`closeEvent`) or dismissal (`reject`).
2. **Dirty Check Guard Modal (`LibraryDirtyPullWarningDialog`)**:
   - Intercepts pull operations when uncommitted local edits or untracked files are present.
   - Displays modified file paths and presents options to abort or navigate directly to the
     commit dialog.
3. **Two-Way Commit & Push Flow (`LibraryCommitPushDialog`)**:
   - Allows users to select files to stage and author descriptive commit messages.
   - Supports "Commit Only" and "Commit & Push" actions with remote upstream tracking.
4. **Clone Dialog with Hybrid Authentication (`LibraryCloneDialog`)**:
   - Form-based wizard for cloning public or private Git collection repositories.
   - Configures authentication modes: System SSH Agent, Personal Access Token (PAT), or
     Custom SSH Private Key with passphrase.
5. **Branch Switching UI (`LibraryBranchSwitchDialog`)**:
   - Enumerates local and remote branches for checkout with safety dirty checks.
6. **Presenter Coordination (`LibraryPresenter`)**:
   - Decoupled `QObject` presenter handling background Git service calls, manifest loading,
     status caching, structured diagnostic error presentation, admission control, and cooperative
     cancellation / teardown lifecycle management.

---

## Architecture & Components

```text
pypost/
├── models/
│   ├── git_library.py            # Git operation and repository status models
│   └── library_manager.py       # Connection, row, status, and operation guard models
├── core/
│   ├── git_service.py            # Git lifecycle and path-aware operations
│   ├── library_connection_store.py # Durable connection registry
│   ├── library_manager_service.py  # Connection-aware business facade
│   ├── library_status.py         # Status normalization and stale-state rules
│   └── qt/library_operation_worker.py # Bounded worker boundary for UI operations
└── ui/
    ├── widget_ids.py            # Automation identifiers for library manager surfaces
    ├── main_window.py           # Menu bar and top-bar button integration
    ├── presenters/
    │   └── library_presenter.py # LibraryPresenter coordinating UI state and GitLibraryService
    ├── widgets/
    │   └── library_manager_panel.py # LibraryListWidget, LibraryDetailWidget, etc.
    └── dialogs/
        └── library_dialogs.py   # LibraryManagerDialog, CloneDialog, CommitPushDialog, GuardDialogs
```

## Connection and Status Contract

`LibraryConnectionStore` persists connection metadata atomically in the user's PyPost
configuration directory. A connection is one of two explicit source types:

- **Registered local directory**: points at an existing directory without cloning it. Connecting
  and disconnecting do not rewrite or delete the directory; explicit user-approved Git actions
  such as commit, pull, or checkout can mutate it through path-aware methods.
- **Cloned managed copy**: is created below the Git service's managed clone root. Delete is
  available only for an authoritative cloned record, after confirmation and managed-root
  containment checks; it also removes the associated overlay.

Rows use the manifest/library stable ID for identity and retain the exact `local_path` separately.
Display names fall back to the stable ID when a manifest name is unavailable. Clone URLs are
sanitized before persistence, including userinfo, sensitive query values, and fragments.

Status snapshots distinguish ordinary synchronization from conditions that need operator
attention:

- The synchronization values are `Checking`, `Unknown`, `Local changes and remote updates`,
  `Local changes`, `Remote updates available`, `Locally ahead`, `No remote source`, and `Current`.
- The deterministic status sort order is exactly the order above; `Checking` sorts first and
  `Current` last.
- `Offline`, `Unavailable`, `Invalid`, and `Error` are independent conditions. `Stale` is added
  when the last successful snapshot is being shown.
- `Offline` means the remote probe failed while local facts remain available; the row is marked
  `Stale` and retains the last successful local snapshot.
- `Unavailable` means the local path or manifest/collection files cannot be read.
- `Invalid` means manifest validation failed.

## Model/View and Operation Boundaries

`LibraryListWidget` renders a typed `LibraryEntryListModel` through a
`LibraryEntryFilterProxyModel`. The source model owns stable-ID rows and deterministic sorting;
the proxy owns case-insensitive search and exact status filtering. Selection and path-copy actions
use the stable ID and exact local path rather than display text.

Most user-triggered Git mutations and explicit refresh/check/branch actions use
`LibraryPresenter.run_operation_async()`, which admits one operation per library/operation pair
and dispatches it to `LibraryOperationWorker`. Completion, failure, and blocked safety guards
return to the presenter through Qt signals; duplicate admission is reported immediately as
`False` with a warning log and rejection metric. Initial list loading synchronously reads the
small connection registry, and selection synchronously loads its manifest (and can synchronously
refresh status) for immediate detail rendering. The presenter and service retain other
synchronous methods for compatibility and unit-test seams, so callers must keep those I/O
methods off the GUI thread. Dirty-tree checks run before pull, checkout, and commit/push flows.

---

## Cooperative Cancellation and Teardown Lifecycle

PYPOST-1497 introduces cooperative cancellation and lifecycle teardown across `LibraryPresenter`,
`LibraryOperationWorker`, and `LibraryManagerDialog`.

### Presenter Cancellation and Teardown Lifecycle

The presenter tracks all active background workers in `self._workers: Dict[tuple[str, str],
LibraryOperationWorker]` and concurrency admission in `self._active_operations: set[tuple[str,
str]]`. When an operation is cancelled or the presenter is torn down:

- **Targeted Cancellation (`cancel_operation(library_id, operation) -> bool`)**:
  Cooperatively cancels an individual in-flight operation. If an active worker exists, calls
  `worker.cancel()`, which sets the worker's internal cancelled flag, requests thread
  interruption via `requestInterruption()`, and invalidates its `CancellationToken`. Emits
  an `INFO` log `library_presenter_operation_cancelling`. Returns `True` if active and
  cancelled, `False` otherwise.
- **Bulk Cancellation (`cancel_all_operations(timeout_ms: int | None = None) -> bool`)**:
  Iterates all running workers, resolves each worker's grace period via
  `self._settings.resolve_cancel_timeout_ms(op, timeout_ms=timeout_ms)`, and calls `worker.cancel()`
  on every running worker before waiting. Workers with `resolved_ms <= 0` are cancelled
  asynchronously without blocking. Workers with `resolved_ms > 0` are joined via
  `adaptive_thread_join` against per-operation deadlines anchored to a shared
  `cancel_started = time.monotonic()` timestamp (`cancel_started + resolved_ms / 1000.0`), bounding
  total wait to `max(resolved_ms)` rather than `sum(resolved_ms)`. Returns `True` if all workers
  terminated cleanly within their grace periods (or if no workers were running), `False` if any
  worker remained running after its grace period elapsed.
- **Presenter Teardown (`teardown(timeout_ms: int | None = None) -> None`)**:
  Idempotently disposes the presenter (guarded by `self._torn_down`). Emits `INFO` log
  `library_presenter_teardown_started timeout_ms=... active_ops=...` using `timeout_ms` when
  provided or `self._settings.cancel_timeout_ms` when `None`. Invokes
  `all_joined = self.cancel_all_operations(timeout_ms=timeout_ms)`, notifies views by emitting
  `operation_state_changed(lib_id, op, False)` for remaining operations, clears
  `_active_operations` and `_workers`, and emits `INFO` log
  `library_presenter_teardown_completed all_joined=...`.
- **Convenience Alias (`close(timeout_ms: int | None = None) -> None`)**:
  Delegates directly to `teardown(timeout_ms=timeout_ms)`.
- **Settings Property (`settings -> LibraryPresenterSettings`)**:
  Read-only property exposing the presenter's immutable cancellation grace-period configuration.
- **Lifecycle Property (`is_torn_down -> bool`)**:
  Read-only boolean property indicating whether `teardown()` has executed.

### Dialog Close-Path Wiring

`LibraryManagerDialog` overrides `closeEvent` and `reject`:

- **`closeEvent(self, event: QCloseEvent) -> None`**:
  Sets `self._closing = True`, `self._torn_down = True`, and stops `self._cancel_status_timer`, then
  calls `self.presenter.teardown()` and passes the event to `super().closeEvent(event)`. Ensures
  window [X] buttons or system close actions cooperatively terminate background operations and
  prevent post-close UI updates.
- **`reject(self) -> None`**:
  Sets `self._torn_down = True`, stops `self._cancel_status_timer`, invokes
  `self.presenter.teardown()` if not already closing, then delegates to `super().reject()`.
  Guarantees Escape key dismissal or cancel button triggers clean presenter teardown.

### Transient Cancellation Status Notification (PYPOST-1528)

`LibraryManagerDialog` surfaces cooperative operation cancellations as a transient inline banner in
the details panel rather than a blocking modal dialog:

- **Bound-Slot Wiring**: Connects `self.presenter.operation_cancelled` to the bound method slot
  `_on_operation_cancelled(self, operation: str)` and `self._cancel_status_timer.timeout` to
  `_clear_cancel_status(self)` (avoiding lambdas that would pin the dialog or presenter in memory).
- **Details Panel Helpers**: `LibraryDetailWidget.show_cancelled_status(message: str)` sets
  `progress_label` to `"Cancelled <op>."` (with underscores replaced by spaces, or
  `"Operation cancelled."` if `operation` is empty/whitespace), and
  `LibraryDetailWidget.clear_cancelled_status()` clears `progress_label`.
- **Single-Shot Auto-Clear Timer**: `LibraryManagerDialog` defines
  `CANCEL_STATUS_TIMEOUT_MS = 4000` and starts a parented single-shot `QTimer(self)`
  (`_cancel_status_timer`) on each cancellation. Starting a new operation
  (`_on_operation_state_changed` with `active=True`) or changing/clearing selection
  (`_on_library_selected`, `_on_selection_cleared`) stops `_cancel_status_timer` so a prior
  cancellation timer cannot clear a newly started operation's progress text.
- **Teardown Guards**: Both `_on_operation_cancelled` and `_clear_cancel_status` return early when
  `self._torn_down` is `True` or `not shiboken6.isValid(self)`, safely ignoring late signals or
  timer callbacks during/after dialog teardown (including headless tests where `isVisible()` is
  `False`).

### Signal Wiring and Late Signal Suppression

- **Worker Signal Connection**:
  In `run_operation_async()`, `worker.operation_cancelled` is connected to
  `_worker_cancelled(key)`. When a worker cooperatively cancels, `_worker_cancelled` invokes
  `self.finish_operation(*key)` to release the `(library_id, operation)` admission lock, records
  metrics, and emits `operation_cancelled` (`Signal(str)`) and
  `operation_cancelled_for_library` (`Signal(str, str)`).
- **Late Result and Error Suppression**:
  When `self._torn_down` is `True`, `_worker_succeeded` and `_worker_failed` immediately return
  after calling `finish_operation(*key)`. View-facing signals (`operation_completed`,
  `operation_completed_for_library`, `operation_failed`, `operation_failed_for_library`,
  `operation_blocked`), cache updates, and modal error popups are strictly suppressed, preventing
  stale UI updates or error dialogs against dismissed widgets. `_worker_failed` also avoids
  logging `library_operation_failed` at `ERROR` level when torn down, suppressing false alerts.

---

## Observability

The presenter emits structured `INFO`, `WARNING`, and `ERROR` events. Context is sanitized via
`self._safe_operation_id()`; paths and URLs are emitted as opaque SHA-256 hashes
(`opaque-<digest>`), and credentials, Git URLs, and file contents are excluded.

### Structured Log Events

- `library_operation_started library_id=%s operation=%s`: operation admitted and started.
- `library_operation_completed library_id=%s operation=%s`: operation succeeded.
- `library_operation_blocked library_id=%s operation=%s`: operation blocked by safety guard.
- `library_operation_rejected library_id=%s operation=%s`: concurrent operation rejected.
- `library_operation_failed library_id=%s operation=%s error_type=%s`: operation failed.
- `library_presenter_operation_cancelling library_id=%s operation=%s timeout_ms=%d` (`INFO`):
  cancellation requested with the resolved per-operation grace period.
- `library_presenter_operation_cancel_timeout library_id=%s operation=%s timeout_ms=%d` (`WARNING`):
  a worker with `resolved_ms > 0` did not exit before its grace period expired.
- `library_presenter_operation_cancelled library_id=%s operation=%s` (`INFO`):
  cooperative abort completed.
- `library_presenter_teardown_started timeout_ms=%d active_ops=%d` (`INFO`):
  presenter teardown begun (logs explicit `timeout_ms` or `settings.cancel_timeout_ms`).
- `library_presenter_teardown_completed all_joined=%s` (`INFO`):
  presenter teardown and collection cleanup completed, reporting whether all workers joined.
- `library_dialog_cancel_status_shown operation=%s timeout_ms=%d` (`DEBUG`):
  transient cancellation banner displayed in `LibraryDetailWidget.progress_label` and single-shot
  clear timer started.
- `library_dialog_cancel_status_skipped reason=torn_down operation=%s` (`DEBUG`):
  `operation_cancelled` signal ignored because `_torn_down` is `True` or `shiboken6.isValid(self)`
  is `False`.
- `library_dialog_cancel_status_cleared` (`DEBUG`):
  transient cancellation banner cleared after `CANCEL_STATUS_TIMEOUT_MS` elapsed.

### Metrics Tracking

The existing metrics stack exposes `gui_library_operations_total{operation,outcome}`:
- **Operations**: `refresh`, `check_dirty`, `pull`, `commit`, `push`, `commit_and_push`,
  `switch_branch`, `list_branches`, `clone`, `connect`, `disconnect`, and `delete`.
- **Outcomes**: `started`, `success`, `failure`, `blocked`, `rejected`, and `cancelled`.
- Outcome `"cancelled"` is tracked in `_operation_cancelled` via
  `self._metrics.track_gui_library_operation(operation, "cancelled")` and allowlisted in
  `_LIBRARY_OPERATION_OUTCOMES` in `pypost/core/metrics_registry.py`.

---

## Usage and API

Open **Collection Libraries** from the main-window Library Manager button or menu action. Select
a row to inspect its manifest, status, collections, and exact local path. Use **Connect** to
register an existing manifest directory, **Clone** to create a managed copy, **Refresh** to
recheck status, **Copy path** to copy the exact directory, and **Disconnect** to forget a
connection without deleting its files. **Delete** is offered only for cloned rows and always
requires explicit confirmation before removing the managed copy. Canceling any add, disconnect,
or delete dialog before submission leaves the connection record and local files unchanged.

### Presenter Entry Points

- **Data Loading**: `load_libraries()`, `select_library(library_id, refresh=True)`
- **Asynchronous Operations**:
  - `connect_local_library_async(path: Path) -> bool`
  - `clone_library_async(url: str, library_id: Optional[str], ...) -> bool`
  - `refresh_status_async(library_id: str) -> bool`
  - `check_dirty_async(library_id: str) -> bool`
  - `pull_library_async(library_id: str, auth: Optional[GitAuthConfig]) -> bool`
  - `commit_library_async(library_id: str, message: str, files, auth) -> bool`
  - `commit_and_push_async(library_id: str, message: str, files, auth) -> bool`
  - `switch_branch_async(library_id: str, branch_name: str) -> bool`
  - `disconnect_library_async(library_id: str) -> bool`
  - `delete_library_async(library_id: str, confirmed: bool) -> bool`
- **Cancellation & Lifecycle**:
  - `cancel_operation(library_id: str, operation: str) -> bool`
  - `cancel_all_operations(timeout_ms: int | None = None) -> bool`
  - `teardown(timeout_ms: int | None = None) -> None`
  - `close(timeout_ms: int | None = None) -> None`
  - `settings -> LibraryPresenterSettings`
  - `is_torn_down -> bool`

Keep service calls behind `LibraryManagerService` when adding a new manager action so
registered directories continue to use path-aware Git methods.

---

### Library message helpers

`LibraryManagerDialog`, `LibraryCloneDialog` and `LibraryCommitPushDialog` use
`pypost.ui.collection_item_dialogs` for message text, buttons and defaults.
Keep selection, clipboard writes and action eligibility in the calling dialog.
Pass only the safe title and description returned by the presenter to
`show_library_failure`. No additional settings are required.

```python
from pypost.ui import collection_item_dialogs as messages

if messages.confirm_library_disconnect(self, name, source, path):
    self.presenter.disconnect_library_async(library_id)
```

Both `confirm_library_disconnect` and `confirm_library_delete` default to No
and return true only for Yes. If a completion notice is missing, verify that
the operation succeeded and its key appears in `_LIBRARY_COMPLETIONS`. Unknown
operations remain silent. Run the compatibility and ownership checks with
`make test PYTEST_ARGS="tests/test_library_dialog_messages.py tests/test_library_dialog_ownership.py"`.

## Configuration

`LibraryConnectionStore` writes the atomic connection registry to
`~/.pypost/library_connections.json` by default. Managed Git clones live under
`~/.pypost/libraries` unless `GitLibraryService(base_dir=...)` is injected. A clone ID must be
a single non-empty path component; absolute and traversal IDs are rejected before Git runs. The
application passes its configured metrics manager into the Library Manager presenter; isolated
tests may use the no-op metrics implementation.

### Presenter Cancellation Grace Periods (`LibraryPresenterSettings`)

`LibraryPresenterSettings` (`pypost.ui.presenters.library_presenter`) is an immutable
`@dataclass(frozen=True)` value object injected into `LibraryPresenter(..., settings=...)`
(defaulting to `LibraryPresenterSettings()`):

- **`DEFAULT_CANCEL_TIMEOUT_MS = 1000`**: Built-in fallback grace period in milliseconds.
- **`cancel_timeout_ms: int = DEFAULT_CANCEL_TIMEOUT_MS`**: Default join grace period applied
  when no explicit `timeout_ms` or per-operation override is supplied.
- **`operation_cancel_timeouts_ms: Mapping[str, int]`**: Optional per-operation overrides (for
  example `{"clone": 2500, "refresh": 0}`), defensively wrapped in `types.MappingProxyType`.

**Precedence (`resolve_cancel_timeout_ms(operation, timeout_ms=None)`)**:

1. Explicit caller `timeout_ms` (when `timeout_ms is not None`; values `<= 0` cancel
   asynchronously without waiting).
2. Per-operation override (`operation_cancel_timeouts_ms[operation]`).
3. Configured presenter default (`cancel_timeout_ms`).
4. Built-in fallback (`DEFAULT_CANCEL_TIMEOUT_MS`, 1000 ms).

**Validation**:

- `cancel_timeout_ms` and values in `operation_cancel_timeouts_ms` must be non-negative `int`s
  (excluding `bool`); invalid types or negative values raise `ValueError`.
- Keys in `operation_cancel_timeouts_ms` must be non-empty strings.
- Call-time `timeout_ms` in `cancel_all_operations`, `teardown`, and `close` must be `None` or
  an `int` (excluding `bool`); `<= 0` is permitted at call time for non-blocking cancellation.

---

## Troubleshooting

- **Missing manifest after a successful operation**. `refresh_manifest` emits `None`
  for known file and manifest errors. Check the [reader diagnostics](library_manifest_and_overlay.md#malformed-input-at-the-reader-boundary)
  before retrying an already completed pull, switch or clone.
- **Worker failed during preflight**. `guard_operation` blocks on expected Git or
  input failures. Unexpected defects reach the worker failure signal before the
  pull or branch switch runs. A status refresh failure leaves the row visible.
  Use the safe traceback in `library_status_refresh_failed` to locate the fault.
- **Stale row after clone deletion**. In the legacy store-backed path, the clone
  and connection can already be gone when overlay removal fails. An OS error
  emits `library_overlay_delete_failed`. Other errors propagate. Verify the
  filesystem and call `load_libraries()` to rebuild the list before taking further action.
- **Offline / Stale**: the local directory is readable but the remote probe failed. Local
  branch and dirty facts are retained; check connectivity and refresh.
- **Unavailable**: the path, manifest, or declared collection file cannot be read. The detail
  panel shows `Status unavailable` rather than claiming the tree is clean.
- **Invalid**: the manifest is missing, malformed, or references absent collection files.
  Correct the manifest or collection files and refresh.
- **Pull or checkout blocked**: commit or stash the listed local changes first; the manager
  does not discard dirty work automatically.
- **Clone validation/registration failure**: the newly created managed directory is removed
  before the diagnostic is returned. If cleanup fails, inspect the error log by event name and
  exception type; credentials and paths are not emitted by the manager's event.
- **Baseline test failures**: consult the PYPOST-1261 and PYPOST-1262 links in Testing &
  Verification below before changing unrelated parser, Qt, audit, or Make lifecycle code.

---

## Automation Identities (`pypost.ui.widget_ids`)

| Identifier Constant | Value | Description |
| --- | --- | --- |
| `LIBRARY_MANAGER_BUTTON` | `pypost_library_manager_button` | Top-bar Library Manager button |
| `LIBRARY_MANAGER_DIALOG` | `pypost_library_manager_dialog` | Main Library Manager window |
| `LIBRARY_LIST` | `pypost_library_list` | Connected libraries list widget |
| `LIBRARY_CLONE_BUTTON` | `pypost_library_clone_button` | Button to open clone dialog |
| `LIBRARY_PULL_BUTTON` | `pypost_library_pull_button` | Button to trigger sync/pull |
| `LIBRARY_COMMIT_PUSH_BUTTON` | `pypost_library_commit_push_button` | Open commit & push dialog |
| `LIBRARY_SWITCH_BRANCH_BUTTON` | `pypost_library_switch_branch_button` | Open branch switcher |
| `LIBRARY_DELETE_BUTTON` | `pypost_library_delete_button` | Button to remove library |
| `LIBRARY_DIRTY_BADGE` | `pypost_library_dirty_badge` | Working tree clean/dirty badge |
| `LIBRARY_BRANCH_BADGE` | `pypost_library_branch_badge` | Active Git branch badge |
| `LIBRARY_SYNC_BADGE` | `pypost_library_sync_badge` | Ahead/behind sync status badge |
| `LIBRARY_COLLECTIONS_LIST` | `pypost_library_collections_list` | Bundled collections list widget |
| `LIBRARY_CLONE_DIALOG` | `pypost_library_clone_dialog` | Clone repository dialog |
| `LIBRARY_COMMIT_PUSH_DIALOG` | `pypost_library_commit_push_dialog` | Commit & push dialog |
| `LIBRARY_DIRTY_PULL_WARNING_DIALOG` | `pypost_library_dirty_pull_warning_dialog` | Pull guard |
| `LIBRARY_BRANCH_SWITCH_DIALOG` | `pypost_library_branch_switch_dialog` | Branch switcher dialog |

---

## Testing & Verification

- `tests/test_pypost_1528_cancel_status_notification_repro.py`: PYPOST-1528 coverage for
  `LibraryManagerDialog._on_operation_cancelled` bound-slot wiring, `LibraryDetailWidget`
  `show_cancelled_status` / `clear_cancelled_status`, `CANCEL_STATUS_TIMEOUT_MS` single-shot timer
  auto-clear and new-operation preemption, and `_torn_down` / `shiboken6.isValid` close-path
  guards.
- `tests/test_pypost_1527_cancel_grace_period_repro.py`: PYPOST-1527 coverage for
  `LibraryPresenterSettings` validation and precedence, per-operation and default grace periods,
  explicit `timeout_ms` overrides, zero-ms async cancellation, concurrent multi-operation
  deadlines, `teardown`/`close` integration, and timeout warning logs.
- `tests/test_library_presenter_cancel_repro.py`: Comprehensive PYPOST-1497 test suite verifying
  presenter cooperative cancellation (`cancel_operation`, `cancel_all_operations`), teardown
  lifecycle (`teardown`, `close`), admission release, signal emissions (`operation_cancelled`,
  `operation_cancelled_for_library`), `LibraryManagerDialog` close-path hooks (`closeEvent`,
  `reject`), late result and error suppression, caplog contracts, and Prometheus metrics. Has a
  module-level 30-second timeout marker (`pytestmark = pytest.mark.timeout(30)`).
- `tests/test_ui_library_manager_pypost_1278_repro.py`: Focused PYPOST-1278 coverage for rows,
  filtering/sorting, stale status, source-safe lifecycle, clone cleanup, async admission,
  observability, and path redaction. Has a 30-second timeout marker.
- `tests/test_ui_library_manager_repro.py`: Repro coverage for models, widget IDs, presenter
  dirty guards, and two-way commit/push flow.
- `tests/test_ui_library_manager.py`: Comprehensive test suite verifying all dialog actions,
  hybrid authentication mode forms, branch selection, and presenter signals.

Run the focused checks through the repository Make targets:

```bash
make test PYTEST_ARGS='tests/test_library_presenter_cancel_repro.py tests/test_ui_library_manager_pypost_1278_repro.py tests/test_ui_library_manager.py tests/test_ui_library_manager_repro.py -q'
make lint
make typecheck
```

When a clone succeeds at Git level but manifest validation or registry registration fails, the
manager removes the newly created managed directory before re-raising the diagnostic. If this
cleanup itself fails, the event is logged by type only and the original failure remains the
user-facing error.

Known unrelated baseline issues remain tracked in
[PYPOST-1261](https://pypost.atlassian.net/browse/PYPOST-1261) (nested-expression diagnostics,
Qt SIGSEGV, and audit snapshot) and
[PYPOST-1262](https://pypost.atlassian.net/browse/PYPOST-1262) (load-sensitive Make lifecycle
timeouts). Do not duplicate or fix those issues while changing the Library Manager.
