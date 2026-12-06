# GUI Testing (Qt / PySide6)

## Overview

PyPost desktop UI tests run headlessly in CI and locally using Qt's **offscreen** platform and a
module-scoped `QApplication` fixture. The project does **not** depend on the `pytest-qt` package;
tests invoke widget methods and read properties directly.

## Prerequisites

- Virtualenv with app and test dependencies (`make install`).
- `QT_QPA_PLATFORM=offscreen` — set automatically in `tests/conftest.py` and `make test`.

On Linux CI without a display, offscreen is sufficient; Xvfb is optional and not required by this
project.

## Architecture

| Component | Role |
| --- | --- |
| `tests/conftest.py` | Sets offscreen platform at module load; **defers PySide6 import until `qapp`** (PYPOST-926); enforces per-test timeouts |
| Module `pytestmark` | `pytest.mark.timeout(60)` (or 120 for heavy e2e) |
| `qapp` fixture | Imports `QApplication` on first use; `QApplication.instance() or QApplication([])`, scope `module` |
| Widget under test | Constructed in test; closed in `finally` block |

Representative modules:

| Module | Focus |
| --- | --- |
| `tests/test_env_dialog.py` | Environment dialog widgets and MCP toggle |
| `tests/test_settings_dialog.py` | Settings form fields, alert auth, retryable codes save validation (PYPOST-444) |
| `tests/test_settings_encryption_migration_ui.py` | Migration buttons and QMessageBox delegation |
| `tests/test_new_variable_flow_integration.py` | ResponseView → EnvPresenter signals |
| `tests/test_response_view_search.py` | Response body search bar (PYPOST-365) |
| `tests/test_response_view_context_menu.py` | Response body context menu (PYPOST-164) |
| `tests/test_response_search_flow_integration.py` | RequestTab search flow (PYPOST-357) |

## Writing a GUI Test

### Shared `qapp` — two valid consumers (PYPOST-830 / PYPOST-884 / PYPOST-885 / PYPOST-886)

All Qt tests must obtain the process singleton from `tests/conftest.py`. Do **not**
create a module-local `QApplication` in `setUpClass` (or a duplicate local
`def qapp()`). Two request styles are supported:

| Style | When to use | Examples |
| --- | --- | --- |
| Fixture parameter `qapp` | Plain pytest / non-`TestCase` | Responsiveness, gateways, H3 stress, widgets |
| `@pytest.mark.usefixtures("qapp")` | `unittest.TestCase` | Workers, presenters, editors |

Suite-wide alignment (PYPOST-886) removed remaining local lifecycles. Regression
guard: `tests/test_suite_qapp_alignment.py`. Gateway free-function style guard:
`tests/test_gateway_qapp_free_function_style.py` (PYPOST-885).

Reference surfaces (non-exhaustive):

- `tests/test_env_storage_responsiveness.py` — free functions + `qapp`
- `tests/test_environment_storage_gateway.py` — free functions + `qapp` (PYPOST-885)
- `tests/test_collection_storage_gateway.py` — free functions + `qapp` (PYPOST-885)
- `tests/test_storage_gateway_h3_stress.py` — free functions + `qapp` (PYPOST-885)
- `tests/test_collection_storage_worker.py` — `usefixtures("qapp")` (PYPOST-884)
- `tests/test_env_presenter.py` / `tests/test_tabs_presenter.py`
- `tests/test_code_editor.py` / `tests/test_request_editor_*.py`
- `tests/test_mcp_controls_presenter.py` — free functions + `qapp` (verified
  aligned, PYPOST-1110; fix had already landed via unrelated commit 494eb857 /
  PYPOST-1176)

Free-function style (preferred for new plain pytest modules):

```python
import pytest

pytestmark = pytest.mark.timeout(120)


def test_load_async_emits_load_completed(qapp):
    # QApplication provided by shared fixture parameter
    ...
```

`unittest.TestCase` style (when keeping TestCase):

```python
import unittest

import pytest

pytestmark = pytest.mark.timeout(120)


@pytest.mark.usefixtures("qapp")
class TestCollectionStorageWorker(unittest.TestCase):
    def test_load_finished(self):
        # QApplication already provided by shared fixture
        ...
```

Plain pytest class (parameter style):

```python
import pytest

pytestmark = pytest.mark.timeout(60)

from pypost.ui.widgets.response_view import ResponseView


class TestMyWidget:
    def test_behavior(self, qapp):
        widget = ResponseView()
        try:
            widget.body_view.setPlainText("sample")
            # assert on labels, models, or mocked dialogs
        finally:
            widget.close()
```

For **unparented export UI roots** (environment / collection export suites), `close()` alone
is not enough: drain DeferredDelete with
[`dispose_qt_root`](export_ui_qt_dispose.md) while `qapp` is alive, or workers can SIGSEGV
after the last `PASSED` line (PYPOST-1315). The negative control
`test_incomplete_env_dispose_without_deferred_delete_drain_leaves_live_widget` in
`tests/test_environment_export_ui_teardown_repro.py` verifies that omitting the
`DeferredDelete` drain leaves `EnvironmentListWidget` alive (PYPOST-1480).

Similarly, `ActivatedWindow.__exit__` (`tests/helpers/qt_activation.py`) delegates teardown
to `dispose_qt_root` so `DeferredDelete` events are drained synchronously when the context
manager exits (PYPOST-1478).

### Dialog lifetime rule: bound slots and `dispose_qt_root` (PYPOST-1441)

1. **Never capture `self` in a Qt signal-connection `lambda`.**
   A Qt signal connection holds a reference to the callable that Python's cyclic garbage
   collector cannot traverse. If a dialog connects a signal from an owned child or presenter
   to `lambda ...: self.<method>(...)`, the Qt connection pins the closure, which pins `self`,
   which pins the presenter — preventing both from ever being released.
   - **Rule**: Connect signals to bound slot methods on the widget/dialog (for example
     `self.presenter.manifest_loaded.connect(self._on_manifest_loaded)` in
     `pypost/ui/dialogs/library_dialogs.py`), never to a `lambda` that captures `self`.
   - **Test-side corollary**: When monkeypatching methods in lifetime tests, patch on the
     class (e.g., `mp.setattr(LibraryPresenter, "teardown", ...)`), not on an instance with
     a closure that captures the instance.
2. **Dispose dialogs in fixture teardown with `dispose_qt_root`.**
   In UI test modules that construct dialogs (such as `tests/test_ui_library_manager.py`),
   collect created dialogs in a `qt_roots` fixture and dispose them newest-first in
   teardown via `dispose_qt_root(roots.pop(), qapp)` while `qapp` is still alive.
3. **Audit surviving `Library*` roots.**
   `tests/helpers/qt_root_audit_plugin.py` hooks `pytest_runtest_teardown` and inspects
   `QApplication.topLevelWidgets()` with `shiboken6.isValid(widget)`. Any surviving
   `Library*` widget causes `pytest_sessionfinish` to write
   `SURVIVING_QT_ROOTS detected after fixture teardown:` to `stderr` and fail the session.
   `tests/test_pypost_1441_failing_repro.py` runs `tests/test_ui_library_manager.py` with
   `-p tests.helpers.qt_root_audit_plugin` to enforce this contract.

### Tab/presenter lifetime, `removeTab` cleanup, and `shiboken6.isValid` guards (PYPOST-1442)

1. **Use bound slots and widget-owned relay signals in `TabsPresenter` (`PYSIDE-2299`).**
   Connecting a child widget signal to a `lambda` that captures `self` pins `TabsPresenter`,
   its `QTabWidget`, and every tab in Qt's C++ connection table where Python's cyclic GC
   cannot collect them.
   - `TabsPresenter.__init__` connects `self._header.new_tab_requested` to the bound slot
     `self._on_new_tab_requested`.
   - `RequestTab` defines `send_requested`, `save_requested`, and `save_as_requested` relay
     signals (`Signal(object, object)`) emitted by its own bound slots
     (`_on_editor_send_requested`, `_on_editor_save_requested`, `_on_editor_save_as_requested`),
     and `TabsPresenter._wire_tab_signals` connects those relay signals to bound slots
     (`_on_tab_send_requested`, `_on_tab_save_requested`, `_on_tab_save_as_requested`).
2. **Detach and schedule deletion after `QTabWidget.removeTab()`.**
   `QTabWidget.removeTab(index)` removes the page from the tab bar without deleting it, leaving
   the page parented to `qt_tabwidget_stackedwidget`. In
   `pypost/ui/presenters/tabs_presenter_request_close.py` (`close_tabs_for_request_ids`), after
   `presenter._tabs.removeTab(index)`, check `isinstance(tab, RequestTab) and shiboken6.isValid(tab)`,
   then call `tab.setParent(None)` and `tab.deleteLater()`.
3. **Guard `QObject` / widget access with `shiboken6.isValid(...)` in event filters and teardown-reachable methods.**
   During `QTabWidget` / widget destruction (`dispose_qt_root`), `viewport()` can deliver
   teardown events after the parent C++ object is invalidated while `bool(self.code_view)` is
   still `True`. `ResponseMaskController` (`pypost/ui/widgets/response_mask_controller.py`) guards
   `eventFilter`, `clear`, `clear_spans`, and `update_visual_formats` with
   `shiboken6.isValid(self)` and `shiboken6.isValid(self.code_view)` before accessing
   `self.code_view` or `self.code_view.viewport()`.
4. **Configure audited root prefixes via `QT_ROOT_AUDIT_PREFIXES`.**
   `tests/helpers/qt_root_audit_plugin.py` reads `QT_ROOT_AUDIT_PREFIXES` (comma-separated
   widget class-name prefixes, defaulting to `Library` when unset or empty).
   `tests/test_pypost_1442_failing_repro.py` runs `tests/test_delete_open_tabs_integration.py`
   with `QT_ROOT_AUDIT_PREFIXES=QTabWidget,QWidget` to verify 0 surviving top-level roots after
   fixture teardown, while `tests/test_pypost_1441_failing_repro.py` continues to use the
   default `Library` prefix.

### Patterns

- **Dialogs**: patch `QMessageBox` / `QInputDialog` at the module that shows them.
- **Metrics**: pass `metrics=MagicMock()` and assert `track_*` calls.
- **Storage / services**: `MagicMock(spec=...)` or helpers under `tests/helpers/`.
- **Event loop**: prefer calling slot methods directly; for polling use bounded waits (see
  § Bounded nested `QEventLoop` waits below). Use the shared `qapp` fixture — do not create a
  second module-local `QApplication` (including via `setUpClass`).

### Bounded nested `QEventLoop` waits (PYPOST-823 / PYPOST-827 / PYPOST-828 / PYPOST-1320)

Waiting for `QThread` queued signals with a nested `QEventLoop.exec()` is fine **only** if the
wait is guaranteed to return to Python on a wall-clock deadline. A QTimer-only timeout is not
enough: if timer slots never run, `exec()` stays in Qt C++ and `pytest-timeout` SIGALRM cannot
interrupt it (multi-minute stalls past the module timeout until SIGTERM).

Shared hang-resistant wait: `tests.helpers.process_until.process_until`
(`tests/helpers/process_until.py`). Use it for any nested-`exec()` wait that must finish on a
wall-clock deadline.

| Defense | Role |
| --- | --- |
| Qt poll `QTimer` (10 ms) | Checks the predicate and pumps the nested loop |
| `time.monotonic()` deadline | Deadline independent of timer tick delivery |
| Shared deadline scheduler + posted quit | Module-scoped daemon arms |
| | `QTimer.singleShot(0, loop, loop.quit)` on the GUI |
| | thread if poll dies (no per-wait `Timer.start`; |
| | PYPOST-1320) |

The posted-quit backstop is armed through a **module-scoped** `_DeadlineScheduler` in
`process_until.py`: one long-lived daemon thread (`process-until-deadline`) owns a cancellable
deadline heap. Each wait enqueues/cancels under a `Condition`; it does **not** call
`threading.Timer.start` (or `Thread.start`) on the per-wait hot path. That avoids the historical
hang where the GUI thread blocked in `Timer.start` / `_started.wait` while a `QThread` held
logging limbo mid-`logger.error(..., exc_info=True)`.

**Bootstrap (first wait only):** the first `process_until` in a worker process starts the daemon
via `Thread.start`. Later arms only enqueue. Contended first-wait scenarios are rare after
process warm-up; hang-regression and watchdog coverage exercise the hot path after bootstrap.

Contract:

1. Exit when `predicate()` is true **or** the wall-clock deadline passes.
2. Assert with a clear message on deadline (do not hang).
3. Keep `pytest.mark.timeout` (default signal method). Do **not** use `method="thread"` for
   Qt event-loop tests.
4. Prefer shared `qapp` from `tests/conftest.py` (parameter or
   `usefixtures("qapp")` on `TestCase` — see § Shared `qapp` above).
5. Keep `use_poll_timer=False` hang-regression: posted quit alone must still exit near
   `timeout_ms` when Qt poll timers never run.

#### Timeout diagnostics (PYPOST-828)

On deadline with the predicate still false, `process_until` raises `AssertionError` with a
**neutral** reason (no env-biased signal names) plus an optional lazy snapshot:

```text
condition not met within {timeout_ms}ms
(wall-clock deadline; predicate still false)[; <timeout_detail>]
```

| API | Role |
| --- | --- |
| `timeout_detail: Callable[[], str] \| None` | Evaluated **only on timeout**; appended after `; ` |
| `format_storage_async_timeout_detail(...)` | Formats `busy=` / `pending=` and optional |
| | `worker_running=` / `worker_operation=` (omit `None`) |
| `gateway_timeout_detail(gateway)` | One-liner lazy snapshot for gateway waits; |
| | includes `worker_operation=` when the worker |
| | exposes string `_operation` (env load/save; |
| | PYPOST-878). Collection load-only workers omit it. |

Rules:

- **Gateway** load/save waits: pass busy/pending (use `gateway_timeout_detail`).
- **Env gateway** timeouts may also show `worker_operation=load|save` when a
  worker is attached (PYPOST-878).
- **Collection gateway** waits stay without `worker_operation=` (load-only;
  no `_operation` attribute).
- **Worker-only** waits: optional `worker_running` (busy/pending omitted).
  Keep a **local** helper (see `tests/test_collection_storage_worker.py`) until
  a second worker-only consumer appears; do not extract a shared
  `worker_timeout_detail` into `process_until.py` for a single module
  (PYPOST-879 YAGNI deferral).
- **Hang-regression** / no domain context: omit `timeout_detail`; default text is enough.
- Detail failures never mask the timeout (`timeout_detail failed: ...` note) and never
  extend the hang-defense deadline.

Example (gateway wait):

```python
from tests.helpers.process_until import gateway_timeout_detail, process_until

process_until(
    lambda: spy.count() >= 1 or fail_spy.count() >= 1,
    timeout_ms=10_000,
    timeout_detail=gateway_timeout_detail(gateway),
)
```

Example failure text (env gateway with active save worker):

```text
condition not met within 10000ms (wall-clock deadline; predicate still false);
busy=True pending=True worker_running=True worker_operation=save
```

Focused diagnostic tests: `tests/test_process_until_diagnostics.py`.

Hang-regression coverage in `tests/test_env_storage_responsiveness.py`:

- `test_process_until_exits_on_wall_clock_deadline`
- `test_process_until_exits_via_posted_quit_without_poll_timer`

Watchdog / limbo coverage (PYPOST-1320) in `tests/test_process_until_watchdog_repro.py`:

- `test_process_until_exits_near_deadline_under_qthread_exc_info` — wait finishes within
  ~2×`timeout_ms` while a QThread holds limbo mid-`exc_info` logging (proves no per-wait
  `Timer.start` on the hot path)

Modules that use the shared helper (PYPOST-827 / PYPOST-828 / PYPOST-877):

- `tests/test_env_storage_responsiveness.py` — `qapp` parameter
- `tests/test_environment_storage_gateway.py` — `qapp` parameter (PYPOST-885)
- `tests/test_collection_storage_gateway.py` — `qapp` parameter (PYPOST-885)
- `tests/test_collection_storage_worker.py` — `usefixtures("qapp")` (PYPOST-884)
- `tests/test_env_presenter.py` — `usefixtures("qapp")` (PYPOST-886); async-load
  encryption refresh wait and hang-exit proof use shared `process_until`
  (PYPOST-877)
- `tests/test_qthread_lifecycle_integration.py` — `qapp` parameter (PYPOST-1522);
  native `QThread` subclass/`moveToThread` lifecycle, `adaptive_thread_join`/
  `AdaptiveJoinPolicy`, native Qt event-loop signal delivery, stale signal
  suppression, and `ManifestDiscoveryWorker`/`CollectionFetchWorker`/
  `ImportCollectionVariablesDialog` teardown with `dispose_qt_root`

H3 worker-lifecycle canary (PYPOST-829): `tests/test_storage_gateway_h3_stress.py`
(≥200 rapid cycles + GC per gateway; free functions + `qapp`, PYPOST-885).
Prefer isolation when triaging native crashes.

Save-completed + QComboBox GC canary (PYPOST-883):
`tests/test_pypost_883_save_async_gc_probe.py` (≥200 `save_async` →
`process_until` save-completed waits with per-cycle `QComboBox` /
`deleteLater` churn and `gc.collect()` every 25 idle cycles). Kept after
hang investigation closed **not_reproduced** (no product lifecycle harden).
Evidence: `ai-tasks/PYPOST-883/30-findings.md`.

Full-suite re-check after timeout diagnostics (PYPOST-880): focused 828 /
consumer cluster stayed green. A plain `make check` can still stall on
`test_save_async_emits_save_completed` under the default signal timeout
method (nested Qt `exec()`); completing the suite with
`--timeout-method=thread` showed **no PYPOST-828 harness regressions**.
Remaining failures were unrelated SOLID LOC caps and ai-tasks baseline
drift — see `ai-tasks/PYPOST-880/60-tech-debt.md`.

Full-suite re-check after H3 finish-path fix (PYPOST-882): focused gateway
+ responsiveness + H3 stress stayed green (**18 passed**). Same hang-aware
path as PYPOST-880 (`make lint` +
`make test … --timeout-method=thread` + `make verify-ai-tasks`) showed
**no PYPOST-829 finish-path regressions** (1723 passed). Remaining
failures were the same unrelated SOLID LOC caps and ai-tasks baseline
drift — see `ai-tasks/PYPOST-882/60-tech-debt.md`.

### Timeouts

Every test must declare `pytest.mark.timeout`. Use 30–60s for widget tests, 60–120s for
integration/e2e. Do not use `method="thread"` on Qt event-loop tests — see
[do-testing.md](../../.cursor/lsr/do-testing.md). Nested `QEventLoop` waits still need an
internal wall-clock + posted-quit defense (PYPOST-823); the outer timeout is only a backstop
once Python runs again.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `QT_QPA_PLATFORM` | `offscreen` | Headless Qt platform |
| `QT_ROOT_AUDIT_PREFIXES` | `Library` | Comma-separated top-level widget class-name prefixes audited by `tests/helpers/qt_root_audit_plugin.py` |

## Running Tests

Full suite:

```bash
make test
```

Focused GUI modules:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest \
  tests/test_response_view_search.py \
  tests/test_env_dialog.py \
  -v --tb=short
```

## Troubleshooting

| Issue | Solution |
| --- | --- |
| `QApplication` already exists | Use shared `qapp` (param or `usefixtures`); no `setUpClass` app |
| Alignment guard fails | Do not reintroduce local `def qapp()` / `setUpClass` QApplication — see `tests/test_suite_qapp_alignment.py` (PYPOST-886) |
| Segfault combining many large Qt modules | Re-run modules in isolation; shared `qapp` is process-wide (PYPOST-886) |
| Segfault in CI | Ensure offscreen is set before any `PySide6` import |
| Segfault in storage gateway finish | Historical H3 — run `tests/test_storage_gateway_h3_stress.py` in isolation (PYPOST-829) |
| Save-completed stall under widget GC | Probe C canary (PYPOST-883); see `ai-tasks/PYPOST-883/30-findings.md` |
| Full suite stalls on gateway save_async | Known sibling noise (PYPOST-883 / PYPOST-880 / PYPOST-882); not an 828/829 regression — triage with focused modules or temporary `--timeout-method=thread` |
| Hang past module timeout | SIGALRM cannot cut stuck `exec()` — use § Bounded nested waits |
| Timeout assert hard to triage | Pass `timeout_detail` / `gateway_timeout_detail` (PYPOST-828) |
| Test hangs (general) | Add timeout marker; bound waits; prefer `wait_until` (no nested `exec()`) |
| Missing timeout marker | `conftest.py` fails setup — add `pytestmark` or per-function marker |
| ELF `core` file in repo root | Native crash (SIGSEGV), not a Python exception. Delete the file; do not commit. Repo-root `/core` is gitignored. Run tests via `make test` or set `QT_QPA_PLATFORM=offscreen`. If it recurs, capture `lldb -c core --batch -o bt` and file a ticket with Python/PySide6 versions. See [PYPOST-429 investigation](../../ai-tasks/PYPOST-429/investigation-report.md). |
| Large-batch `apply_theme` segfault | Ticketed under epic [PYPOST-1117](https://pypost.atlassian.net/browse/PYPOST-1117): [PYPOST-1212](https://pypost.atlassian.net/browse/PYPOST-1212) (repro), [PYPOST-1213](https://pypost.atlassian.net/browse/PYPOST-1213) (diagnosis), [PYPOST-1214](https://pypost.atlassian.net/browse/PYPOST-1214) (mitigation + CI ownership). See [Large-Batch GUI apply_theme Segfault](gui_batch_segfault.md) for repro procedures, evidence baseline, and pass/fail contrast. |
| Flaky `test_live_collection_tree_missing_option_raises` (parallel `make test`) | Ticketed under epic [PYPOST-1188](https://pypost.atlassian.net/browse/PYPOST-1188): [PYPOST-1215](https://pypost.atlassian.net/browse/PYPOST-1215) (repro), [PYPOST-1216](https://pypost.atlassian.net/browse/PYPOST-1216) (diagnosis), [PYPOST-1217](https://pypost.atlassian.net/browse/PYPOST-1217) (fix). Stabilized in PYPOST-1217 via post-ready event loop flush in `AgentAppSession.start()` and tree realization settlement in `_select_tree()`. See [Testing § Collection tree root cause](testing.md#collection-tree-parallel-flake-root-cause-pypost-1216). |
| UI-wait segfault report | See the PYPOST-1152 note below. |
| Post-PASS worker crash (`SIGSEGV` / `-11` or `SIGBUS` / `-7`) | Run with `PYTHONFAULTHANDLER=1` to capture late `gc.collect()` tracebacks (see below). |

The historical `tests/test_ui_wait.py` segfault report remains unclassified and non-reproduced.
[PYPOST-1152](https://pypost.atlassian.net/browse/PYPOST-1152) recorded 47/47 clean runs across
five invocation shapes: direct `pytest`, `make test PYTEST_ARGS=...`, full-suite embedding,
genuine concurrent multi-subprocess load, and a final standalone rerun. Code review found no
PyPost-owned defect pattern, so the report is not force-fit into the failure classes above.

The existing `tests/test_ui_wait_stress.py` is a green, slow-marked conditional guard for a future
recurrence. Run it with:

```bash
PYTHONFAULTHANDLER=1 make test-slow PYTEST_ARGS='tests/test_ui_wait_stress.py -m slow'
```

A green result means this follow-up remains dormant and requires no action; no PyPost-owned defect
is assumed. If a future run turns red, first preserve each child's stdout and stderr, including
limited Python `faulthandler` diagnostics, before rerunning or interpreting the result. The red
result activates a focused investigation but does not establish a segfault, cause, or ownership.
See [PYPOST-1152 architecture](../../ai-tasks/PYPOST-1152/20-architecture.md) for the evidence
boundary and future-red workflow.

### Capturing post-`pytest_unconfigure` GC crashes (`PYTHONFAULTHANDLER=1`)

In `scripts/run_parallel_tests.py`, each test file runs `pytest.main(...)` in its own
subprocess and exits via `os._exit(code)` (so `atexit` hooks never run). However, pytest
8.4.2 runs `gc.collect()` five times during `unraisableexception` cleanup **after**
`pytest_unconfigure` has already disabled `faulthandler`. A native crash (`SIGSEGV` / `-11`
or `SIGBUS` / `-7`) during those post-unconfigure collection sweeps prints no Python traceback
unless `PYTHONFAULTHANDLER=1` is set in the environment, which causes pytest to keep
`faulthandler` enabled.

To capture diagnostics for an intermittent post-PASS worker crash:

```bash
# Focused single-worker run
PYTHONFAULTHANDLER=1 make test WORKERS=1 PYTEST_ARGS='tests/test_ui_library_manager.py'

# Full parallel suite (the parallel runner forwards environment variables to workers)
PYTHONFAULTHANDLER=1 make test
```

Preserve each failing worker's `stdout` and `stderr` (including any `faulthandler` traceback
and `SURVIVING_QT_ROOTS` diagnostics) before rerunning.

## Agent UI e2e (in-process)

Umbrella guide (setup, tools, identity, golden; **primary packaging** =
broader pack beyond golden via `make test-agent-e2e`, PYPOST-922):
[Agent UI E2E](agent_e2e.md). Environment pack contract (seed, isolation,
fixtures inventory): [Agent E2E Environment Contract](agent_e2e_env.md).

Prefer shared fixtures `agent_e2e_session` / `seeded_agent_e2e_session`
(mark modules `@pytest.mark.agent_e2e`). For launch → ready → shutdown
without `app.exec()`, those fixtures wrap
[`AgentAppSession`](agent_lifecycle.md) (`pypost.agent.lifecycle`). Direct
construction remains valid for multi-session isolation proofs. Smoke
coverage is `tests/test_agent_lifecycle_smoke.py`.

After ready, locate key controls by stable `objectName` values — see
[UI widget identity](ui_identity.md) (`pypost/ui/widget_ids.py`).

Capture a structured visible-UI tree for post-action checks — see
[UI state snapshot](ui_snapshot.md) (`capture_ui_snapshot` /
`AgentAppSession.ui_snapshot()`).

Drive named controls (click / fill / select / send key) — see
[UI action tools](ui_actions.md) (`pypost.agent.ui_actions`).

Wait for async settle conditions after actions — see
[UI settle / wait helpers](ui_wait.md) (`pypost.agent.ui_wait`). Test-only
`tests.helpers.qt_wait.wait_until` re-exports the production poll helper.

Composed golden product flow (Send → response UI) — see
[Agent golden e2e](agent_golden_e2e.md) (`tests/test_agent_golden_e2e.py`).

Product dialog settle after Settings open (timer-before-`exec`,
`activeModalWidget`) — see
[Agent E2E Product Dialog Settle](agent_dialog_settle.md)
(`tests/test_agent_dialog_settle_e2e.py`, PYPOST-919).

Run the broader harness pack (beyond golden) with:

```bash
make test-agent-e2e
```

### WebSocket UI lifecycle tests (PYPOST-1181)

Presenter Connect/Disconnect and TabsPresenter unit tests must stay
hermetic:

- Call `WebSocketSessionController.set_transport_factory(...)` with a
  silent mock **before** `handle_connect()` so Connect never opens live
  sockets / DNS.
- Pass `protocol_picker=...` when constructing `TabsPresenter` so
  close-last-tab never opens a modal picker.

Full guidance: [websocket_ui_client.md](websocket_ui_client.md)
§ Hermetic Connect/Disconnect and TabsPresenter isolation.
Engine DI examples: [websocket_session_engine.md](websocket_session_engine.md) §5.

## References

- [testing.md](testing.md) — suite-wide timeout and MCP testing
- [agent_seed_injection.md](agent_seed_injection.md) — pre-populating session workspace for tests
- [testability.md](testability.md) — RequestService / HTTPClient / MainWindow seams (PYPOST-382)
- [environment_storage_async.md](environment_storage_async.md) — encrypted load/save tests
- [.cursor/lsr/do-testing.md](../../.cursor/lsr/do-testing.md) — agent rules
- [PYPOST-365](https://pypost.atlassian.net/browse/PYPOST-365) — GUI patterns and search tests
- [PYPOST-823](https://pypost.atlassian.net/browse/PYPOST-823) — nested `QEventLoop` hang defense
- [PYPOST-827](https://pypost.atlassian.net/browse/PYPOST-827) — shared `process_until` for siblings
- [PYPOST-828](https://pypost.atlassian.net/browse/PYPOST-828) — richer timeout diagnostics
- [PYPOST-1320](https://pypost.atlassian.net/browse/PYPOST-1320) —
  shared `_DeadlineScheduler` posted-quit backstop (no per-wait `Timer.start`)
- [PYPOST-830](https://pypost.atlassian.net/browse/PYPOST-830) —
  gateway shared `qapp` alignment (initial `usefixtures` on `TestCase`)
- [PYPOST-885](https://pypost.atlassian.net/browse/PYPOST-885) —
  gateway / H3 stress free functions with `qapp` param
- [PYPOST-884](https://pypost.atlassian.net/browse/PYPOST-884) —
  collection storage worker `TestCase` shared `qapp` via `usefixtures`
- [PYPOST-886](https://pypost.atlassian.net/browse/PYPOST-886) —
  suite-wide migrate remaining modules onto shared conftest `qapp`
- [PYPOST-877](https://pypost.atlassian.net/browse/PYPOST-877) —
  env-presenter async-load wait on shared `process_until`
- [PYPOST-883](https://pypost.atlassian.net/browse/PYPOST-883) —
  save-completed + QComboBox GC probe canary (hang not_reproduced)
- [PYPOST-829](https://pypost.atlassian.net/browse/PYPOST-829) —
  storage gateway H3 finish-path `deleteLater` / short wait
- [PYPOST-880](https://pypost.atlassian.net/browse/PYPOST-880) —
  full-suite re-check after PYPOST-828 timeout diagnostics
- [PYPOST-882](https://pypost.atlassian.net/browse/PYPOST-882) —
  full-suite re-check after PYPOST-829 H3 finish-path fix
- [PYPOST-1110](https://pypost.atlassian.net/browse/PYPOST-1110) —
  verified `tests/test_mcp_controls_presenter.py` already aligned with the
  shared conftest `qapp` fixture and guard test; fix had already landed via
  unrelated commit 494eb857 / [PYPOST-1176](https://pypost.atlassian.net/browse/PYPOST-1176)
- [gui_batch_segfault.md](gui_batch_segfault.md) —
  large-batch `apply_theme` segfault deterministic repro and evidence baseline
  ([PYPOST-1212](https://pypost.atlassian.net/browse/PYPOST-1212) /
  [PYPOST-1117](https://pypost.atlassian.net/browse/PYPOST-1117))
- [PYPOST-1442](https://pypost.atlassian.net/browse/PYPOST-1442) —
  tab/presenter bound-slot lifetime, `removeTab` `deleteLater()`, `ResponseMaskController`
  `shiboken6.isValid` guards, and `QT_ROOT_AUDIT_PREFIXES` root auditing
- [PYPOST-1522](https://pypost.atlassian.net/browse/PYPOST-1522) —
  native `PySide6` `QThread` integration and lifecycle test suite
  (`tests/test_qthread_lifecycle_integration.py`) covering `QThread`
  subclass/`moveToThread`, `adaptive_thread_join`/`AdaptiveJoinPolicy`, native Qt
  event-loop signal delivery, stale signal suppression, and worker/dialog teardown
