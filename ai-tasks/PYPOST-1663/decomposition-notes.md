# PYPOST-1663 Decomposition Notes: Cross-Component Execution Identifier Propagation

## Epic Overview

**Epic Key**: [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663)  
**Summary**: Create an execution identifier at each operation start and propagate it across
signals, IPC and services  
**Sprint**: 2134 (Execution ID Propagation)  
**Decomposed by**: [PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673)
(`ai-tasks/PYPOST-1673/10-requirements.md`, `ai-tasks/PYPOST-1673/20-architecture.md`)

### Problem Statement

The epic is follow-up debt `TD-6` of the observability and logging audit
[PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617), finding `F-P1-007` (P1 — High).
At base HEAD `31548c5f`, no execution identifier crosses any component boundary in PyPost
(`correlation_id`, `operation_id`, `trace_id`, `span_id`, `run_id`, `job_id`, and `call_id` occur
`0` times in `pypost/`). Existing identifiers (`generation`, `request_id`, `instance_id`, `pid`,
`library_id`, `session_id`) remain local or entity-scoped. Audit § 8.4 records the following
correlation verdicts across the four in-scope operational chains:

| Operational Chain | Audit § 8.4 Verdict | First Unlinked Hop (HEAD `31548c5f`) |
| --- | --- | --- |
| MCP worker (process mode) | **Unlinked** | `mcp_worker_ipc.py:79-81` envelope has no correlation field; worker failures omit `instance_id` and execution ID |
| GUI HTTP send / cancel | Partial | `RequestWorker` → `RequestService`; `request_service.py` and `http_client.py` log no identifier |
| MCP (thread mode) tool call | Partial | `MCPServerImpl` → `RequestService`; no identifier crosses into HTTP execution or activity log |
| Git library clone / pull / push | Partial | `GitLibraryService` → `git` subprocess (`git_service.py:207` spawns `git` without operation ID) |

A 13 SP epic spanning ten production modules across four operational chains cannot be safely
designed, implemented, reviewed, or rolled back as one unit. Downstream failure-context enrichment
(`TD-12` / [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669)) depends on the
propagation mechanism delivered here.

### Scope and Constraints

- **Granularity & Sizing**: Fibonacci estimates (`2, 5, 5, 3, 5`); all 5 children are `<= 5 SP`
  (below the 8 SP ceiling).
- **Sprint Alignment**: all 5 children are in **Sprint 2134** ("Execution ID Propagation"), with
  zero external sprint blockers (`NFR-1`, independent of `PYPOST-1660`).
- **Type and Labels**: every child is `Debt`, priority `High`, labels `audit`, `observability`,
  `tech-debt`, parent `PYPOST-1663`.
- **Workflow Compliance**: each child runs the full Top-Down lifecycle (Steps 1–8).
- **Canonical Identifier & Propagation Contract**:
  - Field name `execution_id`, 16-char lowercase hex (`uuid.uuid4().hex[:16]`, opaque/non-secret),
    matching the audit `M-10` identifier regex `\b([a-z_]*_id|generation|pid)=`.
  - Hybrid propagation via Qt-free `pypost/core/execution_context.py` (`contextvars` within threads
    and AnyIO `run_in_threadpool`, explicit handoff across Qt `QThread`, Qt signal closures,
    `threading.Thread`, and `multiprocessing.Pipe`).
  - Zero signature breaks on `ExecuteRequestProtocol` and `HTTPClientProtocol`; `MSG_V = 1`
    preserved with optional additive `"execution_id"` on `mcp_worker_ipc.py`.
  - Distributed tracing (OpenTelemetry traces/spans, `traceparent`, external exporters) is
    explicitly out of scope.
- **Quality Gates**:
  - All checks run exclusively via `make` targets (`AGENTS.md`): `make check` (`lint`,
    `check-complexity`, `test`, `verify-ai-tasks`), `make typecheck`, and
    `make check-baseline-metrics` exit 0.
  - Zero raises to `FILE_CAPS`, `function-complexity-caps.toml`, or `mypy-baseline.json` totals
    (175 baseline).
  - Zero new test failures; every new or modified test declares `@pytest.mark.timeout(...)` and
    uses bounded waits (`do-testing`).

---

## Business Goals & Acceptance Criteria

### Core Business Concepts

1. **One canonical `execution_id` per operation start**: minted at GUI send (`tabs_presenter.py`),
   MCP worker start (`mcp_process_supervisor.py`), library operation
   (`library_manager_service.py` / `git_service.py`), and MCP tool call (`mcp_server_impl.py`),
   and propagated to every start, success, and intermediate log event along that chain.
2. **Strict rule-based `TD-12` (`PYPOST-1669`) partition**: on the § 8.2 HTTP-chain and Git-chain
   files, every event classified by the audit `M-10` rule (`fail|error|exhaust|abort|crash`,
   `cancel`, `time(d_)?out`) — 31 HTTP-chain and 22 Git-chain events — is excluded from
   `PYPOST-1663` and owned by `PYPOST-1669`, which reuses `execution_context` directly. The MCP
   chain is outside the HTTP/Git `TD-12` partition (`mcp_worker_start_failed` and
   `mcp_worker_update_tools_failed` are mandated by Epic AC-3).
3. **Zero `Unlinked` components & verified end-to-end correlation**: process-mode MCP IPC carries
   `execution_id` and `instance_id` (resolving § 8.4), and automated integration tests prove one
   GUI send and one real `spawn` process-mode MCP tool call emit the identical `execution_id`
   across >= 4 components (exceeding Epic AC-6's >= 3 minimum).

### Parent Epic Acceptance Criteria Mapping

| Epic AC | Covered By | Deliverable |
| --- | --- | --- |
| **Epic AC-1** (4 operation starts + chain logs) | `PYPOST-1742`, `PYPOST-1743`, `PYPOST-1744`, `PYPOST-1745`, `PYPOST-1746` | Shared `execution_context` + GUI HTTP, MCP worker lifecycle, Git library, and MCP tool-call chains |
| **Epic AC-2** (`TD-12` / `PYPOST-1669` `M-10` boundary) | `PYPOST-1743`, `PYPOST-1745` | Explicit per-module in-scope vs `TD-12` excluded event tables on HTTP and Git chains |
| **Epic AC-3** (MCP IPC envelope + worker failures + zero `Unlinked`) | `PYPOST-1744` | `MSG_V = 1` optional `execution_id` envelope, `START` `instance_id`, `mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed` (`:298`) |
| **Epic AC-4** (Git subprocess spawn at `:207`) | `PYPOST-1745` | `git_subprocess_spawned subcommand=%s pid=%s execution_id=%s` immediately after `subprocess.Popen` (`git_service.py:207`) |
| **Epic AC-5** (`doc/dev/logging.md` contract & catalog) | `PYPOST-1742` (foundation), `PYPOST-1743`–`PYPOST-1745` (chain rows), `PYPOST-1746` (final check) | `Execution Identifiers` section naming `execution_id`, all 4 operation starts, IPC field, and updated catalog rows |
| **Epic AC-6** (GUI send + process-mode MCP tests, >= 3 components) | `PYPOST-1743` (GUI leg), `PYPOST-1746` (process-mode MCP leg) | Offscreen Qt GUI send test (`test_http_execution_id_propagation.py`) and real `spawn` MCP test (`test_mcp_tool_call_execution_id_propagation.py`), each proving >= 4 components |

### Child Acceptance Criteria (Template, Filled Per Child in Jira)

1. **Identifier creation / propagation**: `execution_id` is created at `<operation start(s)>` and
   propagated across `<component boundaries>` onto every in-scope start, success, and intermediate
   log event in `<owned modules>`.
2. **Scope boundary**: `M-10`-classified HTTP- and Git-chain failure/timeout/cancel events remain
   excluded for `PYPOST-1669` (`TD-12`) (or N/A for non-HTTP/Git slices); public protocols and
   existing contracts remain backward-compatible.
3. **Verification tests**: automated tests (`@pytest.mark.timeout`, bounded waits) verify the
   identical `execution_id` across `<component list>`, and existing covering / characterization
   test suites pass unchanged (or with explicitly documented targeted log-string updates).
4. **Documentation**: `doc/dev/logging.md` documents the identifier contract and owned chain rows.
5. **Quality gates**: the Quality Gates list above holds with zero cap raises and zero new
   failures.

---

## Scope Breakdown and Slicing Strategy

The decomposition separates the shared propagation foundation (`EID-1`) from the four operational
chains (`EID-2`, `EID-3`, `EID-5`, `EID-4`) with **zero production file overlap** across all five
children. Once `PYPOST-1742` (`EID-1`) lands, `PYPOST-1743`, `PYPOST-1744`, and `PYPOST-1745` can
proceed in parallel or in table order; `PYPOST-1746` closes the MCP tool-call chain and Epic AC-5 /
AC-6 verification. Table order is the intended Sprint 2134 execution order.

| Child ID | Jira Key | Summary | SP | Dependencies | Focus Area / Epic AC | Sprint |
| --- | --- | --- | ---: | --- | --- | --- |
| `EID-1` | [PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742) | Add execution_id context helper and document propagation contract | 2 | None | Shared Qt-free `execution_context.py`, `doc/dev/logging.md` foundation (AC-1, AC-5) | Sprint 2134 |
| `EID-2` | [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743) | Propagate execution_id across GUI HTTP send chain (TabsPresenter to HTTPClient) | 5 | `PYPOST-1742` | GUI HTTP chain + GUI AC-6 test (AC-1, AC-2, AC-6 GUI leg) | Sprint 2134 |
| `EID-3` | [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744) | Propagate execution_id and instance_id across MCP IPC envelope, supervisor, and worker | 5 | `PYPOST-1742` | `MSG_V = 1` IPC envelope, supervisor & worker lifecycle (AC-1, AC-3, § 8.4) | Sprint 2134 |
| `EID-5` | [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745) | Propagate execution_id across Git library operations and subprocess spawns | 3 | `PYPOST-1742` | `LibraryManagerService` → `GitLibraryService` → `git` spawn `:207` (AC-1, AC-2, AC-4) | Sprint 2134 |
| `EID-4` | [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) | Propagate execution_id across MCP tool calls and verify process-mode correlation | 5 | `PYPOST-1742`, `PYPOST-1743`, `PYPOST-1744` | `MCPServerImpl` + `McpActivityLog` + real `spawn` AC-6 test + final docs (AC-1, AC-5, AC-6 MCP leg) | Sprint 2134 |

All Jira summaries carry the `[PYPOST-1663]` prefix (omitted above for table width).

**Total Estimated Effort**: **20 SP** across 5 child issues (`2, 5, 5, 3, 5 SP`; all `<= 5 SP`),
against the epic's 13 SP estimate. The +7 SP delta reflects five independent Top-Down Steps 1–8
cycles, dedicated red/green correlation test suites (offscreen Qt GUI, real `spawn` MCP worker
with loopback HTTP stub, and real local Git repository), `FILE_CAPS` preservation on `worker.py`
and `mcp_server_impl.py`, and `make check-complexity` compliance across 43 capped functions.

---

## Guardrails: `FILE_CAPS`, Complexity Caps, and Characterization Contracts

### `FILE_CAPS` Headroom Guardrails (Zero Cap Raises)

| File | Live LOC | Cap | Headroom | Owner | Strategy to Stay Strictly Under Cap |
| --- | ---: | ---: | ---: | --- | --- |
| `pypost/core/qt/worker.py` | 180 | 180 | **0** | `PYPOST-1743` | Remove 4 redundant `# Define callback for ...` comments/blank lines in `run()` (`:112-127`, -8 lines) and compact multi-line log/error expressions (-6–8 lines) before adding `execution_id` wiring (+8–10 lines → ~172–176 LOC). Fallback: extract `_resolve_worker_service` to `pypost/core/qt/worker_service_factory.py`. |
| `pypost/core/mcp_server_impl.py` | 403 | 407 | **4** | `PYPOST-1746` | Wrap `call_tool` (`:150-152`, +1 line); place call-start/outcome logging helpers in uncapped `mcp_observability.py` (115 LOC) and `mcp_activity_log.py` (191 LOC); compact multi-line expressions (`:208-212`, `:278-281`, blank lines) to recover 8–12 lines → ~396–402 LOC. |
| `pypost/core/http_client.py` | 399 | 418 | **19** | `PYPOST-1743` | 1 import + 4 in-scope log sites (`:162`, `:344`, `:373`, `:383`) → ~405 LOC. |
| `pypost/ui/presenters/tabs_presenter.py` | 1,080 | 1,165 | **85** | `PYPOST-1743` | ~10 net lines around `_handle_send_request_locked` (`:815-891`) → ~1,090 LOC. |

### `function-complexity-caps.toml` Guardrails (Zero Cap Raises)

`pypost/core/mcp_worker_process.py` (**17** capped functions) and
`pypost/core/mcp_process_supervisor.py` (**26** capped functions) are pinned to their exact
post-Sprint-2133 `(CC, ND)`. `PYPOST-1744` (`EID-3`) must follow these rules:

- **Zero branching or `with` statements inside any capped function**: never add `if`, `and`, `or`,
  conditional expressions, or `with execution_context(...)` inside registered functions.
- **Straight-line helper calls (`+0 CC, +0 ND`)**:
  - `mcp_worker_process.py`: delegate handler context wrapping to
    `_WorkerSession._dispatch_with_context(handler, message)` (register at `cc <= 3, nd <= 2`),
    start identity storage to `_WorkerSession._record_start_identity(message)` (register at
    `cc <= 3, nd <= 1`), and `_run_uvicorn` thread arguments to
    `_WorkerSession._uvicorn_args(impl, host, port)` (register at `cc <= 3, nd <= 1`). Use
    module-level `_instance_id_label(...)` in `_build_impl` (`cc=5, nd=1`, module function) and
    `self._instance_id_label()` / `execution_id_or_dash()` on `_WorkerSession` methods.
  - `mcp_process_supervisor.py`: `spawn_worker`, `update_tools`, `update_variables`, `stop_worker`,
    `_apply_ipc_message`, `_attempt_restart`, and `_spawn_restart_process` are **uncapped**; the
    26 capped monitor helpers pass `execution_id=record.execution_id` (`_send_heartbeat_probe`) and
    append `execution_id_suffix(record.execution_id)` (`+0 CC, +0 ND`).
- **Verify via**: `make complexity-report MODULE=pypost/core/mcp_worker_process.py`,
  `make complexity-report MODULE=pypost/core/mcp_process_supervisor.py`, and
  `make check-complexity` (inside `make check`).

### Characterization & Protocol Test Contracts

- **`tests/test_execute_request_protocol.py`, `tests/test_http_client_protocol.py`,
  `tests/test_worker.py`, `tests/test_mcp_server_impl.py`** (`PYPOST-1743`, `PYPOST-1746`):
  `ExecuteRequestProtocol.execute` and `HTTPClientProtocol.send_request` signatures remain 100%
  unchanged (`RequestService` and `HTTPClient` read active `ContextVar`).
- **`tests/test_mcp_ipc_protocol_version_repro.py`** (`PYPOST-1744`): stays 100% unchanged.
  `MSG_V = 1`, `SUPPORTED_MSG_VERSIONS = frozenset({1})`, `make_message("START")` omits
  `"execution_id"` when `None`, `make_message("START", v=2)["v"] == 2`, and `v=2` validation
  still raises `McpProtocolVersionError`.
- **`tests/test_mcp_worker_main_characterization.py`** (`PYPOST-1744`):
  - `set(impl.kwargs) == LOCAL_KWARGS` (`:398`), `thread.initial_stop_flag` (`:414`), all
    `conn.sent` assertions (`:600`, `:618`, `:632`, `:655`, `:665`, `:680`), and both strict
    5-parameter `uvicorn_hook` tests (`test_ch11_stop_after_start_with_server` at `:701` and
    `test_ch20_one_lock_shared_by_loop_uvicorn_and_activity_log` at `:1074`) stay **100%
    unchanged** via `optional_execution_context` (leaving `ContextVar` unset when IPC omits
    `"execution_id"`) and `self._uvicorn_args(impl, host, port)` (returning 5-tuple when both
    `self.instance_id` and `self.execution_id` are `None`, 7-tuple otherwise).
  - Only **3** updated worker log events / **8** constant & assertion lines require targeted
    contract updates: `mcp_worker_template_service_initialized` (`TS_LOG` at `:43`, used in
    `_start_events` `:377` by `:394`, `:479`, `:504`, plus `:420`, `:494`),
    `mcp_worker_variables_updated` (`:549-550`), and `mcp_worker_update_tools_failed` (`:633`,
    `:639`, `:657`).
- **`tests/test_mcp_monitor_loop_characterization.py`** (`PYPOST-1744`): all 30+ exact log-line
  assertions and `sent == [{"v": 1, "type": "HEARTBEAT", "nonce": nonce}]` (`:1049`) stay **100%
  unchanged** because `_WorkerRecord.execution_id: str | None = None` defaults to `None` and
  `execution_id_suffix(None)` returns `""`.
- **Process-mode MCP correlation test (`PYPOST-1746`, independent of `PYPOST-1660`)**: spawns a
  real `multiprocessing` `"spawn"` worker using a picklable test-only wrapper that attaches a
  `logging.FileHandler(tmp_path / "worker.log")` at `DEBUG` before calling unmodified
  `worker_main(conn)` (exploiting stdlib `logging.basicConfig` no-op behavior when root already
  has handlers) against a loopback `ThreadingHTTPServer`, proving 4 components share `call_eid`
  with zero production logging hooks.

---

## Detailed Child Task Descriptions

Jira descriptions are authoritative; full technical designs live in
`ai-tasks/PYPOST-1673/20-architecture.md` § 1–7.

### [PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742) (`EID-1`): Context Helper & Docs

- **Parent**: `PYPOST-1663` · **Sprint**: 2134 · **SP**: 2 · **Depends on**: none (run first)
- **Owned files**: `pypost/core/execution_context.py` (new, ~60 LOC, stdlib-only / Qt-free),
  `doc/dev/logging.md` (new `Execution Identifiers` section), `tests/test_execution_context.py`
  (new, `@pytest.mark.timeout(15)`).
- **Scope**: implement `EXECUTION_ID_FIELD = "execution_id"`, `new_execution_id()`,
  `get_execution_id()`, `execution_id_or_dash()`, `execution_id_suffix()`,
  `execution_context()`, `ensure_execution_context()`, and `optional_execution_context()`.
  Document the 16-hex format, all four operation starts, and boundary propagation rules in
  `doc/dev/logging.md`. No runtime callers modified yet.
- **`TD-12` boundary**: N/A — shared mechanism reused verbatim by `PYPOST-1743`–`PYPOST-1746`
  and downstream `PYPOST-1669` (`TD-12`).
- **Verification**: format/uniqueness, bind/override/reset (incl. exception), `ensure_*` and
  `optional_*` semantics, `asyncio.gather` isolation, `starlette.concurrency.run_in_threadpool`
  propagation, and Qt-free import check (no `PySide6`).

### [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743) (`EID-2`): GUI HTTP Send Chain

- **Parent**: `PYPOST-1663` · **Sprint**: 2134 · **SP**: 5 · **Depends on**: `PYPOST-1742`
- **Owned files**: `pypost/ui/presenters/tabs_presenter.py` (<= 1,165 LOC),
  `pypost/ui/presenters/tabs_presenter_worker.py`, `pypost/core/qt/worker.py` (**<= 180 LOC**),
  `pypost/core/request_service.py`, `pypost/core/http_client.py` (<= 418 LOC),
  `doc/dev/logging.md` (HTTP catalog notes), `tests/test_http_execution_id_propagation.py` (new,
  offscreen Qt, `@pytest.mark.timeout(30)`).
- **Scope**: `TabsPresenter._handle_send_request_locked` (`:835`) mints `eid = new_execution_id()`,
  passes `execution_id=eid` to `RequestWorker`, stores `sender_tab._execution_id = eid`, and
  captures `eid` in `request_finished` / `script_output` signal lambdas; `RequestWorker.run()`
  wraps execution in `with execution_context(self.execution_id):`; `RequestService` and
  `HTTPClient` read `execution_id_or_dash()` without changing `ExecuteRequestProtocol` or
  `HTTPClientProtocol`.
- **Event ownership & `TD-12` (`PYPOST-1669`) exclusions**:

| Module | In-Scope (`PYPOST-1743` adds `execution_id=%s`) | Excluded (`PYPOST-1669` / `TD-12` owns) |
| --- | --- | --- |
| `tabs_presenter.py` | `request_send_initiated` (`:835`), `request_stop_requested` (`:825`) | `request_send_rejected` (`:819`, pre-mint teardown gate) |
| `tabs_presenter_worker.py` | `request_finished` (`:98`), `script_output` (`:165`), `script_output_ignored` (`:167`), `stale_worker_cleared` (`:231`) | `request_cancelled` (`:132,140`), `request_error` (`:134,147`), `script_error` (`:173`) |
| `core/qt/worker.py` | `worker_stop_requested` (`:97`), `worker_run_started` (`:105`), `worker_run_completed` (`:165`), `RequestWorker unexpected error: %s` (`:173`, retained by `TD-6` unless `PYPOST-1659` renames it first) | `worker_run_cancelled` (`:156`) |
| `request_service.py` | `retry_policy_resolved` (`:118`), `http_attempt` (`:140`), `retryable_status` (`:188`), `retry_backoff` (`:209`), `history_masking_applied` (`:282`), `history_entry_recorded` (`:292`) | `retryable_error` (`:166`), `retry_cancelled_during_backoff` (`:219`), `retry_loop_invariant_failed` (`:233`), `history_record_failed` (`:328`), `retry_exhausted` (`:339`), `request_execution_failed` (`:391`) |
| `http_client.py` | `%s method=%s url=%r` (`:162`, `dot_path_segment_rejected` / `blank_path_segment_rejected`, retained by `TD-6`), `sse_stream_detected` (`:344`), `response_body_truncated` (`:373`), `request_complete` (`:383`) | `yaml_to_json_conversion_failed` (`:200`), `template_integer_conversion_failed` (`:269`), `http_request_aborted_by_cancellation` (`:282,300,318`), `http_request_timed_out` (`:287`), `http_connection_failed` (`:305`), `http_request_failed` (`:323`) |

- **Verification**: offscreen Qt GUI send test against loopback `ThreadingHTTPServer` asserts one
  identical 16-hex `execution_id` across `tabs_presenter`, `core.qt.worker`, `core.request_service`,
  `core.http_client`, and `tabs_presenter_worker` (**GUI leg of Epic AC-6**), distinct IDs across
  consecutive sends, and shared ID on stop events. Existing suites (`test_tabs_presenter.py`,
  `test_worker.py`, `test_worker_race.py`, `test_execute_request_protocol.py`,
  `test_http_client_protocol.py`, `test_request_service.py`, `test_http_client.py`,
  `test_retry.py`) pass unchanged.

### [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744) (`EID-3`): MCP IPC & Worker

- **Parent**: `PYPOST-1663` · **Sprint**: 2134 · **SP**: 5 · **Depends on**: `PYPOST-1742`
- **Owned files**: `pypost/core/mcp_worker_ipc.py`, `pypost/core/mcp_process_supervisor.py` (26
  capped functions), `pypost/core/mcp_worker_process.py` (17 capped functions),
  `function-complexity-caps.toml` (only registering newly extracted helpers at `cc <= 14, nd <= 3`;
  zero cap raises), `doc/dev/logging.md` (MCP worker correlation note),
  `tests/test_mcp_worker_execution_id_propagation.py` (new, `@pytest.mark.timeout(30)`), plus
  targeted log-string updates (3 events / 8 lines) in
  `tests/test_mcp_worker_main_characterization.py`.
- **Scope**:
  - `mcp_worker_ipc.py`: keep `MSG_V = 1`; add optional `execution_id: str | None = None` to
    `make_message` (omitted when `None`) and `message_execution_id(message) -> str | None`.
  - `mcp_process_supervisor.py`: add `_WorkerRecord.execution_id: str | None = None`; mint on
    `spawn_worker` / `_attempt_restart`; attach `instance_id` and `execution_id` to `START` and
    lifecycle/IPC messages (`UPDATE_TOOLS`, `UPDATE_VARIABLES`, `STOP`, `HEARTBEAT`); bind
    `optional_execution_context(msg_eid)` around `on_activity` for `ACTIVITY_RECORDED`; use
    `execution_id_suffix(record.execution_id)` inside capped monitor helpers (`+0 CC, +0 ND`).
  - `mcp_worker_process.py`: store `self.instance_id` and `self.execution_id` via
    `_record_start_identity`, wrap IPC dispatch via `_dispatch_with_context` using
    `optional_execution_context`, pass `_run_uvicorn` args via `self._uvicorn_args(impl, host,
    port)` (5-tuple vs 7-tuple), log `instance_id=%s execution_id=%s` on
    `mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed` (`:298`) (**Epic
    AC-3**, resolving § 8.4 `Unlinked`), plus `_handle_update_variables` (`:315`) and `_build_impl`
    (`:399` `mcp_worker_template_service_initialized`), and attach `execution_id=get_execution_id()`
    on `ACTIVITY_RECORDED` in `worker_activity_log`'s `on_append`.
- **`TD-12` boundary**: MCP files are outside the HTTP/Git `TD-12` partition;
  `mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed` (`:298`) are mandated by
  Epic AC-3.
- **Verification**: IPC round-trip under `MSG_V = 1`, `spawn_worker` → `START` → `STARTED`
  correlation, forced `mcp_worker_start_failed` and `mcp_worker_update_tools_failed` carrying
  `instance_id` + `execution_id`, and `ACTIVITY_RECORDED` parent-context propagation. Existing
  IPC/monitor/complexity/isolation suites pass unchanged; `test_mcp_worker_main_characterization.py`
  keeps all `conn.sent` and both 5-parameter `uvicorn_hook` tests unchanged.

### [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745) (`EID-5`): Git Ops & Spawns

- **Parent**: `PYPOST-1663` · **Sprint**: 2134 · **SP**: 3 · **Depends on**: `PYPOST-1742`
- **Owned files**: `pypost/core/library_manager_service.py`, `pypost/core/git_service.py`,
  `doc/dev/logging.md` (Git correlation note), `tests/test_git_execution_id_propagation.py` (new,
  `@pytest.mark.timeout(30)`).
- **Scope**: wrap public `LibraryManagerService` entry points (`clone`, `pull`, `commit`, `push`,
  `switch_branch`, `status`, `inspect`, `check_dirty`, `list_branches`, `delete` at `:483`) and
  `GitLibraryService` operation entry points in `with ensure_execution_context() as eid:`, emit
  `DEBUG` `library_operation_started`, and emit `DEBUG`
  `git_subprocess_spawned subcommand=%s pid=%s execution_id=%s` immediately after
  `subprocess.Popen` (`git_service.py:207`, **Epic AC-4**). Capture `eid = execution_id_or_dash()`
  before defining `_on_cancel` so `_terminate_process_tree` logs the same `execution_id` across
  threads.
- **Event ownership & `TD-12` (`PYPOST-1669`) exclusions**:

| Module | In-Scope (`PYPOST-1745` adds `execution_id=%s`) | Excluded (`PYPOST-1669` / `TD-12` owns) |
| --- | --- | --- |
| `library_manager_service.py` | new `library_operation_started` (`DEBUG`), `library_manager_get_connection_lookup` (`:101`), `library_clone_cleanup_skipped` (`:397`) | `library_manager_list_connections_cancelled` (`:89`), `library_manager_get_connection_cancelled` (`:110`), `library_manager_read_manifest_cancelled` (`:134`), `library_clone_cleanup_failed` (`:401`) |
| `git_service.py` | new `git_subprocess_spawned` (`:207`, Epic AC-4), `git_binary_not_found` (`:219`, retained by `TD-6`), `git_process_tree_terminated` (`:150,163`), `git_process_tree_kill_escalated` (`:157`), `git_check_dirty_started` (`:345`), `git_check_dirty_skipped_no_repo` (`:348`), `git_dirty_tree_detected` (`:372`), `git_dirty_tree_clean` (`:379`), `git_manifest_discovery_started` (`:384`), `git_manifest_discovered` (`:393`), `git_manifest_not_found` (`:387,399`), `git_clone_started` (`:435`), `git_clone_destination_not_empty` (`:445`), `git_clone_force_clearing_destination` (`:451`), `git_clone_success` (`:502`), `git_fetch_started` (`:539`), `git_fetch_success` (`:563`), `git_pull_started` (`:598`), `git_pull_blocked_dirty_tree` (`:611`), `git_pull_success` (`:649`), `git_status_started` (`:673`), `git_status_completed` (`:748`), `git_list_branches_started` (`:807`), `git_list_branches_completed` (`:849`), `git_checkout_started` (`:882`), `git_checkout_blocked_dirty_tree` (`:895`), `git_checkout_success` (`:936`), `git_commit_started` (`:967`), `git_commit_success` (`:1015`), `git_push_started` (`:1050`), `git_push_success` (`:1085`), `git_library_deleted` (`:1107,1122`), `git_library_delete_skipped_not_found` (`:1109`) | `git_command_cancelled` (`:253`), `git_command_timeout` (`:270`), `git_status_check_failed` (`:357`), `git_clone_cancelled` (`:472`), `git_clone_failed` (`:488`), `git_fetch_failed` (`:550`), `git_pull_failed` (`:636`), `git_list_branches_failed` (`:815`), `git_checkout_failed` (`:922`) |

- **Verification**: real local Git `clone` and `pull` (with nested `check_dirty` + `git` spawns)
  verify one identical 16-hex `execution_id` across `library_operation_started`,
  `git_*_started`, `git_subprocess_spawned` (with integer `pid`), and `git_*_success`; direct
  `GitLibraryService` calls mint their own ID; consecutive operations mint distinct IDs. Existing
  Git/library suites pass unchanged.

### [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) (`EID-4`): MCP Calls & AC-6

- **Parent**: `PYPOST-1663` · **Sprint**: 2134 · **SP**: 5 · **Depends on**: `PYPOST-1742`,
  `PYPOST-1743`, `PYPOST-1744`
- **Owned files**: `pypost/core/mcp_server_impl.py` (**<= 407 LOC**),
  `pypost/core/mcp_activity_log.py`, `pypost/core/mcp_observability.py`, `doc/dev/logging.md`
  (final Epic AC-5 completeness check across all four operation starts),
  `tests/test_mcp_tool_call_execution_id_propagation.py` (new, `@pytest.mark.timeout(60)`).
- **Scope**:
  - `MCPServerImpl.call_tool` (`:150-152`) wraps `_call_tool_inner` in `with execution_context():`
    (AnyIO `run_in_threadpool` automatically propagates it to `_execute_request_sync` and isolates
    concurrent tool calls).
  - Log `execution_id=%s` on `mcp_response_masking_applied` (`:222`), `mcp_param_default_applied`
    (`:285`), `mcp_execution_variables_merged` (`:297`),
    `MCPServerImpl: creating RequestService for MCP call` (`:318`), plus `DEBUG`
    `mcp_tool_call_started` via uncapped `mcp_observability.py`.
  - `mcp_observability.py`: log `execution_id=%s` on `mcp_argument_validation_failed` (`:93`) and
    pass `execution_id=get_execution_id()` to `McpActivityEntry.new_call_tool(...)`.
  - `McpActivityEntry` (`mcp_activity_log.py`): add optional `execution_id: str | None = None`,
    serialize/deserialize in `to_dict()` / `from_dict()`, and log `execution_id=%s` on
    `mcp_activity_recorded` (`:164`) via `execution_id_or_dash(entry.execution_id)`.
  - Verify `doc/dev/logging.md` covers `execution_id`, all 4 operation starts, the IPC envelope
    field, and catalog rows for all 4 chains (**Epic AC-5**).
- **`TD-12` boundary**: MCP files are outside the HTTP/Git `TD-12` partition; downstream HTTP
  failure events in `RequestService` / `HTTPClient` remain excluded for `PYPOST-1669`.
- **Verification**:
  - **Thread mode**: `MCPServerImpl.call_tool` → `RequestService` → `HTTPClient` →
    `McpActivityLog` proves one identical 16-hex `execution_id` across 4 components and concurrent
    isolation.
  - **Process mode (Epic AC-6 MCP leg)**: real `spawn` worker via `McpProcessSupervisor` + loopback
    HTTP stub + test-only pre-`worker_main` `FileHandler` proves identical `call_eid` across
    `mcp_server_impl`, `request_service`, `http_client`, and `mcp_activity_log` (child and parent
    via `ACTIVITY_RECORDED` IPC), plus distinct worker-start `start_eid` correlation (`start_eid !=
    call_eid`).
  - Existing MCP suites pass unchanged.

---

## Coordination With Neighbouring Issues

| Issue | Relation | Affected Children |
| --- | --- | --- |
| [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669) (`TD-12`, HTTP/Git failure/timeout/cancel events) | Downstream consumer (`Blocks`); owns `M-10` excluded events | `PYPOST-1742`, `PYPOST-1743`, `PYPOST-1745` |
| [PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659) (`TD-2`, `ERROR`/`WARNING` policy & literal event names) | File overlap (`Relates`): HTTP & MCP log shapes | `PYPOST-1743`, `PYPOST-1746` |
| [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660) (`TD-3`, shared logging setup & `START` log level) | Additive under `MSG_V = 1` (`Relates`); not a Sprint 2134 blocker | `PYPOST-1744` |
| [PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661) (`TD-4`, worker metric IPC forwarding) | Additive under `MSG_V = 1` (`Relates`) | `PYPOST-1744`, `PYPOST-1746` |
| [PYPOST-1662](https://pypost.atlassian.net/browse/PYPOST-1662) (`TD-5`, bounded-reason failure counters) | File overlap (`Relates`): supervisor & Git metrics | `PYPOST-1744`, `PYPOST-1745` |
| [PYPOST-1664](https://pypost.atlassian.net/browse/PYPOST-1664) (`TD-7`, keyed rate limiter & MCP call summary) | File overlap (`Relates`): `mcp_server_impl.py` / `mcp_observability.py` | `PYPOST-1746` |
| [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665) (`TD-8`, HTTP counter ownership) | File overlap (`Relates`): `tabs_presenter*` & `http_client.py` | `PYPOST-1743` |
| [PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666) (`TD-9`, unified log redaction) | File overlap (`Relates`): URL redaction on HTTP & Git logs | `PYPOST-1743`, `PYPOST-1745` |
| [PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668) (`TD-11`, legacy log shapes & event catalog) | Doc overlap (`Relates`): `doc/dev/logging.md` catalog alignment | `PYPOST-1746` |
| [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654) (tracebacks & `LibraryOperationWorker` failures) | Distinct scope (`Relates`): no execution-ID ownership | `PYPOST-1745` |
| [PYPOST-1628](https://pypost.atlassian.net/browse/PYPOST-1628) (Git auth/env hardening & error scrubbing) | Distinct scope (`Relates`): no execution-ID ownership | `PYPOST-1745` |

### Jira Cross-Issue Links Created (23 / 23 Accepted, HTTP 204)

All 23 links were applied via `jira_update_issue` (1 link per call; 0 rejected):

- **`Blocks` (9 links)**:
  - `PYPOST-1743`, `PYPOST-1744`, `PYPOST-1745` **is blocked by** `PYPOST-1742` (3 links)
  - `PYPOST-1746` **is blocked by** `PYPOST-1742`, `PYPOST-1743`, `PYPOST-1744` (3 links)
  - `PYPOST-1742`, `PYPOST-1743`, `PYPOST-1745` **blocks** `PYPOST-1669` (`TD-12`) (3 links)
- **`Relates` (14 links)**:
  - `PYPOST-1743` → `PYPOST-1659`, `PYPOST-1665`, `PYPOST-1666` (3 links)
  - `PYPOST-1744` → `PYPOST-1660`, `PYPOST-1661`, `PYPOST-1662` (3 links)
  - `PYPOST-1745` → `PYPOST-1662`, `PYPOST-1666`, `PYPOST-1654`, `PYPOST-1628` (4 links)
  - `PYPOST-1746` → `PYPOST-1659`, `PYPOST-1661`, `PYPOST-1664`, `PYPOST-1668` (4 links)

---

## Dependency Graph and Execution Sequence

```mermaid
flowchart LR
    P1742["PYPOST-1742 EID-1: execution_context + doc (2 SP)"]
    P1743["PYPOST-1743 EID-2: GUI HTTP chain + AC-6 GUI test (5 SP)"]
    P1744["PYPOST-1744 EID-3: MCP IPC + supervisor + worker (5 SP)"]
    P1745["PYPOST-1745 EID-5: Git library + subprocess spawn (3 SP)"]
    P1746["PYPOST-1746 EID-4: MCP tool call + AC-6 spawn test (5 SP)"]
    P1669["PYPOST-1669 TD-12: HTTP/Git failures (outside sprint)"]

    P1742 ==blocks==> P1743
    P1742 ==blocks==> P1744
    P1742 ==blocks==> P1745
    P1742 ==blocks==> P1746
    P1743 ==blocks==> P1746
    P1744 ==blocks==> P1746
    P1742 ==blocks==> P1669
    P1743 ==blocks==> P1669
    P1745 ==blocks==> P1669
```

### Execution Strategy

1. **Phase 1 (Foundation)**: [PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742)
   (`EID-1`, 2 SP) lands `pypost/core/execution_context.py` and the `doc/dev/logging.md`
   convention section first, unblocking all four chain issues.
2. **Phase 2 (Independent Chains — zero file overlap)**:
   [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743) (`EID-2`, 5 SP),
   [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744) (`EID-3`, 5 SP), and
   [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745) (`EID-5`, 3 SP) touch completely
   disjoint production modules and can execute in parallel or sequentially in that order.
3. **Phase 3 (MCP Tool Calls & Epic Closure)**:
   [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) (`EID-4`, 5 SP) runs after
   `PYPOST-1742`, `PYPOST-1743`, and `PYPOST-1744` merge, completing the MCP tool-call chain, the
   real `spawn` process-mode Epic AC-6 test, and the final Epic AC-5 `doc/dev/logging.md` check.
4. **Downstream (Outside Sprint 2134)**:
   [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669) (`TD-12`) becomes unblocked once
   `PYPOST-1742`, `PYPOST-1743`, and `PYPOST-1745` land.

---

## Sprint 2134 Allocation Summary

All five children are assigned to **Sprint 2134** ("Execution ID Propagation", active, board 34)
and linked to parent epic **PYPOST-1663** (verified with `jira_get_issue` and both AC-6 JQL
queries: positive `5`, negative `0`):

| Task Key | Story Points | Sprint | Hierarchy | Target Milestone |
| --- | ---: | --- | --- | --- |
| [PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742) (`EID-1`) | 2 SP | Sprint 2134 | Child of `PYPOST-1663` | Phase 1 (Foundation) |
| [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743) (`EID-2`) | 5 SP | Sprint 2134 | Child of `PYPOST-1663` | Phase 2 (GUI HTTP chain) |
| [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744) (`EID-3`) | 5 SP | Sprint 2134 | Child of `PYPOST-1663` | Phase 2 (MCP IPC & worker) |
| [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745) (`EID-5`) | 3 SP | Sprint 2134 | Child of `PYPOST-1663` | Phase 2 (Git library & spawn) |
| [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) (`EID-4`) | 5 SP | Sprint 2134 | Child of `PYPOST-1663` | Phase 3 (MCP tool call & Epic AC-5/6) |
| **Total** | **20 SP** | **Sprint 2134** | **5 child issues** | **Complete Epic Delivery** |
