# PYPOST-1442: Technical Debt Analysis

**Overall Blocker Status**: **0 `BLOCKER` items** (all acceptance criteria in
`ai-tasks/PYPOST-1442/10-requirements.md` are met for Outcome **B — Shown weakness**, and all
tests in `tests/test_delete_open_tabs_integration.py` and `tests/test_pypost_1442_failing_repro.py`
declare explicit `pytest.mark.timeout(...)` markers). All items below are `NON-BLOCKER`.

## Shortcuts Taken

1. **`NON-BLOCKER` — Remaining self-capturing Qt signal lambdas on `WebSocketTab` and `McpClientTab` in `TabsPresenter`**
   - Location: `pypost/ui/presenters/tabs_presenter.py` (line 373 `title_glyph_changed`, lines
     774–780 `_wire_websocket_tab_signals`, lines 782–788 `_wire_mcp_client_tab_signals`).
   - Detail: `TabsPresenter` still connects `WebSocketTab` and `McpClientTab` signals using
     `lambda ..., t=tab: self._handle_*(t, ...)` closures, which hold strong Python closure
     references to `self` inside Qt signal connections (`PYSIDE-2299`) in the same way
     `RequestTab` did prior to PYPOST-1442.
   - Why acceptable for PYPOST-1442: Not exercised by `tests/test_delete_open_tabs_integration.py`
     and outside PYPOST-1442's scope (noted in `ai-tasks/PYPOST-1442/20-architecture.md` under
     *Deliberately not changed*).

2. **`NON-BLOCKER` — `close_workspace_tab` removes non-WebSocket tabs without `deleteLater()`**
   - Location: `pypost/ui/presenters/tabs_presenter_close.py` (`close_workspace_tab`, lines 66–67).
   - Detail: For non-`WebSocketTab` pages (`RequestTab`, `McpClientTab`), `close_workspace_tab`
     calls `presenter._tabs.removeTab(index)` without `tab.setParent(None)` and `tab.deleteLater()`,
     leaving removed pages parented to `qt_tabwidget_stackedwidget` until `QTabWidget` destruction
     (unlike `close_tabs_for_request_ids` in `pypost/ui/presenters/tabs_presenter_request_close.py`).
   - Why acceptable for PYPOST-1442: User-initiated tab close is not exercised by
     `tests/test_delete_open_tabs_integration.py` (noted in `ai-tasks/PYPOST-1442/20-architecture.md`).

3. **`NON-BLOCKER` — Subprocess-based Qt root audit plugin is opt-in per repro test**
   - Location: `tests/helpers/qt_root_audit_plugin.py` (`QT_ROOT_AUDIT_PREFIXES`, default
     `"Library"`) and `tests/test_pypost_1442_failing_repro.py`
     (`test_delete_open_tabs_integration_leaves_no_qt_roots`).
   - Detail: `test_delete_open_tabs_integration_leaves_no_qt_roots` runs
     `tests/test_delete_open_tabs_integration.py` in a child `pytest` subprocess with
     `-p tests.helpers.qt_root_audit_plugin` and `QT_ROOT_AUDIT_PREFIXES=QTabWidget,QWidget`
     rather than enabling root auditing globally across all UI test suites.
   - Why acceptable for PYPOST-1442: Keeps the 4 original tests in
     `tests/test_delete_open_tabs_integration.py` focused and isolates the audit to the in-scope
     integration file.

4. **`NON-BLOCKER` — `PYTHONFAULTHANDLER=1` not enabled by default in test runner**
   - Location: `scripts/run_parallel_tests.py` / `Makefile` (unchanged by PYPOST-1442).
   - Detail: `pytest` 8.4.2 disables `faulthandler` in `pytest_unconfigure` before running
     `gc.collect()` in `unraisableexception` cleanup unless `PYTHONFAULTHANDLER=1` is set in the
     environment. PYPOST-1442 sets `PYTHONFAULTHANDLER=1` in the repro subprocess test rather than
     altering the runner. Already tracked by
     [PYPOST-1586](https://pypost.atlassian.net/browse/PYPOST-1586).

## Code Quality Issues

1. **`NON-BLOCKER` — `RequestTab` relay signals use `Signal(object, object)` with runtime `isinstance` narrowing**
   - Location: `pypost/ui/presenters/tabs_presenter.py` (`RequestTab` lines 98–100;
     `TabsPresenter._on_tab_send_requested`, `_on_tab_save_requested`,
     `_on_tab_save_as_requested` lines 798–808).
   - Detail: To avoid `PYSIDE-2299` closures, `RequestTab` emits `Signal(object, object)` and
     `TabsPresenter` narrows `(source_tab, request_data)` via `isinstance` checks. Passes `mypy`
     cleanly, though unexpected payload types would be silently ignored.

2. **`NON-BLOCKER` — Pre-existing `E302`/`E304`/`E305` spacing warnings in `tests/test_delete_open_tabs_integration.py`**
   - Location: `tests/test_delete_open_tabs_integration.py` (outside the PYPOST-1442 diff, recorded
     in `ai-tasks/PYPOST-1442/40-code-cleanup.md`).
   - Detail: 9 pre-existing blank-line spacing warnings remain untouched to keep the diff strictly
     scoped to PYPOST-1442; `make lint` passes against the test-lint baseline.

## Missing Tests

1. **`NON-BLOCKER` — No lifetime/teardown tests for `WebSocketTab` / `McpClientTab` signal wiring or `close_workspace_tab` deletion**
   - Location: `pypost/ui/presenters/tabs_presenter.py` (`_wire_websocket_tab_signals`,
     `_wire_mcp_client_tab_signals`) and `pypost/ui/presenters/tabs_presenter_close.py`
     (`close_workspace_tab`).
   - Detail: No test currently verifies that an unreferenced `TabsPresenter` with an open
     `WebSocketTab` or `McpClientTab` is released by GC, or that `close_workspace_tab` deletes a
     closed `RequestTab` / `McpClientTab` after `DeferredDelete`.

2. **`NON-BLOCKER` — No direct post-deletion tests for `ResponseMaskController.clear`, `clear_spans`, or `update_visual_formats`**
   - Location: `pypost/ui/widgets/response_mask_controller.py` (lines 282–313, 437–438).
   - Detail: `test_dispose_qt_root_on_tabs_presenter_widget_does_not_raise` exercises the
     `eventFilter` guard during `dispose_qt_root`, while the `shiboken6.isValid` guards in
     `clear()`, `clear_spans()`, and `update_visual_formats()` are verified by inspection.

## Performance Concerns

- **`NON-BLOCKER` — Full-suite runtime impact within NFR tolerance**
  - Focused runs (`tests/test_delete_open_tabs_integration.py`): Step 4 5-run reported median
    `1.03s` vs `1.03s` baseline (`0.00s` delta, within `<= +1.0s` NFR; 20-run wall-clock median
    `2.09s`).
  - Full-suite runs (`make test`): Step 4 3-run standalone median `292.85s`
    (`[287.11s, 297.32s, 292.85s]`) vs `285.28s` baseline (`+2.65%`, within `<= +10%` NFR). The
    modest overhead comes from `test_delete_open_tabs_integration_leaves_no_qt_roots` spawning a
    child `pytest` process in `tests/test_pypost_1442_failing_repro.py`. No production performance
    regression.

## Follow-up Tasks

### Code & Tooling Follow-ups

1. **`NON-BLOCKER` — Priority: Medium — Replace self-capturing Qt signal lambdas for `WebSocketTab` and `McpClientTab` in `TabsPresenter`**
   - Jira: [PYPOST-1588](https://pypost.atlassian.net/browse/PYPOST-1588)
   - Summary: In `pypost/ui/presenters/tabs_presenter.py` (`title_glyph_changed` on line 373,
     `_wire_websocket_tab_signals`, and `_wire_mcp_client_tab_signals`), replace
     `lambda ..., t=tab: self._handle_*(t, ...)` closures with bound slots / relay signals so
     `WebSocketTab` and `McpClientTab` do not pin `TabsPresenter` in memory (`PYSIDE-2299`), and
     add GC release tests.

2. **`NON-BLOCKER` — Priority: Medium — Schedule `deleteLater()` on non-WebSocket tabs closed via `close_workspace_tab`**
   - Jira: [PYPOST-1589](https://pypost.atlassian.net/browse/PYPOST-1589)
   - Summary: In `pypost/ui/presenters/tabs_presenter_close.py` (`close_workspace_tab`), detach
     (`setParent(None)`) and call `deleteLater()` on removed `RequestTab` / `McpClientTab` widgets
     after `removeTab(index)` (matching `close_tabs_for_request_ids`), and add a `DeferredDelete`
     lifetime test.

3. **`NON-BLOCKER` — Priority: Low — Add unit tests for `ResponseMaskController` post-deletion guards**
   - Jira: [PYPOST-1590](https://pypost.atlassian.net/browse/PYPOST-1590)
   - Summary: Add focused unit tests in `tests/` verifying that `ResponseMaskController.clear()`,
     `clear_spans()`, and `update_visual_formats()` return cleanly without `RuntimeError` when
     `code_view` or the controller C++ object is already deleted (`not shiboken6.isValid(...)`).

4. **`NON-BLOCKER` — Priority: Low — Default `PYTHONFAULTHANDLER=1` in parallel test runner**
   - Jira: [PYPOST-1586](https://pypost.atlassian.net/browse/PYPOST-1586)
   - Summary: Set `PYTHONFAULTHANDLER=1` by default in `scripts/run_parallel_tests.py` (or
     `Makefile`) so native crashes during pytest's post-`pytest_unconfigure` `gc.collect()` sweeps
     emit Python tracebacks without manual environment setup.

### Pre-existing Test Failures Observed During Full-Suite Runs

All pre-existing baseline failures below are unrelated to PYPOST-1442 and already tracked in Jira:

- **`NON-BLOCKER — pre-existing`**: [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
- **`NON-BLOCKER — pre-existing`**: [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
- **`NON-BLOCKER — pre-existing`**: [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)
- **`NON-BLOCKER — pre-existing`**: [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554)
- **`NON-BLOCKER — pre-existing`**: [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
- **`NON-BLOCKER — pre-existing`**: [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
- **`NON-BLOCKER — pre-existing`**: [PYPOST-1587](https://pypost.atlassian.net/browse/PYPOST-1587)
