# PYPOST-1743: Propagate `execution_id` across GUI HTTP send chain (`TabsPresenter` to `HTTPClient`)

## Goals

Epic [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) ("Create an execution
identifier at each operation start and propagate it across signals, IPC and services", Epic, High)
addresses follow-up debt `TD-6` from the observability and logging audit
[PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) (finding `F-P1-007`, P1 — High).
Audit § 8.4 rated the GUI HTTP send / cancel chain as **Partial** because correlation breaks at the
`RequestWorker` → `RequestService` hop, and neither `request_service.py` nor `http_client.py` logs
any execution identifier. As a result, an operator or developer investigating a slow, retried,
truncated, stopped, or misbehaving GUI HTTP request cannot trace a single send end-to-end across
presenter initiation, background worker execution, retry orchestration, HTTP transport, history
persistence, and UI completion callbacks — nor separate logs belonging to consecutive or concurrent
sends.

Following the five-child Sprint 2134 decomposition defined in
[PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673) and the shared Qt-free
`execution_context` foundation delivered in
[PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742) (`EID-1`), this task
([PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743), child `EID-2`, Debt, High, 5 SP)
delivers end-to-end `execution_id` propagation across the GUI HTTP send chain:

1. Mint one canonical 16-character lowercase hex `execution_id` at GUI HTTP send start and carry it
   across the UI presenter, background worker thread, request execution service, HTTP transport
   client, and UI completion / script-output handlers.
2. Emit `execution_id=<eid>` on all 20 in-scope start, success, intermediate, and `TD-6`-retained
   log events (falling back to `execution_id=-` when unbound on 19 events, with the single
   characterization-sensitive exception of `script_output_ignored` at
   `tabs_presenter_worker.py:167`, which uses `execution_id_suffix` per `doc/dev/logging.md:96` to
   emit `execution_id=<eid>` whenever an execution identifier or active context is present and omit
   the suffix on direct unbound calls so `tests/test_tabs_presenter.py:367-373` passes unchanged)
   while strictly preserving the `TD-12`
   ([PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669)) boundary on `M-10`-classified
   failure, timeout, and cancel events.
3. Preserve full backward compatibility of `ExecuteRequestProtocol.execute` and
   `HTTPClientProtocol.send_request` signatures and existing covering test suites.
4. Prove end-to-end GUI correlation across at least four components with an automated offscreen Qt
   integration test suite (delivering the GUI leg of Epic AC-6), and update `doc/dev/logging.md`
   HTTP catalog notes.

**Business value:** gives operators and developers a single grep-friendly correlation key linking
every normal-path and stop-request log line of a GUI HTTP send from click to response; delivers
Epic AC-1 (GUI HTTP chain), Epic AC-2 (HTTP `TD-12` boundary), and Epic AC-6 (GUI leg); and
unblocks both MCP tool-call propagation
([PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746), which shares `RequestService` and
`HTTPClient`) and downstream HTTP failure-context enrichment
([PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669) / `TD-12`).

**Implementation language:** Python (GUI presenter, Qt worker, core HTTP execution services, and
offscreen Qt pytest suite), plus Markdown (`doc/dev/logging.md`).

## User Stories

- As an **operator or developer diagnosing a GUI HTTP request**, I want every start, retry,
  transport, history, stop, script-output, and completion log record emitted during one send to
  carry the exact same 16-hex `execution_id`, so that I can grep a single identifier and reconstruct
  the full lifecycle of that send without mixing in other requests.
- As an **operator stopping an in-flight HTTP request from the GUI**, I want the presenter stop log
  and worker stop log to carry the same `execution_id` as the in-flight send, so that I can match
  cancellation actions directly to the request they targeted.
- As an **engineer working on downstream failure enrichment (`PYPOST-1669` / `TD-12`) or MCP tool
  calls (`PYPOST-1746` / `EID-4`)**, I want `RequestService` and `HTTPClient` to read `execution_id`
  from the shared execution context without altering `ExecuteRequestProtocol` or
  `HTTPClientProtocol` signatures, and I want all `M-10`-classified failure, timeout, and cancel
  events left untouched for `PYPOST-1669`, so that downstream work composes cleanly with zero merge
  conflicts or protocol breaks.
- As a **maintainer and reviewer**, I want an automated offscreen Qt integration test against a
  loopback HTTP stub proving identical `execution_id` propagation across the full GUI HTTP chain,
  distinct IDs on consecutive sends, and stop-request correlation, while all existing suites and
  strict `FILE_CAPS` / complexity / mypy gates remain green.

## Definition of Done

Acceptance criteria below map 1:1 to Jira `PYPOST-1743` and the `EID-2` portion of parent epic
`PYPOST-1663` (Epic AC-1 GUI HTTP leg, Epic AC-2 HTTP `TD-12` boundary, Epic AC-5 HTTP catalog
notes, and Epic AC-6 GUI leg).

- **AC-1 — All 20 in-scope HTTP-chain events emit `execution_id`; excluded `TD-12` events remain
  untouched:**
  - All 20 in-scope log call sites across `pypost/ui/presenters/tabs_presenter.py` (2),
    `pypost/ui/presenters/tabs_presenter_worker.py` (4), `pypost/core/qt/worker.py` (4, including
    retained `:173`), `pypost/core/request_service.py` (6), and `pypost/core/http_client.py` (4,
    including retained `:162` covering both `dot_path_segment_rejected` and
    `blank_path_segment_rejected`) emit `execution_id=<eid>` whenever an execution identifier or
    active execution context is present. When unbound, 19 of the 20 sites emit `execution_id=%s`
    with `execution_id=-`; the single characterization-sensitive exception is `script_output_ignored`
    (`tabs_presenter_worker.py:167`), which uses `execution_id_suffix` (`doc/dev/logging.md:96`) to
    emit `execution_id=<eid>` when bound and omit the suffix on direct unbound calls so
    `tests/test_tabs_presenter.py:367-373` passes unchanged (`AC-5`, `NFR-1`).
  - All 17 excluded `TD-12` / pre-mint event names (21 call sites) listed in the Event Inventory
    below remain strictly untouched for `PYPOST-1669`.
- **AC-2 — Public protocol signatures remain unchanged:** `ExecuteRequestProtocol.execute`
  (`pypost/core/execute_request_protocol.py`) and `HTTPClientProtocol.send_request`
  (`pypost/core/http_client_protocol.py`) keep their exact existing signatures with zero added or
  altered parameters.
- **AC-3 — Automated end-to-end GUI correlation test (`tests/test_http_execution_id_propagation.py`):**
  a new offscreen Qt pytest suite (every test decorated with `@pytest.mark.timeout(30)` and using
  bounded waits per `do-testing`) drives a real GUI send (`TabsPresenter` → `RequestWorker` →
  `RequestService` → `HTTPClient` against a local loopback HTTP stub) and verifies:
  - the exact same 16-character lowercase hex `execution_id` (`^[0-9a-f]{16}$`) appears across at
    least 4 distinct components (`tabs_presenter`, `core.qt.worker`, `core.request_service`,
    `core.http_client`, and `tabs_presenter_worker`), satisfying the GUI leg of Epic AC-6;
  - two consecutive GUI sends mint two distinct 16-hex `execution_id` values;
  - stopping an in-flight request emits the in-flight send's `execution_id` on both presenter
    (`request_stop_requested`) and worker (`worker_stop_requested`) stop logs.
- **AC-4 — Developer documentation updated:** `doc/dev/logging.md` HTTP catalog entries reflect
  `execution_id` on the in-scope HTTP-chain events and note the `TD-12` (`PYPOST-1669`) boundary
  for excluded failure, timeout, and cancel events.
- **AC-5 — Regression safety and quality gates:**
  - All existing presenter, worker, protocol, request_service, http_client, and retry test suites
    pass unchanged.
  - All quality gates pass exclusively through `make` targets (`AGENTS.md`): `make check`
    (`make lint`, `make check-complexity`, `make test`, `make verify-ai-tasks`), `make typecheck`,
    and `make check-baseline-metrics` exit `0`.
  - Zero raises to `FILE_CAPS` (`pypost/core/qt/worker.py <= 180`,
    `pypost/core/http_client.py <= 418`, `pypost/ui/presenters/tabs_presenter.py <= 1,165`),
    `function-complexity-caps.toml`, or `mypy-baseline.json` totals (baseline: 175).

## Task Description

### Problem Statement

At live HEAD `95135dc4`, the shared Qt-free execution-context helper
`pypost/core/execution_context.py` (102 LOC) and the `Execution Identifiers` contract in
`doc/dev/logging.md` have landed via `PYPOST-1742`, but none of the five GUI HTTP send-chain
modules yet mint, carry, bind, or log `execution_id`:

- `pypost/ui/presenters/tabs_presenter.py` (1,080 LOC, `FILE_CAPS` 1,165) logs
  `request_send_initiated` and `request_stop_requested` without an execution identifier and creates
  `RequestWorker` without passing one.
- `pypost/ui/presenters/tabs_presenter_worker.py` (236 LOC, uncapped) logs `request_finished`,
  `script_output`, `script_output_ignored`, and `stale_worker_cleared` without an execution
  identifier.
- `pypost/core/qt/worker.py` (180 LOC, `FILE_CAPS` 180 — **0 lines headroom**) runs on a Qt
  `QThread` (which does not inherit Python `contextvars` from the spawning UI thread) and logs
  worker lifecycle events without binding or emitting `execution_id`.
- `pypost/core/request_service.py` (444 LOC, uncapped) logs retry resolution, attempts, retryable
  statuses, backoff, and history events without any correlation identifier.
- `pypost/core/http_client.py` (399 LOC, `FILE_CAPS` 418 — **19 lines headroom**) logs rejected path
  segments, SSE detection, body truncation, and request completion without any correlation
  identifier.

Because `QThread.start()` and Qt signal callbacks cross OS/event-loop thread boundaries where
`contextvars` do not propagate automatically, the GUI send chain requires explicit handoff across
the Qt boundaries combined with shared context propagation inside synchronous service/client calls.

### Scope (In Scope)

- `pypost/ui/presenters/tabs_presenter.py`
- `pypost/ui/presenters/tabs_presenter_worker.py`
- `pypost/core/qt/worker.py`
- `pypost/core/request_service.py`
- `pypost/core/http_client.py`
- `doc/dev/logging.md` (HTTP domain event catalog notes)
- `tests/test_http_execution_id_propagation.py` (new offscreen Qt integration test suite)

### Exact Event Inventory (Verified at HEAD `95135dc4`)

#### In-Scope Events (`PYPOST-1743` adds `execution_id` — 20 call sites: 19 `execution_id=%s`, 1 `execution_id_suffix`)

| # | Module | Live Line | Level | Event / Message Shape | Notes |
| ---: | --- | ---: | --- | --- | --- |
| 1 | `pypost/ui/presenters/tabs_presenter.py` | 825 | `INFO` | `request_stop_requested` | Carries in-flight worker's `execution_id` |
| 2 | `pypost/ui/presenters/tabs_presenter.py` | 835 | `INFO` | `request_send_initiated` | Operation start; mints 16-hex `execution_id` |
| 3 | `pypost/ui/presenters/tabs_presenter_worker.py` | 98 | `INFO` | `request_finished` | Correlated with originating send |
| 4 | `pypost/ui/presenters/tabs_presenter_worker.py` | 165 | `DEBUG` | `script_output` | Correlated with originating send |
| 5 | `pypost/ui/presenters/tabs_presenter_worker.py` | 167 | `WARNING` | `script_output_ignored` | Characterization-sensitive exception using `execution_id_suffix` (`doc/dev/logging.md:96`): emits `execution_id=<eid>` when bound, omits suffix on direct unbound calls to preserve `tests/test_tabs_presenter.py:367-373` (`AC-5`, `NFR-1`) |
| 6 | `pypost/ui/presenters/tabs_presenter_worker.py` | 231 | `DEBUG` | `stale_worker_cleared` | Carries cleared stale worker's `execution_id` (or `-`) |
| 7 | `pypost/core/qt/worker.py` | 97 | `DEBUG` | `worker_stop_requested` | Carries worker's `execution_id` |
| 8 | `pypost/core/qt/worker.py` | 105 | `DEBUG` | `worker_run_started` | Carries worker's `execution_id` |
| 9 | `pypost/core/qt/worker.py` | 165 | `DEBUG` | `worker_run_completed` | Carries worker's `execution_id` |
| 10 | `pypost/core/qt/worker.py` | 173 | `ERROR` | `RequestWorker unexpected error: %s` | **Retained by `TD-6`** per `PYPOST-1617/60-tech-debt.md:163` (unclassified legacy shape) |
| 11 | `pypost/core/request_service.py` | 118 | `DEBUG` | `retry_policy_resolved` | Reads active context (or `-`) |
| 12 | `pypost/core/request_service.py` | 140 | `DEBUG` | `http_attempt` | Reads active context (or `-`) |
| 13 | `pypost/core/request_service.py` | 188 | `WARNING` | `retryable_status` | Reads active context (or `-`) |
| 14 | `pypost/core/request_service.py` | 209 | `DEBUG` | `retry_backoff` | Reads active context (or `-`) |
| 15 | `pypost/core/request_service.py` | 282 | `DEBUG` | `history_masking_applied` | Reads active context (or `-`) |
| 16 | `pypost/core/request_service.py` | 292 | `DEBUG` | `history_entry_recorded` | Reads active context (or `-`) |
| 17 | `pypost/core/http_client.py` | 162 | `ERROR` | `%s method=%s url=%r` (`dot_path_segment_rejected` / `blank_path_segment_rejected`) | **Retained by `TD-6`** per `PYPOST-1617/60-tech-debt.md:163` (unclassified tokens) |
| 18 | `pypost/core/http_client.py` | 344 | `DEBUG` | `sse_stream_detected` | Reads active context (or `-`) |
| 19 | `pypost/core/http_client.py` | 373 | `WARNING` | `response_body_truncated` | Reads active context (or `-`) |
| 20 | `pypost/core/http_client.py` | 383 | `DEBUG` | `request_complete` | Reads active context (or `-`) |

#### Excluded Events (`TD-12` / `PYPOST-1669` and Pre-Mint Gate — Strictly Untouched)

| Module | Live Line(s) | Level | Event Name | Reason Excluded |
| --- | --- | --- | --- | --- |
| `pypost/ui/presenters/tabs_presenter.py` | 819 | `INFO` | `request_send_rejected` | Pre-mint teardown gate; explicitly excluded for `PYPOST-1669` boundary |
| `pypost/ui/presenters/tabs_presenter_worker.py` | 132, 140 | `INFO` | `request_cancelled` | `M-10` cancel event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/ui/presenters/tabs_presenter_worker.py` | 134, 147 | `ERROR` | `request_error` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/ui/presenters/tabs_presenter_worker.py` | 173 | `WARNING` | `script_error` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/qt/worker.py` | 156 | `DEBUG` | `worker_run_cancelled` | `M-10` cancel event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/request_service.py` | 166 | `WARNING` | `retryable_error` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/request_service.py` | 219 | `DEBUG` | `retry_cancelled_during_backoff` | `M-10` cancel event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/request_service.py` | 233 | `ERROR` | `retry_loop_invariant_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/request_service.py` | 328 | `ERROR` | `history_record_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/request_service.py` | 339 | `WARNING` | `retry_exhausted` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/request_service.py` | 391 | `ERROR` | `request_execution_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/http_client.py` | 200 | `ERROR` | `yaml_to_json_conversion_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/http_client.py` | 269 | `ERROR` | `template_integer_conversion_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/http_client.py` | 282, 300, 318 | `DEBUG` | `http_request_aborted_by_cancellation` | `M-10` abort/cancel event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/http_client.py` | 287 | `ERROR` | `http_request_timed_out` | `M-10` timeout event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/http_client.py` | 305 | `ERROR` | `http_connection_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| `pypost/core/http_client.py` | 323 | `ERROR` | `http_request_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |

#### Non-Send-Chain Log Sites in Affected Modules (Out of Scope — Untouched)

The following log calls reside in the same five files but belong to object construction /
dependency-injection diagnostics, tab management, teardown fencing, or copy-cURL rather than HTTP
request execution, and remain untouched:

- `tabs_presenter.py`: constructor DI debug (`:177`), tab mutation/creation teardown rejections
  (`:233,239,260,281,298,314`), tab restore (`:465,469,471`), UI/tab actions
  (`:514,607,634,637,644`), environment cutoff (`:899`), history load into editor (`:915`), and
  copy-cURL (`:1077,1079`).
- `tabs_presenter_worker.py`: `lifecycle_late_delivery_ignored` (`:47`, teardown fence already
  correlated via `teardown_id`).
- `core/qt/worker.py`: constructor DI diagnostics (`:60,61,66,72,76`).
- `request_service.py`: constructor DI diagnostics (`:71,75,82`).
- `http_client.py`: constructor DI diagnostics (`:107,109,111`).

### Out of Scope & Boundaries

- **`TD-12` (`PYPOST-1669`) failure/timeout/cancel enrichment:** zero edits to the 17 excluded
  event names (21 call sites) listed above; adding `execution_id`, cause fields, and `elapsed_ms`
  there belongs exclusively to `PYPOST-1669`.
- **Protocol signature modifications:** zero changes to `ExecuteRequestProtocol.execute` or
  `HTTPClientProtocol.send_request`.
- **Other Sprint 2134 operational chains:** MCP IPC / supervisor / worker (`PYPOST-1744`), Git
  library operations and subprocess spawns (`PYPOST-1745`), and MCP tool calls / activity log
  (`PYPOST-1746`) are outside this task.
- **Distributed tracing / OpenTelemetry:** traces, spans, W3C `traceparent` headers, and external
  tracing exporters remain explicitly out of scope.
- **Adjacent observability debt:** log-level/event-name policy (`PYPOST-1659` / `TD-2`), HTTP
  metric counter ownership (`PYPOST-1665` / `TD-8`), and URL log redaction (`PYPOST-1666` / `TD-9`)
  are separate tickets; this task must not rename events, change log levels, alter metrics, or
  change redaction rules.

### Functional Requirements

- **FR-1 — Operation-start minting:** when a GUI HTTP send is admitted (after teardown checks and
  when no worker is currently running on the tab), the presenter mints a fresh opaque 16-character
  lowercase hex `execution_id` (`^[0-9a-f]{16}$`) using the shared `pypost.core.execution_context`
  helper and records it on `request_send_initiated`.
- **FR-2 — Stop-request correlation:** when the user triggers stop on a tab with an in-flight
  worker, both `request_stop_requested` (presenter) and `worker_stop_requested` (worker) emit the
  in-flight send's `execution_id` (falling back to `"-"` if unavailable).
- **FR-3 — Cross-thread and Qt-signal correlation:** the minted `execution_id` is handed off across
  the UI-thread → `RequestWorker` (`QThread`) boundary and bound as the active execution context
  for the duration of worker execution (resetting cleanly on normal exit and error paths). It is
  also associated with the tab/signal callbacks so `request_finished`, `script_output`,
  `script_output_ignored`, and `stale_worker_cleared` emit the originating send's `execution_id` on
  the UI thread without relying on thread-local state leaking across signals.
- **FR-4 — Context-based service and transport correlation:** `RequestService` and `HTTPClient`
  obtain the active `execution_id` from `pypost.core.execution_context` and emit `execution_id=%s`
  on all their in-scope events without adding parameters to `ExecuteRequestProtocol.execute` or
  `HTTPClientProtocol.send_request`.
- **FR-5 — Uniform unbound behavior (with one characterization-sensitive exception):** when
  `RequestWorker` is constructed directly without an explicit `execution_id`, it inherits any
  active context identifier or mints a fresh 16-hex identifier so its thread execution always has a
  valid ID. When `RequestService`, `HTTPClient`, or `TabsPresenterWorkerHandlers` methods are
  invoked directly outside any active execution context (for example in isolated unit tests), the
  other 19 in-scope events emit `execution_id=%s` (`execution_id=-`) without raising errors; the
  single characterization-sensitive exception is `script_output_ignored`
  (`tabs_presenter_worker.py:167`), which uses `execution_id_suffix` (`doc/dev/logging.md:96`) to
  emit `execution_id=<eid>` whenever an execution identifier or active context is present and omit
  the suffix on direct unbound calls so `tests/test_tabs_presenter.py:367-373` passes unchanged
  (`AC-5`, `NFR-1`).
- **FR-6 — Per-send uniqueness and stale-worker isolation:** consecutive sends on the same tab mint
  distinct `execution_id` values; clearing a stale finished worker logs that stale worker's
  `execution_id` (or `"-"` if absent) before the new send mints its own identifier.
- **FR-7 — `TD-12` boundary & `TD-6` retention compliance:** all 20 in-scope events emit
  `execution_id=<eid>` when bound — 19 via `execution_id=%s` (`execution_id=-` when unbound),
  including the two `TD-6`-retained events (`core/qt/worker.py:173` and `http_client.py:162`), plus
  the single characterization-sensitive exception `script_output_ignored`
  (`tabs_presenter_worker.py:167`) via `execution_id_suffix` (`doc/dev/logging.md:96`, omitting the
  suffix on direct unbound calls so `tests/test_tabs_presenter.py:367-373` passes unchanged per
  `AC-5`/`NFR-1`); all 17 excluded `TD-12` / pre-mint event names remain completely unchanged.
- **FR-8 — HTTP logging catalog documentation:** `doc/dev/logging.md` reflects `execution_id` for
  the in-scope HTTP-chain events and preserves accurate documentation of the `TD-12` boundary.

### Non-Functional Requirements

- **NFR-1 — Protocol and test backward compatibility:** zero breaking changes to
  `ExecuteRequestProtocol`, `HTTPClientProtocol`, `RequestWorker` positional/optional caller
  compatibility, or existing presenter/worker/service/client/retry test suites.
- **NFR-2 — Privacy and log safety:** `execution_id` is an opaque random 16-hex token carrying no
  user data, secrets, headers, or URLs, safe at all log levels (`DEBUG`–`ERROR`), and does not alter
  existing sensitive-data redaction behavior.
- **NFR-3 — Strict `FILE_CAPS` compliance (zero cap raises):** all edited files stay within their
  existing `scripts/audit_baseline_metrics.py` caps:
  - `pypost/core/qt/worker.py` `<= 180` LOC (currently 180 / 180, **0 lines headroom**),
  - `pypost/core/http_client.py` `<= 418` LOC (currently 399 / 418, **19 lines headroom**),
  - `pypost/ui/presenters/tabs_presenter.py` `<= 1,165` LOC (currently 1,080 / 1,165, **85 lines
    headroom**).
- **NFR-4 — Complexity and type-checking gates:** zero raises to `function-complexity-caps.toml`
  and zero increases to `mypy-baseline.json` error count (baseline: 175).
- **NFR-5 — Test reliability and isolation:** all new tests in
  `tests/test_http_execution_id_propagation.py` run headless under offscreen Qt, use a local
  loopback HTTP stub (zero external network access), enforce `@pytest.mark.timeout(30)`, use bounded
  waits (`do-testing`), and clean up threads/servers deterministically.
- **NFR-6 — Make-only verification and no tracing creep:** every lint, test, typecheck, complexity,
  baseline-metrics, and artifact check runs exclusively through `make` targets (`AGENTS.md`); no
  distributed tracing or OpenTelemetry spans are introduced.

### Constraints and Assumptions

#### Live Baseline Metrics & Caps (Verified at HEAD `95135dc4`)

| File | Live LOC | `FILE_CAPS` | Headroom | Capped Functions (`function-complexity-caps.toml`) |
| --- | ---: | ---: | ---: | ---: |
| `pypost/ui/presenters/tabs_presenter.py` | 1,080 | 1,165 | 85 | 0 |
| `pypost/ui/presenters/tabs_presenter_worker.py` | 236 | Uncapped | — | 0 |
| `pypost/core/qt/worker.py` | 180 | 180 | **0** | 0 |
| `pypost/core/request_service.py` | 444 | Uncapped | — | 0 |
| `pypost/core/http_client.py` | 399 | 418 | 19 | 0 |

- **Prerequisite fulfilled:** `PYPOST-1742` (`pypost/core/execution_context.py`, 102 LOC) is already
  merged at HEAD `95135dc4` and provides `new_execution_id`, `get_execution_id`,
  `execution_id_or_dash`, `execution_id_suffix`, `execution_context`, `ensure_execution_context`,
  and `optional_execution_context`.
- **Downstream readiness:** because `RequestWorker.run()` binds `execution_context(self.execution_id)`
  for the full worker execution and `RequestTab` / `RequestWorker` retain the active identifier,
  downstream `PYPOST-1669` (`TD-12`) will be able to enrich excluded failure/timeout/cancel sites
  using the same mechanism with zero additional plumbing.
- **Existing covering test suites that must remain green unchanged:**
  `tests/test_tabs_presenter.py`, `tests/test_tabs_presenter_insert.py`,
  `tests/test_tabs_presenter_on_request_error.py`,
  `tests/test_tabs_presenter_response_display.py`, `tests/test_worker.py`,
  `tests/test_worker_race.py`, `tests/test_execute_request_protocol.py`,
  `tests/test_http_client_protocol.py`, `tests/test_request_service.py`,
  `tests/test_http_client.py`, `tests/test_http_client_sse_probe.py`, `tests/test_retry.py`, and
  `tests/test_retryable_status_codes_parse.py`.
- **`mypy-baseline.json` error count:** 175 (must not increase).

### Main Business Entities

| Entity | Description |
| --- | --- |
| GUI HTTP Send Operation | One user-initiated HTTP request execution in a `RequestTab`, starting at `request_send_initiated` and ending at completion, stop/cancellation, or error. |
| Execution Identifier (`execution_id`) | Opaque, non-secret 16-character lowercase hex correlation token minted once per GUI HTTP send and carried across every in-scope event in that send's lifecycle. |
| Request Tab & Presenter | UI owner (`TabsPresenter` / `RequestTab` / `TabsPresenterWorkerHandlers`) that initiates sends, handles stop actions, manages worker lifecycle/generations, and receives completion and script-output callbacks. |
| Background Request Worker | One-shot background execution unit (`RequestWorker`) crossing the Qt thread boundary between the UI presenter and synchronous request execution. |
| Request Execution & HTTP Transport Services | Core services (`RequestService`, `HTTPClient`) performing retry orchestration, HTTP transport, streaming/truncation handling, post-scripts, and history persistence while reading the active execution context. |
| Event Ownership Partition (`TD-6` vs `TD-12`) | Rule-based split separating in-scope start/success/intermediate/`TD-6`-retained events (`PYPOST-1743`) from excluded `M-10` failure/timeout/cancel events (`PYPOST-1669`). |

### User Scenarios (Use Cases)

1. **Standard GUI HTTP send end-to-end:** a user clicks Send in a `RequestTab`; `TabsPresenter`
   mints a fresh 16-hex `execution_id` and logs `request_send_initiated`; `RequestWorker` runs on a
   background `QThread` and logs `worker_run_started` and `worker_run_completed`; `RequestService`
   logs `retry_policy_resolved`, `http_attempt`, and (when history is enabled)
   `history_masking_applied` / `history_entry_recorded`; `HTTPClient` logs `request_complete`; and
   `TabsPresenterWorkerHandlers` logs `request_finished`. Every emitted record carries the exact
   same `execution_id=<eid>`.
2. **Consecutive GUI sends:** a user sends two HTTP requests sequentially on the same tab; the
   first send's chain shares `eid_1`, the second send's chain shares `eid_2`, and `eid_1 != eid_2`.
3. **User stops an in-flight request:** while a slow HTTP request is in flight with `eid_1`, the
   user clicks Stop; `TabsPresenter` logs `request_stop_requested` and `RequestWorker` logs
   `worker_stop_requested`, both carrying `execution_id=eid_1`.
4. **Retries, streaming, truncation, and post-scripts:** during a GUI send that triggers a
   retryable HTTP status, backoff wait, SSE stream detection, response truncation, or post-script
   output, `retryable_status`, `retry_backoff`, `sse_stream_detected`, `response_body_truncated`,
   `script_output`, and `script_output_ignored` all emit the originating send's `execution_id`.
5. **Direct / isolated service call outside a GUI send:** a unit test or headless caller invokes
   `RequestService.execute` or `HTTPClient.send_request` without an active execution context; all
   in-scope events emit `execution_id=-` cleanly without raising or requiring protocol changes.
6. **Excluded failure/timeout/cancel path:** when a timeout, connection error, YAML/template
   conversion error, or cancellation occurs, the `TD-12`-excluded events retain their existing log
   format untouched so `PYPOST-1669` owns their enrichment cleanly.

## Q&A

- **Q: Why must `RequestWorker` unexpected error (`core/qt/worker.py:173`) and HTTP path-segment
  rejection (`http_client.py:162`) be included here instead of deferred to `PYPOST-1669` (`TD-12`)?**
  **A:** Per `ai-tasks/PYPOST-1617/60-tech-debt.md:163`, ownership between `TD-6` (`PYPOST-1663`)
  and `TD-12` (`PYPOST-1669`) is partitioned strictly by the audit `M-10` event-token rule
  (`fail|error|exhaust|abort|crash`, `cancel`, `time(d_)?out`). At live HEAD `95135dc4`, neither
  `RequestWorker unexpected error: %s` nor `%s method=%s url=%r` (`dot_path_segment_rejected` /
  `blank_path_segment_rejected`) matches the `M-10` classifier, so both are explicitly retained by
  `TD-6` (`PYPOST-1743`).
- **Q: Why is `request_send_rejected` (`tabs_presenter.py:819`) excluded?**
  **A:** It fires at the pre-mint teardown guard before any send operation is admitted or any
  `execution_id` is created, and Jira `PYPOST-1743` explicitly lists it in the excluded boundary.
- **Q: Why can `ExecuteRequestProtocol.execute` and `HTTPClientProtocol.send_request` not accept a
  new `execution_id` parameter?**
  **A:** Both are `@runtime_checkable` protocols mocked with `spec=` and custom test doubles across
  multiple suites (`test_execute_request_protocol.py`, `test_http_client_protocol.py`,
  `test_worker.py`, `test_mcp_server_impl.py`). Reading the active `ContextVar` via
  `pypost/core/execution_context.py` propagates `execution_id` across both layers with zero
  signature breaks and also automatically covers MCP tool calls (`PYPOST-1746`).
- **Q: Why is `pypost/core/qt/worker.py` called out as a strict `FILE_CAPS` risk?**
  **A:** At live HEAD `95135dc4`, `pypost/core/qt/worker.py` is exactly 180 lines against a cap of
  180 lines (**0 lines headroom**), and `PYPOST-1743` mandates zero raises to `FILE_CAPS`. Step 2
  (Architecture) must plan how to stay `<= 180` LOC without raising the cap.
- **Q: Are distributed tracing or OpenTelemetry spans in scope?**
  **A:** No. Epic `PYPOST-1663` and `PYPOST-1743` explicitly exclude distributed tracing, OTel
  spans, `traceparent`, and external exporters.

## Sources

- Jira `PYPOST-1743` (Debt, High, 5 SP, parent `PYPOST-1663`, Sprint 2134).
- `ai-tasks/PYPOST-1663/decomposition-notes.md` (`EID-2` / `PYPOST-1743` specification, guardrails,
  and Epic AC mapping).
- `ai-tasks/PYPOST-1673/20-architecture.md` (§ 1, § 2 `FILE_CAPS`, § 6 `EID-2`).
- `ai-tasks/PYPOST-1617/60-tech-debt.md` (`TD-6` at `:157`, `TD-12` at `:163`).
- Live codebase verified at HEAD `95135dc4`: `pypost/core/execution_context.py`,
  `pypost/ui/presenters/tabs_presenter.py`, `pypost/ui/presenters/tabs_presenter_worker.py`,
  `pypost/core/qt/worker.py`, `pypost/core/request_service.py`, `pypost/core/http_client.py`,
  `pypost/core/execute_request_protocol.py`, `pypost/core/http_client_protocol.py`,
  `scripts/audit_baseline_metrics.py`, `function-complexity-caps.toml`, `mypy-baseline.json`, and
  `doc/dev/logging.md`.
