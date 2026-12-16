# PYPOST-1743: Technical Debt Analysis

Honest post-implementation evaluation of the `PYPOST-1743` (`EID-2`) changes across
`pypost/ui/presenters/tabs_presenter.py`, `pypost/ui/presenters/tabs_presenter_worker.py`,
`pypost/core/qt/worker.py`, `pypost/core/request_service.py`, `pypost/core/http_client.py`, and
`tests/test_http_execution_id_propagation.py` against `ai-tasks/PYPOST-1743/10-requirements.md`,
`ai-tasks/PYPOST-1743/20-architecture.md`, and `do-testing` rules.

**Summary Verdict:**

- **BLOCKER items (P0 / P1):** `0`
- **NON-BLOCKER items (intentional trade-offs, minor observations, and Step 8 in-task work):** `6`
- **New Jira follow-up issues required:** `0` (all remaining operational chains, HTTP failure
  enrichment, HTTP metrics ownership, adjacent logging debt, and the pre-existing Qt test crash are
  already tracked in existing Jira issues)

## Shortcuts Taken

No temporary hacks, workarounds, or unapproved architectural deviations were introduced in the five
production modules or `tests/test_http_execution_id_propagation.py`. The following intentional
design compromises and scope-boundary choices are documented for transparency:

1. **`NON-BLOCKER` — `execution_id_suffix` exception on `script_output_ignored`
   (`pypost/ui/presenters/tabs_presenter_worker.py:187-191`):**
   - Nineteen of the twenty in-scope events emit explicit `execution_id=%s` (`execution_id=-` when
     unbound), whereas `script_output_ignored` appends `execution_id_suffix(resolved_eid)` (emits
     `" execution_id=<eid>"` whenever an explicit `execution_id`, `tab._execution_id`, or active
     `execution_context` is present, and omits the suffix on direct unbound calls).
   - *Rationale:* Explicitly reconciled in `10-requirements.md` (`AC-1`, `FR-5`, `FR-7`) and
     `20-architecture.md` to preserve the exact-string assertion in
     `tests/test_tabs_presenter.py:356-374` (`test_on_script_output_rejects_invalid_error_payload`)
     with zero test edits (`AC-5`, `NFR-1`). Every real GUI send still emits `execution_id=<eid>`.
   - *Follow-up needed:* None.
2. **`NON-BLOCKER` — `RequestTab._execution_id` is overwritten on new sends rather than reset in
   `_clear_tab_worker` (`pypost/ui/presenters/tabs_presenter.py:132, 877`;
   `pypost/ui/presenters/tabs_presenter_worker.py:240-259`):**
   - `tab._execution_id` retains the most recently started send's `execution_id` after
     `_clear_tab_worker(tab)` clears `tab.worker = None`, until the next send overwrites it.
   - *Rationale:* In production GUI execution, `worker.request_finished` and `worker.script_output`
     bind `eid=execution_id` explicitly in their signal lambdas, and keeping `tab._execution_id`
     populated leaves it readable for downstream `_on_request_error` enrichment in `PYPOST-1669`
     (`TD-12`). The only edge case is a direct synthetic test call to `_on_script_output(tab, ...)`
     without `execution_id=` on a tab that already completed a prior send, which would inherit the
     prior send's ID rather than `"-"`.
   - *Follow-up needed:* None (acceptable trade-off; `PYPOST-1669` can also bind `eid=execution_id`
     on `worker.error.connect(...)` when enriching `_on_request_error`).
3. **`NON-BLOCKER` — `worker.error` signal lambda intentionally leaves `_on_request_error` signature
   untouched (`pypost/ui/presenters/tabs_presenter.py:884-886`):**
   - Unlike `worker.request_finished` and `worker.script_output`, `worker.error` still connects
     `lambda err, t=sender_tab, g=generation: self._on_request_error(t, err, g)` without passing
     `execution_id=eid`.
   - *Rationale:* Strictly respects the `TD-12` (`PYPOST-1669`) boundary (`10-requirements.md`
     `AC-1`, `FR-7`), which owns `request_cancelled` and `request_error`. `PYPOST-1669` already has
     both `tab._execution_id` and `tab.worker.execution_id` (and can add `execution_id=eid` to the
     `worker.error` lambda when it touches `_on_request_error`).
   - *Follow-up needed:* Already tracked in `PYPOST-1669` (`TD-12`).
4. **`NON-BLOCKER` — `doc/dev/logging.md` HTTP and History catalog update deferred to Step 8
   (`AC-4`):**
   - Per `td-roadmap` and `20-architecture.md`, `doc/dev/logging.md` is owned by Step 8
     (`td-70-dev-docs`), which runs immediately after Step 7 and completes `AC-4` before
     `PYPOST-1743` is committed and closed.
   - *Follow-up needed:* None (completed within `PYPOST-1743` Step 8).

## Code Quality Issues

No code quality defects, linter errors, type regressions, complexity violations, or `FILE_CAPS`
breaches were introduced:

- **Strict `FILE_CAPS` compliance (zero cap raises):**
  - `pypost/core/qt/worker.py`: **170 / 180 LOC** (10 lines headroom; improved over the 176–178 LOC
    Step 2 budget by passing bound callbacks `self.chunk_received.emit`, `self._stop_event.is_set`,
    `self.headers_received.emit`, and `self.retry_attempt.emit` directly instead of four trivial
    nested wrapper functions — a clean, behavior-preserving refinement over `20-architecture.md`).
  - `pypost/core/http_client.py`: **404 / 418 LOC** (14 lines headroom).
  - `pypost/ui/presenters/tabs_presenter.py`: **1,095 / 1,165 LOC** (70 lines headroom).
  - `pypost/ui/presenters/tabs_presenter_worker.py`: **263 LOC** (uncapped).
  - `pypost/core/request_service.py`: **453 LOC** (uncapped).
- **Shared coercion helper (`pypost/ui/presenters/tabs_presenter_worker.py:23-28`):**
  - Promoted `_coerce_execution_id` (planned as private in `20-architecture.md`) to module-level
    `coerce_execution_id` and imported it in `tabs_presenter.py`, avoiding duplicate
    `isinstance(..., str)` / `.strip()` guards against bare `MagicMock` workers
    (`tests/test_worker_race.py:87, 144`).
- **Complexity, typing, and linting:**
  - `make check-complexity`: `111` registered entries checked, `0` violations; touched functions
    remain clean (`RequestWorker.__init__` CC 11 / ND 1, `RequestWorker.run` CC 9 / ND 3,
    `coerce_execution_id` CC 3 / ND 1, `_on_request_finished` CC 7 / ND 1, `_on_script_output`
    CC 8 / ND 2, `_clear_tab_worker` CC 5 / ND 1, `_handle_send_request_locked` CC 8 / ND 1).
  - `make typecheck`: `mypy-baseline.json` steady at `175` known errors (`+0`).
  - `make lint`: `0` flake8 errors, `0` lines > 100 chars, test-lint baseline steady at `408`.
- **Hardcoded values:** None introduced in production code. All `execution_id` generation,
  formatting, and fallback constants remain centralized in `pypost/core/execution_context.py`.
- **Protocol & boundary integrity:** `ExecuteRequestProtocol.execute` and
  `HTTPClientProtocol.send_request` are completely untouched (`AC-2`), and all 17 excluded `TD-12`
  / pre-mint event names (21 call sites) remain strictly untouched (`AC-1`).

## Missing Tests

### Timeout, Bounded-Wait, and `caplog` Guardrail Compliance (`do-testing`)

- **Explicit timeout markers: PASS (`0 BLOCKERs`).** `tests/test_http_execution_id_propagation.py:31`
  declares module-level `pytestmark = pytest.mark.timeout(30)` covering all 9 tests using the
  default signal-based timeout (not `method="thread"`, compliant with `do-testing` GUI rules and
  within the 30–60 s GUI presenter tier).
- **Bounded internal waits: PASS.** Every wait in `tests/test_http_execution_id_propagation.py` has
  an explicit bound and zero wall-clock `time.sleep` calls:
  - `self.server.release_slow.wait(timeout=5.0)` (`:65`)
  - `thread.join(timeout=5.0)` (`:114`)
  - `presenter.teardown(timeout_ms=5_000)` (`:189`)
  - `worker.wait(5_000)` (`:244`)
  - `process_until(..., timeout_ms=5_000)` (`:268-275`, `:413-419`)
  - `server.slow_arrived.wait(timeout=5.0)` (`:406`)
- **Qt lifecycle & `qapp` alignment: PASS.** Uses the shared `qapp` fixture from `tests/conftest.py`
  (`test_suite_qapp_alignment.py` passes), guards worker Qt calls with `shiboken6.isValid`, drains
  `QEvent.Type.DeferredDelete`, and disposes every presenter via `presenter.teardown(timeout_ms=5_000)`
  + `dispose_qt_root`.
- **Error-path logging & allowlist guardrail: PASS.** All 3 intentional negative-path `ERROR` log
  assertions (`dot_path_segment_rejected`, `blank_path_segment_rejected`,
  `RequestWorker unexpected error`) capture records via `_capture_isolated_logs` (`propagate = False`
  restored in `finally`), verifying both behavioral assertions and log content with `+0` root-logger
  `ERROR` drift (`tests/expected_log_allowlist.yaml` untouched; `test_verify_test_log_guardrails.py`
  passes).

### Coverage Assessment

All **20 of 20** in-scope log events have automated test coverage across
`tests/test_http_execution_id_propagation.py` (9 tests) and existing suites (including
`tests/test_tabs_presenter.py:356-374` for the direct unbound `script_output_ignored` contract).
Two minor, non-blocking edge cases remain untested:

1. **`NON-BLOCKER` — Concurrent multi-tab GUI sends in flight simultaneously:**
   - `test_consecutive_gui_sends_mint_distinct_execution_ids` proves sequential sends on one tab
     mint distinct IDs without leakage, while concurrent sends across two open `RequestTab`s are
     guaranteed structurally by per-worker `QThread` `ContextVar` isolation and per-lambda
     `eid=execution_id` closures rather than a simultaneous two-tab test.
   - *Follow-up needed:* None (adequate coverage for `AC-3` and Epic AC-6).
2. **`NON-BLOCKER` — Direct unbound `_on_request_finished` log-field assertion:**
   - Existing `tests/test_tabs_presenter_response_display.py` exercises
     `presenter._on_request_finished(tab, _response(body))` with 2 positional arguments and no
     active context (proving backward compatibility), but does not explicitly assert
     `execution_id=-` on that direct-call log record (unlike unbound `script_output`,
     `stale_worker_cleared`, `request_stop_requested`, `RequestService`, and `HTTPClient`, which all
     explicitly assert `execution_id=-`).
   - *Follow-up needed:* None (behavior is exercised and trivial via `execution_id_or_dash`).

## Performance Concerns

None.

- **Per-send overhead:** one `uuid.uuid4().hex[:16]` mint per GUI HTTP send in
  `TabsPresenter._handle_send_request_locked`, one `ContextVar.set()` / `reset(token)` pair per
  `RequestWorker.run()` (O(1) C-level HAMT operation in CPython), and O(1) `ContextVar.get()`
  lookups at log call sites — negligible relative to HTTP network I/O and Qt UI dispatch.
- **Reduced closure allocations:** passing bound callbacks directly in `RequestWorker.run()`
  (`self.chunk_received.emit`, `self._stop_event.is_set`, `self.headers_received.emit`,
  `self.retry_attempt.emit`) eliminates four per-send nested closure allocations compared to the
  prior implementation.
- **Formatting & memory safety:** 100% lazy `%`-formatting across all 20 sites, zero f-strings in
  log calls, zero new threads/locks/caches, and only one 16-char `str` reference retained on
  `RequestTab` / `RequestWorker`.

## Acceptance Criteria Assessment (`10-requirements.md`)

| Criterion | Status at Step 7 | Classification | Notes |
| --- | --- | --- | --- |
| **AC-1** — All 20 in-scope events emit `execution_id`; 17 excluded `TD-12` / pre-mint events untouched | **MET** | `N/A` (satisfied) | Verified across all 5 modules (19 `execution_id=%s` + 1 `execution_id_suffix` on `script_output_ignored`) and verified 0 edits to all 21 excluded call sites. |
| **AC-2** — `ExecuteRequestProtocol.execute` and `HTTPClientProtocol.send_request` unchanged | **MET** | `N/A` (satisfied) | Both protocol files untouched (`git status -s`); protocol test suites pass unchanged. |
| **AC-3** — `tests/test_http_execution_id_propagation.py` proves end-to-end GUI correlation (`>= 4` components), distinct consecutive IDs, and stop correlation | **MET** | `N/A` (satisfied) | 9 tests (`pytestmark = pytest.mark.timeout(30)`, bounded waits), proves identical 16-hex ID across all 5 components (`tabs_presenter`, `core.qt.worker`, `core.request_service`, `core.http_client`, `tabs_presenter_worker`), distinct consecutive IDs, and stop correlation; 3/3 consecutive clean runs. |
| **AC-4** — `doc/dev/logging.md` HTTP and History catalog notes updated | **PENDING STEP 8** | `NON-BLOCKER` (in-task) | Scheduled for Step 8 (`td-70-dev-docs`) per `td-roadmap`; completes before `PYPOST-1743` close. |
| **AC-5** — Regression suites and Make-only quality gates pass with zero cap/baseline raises | **MET (targeted; full `make check` after Step 8)** | `NON-BLOCKER` (in-task) | 11-file + 4-file covering suites pass unchanged (excluding pre-existing `PYPOST-1636` crash noted below); `make lint`, `make check-complexity`, `make typecheck` (175), `make check-baseline-metrics` (zero raises), and `make verify-ai-tasks` all pass. Full `make check` runs after Step 8 docs edit. |

## Follow-up Tasks

**New Jira issues needed: `0`.** No P0/P1 blockers or unticketed P2/P3 debt were introduced by
`PYPOST-1743`.

All adjacent, downstream, and pre-existing items surfaced during this task are already tracked in
existing Jira issues (do not duplicate):

### Pre-existing Test Failure Observed During Verification

- **`NON-BLOCKER — pre-existing` (`PYPOST-1636`):**
  - Test node id: `tests/test_tabs_presenter_response_display.py::test_error_discards_pending_chunk_flush`
  - Observation: pre-existing native Qt/PySide6 crash in `test_tabs_presenter_response_display.py`
    (unrelated to `PYPOST-1743`; `_on_request_error` was not modified by `PYPOST-1743`, and the
    file's 3 `_on_request_finished` tests pass cleanly). Already tracked in Jira `PYPOST-1636`.

### Already-Tracked Downstream & Adjacent Observability Work

- **`PYPOST-1669` (`TD-12`)** (`NON-BLOCKER — already tracked`): enrich the 17 excluded HTTP-chain
  `M-10` failure, timeout, and cancel event names (21 call sites) plus Git failure/cancel events
  with `execution_id`, cause fields, and `elapsed_ms`. Reuses `RequestWorker.run()`'s
  `execution_context(self.execution_id)` binding and `RequestTab._execution_id` /
  `RequestWorker.execution_id` landed in `PYPOST-1743`.
- **`PYPOST-1744` (`EID-3`)** (`NON-BLOCKER — already tracked`): sibling Epic `PYPOST-1663` child
  propagating `execution_id` across MCP worker lifecycle and `MSG_V = 1` IPC pipes
  (`McpProcessSupervisor` -> IPC -> `mcp_worker_process`).
- **`PYPOST-1745` (`EID-5`)** (`NON-BLOCKER — already tracked`): sibling Epic `PYPOST-1663` child
  propagating `execution_id` across Git library operations and subprocess spawns
  (`LibraryManagerService` -> `GitLibraryService` -> `git`).
- **`PYPOST-1746` (`EID-4`)** (`NON-BLOCKER — already tracked`): sibling Epic `PYPOST-1663` child
  propagating `execution_id` across MCP tool calls and activity log (`MCPServerImpl` ->
  `RequestService` -> `HTTPClient` -> `McpActivityLog` / `mcp_observability`), directly reusing the
  `RequestService` and `HTTPClient` context reads landed in `PYPOST-1743`.
- **`PYPOST-1665` (`TD-8`)** (`NON-BLOCKER — already tracked`): HTTP metric counter ownership and
  metrics instrumentation (strictly excluded from `PYPOST-1743`; `execution_id` must remain
  excluded from Prometheus metric labels to avoid cardinality explosion).
- **`PYPOST-1659` (`TD-2`)** and **`PYPOST-1666` (`TD-9`)** (`NON-BLOCKER — already tracked`):
  log-level/event-name normalization policy and URL redaction standardization (strictly excluded
  from `PYPOST-1743`).
