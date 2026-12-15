# PYPOST-1673: Decompose epic PYPOST-1663 into child issues in the active sprint

## Goals

Epic [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) ("Create an execution
identifier at each operation start and propagate it across signals, IPC and services", Epic, High,
13 SP, To Do) is follow-up debt `TD-6` of the observability and logging audit
[PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617), finding `F-P1-007` (P1 — High).
Today no execution identifier crosses any component boundary in PyPost (`correlation_id`,
`operation_id`, and `trace_id` appear zero times across the codebase), the MCP IPC envelope carries
no correlation field, process-mode MCP worker log events omit `instance_id` and any execution
identifier (leaving the MCP worker `Unlinked` in the § 8.4 correlation matrix), HTTP service and
client logs carry no identifier, and Git subprocess spawns carry no identifier tying them back to
the library operation that started them. Operators and developers investigating a failed or slow
operation cannot stitch together log records across UI, thread, service, IPC, worker-process, and
subprocess boundaries — and downstream failure-context enrichment (`TD-12` /
[PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669)) is blocked until this propagation
mechanism exists.

A 13 SP epic spanning ten production modules across four distinct operational chains (GUI HTTP
send, MCP worker IPC lifecycle, MCP tool call, and Git library operations), plus documentation and
cross-component integration tests, cannot be safely designed, implemented, reviewed, or rolled back
as a single monolithic ticket. This task
([PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673), Story, High, 2 SP) decomposes
`PYPOST-1663` into right-sized, independently testable child issues (target `<= 5` SP, hard ceiling
`8` SP), links every child to `PYPOST-1663`, assigns Fibonacci story points, and places all created
children into the active sprint **Sprint 2134 ("Execution ID Propagation")** so the sprint can
deliver them cleanly one by one.

**Business value:** predictable, incremental sprint delivery of end-to-end log correlation; smaller
reviews and blast radius across sensitive execution paths (GUI worker threads, multiprocessing IPC,
and Git subprocesses); unambiguous ownership boundaries with `TD-12` (`PYPOST-1669`) and
neighbouring observability tickets (`PYPOST-1659`–`PYPOST-1662`, `PYPOST-1664`–`PYPOST-1666`,
`PYPOST-1668`); and timely unblocking of `PYPOST-1669`.

## Programming Language

- **This task (`PYPOST-1673`):** Markdown planning artifacts and Jira process management. No
  production code or test file is changed.
- **Child issues under `PYPOST-1663`:** Python (`pypost/core/`, `pypost/core/qt/`,
  `pypost/ui/presenters/`, `doc/dev/logging.md`, and pytest suites under `tests/`), following
  `lsr-python`, `lsr-markdown`, and `do-testing`.

## User Stories

- As a **sprint planner**, I want `PYPOST-1663` broken down into focused child issues of at most
  5 SP (8 SP hard ceiling), linked to `PYPOST-1663` and placed in Sprint 2134, so that execution
  can proceed task by task with clear board visibility and verified sprint completeness.
- As an **engineer executing a child issue**, I want one cohesive operational chain (or shared
  foundation) per ticket, with exact live file locations, quality-gate constraints (`FILE_CAPS`,
  `function-complexity-caps.toml`), covering tests, and explicit `TD-12` boundary rules, so that I
  can start Step 1 without redoing audit or codebase discovery.
- As a **reviewer**, I want every child issue to have unambiguous acceptance criteria and
  automated tests proving identifier propagation across its component boundaries without touching
  out-of-scope failure events owned by `PYPOST-1669`.
- As an **owner of neighbouring observability debt** (`PYPOST-1669`, `PYPOST-1659`, `PYPOST-1660`,
  `PYPOST-1661`, `PYPOST-1662`, `PYPOST-1664`, `PYPOST-1665`, `PYPOST-1666`, `PYPOST-1668`,
  `PYPOST-1654`, `PYPOST-1628`), I want sequencing and file-level overlaps recorded explicitly on
  each child issue so that parallel or later tickets do not conflict or duplicate work.

## Definition of Done

`PYPOST-1673` is done when all acceptance criteria below hold.

- **AC-1 Epic analysed and fully covered:** all six acceptance criteria and all four operation
  starts of `PYPOST-1663` are mapped cleanly across the created child issues with zero gaps and
  zero double ownership; the final mapping is recorded in `20-architecture.md`.
- **AC-2 Sizing:** every created child issue carries a Fibonacci story-point estimate (target
  `<= 5` SP; `8` SP hard ceiling only with written rationale) in `customfield_10016`; no child
  exceeds 8 SP.
- **AC-3 Independently testable:** every child issue defines its own verification tests, covering
  test files, and `make` targets, and can pass its quality gates independently once its declared
  prerequisites are met.
- **AC-4 Jira creation and linking:** every child issue is created in project `PYPOST` with issue
  type, summary, description, labels, priority, and story points per `FR-4`..`FR-8`, and its
  `parent` field is linked to `PYPOST-1663` (executed in Step 4).
- **AC-5 Sprint placement:** every created child issue is added to the active sprint **Sprint 2134**
  (executed in Step 4).
- **AC-6 JQL verification:** both verification queries below are executed via Jira MCP after
  creation and their results are recorded in `00-roadmap.md`:
  - `project = PYPOST AND parent = PYPOST-1663 AND key != PYPOST-1673 AND sprint = 2134` returns
    exactly the created child issues (count matches number created).
  - `project = PYPOST AND parent = PYPOST-1663 AND key != PYPOST-1673 AND (sprint != 2134 OR
    sprint is EMPTY OR cf[10016] is EMPTY)` returns zero issues.
- **AC-7 No duplicates and clean boundaries:** no child issue duplicates an existing open issue;
  the strict `TD-12` (`PYPOST-1669`) boundary and overlaps with neighbour tickets are recorded on
  the affected child issues.
- **AC-8 Artifacts and gates:** `00-roadmap.md`, `10-requirements.md`, and subsequent step
  artifacts exist under `ai-tasks/PYPOST-1673/`; `make lint` and `make verify-ai-tasks` exit 0
  (`make check` at commit).
- **AC-9 No product change:** no file under `pypost/` or `tests/` is modified by this task.

## Task Description

### Problem Statement

In `PYPOST-1617` (`ai-tasks/PYPOST-1617/30-audit-report.md` § 8.4 and finding `F-P1-007`), static
analysis (`M-11`, `M-12`) and manual chain tracing established that PyPost has no cross-component
execution identifier:

- `correlation_id`, `operation_id`, `trace_id`, `span_id`, `run_id`, `job_id`, and `call_id` occur
  `0` times in `pypost/`.
- Existing identifiers are local or entity-scoped only (`generation` in GUI, `request_id` in
  `TabsPresenter` and `RequestWorker`, `instance_id` and `pid` in `McpProcessSupervisor`,
  `library_id` in Git operations, `session_id` in `WebSocketPresenter`).
- Correlation verdicts in § 8.4:
  - **MCP worker (process mode):** **Unlinked** — the IPC envelope `{v, type, ...}`
    (`pypost/core/mcp_worker_ipc.py:79-81`) has no correlation field, and worker events
    `mcp_worker_start_failed` and `mcp_worker_update_tools_failed` carry neither `instance_id` nor
    an execution identifier.
  - **GUI HTTP send/cancel:** **Partial** — first unlinked hop is `RequestWorker` →
    `RequestService`; `request_service.py` and `http_client.py` log no identifier.
  - **MCP (thread mode) tool call:** **Partial** — first unlinked hop is `MCPServerImpl` →
    `RequestService`; nothing carries an execution identifier downstream.
  - **Git library clone/pull/push:** **Partial** — first unlinked hop is `GitLibraryService` →
    `git` subprocess (`git_service.py:207` spawns `git` without logging an operation identifier).
  - *(For completeness, § 8.4 also lists WebSocket session and Daemon as `Partial`; `PYPOST-1663`
    explicitly scopes the four operation starts and affected modules listed below, while ensuring a
    re-run of § 8.4 reports zero `Unlinked` components.)*

### Parent Epic Acceptance Criteria (`PYPOST-1663`)

Every child decomposition must collectively satisfy all six acceptance criteria verbatim from
`PYPOST-1663` (and `ai-tasks/PYPOST-1617/60-tech-debt.md` § `TD-6 Acceptance Criteria`):

| Epic AC | Requirement |
| --- | --- |
| **Epic AC-1** | **Identifier created and propagated:** an execution identifier is created at GUI send (`tabs_presenter.py`), MCP tool call (`mcp_server_impl.py`), library operation (`library_manager_service.py`, `git_service.py`), and worker start (`mcp_process_supervisor.py`), and appears on every start, success, and intermediate log event of that operation in `TabsPresenter`, `RequestWorker` (`core/qt/worker.py`), `RequestService`, `HTTPClient`, `MCPServerImpl`, the supervisor, the worker, and `GitService`. |
| **Epic AC-2** | **Boundary with `TD-12`:** every event in the § 8.2 HTTP- and Git-chain files that the report's `M-10` rule classifies as failure, timeout, or cancel (the `31` HTTP-chain and `22` Git-chain events, named examples `http_client.py:287,305`, `request_service.py:233,391`, `git_service.py:253,270,488`) is excluded from this item; `TD-12` (`PYPOST-1669`) adds the identifier, cause, and duration there using the propagation mechanism delivered here. Every other event on those chains (start, success, intermediate) belongs to `PYPOST-1663`. |
| **Epic AC-3** | **IPC envelope linked:** the MCP IPC envelope (`mcp_worker_ipc.py:79-81`) carries the identifier (with a protocol version bump if required), and worker events `mcp_worker_start_failed` and `mcp_worker_update_tools_failed` (`mcp_worker_process.py:140` and live `:298`, audit `:282`) carry `instance_id` and the identifier; a re-run of the § 8.4 correlation matrix reports no `Unlinked` component. |
| **Epic AC-4** | **Git subprocess linked:** the `git` spawn at `git_service.py:207` logs the identifier of the library operation that started it. |
| **Epic AC-5** | **Docs:** `doc/dev/logging.md` names the identifier field and the operation starts that create it. |
| **Epic AC-6** | **Tests:** a test follows one GUI send and one process-mode MCP tool call and asserts the same identifier on records from at least three components (`tests/`). |

### Strict Boundary with `TD-12` (`PYPOST-1669`)

The partition between `PYPOST-1663` (`TD-6`) and `PYPOST-1669` (`TD-12`) is defined **by rule**,
not ad hoc (`ai-tasks/PYPOST-1617/60-tech-debt.md` lines 157, 163, 242, 290–291):

- **Partition scope:** the § 8.2 HTTP-chain files (`tabs_presenter.py`,
  `tabs_presenter_worker.py`, `core/qt/worker.py`, `request_service.py`, `http_client.py`,
  `http_transport_abort.py`, `http_sse.py`, `cancellation.py`) and Git-chain files
  (`library_presenter.py`, `core/qt/library_operation_worker.py`, `library_manager_service.py`,
  `git_service.py`, `git_auth.py`).
- **Classifier (`M-10`, `30-audit-report.md:2074-2076`):** an event token is classified as
  failure, cancel, or timeout when it matches `fail|error|exhaust|abort|crash`, `cancel`, or
  `time(d_)?out`.
- **Owned by `PYPOST-1669` (`TD-12`, sequenced AFTER `PYPOST-1663`):** all `M-10`-classified
  events in those HTTP-chain (`31` events) and Git-chain (`22` events) files, at every log level,
  where `PYPOST-1669` adds the identifier (using `PYPOST-1663`'s propagation mechanism), a cause
  key, and `elapsed_ms`. Named examples excluded from `PYPOST-1663`:
  - HTTP chain: `http_client.py:200,269,287,305,323`, `request_service.py:166,219,233,328,339,391`,
    `core/qt/worker.py:156`, `tabs_presenter_worker.py:132,134,140,147`.
  - Git chain: `git_service.py:253,270,357,472,488,550,636,815,922`,
    `library_manager_service.py:89,110,134,401`, `core/qt/library_operation_worker.py:44`.
- **Owned by `PYPOST-1663` (`TD-6`):**
  1. The execution-identifier creation and propagation mechanism across all four chains.
  2. Every **unclassified** (start, success, and intermediate) log event in the HTTP- and Git-chain
     modules listed in Epic AC-1, plus the unclassified events explicitly retained by `TD-6` in
     `60-tech-debt.md:163` (`git_service.py:219` `git_binary_not_found`, `http_client.py:162`
     dynamic path-segment event, and `core/qt/worker.py:173` `RequestWorker unexpected error: %s`,
     unless `PYPOST-1659` / `TD-2` renames them into `M-10`-classified tokens before execution).
  3. The MCP IPC envelope and supervisor ↔ worker events — **explicitly including** the two
     MCP-worker events `mcp_worker_start_failed` (`mcp_worker_process.py:140`) and
     `mcp_worker_update_tools_failed` (`mcp_worker_process.py:298`, audit `:282`), which are in
     the MCP chain (outside the HTTP/Git `TD-12` partition) and explicitly mandated by Epic AC-3.
  4. The `git` subprocess spawn log at `git_service.py:207` (Epic AC-4).

### Live Codebase Evidence Inventory (HEAD `31548c5f`)

Every affected file named in `PYPOST-1663` plus directly coupled helper/protocol files was
re-checked read-only at HEAD `31548c5f`. Two modules (`mcp_worker_process.py` and
`mcp_process_supervisor.py`) were refactored after the `PYPOST-1617` audit (`2a6e3465`) by
`PYPOST-1720`, `PYPOST-1647`, and `PYPOST-1724`, shifting line numbers and adding registered
complexity caps.

| Module | Live LOC | `FILE_CAPS` (headroom) | Complexity caps | `mypy` baseline | Key live sites / drift since audit |
| --- | ---: | --- | ---: | ---: | --- |
| `pypost/core/mcp_worker_ipc.py` | 133 | uncapped | 0 | 0 | `MSG_V = 1` (`:9`), `make_message` (`:79-81`) — matches audit |
| `pypost/core/mcp_worker_process.py` | 430 | uncapped | 17 | 0 | **Drifted (`PYPOST-1720`):** `mcp_worker_start_failed` at `:140`; `mcp_worker_update_tools_failed` moved `:282` → `:298` (inside `_WorkerSession._handle_update_tools`); `basicConfig(WARNING)` at `:151` |
| `pypost/core/mcp_process_supervisor.py` | 1,518 | uncapped | 26 | 0 | **Drifted (`PYPOST-1647`/`1724`):** `spawn_worker` at `:324-416` (`mcp_worker_spawned` `:380`, `START` `:396`); `_apply_ipc_message` at `:743-861`; `_attempt_restart` at `:1286-1404` (`START` `:1319`) |
| `pypost/core/request_service.py` | 444 | uncapped | 0 | 2 | `_execute_http_with_retry` (`:99-243`), `execute` (`:362-444`), `retry_loop_invariant_failed` (`:233`), `request_execution_failed` (`:391`) — matches audit |
| `pypost/core/http_client.py` | 399 | 418 (**19**) | 0 | 0 | `send_request` (`:239-399`), `sse_stream_detected` (`:344`), `response_body_truncated` (`:373`), `request_complete` (`:383`) — matches audit |
| `pypost/core/qt/worker.py` | 180 | 180 (**0**) | 0 | 0 | **Zero-line cap headroom!** `RequestWorker.stop` (`:91`), `run` (`:104-180`), `worker_run_started` (`:105`), `worker_run_completed` (`:165`) |
| `pypost/ui/presenters/tabs_presenter.py` | 1,080 | 1,165 (85) | 0 | 5 | `_handle_send_request_locked` (`:815-891`), `request_stop_requested` (`:825`), `request_send_initiated` (`:835`) |
| `pypost/ui/presenters/tabs_presenter_worker.py` | 236 | uncapped | 0 | 10 | Adjacent GUI worker handler: `request_finished` (`:98`), `script_output` (`:165`), `stale_worker_cleared` (`:231`) |
| `pypost/core/git_service.py` | 1,224 | uncapped | 0 | 0 | `_run_git` (`:169-284`), `subprocess.Popen` (`:207`), `clone` (`:402`), `fetch` (`:518`), `pull` (`:572`), `status` (`:658`), `list_branches` (`:792`), `checkout` (`:856`), `commit` (`:946`), `push` (`:1027`) |
| `pypost/core/library_manager_service.py` | 525 | uncapped | 0 | 0 | Facade entry points: `clone` (`:354`), `pull` (`:431`), `commit` (`:439`), `push` (`:452`), `switch_branch` (`:467`), `status` (`:315`), `inspect` (`:213`), `_git_call` (`:511`) |
| `pypost/core/mcp_server_impl.py` | 403 | 407 (**4**) | 0 | 0 | **4-line cap headroom!** `call_tool` (`:150`), `_call_tool_inner` (`:154-249`), `_build_execution_variables` (`:266`), `_execute_request_sync` (`:324-342`) |
| `pypost/core/execute_request_protocol.py` | 26 | uncapped | 0 | 0 | `ExecuteRequestProtocol.execute` runtime-checkable protocol |
| `pypost/core/http_client_protocol.py` | 23 | uncapped | 0 | 0 | `HTTPClientProtocol.send_request` runtime-checkable protocol |
| `pypost/core/mcp_activity_log.py` | 191 | uncapped | 0 | 0 | `McpActivityEntry` / `McpActivityLog.append` (`mcp_activity_recorded` `:164`) |
| `pypost/core/mcp_observability.py` | 115 | uncapped | 0 | 0 | `record_mcp_call_outcome`, `validate_mcp_call_arguments`, `record_mcp_validation_failure` (`:93`) |
| `doc/dev/logging.md` | 648 | uncapped | 0 | 0 | Log format (`:17-62`), HTTP catalog (`:189-224`), MCP & Git catalogs |

#### Existing Covering Tests (Python files under `tests/` referencing each component)

- **IPC & MCP worker (`mcp_worker_ipc`, `worker_main`, `McpProcessSupervisor`):**
  `test_mcp_ipc_protocol_version_repro.py` (notably asserts `1 in SUPPORTED_MSG_VERSIONS`,
  `make_message("START")["v"] == 1`, and rejects `v=2`), `test_mcp_worker_main_characterization.py`,
  `test_mcp_worker_main_complexity.py`, `test_mcp_ipc_heartbeat_watchdog_repro.py`,
  `test_mcp_monitor_loop_characterization.py`, `test_mcp_monitor_loop_complexity.py`,
  `test_mcp_supervisor_lock_discipline.py`, `test_mcp_process_isolation_repro.py`,
  `test_mcp_process_proxy_repro.py`, `test_mcp_process_stress_10x.py`,
  `test_pypost_1563_failing_repro.py`, `test_mcp_activity_log.py`.
- **GUI HTTP chain (`TabsPresenter`, `RequestWorker`, `RequestService`, `HTTPClient`):**
  `test_tabs_presenter.py`, `test_tabs_presenter_on_request_error.py`, `test_worker.py`,
  `test_worker_race.py`, `test_execute_request_protocol.py`, `test_http_client_protocol.py`,
  `test_request_service.py`, `test_http_client.py`, `test_http_client_sse_probe.py`,
  `test_retry.py`, `test_default_retry_policy_integration.py`, `test_history_masking_e2e.py`,
  `test_remote_http_transport_abort_repro.py`, `test_presenter_teardown_contract_repro.py`.
- **MCP server tool call (`MCPServerImpl`):**
  `test_mcp_server_impl.py`, `test_mcp_activity_log.py`, `test_mcp_validation_observability.py`,
  `test_mcp_environment_override_policy.py`, `test_mcp_hidden_response_fields_masking.py`,
  `test_mcp_process_isolation_repro.py`, `test_mcp_standalone_wire_ipc_repro.py`,
  `test_mcp_server_registry.py`, `test_websocket_mcp_probe_repro.py`.
- **Git / library chain (`LibraryManagerService`, `GitLibraryService`):**
  `test_git_library_service_repro.py`, `test_library_manager_protocol_repro.py`,
  `test_library_presenter_cancel_repro.py`, `test_forward_cancellation_nested_helpers_repro.py`,
  `test_ui_library_manager.py`, `test_ui_library_manager_repro.py`,
  `test_ui_library_manager_pypost_1278_repro.py`,
  `tests/integration/test_git_cancel_process_tree.py`, `test_pypost_1441_failing_repro.py`,
  `test_pypost_1519_failing_repro.py`, `test_pypost_1527_cancel_grace_period_repro.py`,
  `test_pypost_1528_cancel_status_notification_repro.py`.

### Applicable Quality Gates

Every child issue under `PYPOST-1663` must pass all repository gates exclusively via `make`
targets (`AGENTS.md`):

- **`make check`:** combined gate running `lint`, `check-complexity`, `test`, and `verify-ai-tasks`.
- **`make lint`:** `flake8 --jobs=1 pypost/` (`max-line-length = 100`, `T201` no `print()`),
  test-lint baseline, user-doc markdown lint, and relative-link check.
- **`make check-complexity` (`function-complexity-caps.toml`):** enforces registered `CC` / `ND`
  caps — critically, **17** functions in `mcp_worker_process.py` and **26** functions in
  `mcp_process_supervisor.py` are capped and caps must never be raised.
- **`make check-baseline-metrics` (`scripts/audit_baseline_metrics.py` `FILE_CAPS`):** caps must
  not be raised casually. `pypost/core/qt/worker.py` (180 / 180, **0 headroom**) and
  `pypost/core/mcp_server_impl.py` (403 / 407, **4 lines headroom**) require special care in Step 2
  and during child implementation; `http_client.py` has 19 lines headroom and `tabs_presenter.py`
  has 85 lines headroom.
- **`make typecheck` (`mypy-baseline.json`):** baseline total is `175` known errors (`0` in most
  affected files; `2` in `request_service.py`, `5` in `tabs_presenter.py`, `10` in
  `tabs_presenter_worker.py`); error totals must not increase.
- **`make test` / `make test-cov`:** no new test failures beyond any pre-existing baseline; every
  new or modified test must declare `@pytest.mark.timeout(...)` and use bounded waits
  (`do-testing`).
- **`make verify-ai-tasks`:** AI task artifact integrity check.

### Duplicate and Ownership Check (Live Jira JQL at Step 1 Start)

Live Jira queries run by the orchestrator at the start of Step 1 established:

1. **Existing children of `PYPOST-1663`:** `1` issue — `PYPOST-1673` itself (Story, High, 2 SP,
   In Progress, Sprint 2134). **Zero** implementation child issues exist yet. `PYPOST-1673` must
   be excluded in the AC-6 JQL verification queries.
2. **Related open observability and neighbour Debt issues in `PYPOST` (all To Do):**

| Key | Priority / SP | Summary | Relationship to `PYPOST-1663` children |
| --- | --- | --- | --- |
| `PYPOST-1669` | High / 8 SP | `TD-12` — Add identifier, cause and `elapsed_ms` to every HTTP and Git chain failure, timeout and cancel log event | **Strict partition & downstream consumer:** sequenced **after** `PYPOST-1663`; owns all `M-10`-classified failure/timeout/cancel events on HTTP and Git chains. |
| `PYPOST-1659` | High / 8 SP | `TD-2` — Adopt `ERROR` vs `WARNING` log-once policy and literal event names on HTTP and MCP execution paths | **File overlap (coordination):** edits levels and legacy/dynamic shapes in `http_client.py`, `request_service.py`, `core/qt/worker.py`, `mcp_server_impl.py`. |
| `PYPOST-1660` | High / 5 SP | `TD-3` — Shared logging setup for GUI, daemon, MCP worker, and agent sidecar with validated level and file sink | **Protocol & worker overlap (coordination):** adds log level to `START` in `mcp_worker_ipc.py` and replaces `basicConfig(WARNING)` in `mcp_worker_process.py`. Not in Sprint 2134; `PYPOST-1663` children must not block on it. |
| `PYPOST-1661` | High / 8 SP | `TD-4` — Forward process-mode MCP worker metric increments over IPC to parent registry | **IPC overlap (coordination):** adds metrics IPC messages in `mcp_worker_ipc.py`, `mcp_worker_process.py`, `mcp_process_supervisor.py`, `mcp_server_impl.py`. |
| `PYPOST-1662` | High / 5 SP | `TD-5` — Bounded-reason failure counters for MCP worker supervision, daemon runtime, and Git operations | **File overlap (coordination):** touches `mcp_process_supervisor.py` and `git_service.py` for metrics, not execution IDs. |
| `PYPOST-1664` | High / 5 SP | `TD-7` — Shared keyed log rate limiter and per-call summary lines on inbound MCP surface | **File overlap (coordination):** touches `mcp_server_impl.py` (`mcp_param_default_applied`) and `mcp_observability.py`. |
| `PYPOST-1665` | High / 5 SP | `TD-8` — Fix metric accuracy: single owner for HTTP counters, bounded `function_name`, wire or drop WebSocket counters | **File overlap (coordination):** touches `tabs_presenter.py`, `tabs_presenter_worker.py`, and `http_client.py` for HTTP counter ownership, not execution IDs. |
| `PYPOST-1666` | Medium / 5 SP | `TD-9` — Unify log redaction with one sensitive pattern set and one mask constant | **File overlap (coordination):** sanitizes template URLs in `tabs_presenter.py`, `core/qt/worker.py`, `request_service.py`, `http_client.py`, `git_service.py`. |
| `PYPOST-1668` | Low / 8 SP | `TD-11` — Migrate remaining legacy log message shapes and align dev logging event catalog | **Doc overlap (coordination):** updates `doc/dev/logging.md` event catalog; sequenced after `PYPOST-1663` / `PYPOST-1660`. |
| `PYPOST-1654` | Medium / 5 SP | Restore tracebacks on broad-catch error logs and add failure logging to `LibraryOperationWorker`, library dialogs, and `LibraryConnectionStore.load` | **Distinct:** owns tracebacks and `LibraryOperationWorker` failure logging; does not own execution IDs. |
| `PYPOST-1628` | High / 3 SP | Harden Git hybrid auth, subprocess env isolation, `--` option separation, and error scrubbing | **Distinct:** owns Git security hardening and error scrubbing; does not own execution IDs. |

**Result:** no open issue owns execution-identifier creation or cross-component propagation. No
candidate child is a duplicate; every neighbour overlap above must be recorded on the affected
child issues.

### Scope (This Task)

- Analyse `PYPOST-1663`, its source audit (`ai-tasks/PYPOST-1617/`), live affected modules, tests,
  and repository gates.
- Define right-sized, independently testable child issues covering 100% of `PYPOST-1663`'s scope
  and acceptance criteria while honouring the `TD-12` (`PYPOST-1669`) boundary.
- In Step 4: estimate each child on the Fibonacci scale, create the child issues in Jira linked to
  `PYPOST-1663`, add them to Sprint 2134, and verify via the AC-6 JQL queries.

### Out of Scope (This Task)

- Any modification under `pypost/` or `tests/` (implementation and red/green tests belong to the
  child issues; Step 3 of `PYPOST-1673` is N/A).
- Adding identifiers, causes, or `elapsed_ms` to `M-10`-classified HTTP- or Git-chain failure,
  timeout, or cancel events (owned by `PYPOST-1669` / `TD-12`).
- Distributed tracing (OpenTelemetry traces, spans, W3C `traceparent` propagation, or external
  tracing backends) — explicitly out of scope in `PYPOST-1663`.
- Implementing, re-scoping, or moving `PYPOST-1669`, `PYPOST-1660`, `PYPOST-1659`, or any other
  neighbour ticket into Sprint 2134.
- Changing log levels, log format (`%(asctime)s`, `%(process)d`), file sinks, log redaction rules,
  broad-catch tracebacks, or Git error scrubbing (owned by the respective neighbour tickets).

### Functional Requirements

- **FR-1 Complete, non-overlapping coverage:** every operation start, affected module, and
  acceptance criterion of `PYPOST-1663` (Epic AC-1 through Epic AC-6) is mapped to child issues
  with zero gaps and zero double ownership.
- **FR-2 Sizing:** every child issue is estimated on the Fibonacci scale (`1, 2, 3, 5`; `8` only
  with written justification) following the `jira-create-issue` skill; no child exceeds 8 SP.
- **FR-3 Independent testability:** every child issue can be implemented, verified through its own
  Top-Down workflow (Steps 1–8), and merged independently once any declared prerequisite child has
  landed.
- **FR-4 Parent link:** every created child's `parent` field is set to `PYPOST-1663`.
- **FR-5 Sprint placement:** every created child is added to active Sprint 2134 ("Execution ID
  Propagation").
- **FR-6 Estimate field:** story points are recorded in `customfield_10016` on every created child.
- **FR-7 Issue type, summary, and labels:** issue type `Debt` (matching `PYPOST-1617` follow-up
  convention and `PYPOST-1672` precedent); summary prefixed `[PYPOST-1663]`; labels inherited from
  `PYPOST-1663`: `audit`, `observability`, `tech-debt`.
- **FR-8 Priority inheritance:** every child inherits the epic priority `High` (source finding
  `F-P1-007` is P1 — High), unless Step 2 explicitly justifies `Medium` for a pure-documentation or
  tooling-only slice.
- **FR-9 Strict `TD-12` (`PYPOST-1669`) boundary on every HTTP/Git child:** every child touching
  HTTP-chain or Git-chain modules must explicitly list the `M-10` partition rule and state that
  failure/timeout/cancel events remain excluded for `PYPOST-1669`, while start, success, and
  intermediate events (plus the three explicitly retained unclassified events) are in scope.
- **FR-10 MCP IPC and worker linking:** the MCP worker child must explicitly require carrying the
  execution identifier on the IPC envelope (`mcp_worker_ipc.py`), adding `instance_id` and the
  execution identifier to `mcp_worker_start_failed` (`:140`) and
  `mcp_worker_update_tools_failed` (`:298`), and resolving the `Unlinked` verdict in § 8.4.
- **FR-11 Git subprocess linking:** the Git child must explicitly require logging the library
  operation's execution identifier at the `git` subprocess spawn (`git_service.py:207`).
- **FR-12 Documentation and multi-component integration tests:** the child set must deliver the
  `doc/dev/logging.md` update naming the identifier field and all four operation starts (Epic AC-5)
  and automated tests following one GUI send and one process-mode MCP tool call asserting the same
  identifier on records from at least three components (Epic AC-6).
- **FR-13 Gate and constraint awareness:** each child description must state live `FILE_CAPS`
  headroom (`worker.py` 0 lines, `mcp_server_impl.py` 4 lines, `http_client.py` 19 lines),
  `function-complexity-caps.toml` constraints (`mcp_worker_process.py` 17 functions,
  `mcp_process_supervisor.py` 26 functions), and `tests/test_mcp_ipc_protocol_version_repro.py`
  contracts where applicable.
- **FR-14 Traceability and coordination:** each child description must cite origin (`TD-6` /
  `F-P1-007` / `PYPOST-1617`), parent epic (`PYPOST-1663`), exact affected files, prerequisite
  children, downstream dependency (`PYPOST-1669`), and relevant neighbour coordination notes.

### Child Acceptance Criteria Template

Every created child issue must carry concrete, testable acceptance criteria adapted from this
template:

1. **Identifier creation / propagation:** execution identifier is created at `<operation start(s)>`
   and propagated across `<component boundaries>` onto every start, success, and intermediate log
   event in `<owned modules>`.
2. **Scope boundary:** `M-10`-classified failure/timeout/cancel events on HTTP and Git chains
   remain excluded for `PYPOST-1669` (`TD-12`) (or N/A for non-HTTP/Git slices); existing public
   contracts and unrelated log event names remain backward-compatible.
3. **Verification tests:** automated tests (`@pytest.mark.timeout`, bounded waits) verify the same
   execution identifier appears across `<component list>` and existing covering test suites pass
   unchanged (or with explicit contract updates where required).
4. **Documentation (where applicable):** `doc/dev/logging.md` documents the identifier field and
   the operation start(s) owned by the child.
5. **Quality gates:** `make check` (`lint`, `check-complexity`, `test`, `verify-ai-tasks`),
   `make typecheck`, and `make check-baseline-metrics` pass without raising `FILE_CAPS`,
   `function-complexity-caps.toml` caps, or `mypy-baseline.json` totals, and with zero new test
   failures.

### Non-Functional Requirements

- **NFR-1 Sprint runnability (no external sprint blockers):** every child placed in Sprint 2134
  must be runnable within Sprint 2134 without waiting on tickets outside Sprint 2134 (such as
  `PYPOST-1660` / `TD-3`). Any dependency between children must form a clean DAG within Sprint
  2134.
- **NFR-2 Backward compatibility & low risk:** propagation must preserve existing call-site
  behaviour and test doubles (including protocol-compliant doubles for `ExecuteRequestProtocol` and
  `HTTPClientProtocol`), without introducing sensitive data into identifier values (opaque,
  non-secret identifiers only).
- **NFR-3 Sizing discipline:** the sum of child estimates may exceed the epic's 13 SP because each
  child includes its own Top-Down cycle, tests, and gate compliance; any delta versus 13 SP is
  explained in Step 2.
- **NFR-4 Make-only verification:** all children verify exclusively via `make` targets
  (`AGENTS.md`).
- **NFR-5 No tracing scope creep:** execution identifiers are plain correlation tokens for logs and
  IPC envelopes, not distributed-tracing spans or telemetry exporters.

### Main Business Entities

| Entity | Description |
| --- | --- |
| Parent epic | `PYPOST-1663` (`TD-6` / `F-P1-007` from `PYPOST-1617`), cross-component execution identifier propagation |
| Execution identifier | Opaque, per-operation correlation token created at each operation start and attached to log events and IPC envelopes on that operation's chain |
| Operation start | One of the four entry points that mints a fresh execution identifier: GUI send, MCP tool call, library operation, or MCP worker start |
| Operational chain | Sequence of components traversed by one operation (GUI HTTP send, MCP worker lifecycle/IPC, MCP tool call, Git library operation) |
| `TD-12` boundary | Rule-based partition separating start/success/intermediate events (`PYPOST-1663`) from `M-10` failure/timeout/cancel events on HTTP and Git chains (`PYPOST-1669`) |
| Child issue | Independently testable `Debt` issue under `PYPOST-1663` scheduled in Sprint 2134 |
| Active sprint | Sprint 2134 "Execution ID Propagation" |
| Neighbour debt | Open observability and adjacent tickets (`PYPOST-1669`, `PYPOST-1659`–`PYPOST-1662`, `PYPOST-1664`–`PYPOST-1666`, `PYPOST-1668`, `PYPOST-1654`, `PYPOST-1628`) |

### Initial Candidate Decomposition (Provisional — Final Shape Decided in Step 2)

The candidate split below organizes `PYPOST-1663` by shared contract plus operational chain. All
technical design choices (identifier naming/format, propagation mechanism, IPC versioning strategy,
and `FILE_CAPS` headroom strategy) are intentionally deferred to Step 2.

| ID | Provisional Scope | Indicative SP | Depends on | Covers Epic AC |
| --- | --- | ---: | --- | --- |
| `EID-1` | Execution-identifier contract, creation rules, and logging convention doc foundation (`doc/dev/logging.md`) | 2–3 | — | AC-1 (shared foundation), AC-5 |
| `EID-2` | GUI HTTP send chain (`TabsPresenter` → `RequestWorker` → `RequestService` → `HTTPClient`) + GUI multi-component correlation test | 5 | `EID-1` | AC-1 (GUI/HTTP), AC-2 (HTTP boundary), AC-6 (GUI leg) |
| `EID-3` | MCP worker IPC envelope & supervisor ↔ worker lifecycle linking (`mcp_worker_ipc.py`, `mcp_process_supervisor.py`, `mcp_worker_process.py`) incl. `instance_id` + identifier on `mcp_worker_start_failed` and `mcp_worker_update_tools_failed` | 5 | `EID-1` | AC-1 (worker start), AC-3 (IPC + § 8.4 no `Unlinked`) |
| `EID-4` | MCP tool call chain (`MCPServerImpl` → `RequestService` → `HTTPClient`) + process-mode MCP multi-component correlation test & final doc check | 3–5 | `EID-1`, `EID-2`, `EID-3` | AC-1 (MCP tool call), AC-5 (verify), AC-6 (process-mode MCP leg) |
| `EID-5` | Git library operation & subprocess spawn chain (`LibraryManagerService` → `GitLibraryService` → `git` subprocess at `:207`) | 3–5 | `EID-1` | AC-1 (library/Git), AC-2 (Git boundary), AC-4 |

Indicative total: **18–23 SP** across 5 children (each `<= 5` SP, well within the 8 SP ceiling),
compared to the 13 SP epic estimate. After `EID-1` lands, `EID-2`, `EID-3`, and `EID-5` can proceed
in parallel, with `EID-4` closing the process-mode MCP tool-call chain and end-to-end verification.

Alternatives to evaluate in Step 2:

- **Fold `EID-1` into `EID-2`:** reduces child count to 4, but serializes `EID-3` and `EID-5`
  behind the larger GUI HTTP slice.
- **Separate cross-component integration & docs verification child (`EID-6`):** if keeping `EID-4`
  strictly focused on `MCPServerImpl` (thread + process mode) is cleaner, a small `2` SP closing
  child could own the combined Epic AC-6 process-mode verification, § 8.4 matrix check, and final
  `doc/dev/logging.md` reconciliation.
- **IPC envelope versioning:** Step 2 must decide whether the correlation field is added as an
  optional field under `MSG_V = 1` (preserving existing `test_mcp_ipc_protocol_version_repro.py`
  assertions) or requires bumping `MSG_V` with coordinated contract-test updates.

## Q&A

**Q: Why exclude failure, timeout, and cancel events on the HTTP and Git chains from
`PYPOST-1663`?**
A: `PYPOST-1617` (`60-tech-debt.md`) explicitly partitioned HTTP- and Git-chain log events by the
`M-10` token rule between `TD-6` (`PYPOST-1663`) and `TD-12` (`PYPOST-1669`). Keeping that
partition prevents double work and merge conflicts: `PYPOST-1663` builds the propagation mechanism
and instruments start, success, and intermediate events, and `PYPOST-1669` then adds the identifier,
cause, and `elapsed_ms` to all 31 HTTP-chain and 22 Git-chain failure/timeout/cancel events. Note
that the two MCP-worker events (`mcp_worker_start_failed`, `mcp_worker_update_tools_failed`) are
outside the HTTP/Git `TD-12` partition and are explicitly required by `PYPOST-1663` AC-3.

**Q: `PYPOST-1617` suggested running `TD-3` (`PYPOST-1660`) before `TD-6` (`PYPOST-1663`). Is
`PYPOST-1660` in Sprint 2134, and do `PYPOST-1663` children block on it?**
A: No. `PYPOST-1660` is `To Do` outside Sprint 2134. Under `NFR-1`, Sprint 2134 children must be
runnable without blocking on `PYPOST-1660`. Step 2 must ensure the process-mode MCP correlation
test (`Epic AC-6`) works reliably even while `mcp_worker_process.py:151` defaults to `WARNING`, and
note the coordination point on `mcp_worker_ipc.py` / `mcp_worker_process.py` for when `PYPOST-1660`
lands later.

**Q: Why are `FILE_CAPS` and `function-complexity-caps.toml` highlighted so prominently here?**
A: At live HEAD `31548c5f`, `pypost/core/qt/worker.py` has **0 lines** of `FILE_CAPS` headroom
(180/180), `pypost/core/mcp_server_impl.py` has **4 lines** of headroom (403/407), and
`mcp_worker_process.py` (17 functions) plus `mcp_process_supervisor.py` (26 functions) are now
enforced by `make check-complexity` inside `make check`. Calling these constraints out in Step 1
ensures Step 2 designs propagation boundaries that stay within all caps.

**Q: When are the child Jira issues created and added to Sprint 2134?**
A: In Step 4, after Step 2 finalizes the decomposition architecture and sizing. Step 3 is N/A
because `PYPOST-1673` makes no behavioral or product-code changes (following precedent
`PYPOST-1672`).

## Sources

- Jira (read-only snapshot & orchestrator JQL): `PYPOST-1663`, `PYPOST-1673`, `PYPOST-1669`,
  `PYPOST-1659`, `PYPOST-1660`, `PYPOST-1661`, `PYPOST-1662`, `PYPOST-1664`, `PYPOST-1665`,
  `PYPOST-1666`, `PYPOST-1668`, `PYPOST-1654`, `PYPOST-1628`.
- Source audit: `ai-tasks/PYPOST-1617/30-audit-report.md` (`F-P1-007`, § 8.2, § 8.4, § 10.3,
  `diagnostics.py`), `ai-tasks/PYPOST-1617/60-tech-debt.md` (`TD-6`, `TD-12`).
- Precedent decomposition: `ai-tasks/PYPOST-1672/00-roadmap.md`,
  `ai-tasks/PYPOST-1672/10-requirements.md`.
- Live codebase & gates (HEAD `31548c5f`): `pypost/core/mcp_worker_ipc.py`,
  `pypost/core/mcp_worker_process.py`, `pypost/core/mcp_process_supervisor.py`,
  `pypost/core/request_service.py`, `pypost/core/http_client.py`, `pypost/core/qt/worker.py`,
  `pypost/ui/presenters/tabs_presenter.py`, `pypost/ui/presenters/tabs_presenter_worker.py`,
  `pypost/core/git_service.py`, `pypost/core/library_manager_service.py`,
  `pypost/core/mcp_server_impl.py`, `pypost/core/execute_request_protocol.py`,
  `pypost/core/http_client_protocol.py`, `pypost/core/mcp_activity_log.py`,
  `pypost/core/mcp_observability.py`, `doc/dev/logging.md`, `scripts/audit_baseline_metrics.py`,
  `function-complexity-caps.toml`, `mypy-baseline.json`, `Makefile`, `AGENTS.md`.
