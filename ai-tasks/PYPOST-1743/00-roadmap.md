# Roadmap: PYPOST-1743

## Task Metadata

- **Implementation language**: Python (GUI presenter, Qt worker, core HTTP execution services,
  offscreen Qt pytest suite, and Markdown documentation in `doc/dev/logging.md`)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1743/10-requirements.md`.
  - Business reason: child `EID-2` of epic `PYPOST-1663` (`TD-6` / `F-P1-007` from observability
    audit `PYPOST-1617`, P1 — High; decomposed in `PYPOST-1673`). Today the GUI HTTP send chain
    breaks correlation at `RequestWorker` → `RequestService`, and neither `request_service.py` nor
    `http_client.py` logs any execution identifier, preventing operators and developers from
    correlating a GUI send with its retries, transport activity, history writes, stop actions, and
    completion callbacks.
  - Sources read: Jira `PYPOST-1743` (Debt, High, 5 SP, parent `PYPOST-1663`, Sprint 2134),
    `ai-tasks/PYPOST-1663/decomposition-notes.md`, `ai-tasks/PYPOST-1673/20-architecture.md`,
    `ai-tasks/PYPOST-1617/60-tech-debt.md` (`TD-6`, `TD-12`), `pypost/core/execution_context.py`,
    `pypost/ui/presenters/tabs_presenter.py`, `pypost/ui/presenters/tabs_presenter_worker.py`,
    `pypost/core/qt/worker.py`, `pypost/core/request_service.py`, `pypost/core/http_client.py`,
    `pypost/core/execute_request_protocol.py`, `pypost/core/http_client_protocol.py`,
    `scripts/audit_baseline_metrics.py`, `function-complexity-caps.toml`, `mypy-baseline.json`,
    and `doc/dev/logging.md`.
  - Baseline verified: `pypost/core/execution_context.py` (102 LOC, landed in
    `PYPOST-1742`) is available; `tabs_presenter.py` is 1,080 / 1,165 LOC (85 headroom),
    `tabs_presenter_worker.py` is 236 LOC (uncapped), `core/qt/worker.py` is 180 / 180 LOC (0
    headroom), `request_service.py` is 444 LOC (uncapped), `http_client.py` is 399 / 418 LOC (19
    headroom); 0 functions in these 5 modules appear in `function-complexity-caps.toml`;
    `mypy-baseline.json` error count is 175; all 20 in-scope events (including 2 retained sites at
    `worker.py:173` and `http_client.py:162`) and all 17 excluded `TD-12` / pre-mint event names
    (21 call sites) verified against live code.
  - Scope boundary & dependencies: depends on `PYPOST-1742` (done); unblocks `PYPOST-1746` (`EID-4`)
    and `PYPOST-1669` (`TD-12`). Strictly excludes `TD-12` failure/timeout/cancel events, protocol
    signature changes, other operational chains, and distributed tracing / OTel spans.
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1743/20-architecture.md`.
  - Propagation design: `TabsPresenter._handle_send_request_locked` mints `new_execution_id()`,
    stores `sender_tab._execution_id`, passes `execution_id=eid` to `RequestWorker`, and captures
    `eid` in `request_finished` / `script_output` signal lambdas; `RequestWorker.__init__` accepts
    optional `execution_id: str | None = None` (inheriting active context or minting when omitted
    per FR-5) and `RequestWorker.run()` binds `with execution_context(self.execution_id):`;
    `RequestService` and `HTTPClient` read `execution_id_or_dash()` with zero changes to
    `ExecuteRequestProtocol` or `HTTPClientProtocol`.
  - Regression & test-contract safeguards: uses `execution_id_suffix` on `script_output_ignored`
    (`tabs_presenter_worker.py:167`) so the exact `assertEqual` in
    `tests/test_tabs_presenter.py:367-373` stays unchanged while all GUI sends emit
    `execution_id=<eid>`; coerces non-`str` `worker.execution_id` attributes (bare `MagicMock` in
    `tests/test_worker_race.py:87,144`) to `None` → `execution_id=-`; preserves ERROR allowlist
    prefixes (`RequestWorker unexpected error`, `dot_path_segment_rejected`,
    `blank_path_segment_rejected`).
  - Strict `FILE_CAPS` plan (zero raises): `pypost/core/qt/worker.py` recovers 15 lines (`:112-127`
    callback comments/blanks `-7`, hoisted `err = result.execution_error` `-7`, inlined `stopped`
    `-1`) to finish at `176–178 / 180 LOC`; `pypost/core/http_client.py` adds `+5` lines →
    `404 / 418 LOC`; `pypost/ui/presenters/tabs_presenter.py` adds `~13` lines → `~1,093 / 1,165
    LOC`.
  - 20-event in-scope logging matrix and 17-event (21-site) excluded `TD-12` (`PYPOST-1669`)
    non-modification boundary documented; Step 3 red repro designed for
    `tests/test_http_execution_id_propagation.py` (offscreen Qt + loopback `ThreadingHTTPServer`,
    `@pytest.mark.timeout(30)`, bounded `process_until`).
- [x] **STEP 3: Failing Repro Test**
  - Red test: `tests/test_http_execution_id_propagation.py` (5 tests, module-level
    `pytestmark = pytest.mark.timeout(30)`, shared `qapp` fixture, bounded `process_until`,
    in-process loopback `ThreadingHTTPServer` `/ok` & `/slow`).
  - Red run (`make test PYTEST_ARGS="tests/test_http_execution_id_propagation.py"`): **5 failed / 0
    passed in 2.31s** — every test drove the real offscreen Qt / loopback HTTP path cleanly and
    failed on missing `execution_id` fields (`request_send_initiated` lacking 16-hex `execution_id`
    across the 5-component GUI send, consecutive-send, and stop-request tests;
    `retry_policy_resolved` lacking `execution_id=-` on direct unbound calls; and
    `script_output_ignored` lacking `execution_id=<eid>` under active `execution_context`).
  - `make lint` and `make test PYTEST_ARGS="tests/test_suite_qapp_alignment.py"` both pass (exit 0);
    zero production files modified.
- [x] **STEP 4: Development**
  - [x] Implemented `execution_id` propagation and logging across all 5 target HTTP-chain modules per `20-architecture.md` (zero protocol changes, zero `FILE_CAPS`/complexity/mypy raises, all 17 excluded `TD-12` event names / 21 call sites untouched):
    - `pypost/core/qt/worker.py` (170 / 180 LOC): added optional `execution_id: str | None = None` to `RequestWorker.__init__` (inherits active context or mints 16-hex ID when omitted), wrapped `run()` in `with execution_context(self.execution_id):`, passed bound signal/event callbacks directly and hoisted `err = result.execution_error` to stay 10 lines under cap, and emitted `execution_id=%s` on all 4 in-scope events (`worker_stop_requested`, `worker_run_started`, `worker_run_completed`, and `TD-6`-retained `RequestWorker unexpected error: %s`).
    - `pypost/ui/presenters/tabs_presenter.py` (1,095 / 1,165 LOC): initialized `RequestTab._execution_id`, minted `new_execution_id()` at send start (`request_send_initiated`), logged coerced in-flight worker `execution_id` on `request_stop_requested`, passed `execution_id` to `RequestWorker`, and bound `eid=execution_id` in `request_finished` and `script_output` signal lambdas.
    - `pypost/ui/presenters/tabs_presenter_worker.py` (263 LOC): added `coerce_execution_id` guard for `MagicMock` workers, added optional `execution_id: str | None = None` to `_on_request_finished` and `_on_script_output`, emitted `execution_id=%s` on `request_finished`, `script_output`, and `stale_worker_cleared`, and appended `execution_id_suffix(resolved_eid)` on `script_output_ignored` (preserving `tests/test_tabs_presenter.py:367-373` unchanged).
    - `pypost/core/request_service.py` (453 LOC): added `execution_id=%s` via `execution_id_or_dash()` on all 6 in-scope events (`retry_policy_resolved`, `http_attempt`, `retryable_status`, `retry_backoff`, `history_masking_applied`, `history_entry_recorded`).
    - `pypost/core/http_client.py` (404 / 418 LOC): added `execution_id=%s` via `execution_id_or_dash()` on all 4 in-scope events (`dot_path_segment_rejected`/`blank_path_segment_rejected`, `sse_stream_detected`, `response_body_truncated`, `request_complete`).
  - [x] Expanded `tests/test_http_execution_id_propagation.py` (9 tests total, module-level `pytestmark = pytest.mark.timeout(30)`, bounded waits) so all 5 Step 3 repro tests pass green and all remaining in-scope events (`retryable_status`, `retry_backoff`, `sse_stream_detected`, `response_body_truncated`, `dot_path_segment_rejected`, `blank_path_segment_rejected`, `RequestWorker unexpected error`, `script_output`, `stale_worker_cleared`) plus `MagicMock` worker fallback are verified.
  - [x] Step 4 review fixes in `tests/test_http_execution_id_propagation.py`: guarded worker Qt method calls with `shiboken6.isValid(worker)`, drained `QEvent.Type.DeferredDelete` + `qapp.processEvents()` after each send/stop wait, replaced bare `presenter.widget.close()` across all 5 GUI tests with `_teardown_presenter` (`presenter.teardown(timeout_ms=5_000)` + `dispose_qt_root`), and isolated the 3 intentional negative-path ERROR log assertions via `_capture_isolated_logs` (`propagate = False` with restored state in `finally`) for `+0` ERROR lines on the root logger (`expected_log_allowlist.yaml` untouched).
  - [x] Verification (Make-only):
    - 11-file test suite (`test_http_execution_id_propagation.py`, `test_tabs_presenter.py`, `test_worker.py`, `test_worker_race.py`, `test_execute_request_protocol.py`, `test_http_client_protocol.py`, `test_request_service.py`, `test_http_client.py`, `test_retry.py`, `test_suite_qapp_alignment.py`, `test_verify_test_log_guardrails.py`): **3/3 consecutive clean runs (11/11 files passed in 6.54s, 6.81s, 6.27s; zero SIGBUS, zero failures)**.
    - Root-logger ERROR check on `tests/test_http_execution_id_propagation.py` (`--log-file-level=WARNING`): **0 ERROR lines** (4 expected WARNING lines only).
    - Additional covering suites (`test_tabs_presenter_insert.py`, `test_tabs_presenter_on_request_error.py`, `test_http_client_sse_probe.py`, `test_retryable_status_codes_parse.py`): **4/4 files passed (1.41s)**. (Pre-existing `tests/test_tabs_presenter_response_display.py::test_error_discards_pending_chunk_flush` native crash is tracked in `PYPOST-1636`; its 3 `_on_request_finished` tests pass.)
    - `make lint`: passed (test lint baseline 408 OK, flake8 0 errors, markdown lint 17 files OK, relative link check 19 files OK).
    - `make check-complexity`: passed (111 entries checked, 0 violations).
    - `make typecheck`: passed (`mypy-baseline.json` steady at 175 known errors).
    - `make check-baseline-metrics`: passed (`FILE_CAPS` respected with zero raises).
    - `make verify-ai-tasks`: passed.
- [x] **STEP 5: Code Cleanup**
  - Artifact: `ai-tasks/PYPOST-1743/40-code-cleanup.md`.
  - Audited full `PYPOST-1743` diff across all 5 modified production modules and `tests/test_http_execution_id_propagation.py`: zero lines > 100 chars, zero unused imports/variables, zero debug prints, zero merge conflicts, zero `TD-12` edits, zero protocol changes, zero `doc/dev/logging.md` edits.
  - Safe readability cleanups in `tests/test_http_execution_id_propagation.py`: normalized stdlib import grouping, updated `_LoopbackHTTPServer` docstring to list all 4 endpoints, and deduplicated `_send_sse`/`_send_json` via `_send_response` (695 → 691 LOC).
  - LOC caps verified: `worker.py` 170 / 180, `http_client.py` 404 / 418, `tabs_presenter.py` 1,095 / 1,165, `tabs_presenter_worker.py` 263, `request_service.py` 453.
  - Make-only verification passed: `make lint`, `make check-complexity` (111 entries, 0 violations), `make typecheck` (175 baseline), `make check-baseline-metrics`, `make verify-ai-tasks`, and 11-file `make test` suite (11/11 files passed in 6.68s).
- [x] **STEP 6: Observability**
  - Artifact: `ai-tasks/PYPOST-1743/50-observability.md`.
  - Audited all 20 in-scope GUI HTTP send-chain events across `tabs_presenter.py` (2),
    `tabs_presenter_worker.py` (4), `core/qt/worker.py` (4, including `TD-6`-retained `:158`),
    `core/request_service.py` (6), and `core/http_client.py` (4, including `TD-6`-retained `:163`):
    verified syslog-compatible log levels unchanged (2 `ERROR`, 3 `WARNING`, 3 `INFO`, 12 `DEBUG`),
    100% lazy `%` formatting, 19 `execution_id=%s` sites + 1 `execution_id_suffix` site
    (`script_output_ignored` preserving `tests/test_tabs_presenter.py:367-373`), and
    `coerce_execution_id` guards against `MagicMock` / blank values.
  - PII & secret-safety verified: opaque 16-hex `execution_id` token only, zero headers/tokens/
    bodies/rejected `err` payloads leaked, preserved `_template_error_log_url` / `_error_log_url`
    URL sanitization and scalar `hidden_key_count` masking logs.
  - Guardrails & strict boundaries verified: `tests/expected_log_allowlist.yaml` untouched
    (`baseline_error_count: 255`, `error_margin: 5`), both `ERROR` prefixes aligned, `+0` root
    `ERROR` drift (`_capture_isolated_logs`), all 17 excluded `TD-12` (`PYPOST-1669`) / pre-mint
    event names (21 call sites) untouched, zero OTel spans or extra Prometheus metrics added, and
    `doc/dev/logging.md` untouched (Step 8).
  - Verification (Make-only): `make verify-ai-tasks` and `make lint` passed.
- [x] **STEP 7: Technical Debt Analysis**
  - Artifact: `ai-tasks/PYPOST-1743/60-tech-debt.md`.
  - Audited full `PYPOST-1743` diff across all 5 modified production modules and
    `tests/test_http_execution_id_propagation.py` against `10-requirements.md`,
    `20-architecture.md`, and `do-testing`: **0 BLOCKERs**, **0 new Jira follow-up issues needed**,
    all 9 tests have explicit `pytestmark = pytest.mark.timeout(30)` + bounded waits + isolated
    negative-path `ERROR` capture (`+0` allowlist drift), all 20/20 in-scope events covered, and
    zero `FILE_CAPS` / complexity / mypy / protocol regressions.
  - Documented intentional `NON-BLOCKER` trade-offs (`execution_id_suffix` on
    `script_output_ignored` preserving `tests/test_tabs_presenter.py:356-374`, `tab._execution_id`
    retained across completion for `PYPOST-1669`, `worker.error` lambda untouched for `TD-12`,
    Step 8 `doc/dev/logging.md` update pending for `AC-4`) and explicitly cross-referenced
    already-tracked Jira issues (`PYPOST-1669` `TD-12`, `PYPOST-1744`/`PYPOST-1745`/`PYPOST-1746`
    sibling EID tasks, `PYPOST-1665` `TD-8`, `PYPOST-1659` `TD-2`, `PYPOST-1666` `TD-9`, and
    pre-existing `PYPOST-1636` crash in
    `tests/test_tabs_presenter_response_display.py::test_error_discards_pending_chunk_flush`).
  - Verification (Make-only): `make verify-ai-tasks` and `make lint` passed.
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/logging.md`:
    - Added `### GUI HTTP send chain (PYPOST-1743)` under `## Execution Identifiers` (and marked
      GUI HTTP send implemented in `### Operation starts`), documenting minting in
      `TabsPresenter._handle_send_request_locked`, `RequestWorker(execution_id=...)` and
      `with execution_context(self.execution_id):` in `RequestWorker.run()`, protocol-preserving
      `execution_id_or_dash()` reads in `RequestService` / `HTTPClient` (zero changes to
      `ExecuteRequestProtocol` or `HTTPClientProtocol`), `TabsPresenterWorkerHandlers` signal
      lambda handoff and `coerce_execution_id` fallback, the 19 `execution_id=%s` (`-` unbound)
      + 1 `execution_id_suffix` (`script_output_ignored`) contract, and the 17-event (21-site)
      excluded `TD-12` (`PYPOST-1669`) / pre-mint boundary.
    - Updated `## Domain Event Catalog` (`### HTTP requests and retries` and `### History`) to list
      `execution_id` on all 20 in-scope events (including `RequestWorker unexpected error` and
      `script_output_ignored`) while keeping all excluded `TD-12` failure, timeout, and
      cancellation rows untouched.
  - Verification (Make-only): `make lint` (test lint, flake8, markdown lint, relative links) and
    `make verify-ai-tasks` passed.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1743/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1743/20-architecture.md`

### STEP 3: Failing Repro

- `tests/test_http_execution_id_propagation.py`

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1743/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1743/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1743/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
