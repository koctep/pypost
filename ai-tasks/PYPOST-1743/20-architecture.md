# PYPOST-1743: Propagate `execution_id` across GUI HTTP send chain (`TabsPresenter` to `HTTPClient`)

## Research

### Inputs and Verified Codebase Baseline

Inspected live HEAD `95135dc4` alongside approved requirements
(`ai-tasks/PYPOST-1743/10-requirements.md`), parent decomposition architecture
(`ai-tasks/PYPOST-1673/20-architecture.md`), epic notes
(`ai-tasks/PYPOST-1663/decomposition-notes.md`), and the landed `EID-1` foundation
(`pypost/core/execution_context.py`, 102 LOC):

| File | Live LOC | `FILE_CAPS` | Headroom | Capped Functions (`function-complexity-caps.toml`) |
| --- | ---: | ---: | ---: | ---: |
| `pypost/ui/presenters/tabs_presenter.py` | 1,080 | 1,165 | 85 | 0 |
| `pypost/ui/presenters/tabs_presenter_worker.py` | 236 | Uncapped | — | 0 |
| `pypost/core/qt/worker.py` | 180 | 180 | **0** | 0 |
| `pypost/core/request_service.py` | 444 | Uncapped | — | 0 |
| `pypost/core/http_client.py` | 399 | 418 | 19 | 0 |
| `pypost/core/execute_request_protocol.py` | 26 | Uncapped | — | 0 (read-only; must not change) |
| `pypost/core/http_client_protocol.py` | 23 | Uncapped | — | 0 (read-only; must not change) |

Code quality constraints verified from repository configuration:
- `.flake8`: `max-line-length = 100`, `extend-select = T201` (no `print()` in `pypost/`).
- `pyproject.toml` `[tool.mypy]`: `python_version = "3.11"`, `check_untyped_defs = true`,
  `no_implicit_optional = true`, `warn_return_any = true`; `mypy-baseline.json` count is `175`
  (must not increase).
- `scripts/audit_baseline_metrics.py`: enforces `total_lines <= cap` on `FILE_CAPS` entries; zero
  cap raises permitted (`NFR-3`).

### Runtime Propagation Across Python `contextvars` and PySide6 `QThread` / Signals

Research on Python `contextvars` ([Python stdlib `contextvars` documentation][py-contextvars]) and
PySide6 threading confirmed two hard runtime constraints governing the GUI HTTP send chain:

1. **`QThread.start()` does not inherit `contextvars`:** starting a PySide6 `QThread` spawns a new
   OS thread with an empty `ContextVar` state. Any `execution_id` set on the Qt main thread is
   invisible inside `RequestWorker.run()` unless handed off explicitly (constructor argument stored
   as `self.execution_id`) and bound at thread entry via `with execution_context(self.execution_id):`.
2. **Qt `Signal` delivery crosses back to the GUI thread with no `ContextVar` transport:** queued
   Qt signal slots execute on the main event loop long after `_handle_send_request_locked` returned
   (and potentially interleaved with other tabs' sends). Relying on a GUI-thread `ContextVar` would
   either read `None` or bleed across concurrent tabs. Capturing `eid=execution_id` in the signal
   connection lambdas (matching the existing `g=generation` closure pattern in
   `tabs_presenter.py:868-873`) and storing `sender_tab._execution_id = execution_id` makes UI
   completion and script-output correlation deterministic per send.

[py-contextvars]: https://docs.python.org/3/library/contextvars.html

### Existing Test-Contract and Allowlist Audit (Regression Findings)

Inspection of all covering test suites and `tests/expected_log_allowlist.yaml` surfaced four
concrete contracts that directly shape the design so every existing test passes unchanged (`AC-5`,
`NFR-1`):

1. **Exact `assertEqual` on `script_output_ignored` (`tests/test_tabs_presenter.py:356-374`):**
   `test_on_script_output_rejects_invalid_error_payload` calls
   `p._on_script_output(tab, [], {"secret": "must-not-be-forwarded"})` directly on a fresh tab with
   no active send or `execution_context` and asserts exact string equality:
   ```python
   "WARNING:pypost.ui.presenters.tabs_presenter_worker:"
   "script_output_ignored reason=invalid_error_type type=dict"
   ```
   Using `execution_id_suffix(resolved_eid)` (specifically introduced in `PYPOST-1742` for
   characterization-sensitive sites — `doc/dev/logging.md:96`, and codified as the single unbound
   exception in `ai-tasks/PYPOST-1743/10-requirements.md` `AC-1`, `FR-5`, and `FR-7`) emits
   `" execution_id=<eid>"` on every real GUI send and whenever an `execution_id` or active context
   is present, while emitting `""` on that direct unbound test call so
   `tests/test_tabs_presenter.py` stays **100% unchanged** (`AC-5`, `NFR-1`).
2. **`MagicMock()` workers assigned to `tab.worker` (`tests/test_worker_race.py:87, 144`):**
   `test_second_send_while_running_does_not_create_second_worker` and
   `test_stale_worker_cleared_emits_debug_log` attach a bare `MagicMock()` to `tab.worker`.
   Reading `getattr(tab.worker, "execution_id", None)` on a bare `MagicMock` returns a child
   `MagicMock` (not `None` and not `str`), which would cause `_normalize_execution_id` to emit
   `execution_id=<MagicMock ...>`. Coercing non-`str` values to `None` via
   `raw if isinstance(raw, str) else None` guarantees clean `execution_id=-` fallback on mock
   workers while passing through real `str` identifiers verbatim.
3. **Direct `TabsPresenterWorkerHandlers` invocations (`tests/test_tabs_presenter_response_display.py:59, 87`):**
   Existing tests call `presenter._on_request_finished(tab, _response(body))` with 2 positional
   arguments and `p._on_script_output(tab, [], payload)` with 3 positional arguments. Any added
   `execution_id` parameter on `_on_request_finished` and `_on_script_output` must default to
   `None`.
4. **ERROR log allowlist prefixes (`tests/expected_log_allowlist.yaml:28, 135, 137` and
   `tests/test_http_client.py:1005-1008`):**
   - `pypost.core.qt.worker` allowlist requires `message_prefix: RequestWorker unexpected error`
     and `tests/test_worker.py:256` checks `"unexpected error" in r.message`. Appending
     `execution_id=%s` at the end (`"RequestWorker unexpected error: %s execution_id=%s"`)
     preserves the prefix and substring intact.
   - `pypost.core.http_client` allowlist requires `message_prefix: dot_path_segment_rejected` and
     `blank_path_segment_rejected`, and `tests/test_http_client.py:1008` asserts
     `assertNotIn("..", joined.split("url=", 1)[-1])`. Appending `execution_id=%s` after `url=%r`
     preserves the prefix, keeps origin-only URL safety intact, and never introduces `".."`.
   - Test suites must use the module-scoped `qapp` fixture from `tests/conftest.py` (never define a
     local `def qapp()`, enforced by `tests/test_suite_qapp_alignment.py`) and use
     `tests.helpers.process_until.process_until` for bounded GUI event-loop waits.

## Implementation Plan

### Ordered Sequencing (Research → Red Test → Green Implementation → Docs & Gates)

1. **Step 3 — Failing Repro Test (`tests/test_http_execution_id_propagation.py`):**
   Create the new offscreen Qt integration and fallback correlation test suite before editing any
   production code; run via `make test PYTEST_ARGS="tests/test_http_execution_id_propagation.py"`
   and verify it fails red for the exact missing `execution_id` propagation assertions.
2. **Step 4 — Production Implementation (zero protocol changes, zero `FILE_CAPS` raises):**
   - `pypost/core/qt/worker.py` (`<= 180 LOC`): apply planned LOC recovery (-15 lines), accept
     optional `execution_id: str | None = None`, resolve `self.execution_id`, bind
     `with execution_context(self.execution_id):` across `run()`, and emit `execution_id=%s` on
     its 4 in-scope log sites (`:97`, `:105`, `:165`, `:173`), leaving `worker_run_cancelled`
     (`:156`) untouched.
   - `pypost/ui/presenters/tabs_presenter.py` (`<= 1,165 LOC`): initialize
     `self._execution_id: str | None = None` on `RequestTab`, mint `execution_id = new_execution_id()`
     in `_handle_send_request_locked`, log on `request_send_initiated` and `request_stop_requested`
     (with `isinstance(..., str)` guard on `worker.execution_id`), pass `execution_id=execution_id`
     to `RequestWorker`, store on `sender_tab._execution_id`, and capture `eid=execution_id` in
     `request_finished` and `script_output` signal lambdas. Leave `request_send_rejected` (`:819`)
     untouched.
   - `pypost/ui/presenters/tabs_presenter_worker.py`: add optional `execution_id: str | None = None`
     to `_on_request_finished` and `_on_script_output`, log `execution_id=%s` on `request_finished`,
     `script_output`, and `stale_worker_cleared`, and append `execution_id_suffix(resolved_eid)` on
     `script_output_ignored`. Leave `request_cancelled`, `request_error`, and `script_error`
     untouched.
   - `pypost/core/request_service.py`: import `execution_id_or_dash` and add `execution_id=%s` to
     all 6 in-scope sites (`retry_policy_resolved`, `http_attempt`, `retryable_status`,
     `retry_backoff`, `history_masking_applied`, `history_entry_recorded`). Leave all 6 `TD-12`
     excluded sites untouched.
   - `pypost/core/http_client.py` (`<= 418 LOC`): import `execution_id_or_dash` and add
     `execution_id=%s` to all 4 in-scope sites (`:162` path-segment rejection, `sse_stream_detected`,
     `response_body_truncated`, `request_complete`). Leave all 6 `TD-12` excluded event names (8
     call sites) untouched.
3. **Step 5–8 — Cleanup, Observability Verification, Tech Debt, and Dev Docs:**
   - Update `doc/dev/logging.md` `### HTTP requests and retries` and `### History` catalog rows to
     list `execution_id` on all in-scope events and document the `TD-12` (`PYPOST-1669`) boundary
     on excluded failure, timeout, and cancel events.
   - Run full quality gates exclusively via `make`.

### Mandatory — Failing Repro (next Step 3)

- **File:** `tests/test_http_execution_id_propagation.py` (new; module-level
  `pytestmark = pytest.mark.timeout(30)` using default signal-based timeout per `do-testing`,
  shared `qapp` fixture from `tests/conftest.py`, and bounded `process_until(..., timeout_ms=5_000)`
  waits).
- **Local loopback HTTP stub (zero external network):** an in-process
  `http.server.ThreadingHTTPServer(("127.0.0.1", 0), _StubHandler)` started on a daemon thread in a
  context manager / fixture with `server.shutdown()` and `server.server_close()` in `finally`:
  - `GET /ok` → immediate `200 OK` JSON `{"ok": true}`.
  - `GET /slow` → signals a `threading.Event` (`request_arrived`) and waits on a bounded release
    event (`release_slow.wait(timeout=5.0)`) before returning `200 OK` so the stop test deterministically
    clicks Stop while the `RequestWorker` is genuinely in flight, then unblocks the server thread
    in `finally` for clean teardown.
- **Test cases and assertions (desired behavior — all fail red before Step 4):**
  1. `test_gui_send_propagates_identical_execution_id_across_chain(qapp, caplog, tmp_path)`:
     - Instantiates a real `TabsPresenter` (with lightweight `FakeRequestManager`, `FakeStateManager`,
       `AppSettings()`, mock `metrics`, and a `HistoryManager` stub/recording double or temp path
       so history logs are also exercised), opens a `RequestTab` with `GET http://127.0.0.1:<port>/ok`,
       and triggers a real GUI send via `tab.request_editor.send_requested.emit(req)` (running a
       real `RequestWorker` `QThread` → real `RequestService` → real `HTTPClient`).
     - Waits via bounded `process_until` for `presenter.request_executed` and `not worker.isRunning()`.
     - Extracts `execution_id=([0-9a-f]{16})` from `caplog` records at `DEBUG` across all **5**
       components (`>= 4` required by AC-3 and Epic AC-6):
       - `pypost.ui.presenters.tabs_presenter`: `request_send_initiated`
       - `pypost.core.qt.worker`: `worker_run_started`, `worker_run_completed`
       - `pypost.core.request_service`: `retry_policy_resolved`, `http_attempt` (and
         `history_masking_applied`, `history_entry_recorded` when `history_manager` is supplied)
       - `pypost.core.http_client`: `request_complete`
       - `pypost.ui.presenters.tabs_presenter_worker`: `request_finished`
     - Asserts every matched record carries the **exact same** 16-character lowercase hex
       `execution_id` (`re.fullmatch(r"[0-9a-f]{16}", eid)`).
  2. `test_consecutive_gui_sends_mint_distinct_execution_ids(qapp, caplog)`:
     - Executes two sequential real GUI sends on the same `RequestTab` against `GET /ok`, waiting
       for each to finish before sending the second.
     - Asserts Send 1's chain shares `eid_1`, Send 2's chain shares `eid_2`, both match
       `^[0-9a-f]{16}$`, and `eid_1 != eid_2`.
  3. `test_stop_in_flight_request_correlates_presenter_and_worker_stop_logs(qapp, caplog)`:
     - Triggers a real GUI send to `GET /slow`, waits via `request_arrived.wait(timeout=5.0)` for
       the request to be actively in flight, then triggers Stop by emitting
       `tab.request_editor.send_requested.emit(req)` while `tab.worker.isRunning()` is `True`.
     - Releases `release_slow` and waits via bounded `process_until` for the worker to terminate.
     - Asserts `request_send_initiated` (`tabs_presenter`), `request_stop_requested`
       (`tabs_presenter`), and `worker_stop_requested` (`core.qt.worker`) all carry the **exact
       same** 16-hex `execution_id`.
  4. `test_direct_service_and_client_calls_emit_dash_outside_context(caplog)`:
     - Invokes `RequestService.execute(...)` and `HTTPClient.send_request(...)` directly outside
       any `execution_context(...)` against `GET /ok` (no GUI/worker).
     - Asserts `retry_policy_resolved`, `http_attempt`, and `request_complete` emit
       `execution_id=-` cleanly without raising and without changing protocol signatures.
  5. `test_script_output_ignored_emits_execution_id_when_bound(qapp, caplog)`:
     - Invokes `presenter._on_script_output(tab, [], {"secret": "must-not-be-forwarded"})` on a
       fresh tab inside `with execution_context(eid):`, and also invokes
       `presenter._on_script_output(tab, [], {"secret": "must-not-be-forwarded"}, execution_id=eid)`
       outside any active context.
     - Asserts the `WARNING` log record for `script_output_ignored` contains `execution_id=<eid>`
       in both bound forms (and never leaks `"must-not-be-forwarded"`), confirming the bound half
       of the reconciled `10-requirements.md` `AC-1` / `FR-5` `execution_id_suffix` contract while
       `tests/test_tabs_presenter.py:367-373` guards the direct unbound case.
- **Why it fails red before Step 4:** none of the five production modules currently emit
  `execution_id=` on any of these events, so all five tests fail on missing `execution_id=` fields
  while exercising the real offscreen Qt + loopback HTTP path cleanly.

## Architecture

### System Module Diagram and Thread Boundaries

```mermaid
flowchart TB
    subgraph MainThread["Qt Main Thread (GUI Event Loop)"]
        TP["TabsPresenter\n(tabs_presenter.py)\nMints execution_id at send start;\nreads worker.execution_id on stop"]
        RT["RequestTab\n(_execution_id, worker, generation)"]
        WH["TabsPresenterWorkerHandlers\n(tabs_presenter_worker.py)\nrequest_finished, script_output,\nscript_output_ignored, stale_worker_cleared"]
        TP --> RT
        TP -.inherits.-> WH
    end

    EC["pypost/core/execution_context.py\n(Qt-free stdlib ContextVar helper)\nnew_execution_id, get_execution_id,\nexecution_context, execution_id_or_dash,\nexecution_id_suffix"]

    subgraph WorkerThread["Background QThread (RequestWorker.run)"]
        RW["RequestWorker\n(core/qt/worker.py)\nStores self.execution_id;\nbinds with execution_context(self.execution_id)"]
        RS["RequestService\n(core/request_service.py)\nImplements ExecuteRequestProtocol (unchanged);\nreads execution_id_or_dash()"]
        HC["HTTPClient\n(core/http_client.py)\nImplements HTTPClientProtocol (unchanged);\nreads execution_id_or_dash()"]
        RW -->|"service.execute(...) [unchanged]"| RS
        RS -->|"http_client.send_request(...) [unchanged]"| HC
    end

    TP -->|"1. new_execution_id()"| EC
    TP -->|"2. RequestWorker(..., execution_id=eid)"| RW
    TP -->|"3. worker.stop() [reads worker.execution_id]"| RW
    RW -->|"4. with execution_context(self.execution_id)"| EC
    RS -->|"5. execution_id_or_dash()"| EC
    HC -->|"6. execution_id_or_dash()"| EC
    RW -.->|"7. Qt Signals (lambdas capture eid=execution_id)"| WH
```

### Cross-Thread Propagation Sequence

```mermaid
sequenceDiagram
    participant UI as TabsPresenter (Qt Main Thread)
    participant WH as TabsPresenterWorkerHandlers (Qt Main Thread)
    participant QW as RequestWorker (QThread)
    participant RS as RequestService (QThread)
    participant HC as HTTPClient (QThread)

    Note over UI,WH: Optional stale-worker cleanup before new send
    UI->>WH: _clear_tab_worker(tab, reason="stale")
    WH->>WH: log stale_worker_cleared execution_id=prev_eid (or -)

    Note over UI,HC: Standard GUI HTTP send
    UI->>UI: eid = new_execution_id()
    UI->>UI: log request_send_initiated ... execution_id=eid
    UI->>QW: RequestWorker(..., execution_id=eid)
    UI->>UI: tab._execution_id = eid; connect lambdas capturing eid=eid
    UI->>QW: worker.start()

    QW->>QW: run(): with execution_context(self.execution_id)
    QW->>QW: log worker_run_started ... execution_id=eid
    QW->>RS: service.execute(...) [protocol signature unchanged]
    RS->>RS: log retry_policy_resolved / http_attempt ... execution_id=execution_id_or_dash()
    RS->>HC: http_client.send_request(...) [protocol signature unchanged]
    HC->>HC: log [sse / truncated / path-reject] + request_complete ... execution_id=execution_id_or_dash()
    RS->>RS: [optional retries / history_masking_applied / history_entry_recorded]
    QW-->>WH: script_output signal (lambda passes execution_id=eid)
    WH->>WH: log script_output / script_output_ignored ... execution_id=eid
    QW->>QW: log worker_run_completed ... execution_id=eid
    QW-->>WH: request_finished signal (lambda passes execution_id=eid)
    WH->>WH: log request_finished ... execution_id=eid
    QW->>QW: exit execution_context (ContextVar token reset in finally)

    Note over UI,QW: Concurrent stop while in flight
    UI->>UI: read stop_eid = _coerce_execution_id(tab.worker.execution_id)
    UI->>UI: log request_stop_requested ... execution_id=stop_eid
    UI->>QW: tab.worker.stop()
    QW->>QW: log worker_stop_requested ... execution_id=self.execution_id
```

### Module Responsibilities and Interfaces

1. **`pypost/core/execution_context.py` (unchanged, `EID-1`):**
   Provides `new_execution_id()`, `get_execution_id()`, `execution_id_or_dash(execution_id=None)`,
   `execution_id_suffix(execution_id=None)`, and `execution_context(execution_id=None)`. No edits.
2. **`pypost/core/execute_request_protocol.py` and `pypost/core/http_client_protocol.py` (unchanged):**
   Both `@runtime_checkable` protocols retain their exact signatures (`AC-2`, `NFR-1`).
3. **`pypost/ui/presenters/tabs_presenter.py` (operation-start minter & Qt wiring owner):**
   - `RequestTab.__init__`: initializes `self._execution_id: str | None = None`.
   - `_handle_send_request_locked`:
     - Leaves teardown guard `request_send_rejected` (`:819`) untouched.
     - Calls `_clear_tab_worker(sender_tab, reason="stale", request_data=request_data)` BEFORE
       minting any new ID so stale-worker cleanup logs the prior worker's `execution_id` (`FR-6`).
     - On stop (`:824-833`): reads `raw_eid = getattr(sender_tab.worker, "execution_id", None)`,
       coerces non-`str` (such as bare `MagicMock` in `test_worker_race.py:87`) to `None`, and logs
       `request_stop_requested method=%s url=%s execution_id=%s` via `execution_id_or_dash(...)`.
     - On admitted send (`:835`): mints `execution_id = new_execution_id()`, logs
       `request_send_initiated method=%s url=%s request_id=%s execution_id=%s`, passes
       `execution_id=execution_id` to `RequestWorker(...)`, stores
       `sender_tab._execution_id = execution_id`, and connects `worker.request_finished` and
       `worker.script_output` via default-bound lambdas capturing `t=sender_tab, eid=execution_id`.
4. **`pypost/ui/presenters/tabs_presenter_worker.py` (UI-thread callback owner):**
   - Helper `_coerce_execution_id(value: object) -> str | None` returns `value` only when
     `isinstance(value, str)`, protecting against bare `MagicMock` workers in unit tests.
   - `_on_request_finished(self, tab, response, generation=None, execution_id=None)`:
     resolves `execution_id` in precedence order: explicit parameter → `tab.worker.execution_id`
     (read before `_clear_tab_worker` nulls `tab.worker`) → `tab._execution_id` → active context /
     `"-"` via `execution_id_or_dash(resolved_eid)`. Emits `execution_id=%s` on `request_finished`.
   - `_on_script_output(self, tab, logs, err, execution_id=None)`:
     resolves `execution_id` from explicit parameter → `tab._execution_id`. Emits `execution_id=%s`
     via `execution_id_or_dash(resolved_eid)` on `script_output`, and appends
     `execution_id_suffix(resolved_eid)` (`%s`) on `script_output_ignored` per the reconciled
     characterization-sensitive exception in `ai-tasks/PYPOST-1743/10-requirements.md` (`AC-1`,
     `FR-5`, `FR-7`): emits `" execution_id=<eid>"` whenever an explicit `execution_id`,
     `tab._execution_id`, or active `execution_context` is present, and omits the suffix on direct
     unbound calls so `tests/test_tabs_presenter.py:367-373` passes unchanged (`AC-5`, `NFR-1`).
     Leaves `script_error` (`:173`) untouched for `TD-12`.
   - `_clear_tab_worker(self, tab, *, reason="completed", request_data=None)`:
     when `reason == "stale"`, reads `stale_eid = _coerce_execution_id(getattr(tab.worker, "execution_id", None))`
     and emits `execution_id=%s` via `execution_id_or_dash(stale_eid)` on `stale_worker_cleared`.
   - `_on_request_error`: untouched (`request_cancelled` and `request_error` belong to `TD-12`).
5. **`pypost/core/qt/worker.py` (Qt thread boundary owner — `<= 180 LOC`):**
   - `RequestWorker.__init__`: adds trailing optional parameter `execution_id: str | None = None`
     (100% positional/keyword compatible with all existing callers). Sets:
     ```python
     self.execution_id = (
         (execution_id or "").strip() or get_execution_id() or new_execution_id()
     )
     ```
     This guarantees `self.execution_id` is always a valid non-blank `str`: explicit ID from
     `TabsPresenter`, inherited ID when constructed inside an active `execution_context`, or freshly
     minted 16-hex ID when constructed directly (`FR-5`).
   - `RequestWorker.stop()`: logs `worker_stop_requested method=%s url=%s execution_id=%s` with
     `self.execution_id`.
   - `RequestWorker.run()`: wraps the entire method body (`worker_run_started`, `try` block,
     `self.service.execute(...)`, `worker_run_completed`, and `except Exception:` block) in
     `with execution_context(self.execution_id):`.
     - **Why `execution_context(self.execution_id)` rather than `optional_execution_context`:**
       1. `FR-5` requires a directly constructed `RequestWorker` without an explicit `execution_id`
          to inherit any active context or mint a fresh 16-hex ID so its thread execution always
          correlates `worker_run_started` → `RequestService` → `HTTPClient` → `worker_run_completed`.
          Thus `self.execution_id` is always a non-empty `str`.
       2. `execution_context` unconditionally resets `_current_execution_id` in `finally`, so
          synchronous `worker.run()` calls in unit tests (`test_worker.py`, `test_worker_race.py`)
          never leak context into subsequent tests, and no existing `RequestWorker` test asserts
          `execution_id=-` or exact log strings.
       3. Direct unbound calls to `RequestService.execute()` and `HTTPClient.send_request()` bypass
          `RequestWorker` altogether and naturally emit `execution_id=-` via
          `execution_id_or_dash()` (`FR-5`).
   - Leaves `worker_run_cancelled` (`:156`) untouched (`TD-12`), and does **not** alter
     `self.service.execute(...)` arguments (`AC-2`).
6. **`pypost/core/request_service.py` (retry & history service):**
   Reads `execution_id_or_dash()` at its 6 in-scope log sites (`:118`, `:140`, `:188`, `:209`,
   `:282`, `:292`). Zero signature changes on `execute(...)`; all 6 `TD-12` events untouched.
7. **`pypost/core/http_client.py` (HTTP transport — `<= 418 LOC`):**
   Reads `execution_id_or_dash()` at its 4 in-scope log sites (`:162`, `:344`, `:373`, `:383`).
   Zero signature changes on `send_request(...)`; all 6 `TD-12` event names (8 call sites)
   untouched.

### Exact Line-by-Line LOC Budget Plan (Zero `FILE_CAPS` Raises)

#### 1. `pypost/core/qt/worker.py` (Current: `180`, Cap: `180`, Headroom: `0`)

| Change | Current Lines | Planned Lines | Delta | Details |
| --- | --- | --- | ---: | --- |
| Import `execution_context`, `get_execution_id`, `new_execution_id` | — | 1 | `+1` | Single line (`95` chars `<= 100`) |
| `__init__` parameter `execution_id: str \| None = None` | — | 1 | `+1` | Appended after `service_factory` |
| `self.execution_id` initialization | — | 3 | `+3` | Wrapped cleanly `<= 90` chars (`(execution_id or "").strip() or get_execution_id() or new_execution_id()`) |
| `stop()` add `execution_id=%s` arg | `:97-101` (5) | 6 | `+1` | Adds `self.execution_id` arg |
| `run()` wrap in `with execution_context(self.execution_id):` | — | 1 | `+1` | Indents body +4 spaces (max existing line becomes `90` chars `<= 100`) |
| `worker_run_started` add `execution_id=%s` arg | `:105-110` (6) | 7 | `+1` | Format line `84` chars `<= 100` |
| Remove 4 redundant `# Define callback for ...` comments + 3 separating blank lines between trivial 2-line nested closures | `:112-127` (16) | 9 | **`-7`** | Zero behavior change; keeps blank line before `result = self.service.execute(...)` |
| Hoist `err = result.execution_error` to collapse 6-line `SCRIPT` check (`:140-145`) to 2 lines and 4-line `CANCELLED` check (`:152-155`) to 1 line | `:140-145` (6), `:152-155` (4) | 2 + 1 | **`-7`** | `script_err = err.detail if err and err.category == ErrorCategory.SCRIPT else None` (`97` chars `<= 100`); `if err and err.category == ErrorCategory.CANCELLED:` (`67` chars) |
| Inline `stopped = self._stop_event.is_set()` into `worker_run_completed` log call and add `execution_id=%s` arg | `:164-170` (7) | 7 | `0` | Drops 1-line temp (`-1`), adds `self.execution_id` arg (`+1`); format line `83` chars `<= 100` |
| `RequestWorker unexpected error` add `execution_id=%s` and wrap `<= 100` chars | `:173` (1) | 5 | `+4` | Format `"RequestWorker unexpected error: %s execution_id=%s"` preserves allowlist prefix |
| **Net total** | **180** | **178** | **`-2`** | **178 LOC `<= 180`** (2 lines headroom; 1-line `self.execution_id` yields **176 LOC**, 4 lines headroom) |

*Fallback option (not expected to be needed):* if any unforeseen formatting edit exceeds 180 LOC,
extract service resolution (`:71-88`) into an adjacent uncapped helper
`pypost/core/qt/worker_service_factory.py` rather than raising `FILE_CAPS`.

#### 2. `pypost/core/http_client.py` (Current: `399`, Cap: `418`, Headroom: `19`)

| Change | Current Lines | Planned Lines | Delta | Max Line Length |
| --- | --- | --- | ---: | ---: |
| Import `execution_id_or_dash` from `pypost.core.execution_context` | — | 1 | `+1` | 60 chars |
| `:162` path-segment rejection (`dot_path_segment_rejected` / `blank_path_segment_rejected`) | `:162-167` (6) | 7 | `+1` | 54 chars |
| `:344` `sse_stream_detected` | `:344-349` (6) | 7 | `+1` | 90 chars |
| `:373` `response_body_truncated` | `:373-378` (6) | 7 | `+1` | 92 chars |
| `:383` `request_complete` | `:383-389` (7) | 8 | `+1` | 94 chars |
| **Net total** | **399** | **404** | **`+5`** | **404 LOC `<= 418`** (14 lines headroom remaining) |

#### 3. `pypost/ui/presenters/tabs_presenter.py` (Current: `1,080`, Cap: `1,165`, Headroom: `85`)

Approximately `+13` net lines (`1` import, `1` `RequestTab._execution_id`, `4` stop-ID coercion +
log arg, `2` mint + send log arg, `1` `RequestWorker` kwarg, `1` `sender_tab._execution_id`, `3`
signal lambda captures) → **~1,093 LOC `<= 1,165`** (~72 lines headroom remaining).

### Exact 20-Event In-Scope Logging Matrix

| # | Event / Message Shape | File | Live Line | Level | Target Log Format | `execution_id` Source |
| ---: | --- | --- | ---: | --- | --- | --- |
| 1 | `request_stop_requested` | `pypost/ui/presenters/tabs_presenter.py` | 825 | `INFO` | `"request_stop_requested method=%s url=%s execution_id=%s"` | `execution_id_or_dash(raw if isinstance(raw, str) else None)` from `sender_tab.worker.execution_id` |
| 2 | `request_send_initiated` | `pypost/ui/presenters/tabs_presenter.py` | 835 | `INFO` | `"request_send_initiated method=%s url=%s request_id=%s execution_id=%s"` | Minted `execution_id = new_execution_id()` |
| 3 | `request_finished` | `pypost/ui/presenters/tabs_presenter_worker.py` | 98 | `INFO` | `"request_finished method=%s status_code=%s elapsed_time=%.3fs size=%s execution_id=%s"` | `execution_id_or_dash(resolved_eid)` (signal arg → `tab.worker.execution_id` → `tab._execution_id` → context → `-`) |
| 4 | `script_output` | `pypost/ui/presenters/tabs_presenter_worker.py` | 165 | `DEBUG` | `"script_output tab_id=%s line=%s execution_id=%s"` | `execution_id_or_dash(resolved_eid)` (signal arg → `tab._execution_id` → context → `-`) |
| 5 | `script_output_ignored` | `pypost/ui/presenters/tabs_presenter_worker.py` | 167 | `WARNING` | `"script_output_ignored reason=invalid_error_type type=%s%s"` | `execution_id_suffix(resolved_eid)` per `10-requirements.md` `AC-1`/`FR-5` (emits `" execution_id=<eid>"` on all GUI sends / active contexts; `""` when unbound to preserve `tests/test_tabs_presenter.py:367-373`) |
| 6 | `stale_worker_cleared` | `pypost/ui/presenters/tabs_presenter_worker.py` | 231 | `DEBUG` | `"stale_worker_cleared method=%s url=%s execution_id=%s"` | `execution_id_or_dash(_coerce_execution_id(getattr(tab.worker, "execution_id", None)))` |
| 7 | `worker_stop_requested` | `pypost/core/qt/worker.py` | 97 | `DEBUG` | `"worker_stop_requested method=%s url=%s execution_id=%s"` | `self.execution_id` |
| 8 | `worker_run_started` | `pypost/core/qt/worker.py` | 105 | `DEBUG` | `"worker_run_started method=%s url=%s request_id=%s execution_id=%s"` | `self.execution_id` (inside `execution_context`) |
| 9 | `worker_run_completed` | `pypost/core/qt/worker.py` | 165 | `DEBUG` | `"worker_run_completed method=%s url=%s stopped=%s execution_id=%s"` | `self.execution_id` (inside `execution_context`) |
| 10 | `RequestWorker unexpected error: %s` (**TD-6 retained**) | `pypost/core/qt/worker.py` | 173 | `ERROR` | `"RequestWorker unexpected error: %s execution_id=%s"` | `self.execution_id` (preserves allowlist prefix `RequestWorker unexpected error`) |
| 11 | `retry_policy_resolved` | `pypost/core/request_service.py` | 118 | `DEBUG` | `"retry_policy_resolved method=%s url=%r source=%s max_retries=%d execution_id=%s"` | `execution_id_or_dash()` |
| 12 | `http_attempt` | `pypost/core/request_service.py` | 140 | `DEBUG` | `"http_attempt method=%s url=%r attempt=%d max_retries=%d execution_id=%s"` | `execution_id_or_dash()` |
| 13 | `retryable_status` | `pypost/core/request_service.py` | 188 | `WARNING` | `"retryable_status method=%s url=%r status=%d attempt=%d max_retries=%d execution_id=%s"` | `execution_id_or_dash()` |
| 14 | `retry_backoff` | `pypost/core/request_service.py` | 209 | `DEBUG` | `"retry_backoff method=%s url=%r attempt=%d wait_seconds=%.2f execution_id=%s"` | `execution_id_or_dash()` |
| 15 | `history_masking_applied` | `pypost/core/request_service.py` | 282 | `DEBUG` | `"history_masking_applied method=%s hidden_key_count=%d execution_id=%s"` | `execution_id_or_dash()` |
| 16 | `history_entry_recorded` | `pypost/core/request_service.py` | 292 | `DEBUG` | `"history_entry_recorded method=%s url=%s status=%d response_time_ms=%.1f execution_id=%s"` | `execution_id_or_dash()` |
| 17 | `%s method=%s url=%r` (`dot_path_segment_rejected` / `blank_path_segment_rejected`, **TD-6 retained**) | `pypost/core/http_client.py` | 162 | `ERROR` | `"%s method=%s url=%r execution_id=%s"` | `execution_id_or_dash()` (preserves allowlist prefixes and origin-only URL safety) |
| 18 | `sse_stream_detected` | `pypost/core/http_client.py` | 344 | `DEBUG` | `"sse_stream_detected method=%s url=%s content_type=%s execution_id=%s"` | `execution_id_or_dash()` |
| 19 | `response_body_truncated` | `pypost/core/http_client.py` | 373 | `WARNING` | `"response_body_truncated method=%s url=%s max_bytes=%d execution_id=%s"` | `execution_id_or_dash()` |
| 20 | `request_complete` | `pypost/core/http_client.py` | 383 | `DEBUG` | `"request_complete method=%s status=%d elapsed_ms=%.0f size=%d execution_id=%s"` | `execution_id_or_dash()` |

### Explicit Non-Modification Boundary (All 17 Excluded `TD-12` / Pre-Mint Event Names — 21 Call Sites)

None of the following call sites may be edited in `PYPOST-1743`:

| # | Event Name | File | Live Line(s) | Level | Owner / Reason |
| ---: | --- | --- | --- | --- | --- |
| 1 | `request_send_rejected` | `pypost/ui/presenters/tabs_presenter.py` | 819 | `INFO` | Pre-mint teardown gate (explicitly excluded) |
| 2 | `request_cancelled` | `pypost/ui/presenters/tabs_presenter_worker.py` | 132, 140 | `INFO` | `PYPOST-1669` (`TD-12`, `M-10` cancel) |
| 3 | `request_error` | `pypost/ui/presenters/tabs_presenter_worker.py` | 134, 147 | `ERROR` | `PYPOST-1669` (`TD-12`, `M-10` failure) |
| 4 | `script_error` | `pypost/ui/presenters/tabs_presenter_worker.py` | 173 | `WARNING` | `PYPOST-1669` (`TD-12`, `M-10` failure) |
| 5 | `worker_run_cancelled` | `pypost/core/qt/worker.py` | 156 | `DEBUG` | `PYPOST-1669` (`TD-12`, `M-10` cancel) |
| 6 | `retryable_error` | `pypost/core/request_service.py` | 166 | `WARNING` | `PYPOST-1669` (`TD-12`, `M-10` failure) |
| 7 | `retry_cancelled_during_backoff` | `pypost/core/request_service.py` | 219 | `DEBUG` | `PYPOST-1669` (`TD-12`, `M-10` cancel) |
| 8 | `retry_loop_invariant_failed` | `pypost/core/request_service.py` | 233 | `ERROR` | `PYPOST-1669` (`TD-12`, `M-10` failure) |
| 9 | `history_record_failed` | `pypost/core/request_service.py` | 328 | `ERROR` | `PYPOST-1669` (`TD-12`, `M-10` failure) |
| 10 | `retry_exhausted` | `pypost/core/request_service.py` | 339 | `WARNING` | `PYPOST-1669` (`TD-12`, `M-10` failure) |
| 11 | `request_execution_failed` | `pypost/core/request_service.py` | 391 | `ERROR` | `PYPOST-1669` (`TD-12`, `M-10` failure) |
| 12 | `yaml_to_json_conversion_failed` | `pypost/core/http_client.py` | 200 | `ERROR` | `PYPOST-1669` (`TD-12`, `M-10` failure) |
| 13 | `template_integer_conversion_failed` | `pypost/core/http_client.py` | 269 | `ERROR` | `PYPOST-1669` (`TD-12`, `M-10` failure) |
| 14 | `http_request_aborted_by_cancellation` | `pypost/core/http_client.py` | 282, 300, 318 | `DEBUG` | `PYPOST-1669` (`TD-12`, `M-10` abort/cancel) |
| 15 | `http_request_timed_out` | `pypost/core/http_client.py` | 287 | `ERROR` | `PYPOST-1669` (`TD-12`, `M-10` timeout) |
| 16 | `http_connection_failed` | `pypost/core/http_client.py` | 305 | `ERROR` | `PYPOST-1669` (`TD-12`, `M-10` failure) |
| 17 | `http_request_failed` | `pypost/core/http_client.py` | 323 | `ERROR` | `PYPOST-1669` (`TD-12`, `M-10` failure) |

Constructor DI diagnostics (`tabs_presenter.py:177`, `worker.py:60,61,66,72,76`,
`request_service.py:71,75,82`, `http_client.py:107,109,111`), tab/save/copy-cURL UI logs, and
`lifecycle_late_delivery_ignored` (`tabs_presenter_worker.py:47`, correlated via `teardown_id`)
also remain strictly untouched.

### Verification Strategy (Make-Only per `AGENTS.md`)

All validation runs exclusively through `Makefile` targets:

| Gate | Command | Purpose |
| --- | --- | --- |
| Targeted Step 3 red / Step 4 green run | `make test PYTEST_ARGS="tests/test_http_execution_id_propagation.py"` | Prove red failure in Step 3 and green pass in Step 4 |
| Covering regression suites | `make test PYTEST_ARGS="tests/test_tabs_presenter.py tests/test_tabs_presenter_insert.py tests/test_tabs_presenter_on_request_error.py tests/test_tabs_presenter_response_display.py tests/test_worker.py tests/test_worker_race.py tests/test_execute_request_protocol.py tests/test_http_client_protocol.py tests/test_request_service.py tests/test_http_client.py tests/test_http_client_sse_probe.py tests/test_retry.py tests/test_retryable_status_codes_parse.py"` | Confirm zero regressions across all 13 existing suites |
| Full combined gate | `make check` | Runs `make lint`, `make check-complexity`, `make test`, `make verify-ai-tasks` |
| Type checking | `make typecheck` | Confirm `mypy-baseline.json` error count remains `<= 175` |
| Baseline LOC caps | `make check-baseline-metrics` | Confirm `worker.py <= 180`, `http_client.py <= 418`, `tabs_presenter.py <= 1,165` |
| Doc link / lint check (Step 8) | `make lint-docs` / `make check-docs-links` | Confirm `doc/dev/logging.md` formatting and cross-links |

## Q&A

- **Q: Should `RequestWorker.run()` use `execution_context(self.execution_id)` or
  `optional_execution_context(self.execution_id)`?**
  **A:** `execution_context(self.execution_id)`. Per `10-requirements.md` FR-5 and
  `PYPOST-1673/20-architecture.md` § 6 (`EID-2`), `RequestWorker.__init__` resolves
  `self.execution_id = (execution_id or "").strip() or get_execution_id() or new_execution_id()`,
  so every `RequestWorker` instance has a valid 16-hex identifier even when instantiated directly
  outside `TabsPresenter`. `execution_context(self.execution_id)` binds it for the duration of
  `run()` and unconditionally resets `_current_execution_id` in `finally`, keeping direct
  `worker.run()` unit tests isolated with zero leaked context. Direct calls to
  `RequestService.execute()` and `HTTPClient.send_request()` outside `RequestWorker` still see an
  unbound context and emit `execution_id=-`.
- **Q: Why does `script_output_ignored` (`tabs_presenter_worker.py:167`) use
  `execution_id_suffix(resolved_eid)` instead of `execution_id=%s` with `execution_id_or_dash`?**
  **A:** `tests/test_tabs_presenter.py:356-374` (`test_on_script_output_rejects_invalid_error_payload`)
  calls `p._on_script_output(tab, [], {...})` directly on a fresh tab with no active send or
  context and asserts exact equality against
  `"WARNING:pypost.ui.presenters.tabs_presenter_worker:script_output_ignored reason=invalid_error_type type=dict"`.
  Per the reconciled exception in `ai-tasks/PYPOST-1743/10-requirements.md` (`AC-1`, `FR-5`, and
  `FR-7`), using `execution_id_suffix(resolved_eid)` (designed in `PYPOST-1742` specifically for
  characterization-sensitive sites — `doc/dev/logging.md:96`) emits `" execution_id=<eid>"` on
  every real GUI send and whenever an `execution_id` or active context is present (verified by
  `test_script_output_ignored_emits_execution_id_when_bound` in
  `tests/test_http_execution_id_propagation.py`), while omitting the suffix on direct unbound calls
  so `tests/test_tabs_presenter.py` stays 100% unchanged (`AC-5`, `NFR-1`). All other 19 in-scope
  events use explicit `execution_id=%s` with `execution_id_or_dash(...)` (or `self.execution_id`).
- **Q: Why guard `getattr(tab.worker, "execution_id", None)` with `isinstance(..., str)`?**
  **A:** Existing tests (`tests/test_worker_race.py:87, 144`) attach bare `MagicMock()` instances
  to `tab.worker`. Without `isinstance(..., str)`, `getattr(mock, "execution_id", None)` yields a
  child `MagicMock`, causing `execution_id_or_dash(...)` to call `.strip()` on a mock and log
  `execution_id=<MagicMock ...>`. Coercing non-`str` values to `None` guarantees clean
  `execution_id=-` fallback on mock workers without affecting real `RequestWorker` instances.
- **Q: How does `pypost/core/qt/worker.py` stay `<= 180` LOC starting from 180/180?**
  **A:** Removing the 4 redundant `# Define callback for ...` comments plus 3 blank lines between
  the trivial 2-line nested callbacks (`:112-127`, `-7` lines), hoisting
  `err = result.execution_error` to collapse the two multi-line `if (result.execution_error and ...)`
  blocks (`:140-145` and `:152-155`, `-7` lines), and inlining `stopped = self._stop_event.is_set()`
  (`:164`, `-1` line) recovers 15 lines before adding the `+11` to `+13` lines of `execution_id`
  wiring, finishing at **176–178 LOC `<= 180`** with zero behavior changes and zero `FILE_CAPS`
  raises.
- **Q: How does downstream `PYPOST-1669` (`TD-12`) reuse this work?**
  **A:** Every excluded HTTP-chain failure, timeout, and cancel log in `RequestWorker`,
  `RequestService`, and `HTTPClient` already executes inside `with execution_context(self.execution_id):`,
  and `RequestTab._execution_id` plus `RequestWorker.execution_id` are already populated for UI
  error/cancel handlers in `tabs_presenter_worker.py`. `PYPOST-1669` can enrich all 17 excluded
  events directly without changing propagation plumbing.
