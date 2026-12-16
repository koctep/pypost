# PYPOST-1746: Propagate `execution_id` across MCP tool calls and verify process-mode correlation

## Goals

Epic [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) ("Create an execution
identifier at each operation start and propagate it across signals, IPC and services", Epic, High)
addresses follow-up debt `TD-6` from the observability and logging audit
[PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) (finding `F-P1-007`, P1 — High).
Audit § 8.4 rated the **MCP (thread mode) tool call** operational chain as **Partial** because:

- `MCPServerImpl` (`pypost/core/mcp_server_impl.py`) executes inbound MCP tool calls without
  minting or recording an execution identifier;
- downstream `RequestService` and `HTTPClient` logs triggered by an MCP tool call therefore log
  unbound placeholder identifiers (`execution_id=-`) instead of a call-specific correlation token;
- validation-failure, variable-merge, parameter-default, response-masking, and activity-log events
  emitted across `mcp_server_impl.py`, `mcp_observability.py`, and `mcp_activity_log.py` cannot be
  linked to one inbound tool invocation; and
- `McpActivityEntry` carries no `execution_id` attribute across serialization or process-mode
  `ACTIVITY_RECORDED` IPC forwarding, preventing parent-process activity records from correlating
  back to the child worker's tool-call and HTTP logs.

Following the five-child Sprint 2134 decomposition defined in
[PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673) and building on the prerequisites
already delivered in [PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742) (`EID-1`,
shared `execution_context`), [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743)
(`EID-2`, `RequestService` and `HTTPClient` context reads), and
[PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744) (`EID-3`, process-mode IPC envelope
and `ACTIVITY_RECORDED` parent-context propagation), this final Sprint 2134 task
([PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746), child `EID-4`, Debt, High, 5 SP)
delivers:

1. Per-invocation `execution_id` creation and propagation on every inbound MCP tool call so one
   canonical 16-character lowercase hex identifier links `MCPServerImpl`, `mcp_observability`,
   offloaded `RequestService` and `HTTPClient` execution, and `McpActivityLog` (in both thread mode
   and spawned process mode), with strict isolation across concurrent tool calls.
2. Backward-compatible `execution_id` support on `McpActivityEntry` (including serialization,
   deserialization, and `new_call_tool` creation) and `execution_id` logging on
   `mcp_activity_recorded` and all in-scope `mcp_server_impl` and `mcp_observability` tool-call
   events (including a new `DEBUG` `mcp_tool_call_started` event).
3. Automated end-to-end correlation verification in both thread mode (including concurrent
   non-bleeding invocations) and real spawned process mode (Epic AC-6 process-mode leg, independent
   of `PYPOST-1660`), proving identical `execution_id` across at least four components plus
   distinct worker-start correlation.
4. Final Epic AC-5 completeness reconciliation of `doc/dev/logging.md` confirming that
   `execution_id`, all four operation starts, the IPC envelope field, and updated catalog rows for
   all four operational chains are completely and consistently documented.

**Business value:** closes the final operational chain of Epic `PYPOST-1663`; enables operators and
developers to grep a single `execution_id` to trace any inbound MCP tool call end-to-end across
MCP server dispatch, validation, variable resolution, outbound HTTP execution, and child/parent
activity logs without confusing concurrent calls or worker-startup events; delivers Epic AC-1 (MCP
tool-call start), Epic AC-5 (complete logging contract documentation), and Epic AC-6 (process-mode
MCP correlation proof).

**Implementation language:** Python (core MCP server implementation, MCP observability, MCP
activity log, and pytest suite), plus Markdown (`doc/dev/logging.md`).

## User Stories

- As an **operator or developer diagnosing an inbound MCP tool call**, I want every log line for
  that invocation — tool-call start, parameter defaults, variable merge, validation failure,
  request-service creation, outbound HTTP attempt/completion, response masking, and activity
  recording — to carry the exact same 16-hex `execution_id`, so that I can trace one tool call
  end-to-end with a single grep.
- As an **operator running concurrent MCP tool calls**, I want each inbound tool call to receive a
  fresh, isolated `execution_id` that never bleeds into sibling concurrent calls or leaks into
  subsequent operations after completion or error.
- As an **operator running MCP servers in isolated process mode**, I want an inbound tool call's
  `execution_id` to match across child-process MCP/HTTP/activity logs and the parent-process
  `mcp_activity_recorded` log forwarded over `ACTIVITY_RECORDED` IPC, while remaining distinct from
  the worker-startup `execution_id` shared between supervisor and child startup logs.
- As a **maintainer reading or auditing `doc/dev/logging.md`**, I want a complete, accurate
  reference covering the `execution_id` field, all four operation starts (GUI HTTP send, MCP worker
  start, Git library operation, and MCP tool call), the `MSG_V = 1` IPC envelope and activity entry
  fields, and up-to-date Domain Event Catalog rows with no stale pending notes.
- As a **reviewer enforcing repository health**, I want `pypost/core/mcp_server_impl.py` to remain
  at or below its 407 LOC cap with zero raises to `FILE_CAPS`, `function-complexity-caps.toml`, or
  `mypy-baseline.json`, zero root-logger `ERROR` drift, and all existing MCP test suites passing
  unchanged.

## Definition of Done

Acceptance criteria below map 1:1 to Jira `PYPOST-1746` and close the remaining deliverables of
parent epic `PYPOST-1663` (Epic AC-1 MCP tool-call leg, Epic AC-5 final completeness check, and
Epic AC-6 process-mode MCP leg).

- **AC-1 — Per-call `execution_id` creation, propagation, activity recording, and event logging:**
  - Every inbound `MCPServerImpl.call_tool` invocation mints a fresh canonical 16-character
    lowercase hex `execution_id` (`^[0-9a-f]{16}$`), binds it for the lifetime of the call, resets
    context cleanly on normal exit and exception, and propagates it automatically across threadpool
    offloading into downstream `RequestService` and `HTTPClient`.
  - A `DEBUG` `mcp_tool_call_started` event carrying safe scalar metadata and `execution_id=<eid>`
    is emitted for inbound tool calls via uncapped `pypost/core/mcp_observability.py` (keeping
    `pypost/core/mcp_server_impl.py <= 407` LOC).
  - All 6 existing in-scope log sites across `pypost/core/mcp_server_impl.py`,
    `pypost/core/mcp_observability.py`, and `pypost/core/mcp_activity_log.py` emit
    `execution_id=<eid>` (falling back to `execution_id=-` when invoked outside an active context).
  - `McpActivityEntry` supports an optional `execution_id: str | None = None` attribute with
    backward-compatible defaults, automatic active-context capture in `new_call_tool`, lossless
    round-trip through `to_dict()` / `from_dict()` (defaulting safely to `None` when omitted), and
    `execution_id=<eid>` emission on `mcp_activity_recorded`.
- **AC-2 — Thread-mode and real `spawn` process-mode correlation tests (Epic AC-6 MCP leg):**
  - `tests/test_mcp_tool_call_execution_id_propagation.py` (decorated with
    `@pytest.mark.timeout(60)` and using bounded waits and loopback HTTP stubs only) verifies:
    - **Thread mode:** one identical 16-hex `execution_id` across 4 components (`mcp_server_impl`,
      `request_service`, `http_client`, and `mcp_activity_log`), plus concurrent tool calls
      receiving distinct, non-bleeding `execution_id` values.
    - **Process mode (Epic AC-6, independent of `PYPOST-1660`):** one real `spawn` MCP worker
      managed by `McpProcessSupervisor` serving against a loopback HTTP stub emits the identical
      16-hex `call_eid` across 4 components (`mcp_server_impl`, `request_service`, `http_client`,
      and `mcp_activity_log` in both child and parent via `ACTIVITY_RECORDED` IPC), while worker
      startup correlation (`start_eid`) matches across supervisor and worker logs and is strictly
      distinct from `call_eid` (`start_eid != call_eid`).
- **AC-3 — Final Epic AC-5 completeness check on `doc/dev/logging.md`:**
  - `doc/dev/logging.md` completely documents `execution_id`, all four operation starts (marked
    implemented: GUI HTTP send, MCP worker start, Library / Git operation, and MCP tool call),
    the IPC envelope and `McpActivityEntry` correlation fields, an MCP tool-call chain section,
    and updated Domain Event Catalog rows for all four chains, with zero stale "lands in
    PYPOST-1746" placeholders remaining.
- **AC-4 — Backward compatibility and repository quality gates:**
  - All existing MCP test suites pass unchanged.
  - `make check` (`lint`, `check-complexity`, `test`, `verify-ai-tasks`), `make typecheck`, and
    `make check-baseline-metrics` all exit `0`.
  - Zero raises to `FILE_CAPS` (`pypost/core/mcp_server_impl.py <= 407` LOC),
    `function-complexity-caps.toml`, or `mypy-baseline.json` (175 baseline).
  - `tests/expected_log_allowlist.yaml` ERROR count drift remains `+0` (any forced `ERROR` log
    assertions in new tests are isolated from root-logger capture).

## Task Description

### Problem and Context

PyPost exposes user-configured HTTP requests and WebSocket probes as MCP tools through
`MCPServerImpl`, running either in-process (thread mode) or inside a headless spawned worker
subprocess (process mode). Earlier Sprint 2134 tasks established the shared Qt-free
`execution_context` helper (`PYPOST-1742`), instrumented `RequestService` and `HTTPClient` to read
the active `execution_id` (`PYPOST-1743`), and wired `execution_id` across process-mode IPC
envelopes including `ACTIVITY_RECORDED` forwarding (`PYPOST-1744`).

However, inbound MCP tool calls still lack an operation start that mints and binds `execution_id`:

1. `MCPServerImpl.call_tool` does not enter an execution context, so `RequestService` and
   `HTTPClient` emit `execution_id=-` during MCP tool execution.
2. In-scope tool-call logs in `mcp_server_impl.py` (`mcp_response_masking_applied`,
   `mcp_param_default_applied`, `mcp_execution_variables_merged`,
   `MCPServerImpl: creating RequestService for MCP call`) and `mcp_observability.py`
   (`mcp_argument_validation_failed`) omit `execution_id`, and no call-start `DEBUG` event exists.
3. `McpActivityEntry` has no `execution_id` field, so `to_dict()` / `from_dict()` cannot preserve
   the tool call's identifier across IPC, and `mcp_activity_recorded` omits `execution_id`.
4. No automated integration test yet verifies end-to-end `execution_id` correlation across a real
   spawned MCP worker subprocess (Epic AC-6), and `doc/dev/logging.md` still records the MCP
   tool-call chain as pending `PYPOST-1746` (Epic AC-5).

### Scope and Boundaries

**In scope:**

- `pypost/core/mcp_server_impl.py` (must stay `<= 407` LOC).
- `pypost/core/mcp_observability.py`.
- `pypost/core/mcp_activity_log.py`.
- `doc/dev/logging.md` (MCP tool-call documentation, MCP catalog rows, and final Epic AC-5
  completeness reconciliation across all four operational chains).
- `tests/test_mcp_tool_call_execution_id_propagation.py` (new thread-mode and real `spawn`
  process-mode correlation test suite).

**Explicitly out of scope:**

- **Downstream HTTP `TD-12` (`PYPOST-1669`) failure/timeout/cancel events:** `RequestService` and
  `HTTPClient` failure, timeout, and cancellation log events remain excluded for `PYPOST-1669` as
  established in `PYPOST-1743`. (MCP files themselves are outside the HTTP/Git `TD-12` partition.)
- **External dependency `PYPOST-1660` (`TD-3`):** `PYPOST-1660` (shared logging setup and `START`
  log level) is outside Sprint 2134. Process-mode correlation verification must work against
  unmodified `worker_main` without depending on `PYPOST-1660` or adding test-only logging hooks
  to production code.
- **Other MCP modules not owned by `PYPOST-1746`:** `pypost/core/mcp_worker_ipc.py`,
  `pypost/core/mcp_process_supervisor.py`, `pypost/core/mcp_worker_process.py` (already wired by
  `PYPOST-1744`), `pypost/core/mcp_proxy_server_impl.py`, and `pypost/core/websocket_mcp_tools.py`
  (no edits required; both remain backward-compatible with `McpActivityEntry`).
- **Neighbouring audit follow-ups:** renaming legacy `MCPServerImpl:` log prefixes
  (`PYPOST-1659` / `TD-2`), worker metric IPC forwarding (`PYPOST-1661` / `TD-4`), keyed rate
  limiting and per-call summary replacement of `mcp_param_default_applied` (`PYPOST-1664` / `TD-7`),
  and bulk legacy catalog migration (`PYPOST-1668` / `TD-11`).
- **Distributed tracing:** OpenTelemetry traces/spans, W3C `traceparent` headers, and external
  tracing exporters remain explicitly out of scope.
- **High-cardinality metrics:** `execution_id` must never be added as a Prometheus or OpenTelemetry
  metric label.

### Functional Requirements

- **FR-1 — Mint and bind `execution_id` per inbound MCP tool call:**
  Every call to `MCPServerImpl.call_tool` must mint a fresh 16-character lowercase hex
  `execution_id` (`^[0-9a-f]{16}$`) via the shared `execution_context` helper, bind it for the
  entire invocation (including validation, variable merging, threadpool execution, response
  masking, and outcome/activity recording), and guarantee context reset upon exit whether the call
  succeeds or raises.
- **FR-2 — Concurrent call isolation and threadpool propagation:**
  Concurrent inbound MCP tool calls (up to `DEFAULT_MAX_CONCURRENT_MCP_CALLS`) must each maintain
  their own isolated `execution_id` without cross-call bleeding, and offloading synchronous HTTP
  execution via threadpool must propagate the invoking call's exact `execution_id` into
  `RequestService` and `HTTPClient` without altering `ExecuteRequestProtocol` or
  `HTTPClientProtocol` signatures.
- **FR-3 — Emit `DEBUG` `mcp_tool_call_started` via `mcp_observability.py`:**
  Inbound tool calls must emit a `DEBUG` `mcp_tool_call_started` event carrying safe scalar
  metadata (tool name, transport/method, argument count, and `execution_id=<eid>`) through
  uncapped `pypost/core/mcp_observability.py` so `pypost/core/mcp_server_impl.py` remains within
  its `407` LOC cap. Raw argument values, environment variable values, and secrets must never be
  logged.
- **FR-4 — Enrich all in-scope `mcp_server_impl.py` and `mcp_observability.py` events:**
  Every in-scope tool-call log event listed in the Verified Event Inventory below
  (`mcp_response_masking_applied`, `mcp_param_default_applied`, `mcp_execution_variables_merged`,
  `MCPServerImpl: creating RequestService for MCP call`, and `mcp_argument_validation_failed`) must
  emit `execution_id=<eid>` using lazy `%` formatting, falling back to `execution_id=-` when
  invoked outside an active execution context. Existing event names, log levels, and redaction
  guarantees must be preserved.
- **FR-5 — Extend `McpActivityEntry` and `mcp_activity_recorded`:**
  - `McpActivityEntry` must include an optional `execution_id: str | None = None` attribute
    defaulting to `None` so all existing callers constructing `McpActivityEntry(...)` without it
    continue to work unchanged.
  - `McpActivityEntry.new_call_tool(...)` must accept an optional `execution_id: str | None = None`
    parameter, resolving from the active execution context when omitted or `None` (and normalizing
    blank strings to `None`).
  - `mcp_observability.py` outcome recording must pass the active `execution_id` when recording
    tool-call activity entries (covering success, error, and `validation_error` outcomes).
  - `McpActivityEntry.to_dict()` must include `"execution_id"` (JSON-safe `str | None`), and
    `McpActivityEntry.from_dict()` must restore a non-blank string `"execution_id"` while safely
    defaulting missing, `None`, blank, or non-string values to `None`.
  - `McpActivityLog.append()` must emit `execution_id=<eid>` on `mcp_activity_recorded`, resolving
    from `entry.execution_id` first, then the active execution context, and falling back to `"-"`
    when unbound.
- **FR-6 — Thread-mode correlation verification:**
  Automated tests in `tests/test_mcp_tool_call_execution_id_propagation.py` must verify:
  - A full thread-mode tool call (`MCPServerImpl.call_tool` → `RequestService` → `HTTPClient`
    against a local loopback HTTP stub → `McpActivityLog`) emits one identical 16-hex
    `execution_id` across all 4 components (`mcp_server_impl`, `request_service`, `http_client`,
    and `mcp_activity_log`), and records the same `execution_id` on the stored `McpActivityEntry`.
  - Multiple concurrent tool calls receive distinct 16-hex `execution_id` values with zero
    cross-call bleeding across components and activity entries.
  - Validation failures, default-parameter applications, response masking, and
    `to_dict()` / `from_dict()` round-trip (including missing/blank legacy payloads) all preserve
    expected `execution_id` semantics and unbound `"-"` fallback.
- **FR-7 — Real `spawn` process-mode correlation verification (Epic AC-6 MCP leg):**
  Automated tests in `tests/test_mcp_tool_call_execution_id_propagation.py` must spawn a real
  `multiprocessing` `"spawn"` worker via `McpProcessSupervisor` against a local loopback HTTP stub
  (independent of `PYPOST-1660`, capturing child `DEBUG`+ logs via a test-only pre-`worker_main`
  `FileHandler` without adding test hooks to production code) and verify:
  - One inbound MCP tool call emits the exact same 16-hex `call_eid` across 4 components:
    1. `pypost.core.mcp_server_impl` (child process),
    2. `pypost.core.request_service` (child process),
    3. `pypost.core.http_client` (child process), and
    4. `pypost.core.mcp_activity_log` in **both** the child process and the parent process (via
       `ACTIVITY_RECORDED` IPC forwarding into the parent activity log).
  - The parent `McpActivityEntry` received over IPC preserves `entry.execution_id == call_eid`.
  - Worker-start correlation (`start_eid`) matches across `pypost.core.mcp_process_supervisor` and
    `pypost.core.mcp_worker_process` startup logs and is strictly distinct from the tool-call
    identifier (`start_eid != call_eid`).
- **FR-8 — Final Epic AC-5 completeness check on `doc/dev/logging.md`:**
  Update and audit `doc/dev/logging.md` so that:
  - The `Execution Identifiers` overview and `Operation starts` table reflect all four operation
    starts as implemented (`PYPOST-1743`, `PYPOST-1744`, `PYPOST-1745`, `PYPOST-1746`).
  - A dedicated `MCP tool-call chain (PYPOST-1746)` subsection documents minting, threadpool
    propagation, `McpActivityEntry` serialization/IPC forwarding, in-scope events, and unchanged
    events.
  - The `Domain Event Catalog` documents `execution_id` on `mcp_activity_recorded` and lists all
    in-scope `mcp_server_impl` and `mcp_observability` tool-call events (`mcp_tool_call_started`,
    `mcp_response_masking_applied`, `mcp_param_default_applied`, `mcp_execution_variables_merged`,
    `MCPServerImpl: creating RequestService for MCP call`, `mcp_argument_validation_failed`).
  - All four operational chains (`GUI HTTP send`, `MCP worker start`, `Library / Git operation`,
    and `MCP tool call`) plus the `MSG_V = 1` IPC envelope field are consistently documented with
    zero remaining "lands in PYPOST-1746" placeholders.

### Non-Functional Requirements

- **NFR-1 — Zero `FILE_CAPS`, complexity-cap, or mypy-baseline raises:**
  `pypost/core/mcp_server_impl.py` (currently 403 LOC, cap 407 LOC, 4 lines headroom) must remain
  `<= 407` LOC with zero raises to `scripts/audit_baseline_metrics.py`,
  `function-complexity-caps.toml`, or `mypy-baseline.json` (175 baseline errors).
- **NFR-2 — Backward compatibility & Qt-free core:**
  - `ExecuteRequestProtocol.execute` and `HTTPClientProtocol.send_request` signatures must remain
    100% unchanged.
  - `McpActivityEntry`, `McpActivityEntry.new_call_tool`, `to_dict()`, and `from_dict()` must
    remain backward-compatible with all existing callers (`MCPProxyServerImpl`,
    `websocket_mcp_tools`, UI dialogs, supervisor/worker IPC, and tests).
  - None of the owned core modules may introduce `PySide6` imports (headless spawned worker RSS
    constraint).
- **NFR-3 — Secret safety and privacy:**
  `execution_id` is an opaque random 16-hex token containing zero user data or secrets. New and
  updated log statements must preserve existing redaction guarantees (counts/types/tool names only;
  never raw MCP argument values, default values, environment values, headers, or credentials).
- **NFR-4 — Test reliability and log hygiene:**
  - `tests/test_mcp_tool_call_execution_id_propagation.py` must declare `@pytest.mark.timeout(60)`,
    use loopback `127.0.0.1` ephemeral ports with clean teardown, and use bounded waits only (no
    unbounded polling or external network calls).
  - `tests/expected_log_allowlist.yaml` ERROR count drift must remain `+0`; any test deliberately
    triggering an `ERROR` log must isolate it from root-logger capture.
- **NFR-5 — Make-only verification:**
  All repository checks must execute exclusively through `make` targets (`make check`,
  `make typecheck`, `make check-baseline-metrics`, `make lint`, `make verify-ai-tasks`).

### Verified Live Event and `McpActivityEntry` Inventory

Verified against live source files prior to implementation:

#### Log Events Across Owned Modules (7 In-Scope, 2 Unchanged)

| Module | Live Line | Event | Level | Scope | Requirement |
| --- | ---: | --- | --- | --- | --- |
| `mcp_observability.py` | *(new)* | `mcp_tool_call_started` | DEBUG | **In-scope (new)** | Emit per inbound tool call with safe scalar metadata and `execution_id=%s` |
| `mcp_server_impl.py` | `:222` | `mcp_response_masking_applied` | DEBUG | **In-scope** | Append `execution_id=%s` (`execution_id_or_dash()`) |
| `mcp_server_impl.py` | `:285` | `mcp_param_default_applied` | INFO | **In-scope** | Append `execution_id=%s` (`execution_id_or_dash()`) |
| `mcp_server_impl.py` | `:297` | `mcp_execution_variables_merged` | DEBUG | **In-scope** | Append `execution_id=%s` (`execution_id_or_dash()`) |
| `mcp_server_impl.py` | `:318` | `MCPServerImpl: creating RequestService for MCP call` | DEBUG | **In-scope** | Append `execution_id=%s` (preserve legacy prefix for `PYPOST-1659`) |
| `mcp_observability.py` | `:93` | `mcp_argument_validation_failed` | WARNING | **In-scope** | Append `execution_id=%s` (`execution_id_or_dash()`) |
| `mcp_activity_log.py` | `:164` | `mcp_activity_recorded` | INFO | **In-scope** | Append `execution_id=%s` (`execution_id_or_dash(entry.execution_id)`) |
| `mcp_server_impl.py` | `:127` | `MCPServerImpl: using injected TemplateService id=%d` | DEBUG | Unchanged | Server init time (not an inbound tool call) |
| `mcp_activity_log.py` | `:191` | `mcp_activity_cleared` | INFO | Unchanged | UI/operator ring-buffer clear (not an inbound tool call) |

#### `McpActivityEntry` Surface (`pypost/core/mcp_activity_log.py`)

| Member | Live Line | Required Change | Backward-Compatibility Requirement |
| --- | ---: | --- | --- |
| `McpActivityEntry` dataclass | `:21-34` | Add optional `execution_id: str \| None = None` | Default `None` keeps direct constructors (`MCPProxyServerImpl`, `new_list_tools`, tests) valid |
| `to_dict()` | `:45-58` | Include `"execution_id": self.execution_id` | JSON-safe (`str \| None`); compatible with `encode_activity_entry` and characterization tests |
| `from_dict()` | `:61-110` | Parse optional `"execution_id"` (strip non-blank `str`, else `None`) | Legacy dicts omitting `"execution_id"` deserialize cleanly with `execution_id=None` |
| `new_call_tool()` | `:123-142` | Accept optional `execution_id: str \| None = None`; default from active context | Callers omitting `execution_id` (including `websocket_mcp_tools.py`) automatically inherit active context |

### Constraints and Repository Baselines

| Constraint / Baseline | Live Value | Allowed Delta |
| --- | --- | --- |
| `pypost/core/mcp_server_impl.py` LOC (`FILE_CAPS`) | `403` / cap `407` (4 lines headroom) | Must stay `<= 407` (`+0` cap raise) |
| `pypost/core/mcp_observability.py` LOC | `115` (uncapped) | Uncapped |
| `pypost/core/mcp_activity_log.py` LOC | `191` (uncapped) | Uncapped |
| `function-complexity-caps.toml` entries | `115` total (`0` in owned MCP modules) | `+0` cap raises |
| `mypy-baseline.json` error count | `175` total (`0` in owned MCP modules) | `+0` new errors |
| `tests/expected_log_allowlist.yaml` | `baseline_error_count: 255`, `error_margin: 5` | `+0` root-logger ERROR drift |

**Existing MCP test suites verified to remain unchanged:** `tests/test_mcp_server_impl.py`,
`tests/test_mcp_activity_log.py`, `tests/test_mcp_validation_observability.py`,
`tests/test_mcp_environment_override_policy.py`, `tests/test_mcp_hidden_response_fields_masking.py`,
`tests/test_mcp_process_isolation_repro.py`, `tests/test_mcp_worker_main_characterization.py`, and
`tests/test_mcp_worker_execution_id_propagation.py`.

### Main Business Entities and Interactions

- **Inbound MCP Tool Call:** an agent-initiated request to execute an exposed MCP tool (HTTP or
  WebSocket), which acts as one of PyPost's four operation starts and owns a unique 16-hex
  `execution_id` for its full lifecycle.
- **Execution Identifier (`execution_id`):** an opaque, non-secret 16-character lowercase
  hexadecimal correlation token bound for the lifetime of an operation and propagated across
  in-process execution layers and IPC boundaries.
- **MCP Tool Dispatcher (`MCPServerImpl` & `mcp_observability`):** validates arguments, merges
  environment and parameter defaults, dispatches outbound request execution, sanitizes/masks
  responses, and records observability events tagged with the call's `execution_id`.
- **Outbound HTTP Execution Chain (`RequestService` & `HTTPClient`):** executes the underlying HTTP
  request on behalf of the MCP tool call and automatically inherits the call's active
  `execution_id` on its in-scope logs.
- **MCP Activity Entry & Log (`McpActivityEntry` & `McpActivityLog`):** records tool-call outcomes
  (including `execution_id`) in a thread-safe ring buffer, emits `mcp_activity_recorded`, and — in
  process mode — serializes entries across `ACTIVITY_RECORDED` IPC so parent and child activity
  logs correlate under the same `execution_id`.
- **Process-Mode Worker Lifecycle (`McpProcessSupervisor` & headless worker):** owns its own
  distinct worker-start `execution_id` (`start_eid`), separate from each inbound tool call's
  `execution_id` (`call_eid`), while relaying `ACTIVITY_RECORDED` entries with `call_eid` back to
  the parent process.

### Assumptions and Dependencies

- `PYPOST-1742` (`pypost/core/execution_context.py`), `PYPOST-1743` (`RequestService` /
  `HTTPClient` context reads), `PYPOST-1744` (`mcp_worker_ipc` / `mcp_process_supervisor` /
  `mcp_worker_process` `ACTIVITY_RECORDED` forwarding and parent context binding), and
  `PYPOST-1745` (Git library documentation in `doc/dev/logging.md`) are already merged on HEAD.
- `PYPOST-1660` (`TD-3`) is outside Sprint 2134 and is not a prerequisite for `PYPOST-1746`.
- Local loopback networking (`127.0.0.1` ephemeral ports) and `multiprocessing` `"spawn"` workers
  are available in the test environment (already exercised by
  `tests/test_mcp_process_isolation_repro.py`).

## Q&A

**Q: Why is `PYPOST-1746` needed from a business perspective when `RequestService`, `HTTPClient`,
and process-mode MCP IPC already support `execution_id`?**
A: Without an operation start at `MCPServerImpl.call_tool`, every MCP-triggered HTTP call still
logs `execution_id=-` in `RequestService` and `HTTPClient`, and MCP activity records cannot be
linked to the underlying HTTP execution or separated across concurrent calls. `PYPOST-1746` closes
the final uninstrumented operation start in Epic `PYPOST-1663`, proves cross-process correlation
end-to-end (Epic AC-6), and completes the canonical logging contract in `doc/dev/logging.md`
(Epic AC-5).

**Q: Why does `PYPOST-1746` include `mcp_argument_validation_failed` while excluding downstream
`RequestService` / `HTTPClient` failure events?**
A: The `TD-12` (`PYPOST-1669`) boundary applies strictly to HTTP-chain and Git-chain failure,
timeout, and cancellation events. MCP modules are outside that partition, so enriching
`mcp_argument_validation_failed` belongs to `PYPOST-1746`, whereas downstream HTTP failure events
remain untouched for `PYPOST-1669`.

**Q: Why must `mcp_tool_call_started` be emitted through `mcp_observability.py` instead of
expanding `mcp_server_impl.py`?**
A: `pypost/core/mcp_server_impl.py` currently stands at 403 LOC against a hard `FILE_CAPS` ceiling
of 407 LOC (4 lines of headroom, zero cap raises allowed). Placing call-start logging in uncapped
`pypost/core/mcp_observability.py` alongside the existing MCP observability helpers keeps
`mcp_server_impl.py` cleanly within its cap while maintaining cohesive observability ownership.

**Q: How can `PYPOST-1746` verify process-mode correlation (Epic AC-6) without depending on
`PYPOST-1660`?**
A: Process-mode worker logs in `worker_main` default to `WARNING` only when the root logger has no
handlers configured. A test-only wrapper around unmodified `worker_main` can attach a file handler
at `DEBUG` before calling `worker_main`, allowing real `spawn` subprocess verification across all
four components with zero production logging hacks and zero dependency on `PYPOST-1660`.

**Q: Does adding `execution_id` to `McpActivityEntry` affect `MCPProxyServerImpl`, WebSocket MCP
tools, or existing characterization tests?**
A: No. Making `execution_id: str | None = None` optional on `McpActivityEntry` and `from_dict()`
keeps `MCPProxyServerImpl`, `new_list_tools`, UI dialogs, and all existing tests backward-compatible,
while `new_call_tool()` automatically captures the active `execution_id` for both HTTP and
WebSocket MCP tool calls.
