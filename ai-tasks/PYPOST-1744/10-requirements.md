# PYPOST-1744: Propagate `execution_id` and `instance_id` across MCP IPC envelope, supervisor, and worker

## Goals

Epic [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) ("Create an execution
identifier at each operation start and propagate it across signals, IPC and services", Epic, High)
addresses follow-up debt `TD-6` from the observability and logging audit
[PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) (finding `F-P1-007`, P1 — High).
Audit § 8.4 rated the **MCP worker (process mode)** operational chain as the sole **Unlinked**
chain in PyPost because:

- the IPC pipe envelope (`pypost/core/mcp_worker_ipc.py`) carries no correlation field;
- `START` messages do not convey `instance_id` or `execution_id` to the child process;
- child worker failure logs (`mcp_worker_start_failed` and `mcp_worker_update_tools_failed`) omit
  both `instance_id` and `execution_id`; and
- child-to-parent activity forwarding (`ACTIVITY_RECORDED`) carries no execution identifier back to
  the supervisor's activity callback context.

As a result, when a process-mode MCP worker fails to start, crashes, restarts, rejects a tool
update, or forwards an activity entry across the process boundary, operators and developers cannot
link parent supervisor logs to child worker logs or determine which MCP server instance and
lifecycle operation produced a failure record.

Following the five-child Sprint 2134 decomposition defined in
[PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673) and the shared Qt-free
`execution_context` foundation delivered in
[PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742) (`EID-1`), this task
([PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744), child `EID-3`, Debt, High, 5 SP)
delivers bidirectional `execution_id` and `instance_id` propagation across the process-mode MCP
boundary:

1. Preserve IPC protocol version `MSG_V = 1` while adding an optional, additive `execution_id`
   field on IPC envelopes (omitted when absent) and a clean extractor for incoming envelopes.
2. Mint a canonical 16-character lowercase hex `execution_id` at each MCP worker lifecycle start
   (initial spawn and automatic restart), retain it on the supervisor's worker record, transmit
   `instance_id` and `execution_id` across control and heartbeat IPC envelopes, correlate
   supervisor lifecycle and monitor logs with that identifier, and bind incoming `execution_id`
   around parent activity callbacks on `ACTIVITY_RECORDED`.
3. Retain `instance_id` and `execution_id` in the headless worker session, bind incoming execution
   context during IPC handling and server startup, emit both `instance_id=<id>` and
   `execution_id=<eid>` on `mcp_worker_start_failed` and `mcp_worker_update_tools_failed` (Epic
   AC-3) as well as worker template-service and variable-update logs, and forward the active
   `execution_id` on outgoing `ACTIVITY_RECORDED` envelopes.
4. Preserve zero raises across all 43 registered complexity-capped functions (`26` in supervisor,
   `17` in worker), preserve existing IPC protocol, monitor characterization, lock-discipline,
   isolation, and 5-parameter `uvicorn_hook` contracts, keep `tests/expected_log_allowlist.yaml`
   ERROR count drift at `+0`, and document MCP worker correlation in `doc/dev/logging.md`.

**Business value:** eliminates the final **Unlinked** component in audit § 8.4; enables operators
to trace a process-mode MCP worker start, restart, update, heartbeat, stop, or failure end-to-end
across parent and child processes using a single `execution_id` alongside `instance_id`; satisfies
Epic AC-1 (MCP worker start) and Epic AC-3 (IPC envelope + worker failure logs); and provides the
cross-process `ACTIVITY_RECORDED` propagation bridge required by downstream MCP tool-call
correlation ([PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) / `EID-4`).

**Implementation language:** Python (core MCP IPC, process supervisor, headless worker process,
complexity-cap registry, and pytest suite), plus Markdown (`doc/dev/logging.md`).

## User Stories

- As an **operator or developer investigating a process-mode MCP worker failure**, I want
  `mcp_worker_start_failed` and `mcp_worker_update_tools_failed` in the child worker to log both
  `instance_id` and `execution_id`, matching the parent supervisor's spawn/restart/update logs, so
  that I can immediately attribute child failures to the exact MCP server instance and lifecycle
  operation without guessing across PIDs.
- As an **operator tracing a worker across restarts and runtime updates**, I want each worker
  spawn and each restart attempt to mint a distinct 16-hex `execution_id` that flows across
  supervisor logs, IPC messages (`START`, `STARTED`, `START_FAILED`, `UPDATE_TOOLS`,
  `UPDATE_VARIABLES`, `HEARTBEAT`, `HEARTBEAT_PONG`, `ACK`, `WORKER_ERROR`, `STOP`, `EXITED`),
  and monitor-loop diagnostics, so that lifecycle generations never blur together.
- As an **engineer implementing downstream MCP tool-call propagation (`PYPOST-1746` / `EID-4`)**,
  I want `ACTIVITY_RECORDED` envelopes emitted by the worker to carry the active `execution_id` and
  the supervisor to invoke `on_activity` under that execution context, so that process-mode tool
  calls correlate automatically back to the parent process without further edits to the worker or
  supervisor modules.
- As a **maintainer and reviewer**, I want `MSG_V = 1` compatibility, all 43 complexity-capped
  functions, lock-discipline guarantees, characterization contracts (including both 5-parameter
  `uvicorn_hook` tests and all monitor-loop exact-string assertions), and root-logger ERROR
  allowlist baselines to remain strictly intact with automated regression tests.

## Definition of Done

Acceptance criteria below map 1:1 to Jira `PYPOST-1744` and the `EID-3` portion of parent epic
`PYPOST-1663` (Epic AC-1 worker-start leg, Epic AC-3 IPC envelope + worker failures + zero
`Unlinked`, and Epic AC-5 MCP worker documentation note).

- **AC-1 — `MSG_V = 1` IPC envelope contract preserved with optional `execution_id`:**
  - `MSG_V` remains `1` and `SUPPORTED_MSG_VERSIONS` remains `frozenset({1})`.
  - Envelope construction accepts an optional `execution_id` and omits the `"execution_id"` key
    when `None` (preserving legacy exact-dict payloads and explicit `v=` overrides).
  - An IPC helper extracts a non-empty string `execution_id` cleanly from incoming envelopes (or
    returns `None` when absent, empty, or non-string).
  - `tests/test_mcp_ipc_protocol_version_repro.py` passes **100% unchanged**.
- **AC-2 — End-to-end supervisor ↔ worker lifecycle and activity `execution_id` correlation:**
  - Supervisor initial spawn and restart attempts each mint a fresh 16-character lowercase hex
    `execution_id` (`^[0-9a-f]{16}$`), record it on the worker record, and propagate it alongside
    `instance_id` across `START` → worker initialization → `STARTED` / `START_FAILED`, so
    supervisor logs, worker logs, and IPC envelopes share the exact same `execution_id`.
  - Control and health-check envelopes (`UPDATE_TOOLS`, `UPDATE_VARIABLES`, `HEARTBEAT`, `STOP`,
    and their worker replies `ACK`, `WORKER_ERROR`, `HEARTBEAT_PONG`, `EXITED`) propagate
    `execution_id` cleanly across the pipe while omitting the key when unbound.
  - Monitor-loop logs append `execution_id=<eid>` whenever the worker record has a bound
    `execution_id`, and emit no trailing suffix when `record.execution_id` is `None`.
  - `ACTIVITY_RECORDED` carries the active `execution_id` from the worker process back across IPC
    so the supervisor invokes `on_activity` with that `execution_id` bound in execution context.
- **AC-3 — Mandated worker failure logs carry both `instance_id` and `execution_id` (Epic AC-3):**
  - `mcp_worker_start_failed` (`pypost/core/mcp_worker_process.py:140`) and
    `mcp_worker_update_tools_failed` (`pypost/core/mcp_worker_process.py:298`) both emit
    `instance_id=<id>` and `execution_id=<eid>` (falling back to `"-"` when unbound).
  - Worker `mcp_worker_template_service_initialized` (`:399`) and `mcp_worker_variables_updated`
    (`:315`) also emit `instance_id=<id>` and `execution_id=<eid>` (or `"-"` when unbound).
  - Automated tests force both `mcp_worker_start_failed` and `mcp_worker_update_tools_failed` and
    assert both `instance_id=<id>` and `execution_id=<eid>` while isolating forced ERROR logs so
    `tests/expected_log_allowlist.yaml` ERROR count drift remains `+0`.
- **AC-4 — Characterization, complexity, lock-discipline, and isolation suites remain green:**
  - `tests/test_mcp_monitor_loop_characterization.py`,
    `tests/test_mcp_monitor_loop_complexity.py`, `tests/test_mcp_worker_main_complexity.py`,
    `tests/test_mcp_supervisor_lock_discipline.py`, `tests/test_mcp_process_isolation_repro.py`,
    and `tests/test_mcp_ipc_protocol_version_repro.py` all pass **100% unchanged**.
  - `tests/test_mcp_worker_main_characterization.py` passes with **both** strict 5-parameter
    `uvicorn_hook` tests (`test_ch11_stop_after_start_with_server` at `:701` and
    `test_ch20_one_lock_shared_by_loop_uvicorn_and_activity_log` at `:1074`), all `conn.sent`
    assertions, `LOCAL_KWARGS`, and `initial_stop_flag` assertions **100% unchanged**, updating
    only the 3 worker log events / 8 constant & assertion lines (`:43`, `:420`, `:494`, `:549`,
    `:550`, `:633`, `:639`, `:657`).
  - `make check-complexity` reports **0 violations** with **zero cap raises** to any existing
    entry in `function-complexity-caps.toml` (`26` supervisor + `17` worker functions), and any
    tiny new helpers registered at `cc <= 3, nd <= 2`.
- **AC-5 — Dedicated correlation test suite and developer documentation:**
  - New `tests/test_mcp_worker_execution_id_propagation.py` (every test with
    `@pytest.mark.timeout(30)` and bounded waits) covers `MSG_V = 1` optional `execution_id`
    round-trip, spawn/restart → `START` → `STARTED` correlation across supervisor/worker/IPC,
    forced `mcp_worker_start_failed` and `mcp_worker_update_tools_failed` logging `instance_id`
    and `execution_id`, and `ACTIVITY_RECORDED` propagation into supervisor `on_activity`.
  - `doc/dev/logging.md` documents the MCP worker/supervisor correlation contract, IPC envelope
    field, and updated MCP worker lifecycle catalog rows.
- **AC-6 — Quality gates (Make-only):**
  - `make check` (`make lint`, `make check-complexity`, `make test`, `make verify-ai-tasks`),
    `make typecheck`, and `make check-baseline-metrics` all exit `0`.
  - Zero raises to `function-complexity-caps.toml`, `FILE_CAPS` (`scripts/audit_baseline_metrics.py`),
    `mypy-baseline.json` (175), or `tests/expected_log_allowlist.yaml` (255 / margin 5).

## Task Description

### Problem Statement

In the live codebase (with `PYPOST-1742`'s Qt-free `pypost/core/execution_context.py` and
`PYPOST-1743`'s GUI HTTP chain already merged), the process-mode MCP stack still lacks cross-process
correlation across its three core modules:

- `pypost/core/mcp_worker_ipc.py` (133 LOC, uncapped, 0 capped functions): `make_message` (`:79-81`)
  creates `{"v": MSG_V, "type": msg_type, **payload}` with no first-class `execution_id` handling
  or extraction helper.
- `pypost/core/mcp_process_supervisor.py` (1,518 LOC, uncapped in `FILE_CAPS`, **26** capped
  functions in `function-complexity-caps.toml`): `_WorkerRecord` (`:86-110`) has no `execution_id`
  field; `spawn_worker` (`:324-416`) and `_attempt_restart` / `_spawn_restart_process`
  (`:1286-1454`) do not mint an `execution_id` or send `instance_id` / `execution_id` in `START`;
  control/health IPC sends (`UPDATE_TOOLS` `:435`, `UPDATE_VARIABLES` `:474`, `STOP` `:569`,
  `HEARTBEAT` `:1235`) carry no `execution_id`; `_apply_ipc_message` (`:743-861`) does not bind
  `ACTIVITY_RECORDED`'s `execution_id` around `on_activity` (`:788`) or log `execution_id` on
  `STARTED` / `START_FAILED` / `ACK` / `WORKER_ERROR` / `HEARTBEAT_PONG`; and the 26 capped
  monitor-loop functions log no `execution_id`.
- `pypost/core/mcp_worker_process.py` (430 LOC, uncapped in `FILE_CAPS`, **17** capped functions in
  `function-complexity-caps.toml`): `_WorkerSession` (`:169-362`) does not record `instance_id` or
  `execution_id` from `START` or bind execution context when dispatching IPC handlers; `_run_uvicorn`
  (`:70-147`) receives no `instance_id` or `execution_id`, omits them from `STARTED` /
  `START_FAILED` and `mcp_worker_start_failed` (`:140`); `_handle_update_tools` (`:287-308`) logs
  `mcp_worker_update_tools_failed error=%s` (`:298`) without `instance_id` or `execution_id`;
  `_handle_update_variables` (`:315`) and `_build_impl` (`:399`) omit `instance_id` and
  `execution_id`; and `worker_activity_log`'s `on_append` callback (`:392-397`) sends
  `ACTIVITY_RECORDED` without `execution_id`.

Because `multiprocessing` `"spawn"` child processes and `threading.Thread` server threads do not
inherit Python `contextvars` from the parent process or spawning thread, `execution_id` and
`instance_id` must cross the IPC pipe and thread boundary explicitly and be bound at the receiving
entry points.

### Scope (In Scope)

- `pypost/core/mcp_worker_ipc.py`
- `pypost/core/mcp_process_supervisor.py`
- `pypost/core/mcp_worker_process.py`
- `function-complexity-caps.toml` (only registering tiny newly extracted helpers at `cc <= 3,
  nd <= 2`; **zero** cap raises to existing entries)
- `doc/dev/logging.md` (MCP worker correlation note & lifecycle catalog rows)
- `tests/test_mcp_worker_execution_id_propagation.py` (new test suite)
- `tests/test_mcp_worker_main_characterization.py` (targeted contract updates to only 3 worker log
  events / 8 constant & assertion lines)

### Verified IPC Envelope & Log Event Inventory

#### 1. IPC Protocol & Envelope Contract (`pypost/core/mcp_worker_ipc.py`)

- Protocol constants (must remain unchanged): `MSG_V = 1` (`:9`),
  `SUPPORTED_MSG_VERSIONS = frozenset({MSG_V})` (`:10`).
- Existing `MsgType` values (`:60-76`, 15 types): `START`, `UPDATE_TOOLS`, `UPDATE_VARIABLES`,
  `HEARTBEAT`, `STOP`, `DEBUG_ABORT`, `DEBUG_HANG`, `STARTED`, `START_FAILED`, `HEARTBEAT_PONG`,
  `ACK`, `WORKER_ERROR`, `EXITED`, `VERSION_MISMATCH`, `ACTIVITY_RECORDED`.
- Additive optional `"execution_id"` contract:
  - Included on the envelope when a non-`None` `execution_id` is supplied; omitted when `None` so
    envelopes built without an `execution_id` match legacy dict structure identically.
  - `START` envelopes sent by the supervisor additionally carry `instance_id` and `execution_id`.
  - Outgoing control/health envelopes from the supervisor (`UPDATE_TOOLS`, `UPDATE_VARIABLES`,
    `HEARTBEAT`, `STOP`) and replies/events from the worker (`STARTED`, `START_FAILED`, `ACK`,
    `WORKER_ERROR`, `HEARTBEAT_PONG`, `EXITED`, `ACTIVITY_RECORDED`) carry `execution_id` whenever
    bound and omit it when unbound.

#### 2. Worker Process Log Events (`pypost/core/mcp_worker_process.py`)

All 8 live logger call sites verified in `pypost/core/mcp_worker_process.py`:

| # | Live Line | Level | Function (Cap Status) | Event Name | Requirement |
| ---: | ---: | --- | --- | --- | --- |
| 1 | 140 | `ERROR` (`exception`) | `_run_uvicorn` (uncapped; `CC=4, ND=2`, must stay `<15 / <=3`) | `mcp_worker_start_failed` | **Mandated (Epic AC-3):** emit `instance_id=%s execution_id=%s` (`-` when unbound) |
| 2 | 298 | `ERROR` | `_WorkerSession._handle_update_tools` (capped `cc=5, nd=2`) | `mcp_worker_update_tools_failed` | **Mandated (Epic AC-3):** emit `instance_id=%s execution_id=%s error=%s` (`-` when unbound) |
| 3 | 315 | `DEBUG` | `_WorkerSession._handle_update_variables` (capped `cc=2, nd=1`) | `mcp_worker_variables_updated` | Emit `instance_id=%s execution_id=%s` alongside counts (`-` when unbound) |
| 4 | 399 | `DEBUG` | `_build_impl` (capped `cc=5, nd=1`) | `mcp_worker_template_service_initialized` | Emit `instance_id=%s execution_id=%s` alongside `server_type` (`-` when unbound) |
| 5 | 156 | `ERROR` (`exception`) | `worker_main` (capped `cc=4, nd=2`) | `mcp_worker_fatal` | **Unchanged** (pinned exact message in CH-18 / CH-20 at `:954, :956, :973, :994, :1067`) |
| 6 | 243 | `WARNING` | `_WorkerSession._reject_version` (capped `cc=2, nd=1`) | `mcp_worker_ipc_version_rejected` | **Unchanged** (pinned exact message in CH-12 at `:745, :768, :770`) |
| 7 | 346 | `WARNING` | `_WorkerSession._handle_debug_abort` (capped `cc=2, nd=1`) | `mcp_worker_debug_opcode_rejected` | **Unchanged** (pinned exact message in CH-14 / CH-22 at `:825, :885`) |
| 8 | 356 | `WARNING` | `_WorkerSession._handle_debug_hang` (capped `cc=2, nd=1`) | `mcp_worker_debug_opcode_rejected` | **Unchanged** (pinned exact message in CH-14 / CH-22 at `:825, :904`) |

#### 3. Supervisor Log Events (`pypost/core/mcp_process_supervisor.py`)

Verified live logger call sites across uncapped lifecycle/IPC methods and the 26 capped monitor
functions:

- **Uncapped lifecycle, IPC, and restart log sites (correlate with `execution_id`):**
  - Worker spawn & restart starts: `mcp_worker_spawned` (`:380` in `spawn_worker`, `:1438` in
    `_spawn_restart_process`), `mcp_worker_restarted` (`:1384` in `_attempt_restart`).
  - Runtime updates & stop: `mcp_worker_update_tools_sent` (`:437`),
    `mcp_worker_update_tools_send_failed` (`:444`), `mcp_worker_update_variables_send_failed`
    (`:482`), `mcp_worker_stop_requested` (`:562`), `mcp_worker_terminate` (`:577`),
    `mcp_worker_kill` (`:590`), `mcp_worker_stop_finished` (`:603`).
  - Incoming IPC demux (`_apply_ipc_message`): `mcp_worker_started` (`:803`),
    `mcp_worker_start_failed` (`:814`), `mcp_worker_ipc_ack` (`:821`), `mcp_worker_ipc_error`
    (`:828`), `mcp_worker_heartbeat_pong` (`:849`), `mcp_worker_heartbeat_pong_mismatch` (`:856`),
    plus `mcp_worker_activity_decode_failed` (`:781`) and `mcp_worker_activity_callback_failed`
    (`:790`).
  - Restart failure & cancellation paths: `mcp_worker_restart_cancelled` (`:551`, `:634`),
    `mcp_worker_restart_admission_rejected` (`:1297`), `mcp_worker_restart_start_send_failed`
    (`:1337`), `mcp_worker_restart_process_start_failed` (`:1431`),
    `mcp_worker_restart_scheduled` (`:1474`), `mcp_worker_restart_exhausted` (`:1488`).
  - Pre-mint / generic infrastructure events left without a worker `execution_id`:
    `mcp_worker_spawn_admission_rejected` (`:283`, `:307`, pre-mint admission gate before record
    exists), `mcp_supervisor_shutdown_error` (`:646`), `mcp_ipc_reader_error` (`:737`),
    `mcp_supervisor_ipc_version_rejected` (`:749`, rejected before envelope trust; pinned by
    `test_mcp_ipc_protocol_version_repro.py`), and callback-error logs without a record reference
    (`:1311`, `:1396`, `:1508`, `:1516`).
- **Capped monitor-loop functions (26 entries in `function-complexity-caps.toml`):**
  - Immediate monitor log sites (`mcp_worker_restart_counter_reset` `:906`,
    `mcp_worker_unexpected_exit` `:945` and `:1017`, `mcp_worker_restart_scheduled` `:972`,
    `mcp_worker_restart_exhausted` `:1007`, `mcp_worker_memory_warning` `:1083`,
    `mcp_worker_memory_exceeded` `:1112`, `mcp_worker_heartbeat_timeout` `:1155`) and deferred
    `exit_slot.log` templates (`mcp_worker_restart_scheduled` `:1172`,
    `mcp_worker_restart_exhausted` `:1212`) must emit `execution_id=<eid>` when `record.execution_id`
    is set and emit **no** extra suffix when `record.execution_id` is `None` (so all 30+ exact
    log-line assertions in `tests/test_mcp_monitor_loop_characterization.py` pass unchanged), while
    adding `+0 CC` and `+0 ND` to every capped function.
  - `_send_heartbeat_probe` (`:1225-1237`, capped `cc=2, nd=1`) must attach `record.execution_id`
    to `HEARTBEAT` when present and omit `"execution_id"` when `None` (so
    `test_mcp_monitor_loop_characterization.py:1049` passes unchanged).
  - The 6 `PYPOST-1647` kill primitives (`_escalate_kill`, `_CondemnedProcesses.__init__`,
    `__enter__`, `add`, `__exit__`, `_reap_condemned`) and their exact caps pinned by
    `test_mcp_monitor_loop_complexity.py` remain untouched.

#### 4. Characterization Test Contract Inventory (`tests/test_mcp_worker_main_characterization.py`)

Verified exact lines in `tests/test_mcp_worker_main_characterization.py`:

- **Targeted updates allowed — exactly 3 worker log events / 8 constant & assertion lines:**
  1. `mcp_worker_template_service_initialized`: `TS_LOG` (`:43`, used via `_start_events` `:377` by
     `:394`, `:479`, `:504`), plus `:420` (CH-1) and `:494` (CH-3) — **3 lines**.
  2. `mcp_worker_variables_updated`: `:549` and `:550` (CH-5) — **2 lines**.
  3. `mcp_worker_update_tools_failed`: `:633`, `:639` (CH-8), and `:657` (CH-9) — **3 lines**.
- **Must remain 100% unchanged:**
  - Both strict 5-parameter `uvicorn_hook` tests: `test_ch11_stop_after_start_with_server` (`:701`)
    and `test_ch20_one_lock_shared_by_loop_uvicorn_and_activity_log` (`:1074`).
  - All `conn.sent` assertions (`:417`, `:548`, `:586`, `:600`, `:618`, `:632`, `:655`, `:665`,
    `:680`, `:694`, `:720`, `:738`, `:761`, `:798`, `:823`, `:884`, `:934`, `:952`, `:972`,
    `:1020`, `:1050`, `:1065`, `:1092`).
  - `set(impl.kwargs) == LOCAL_KWARGS` (`:398`), `thread.initial_stop_flag` (`:414`), and exact log
    assertions for `mcp_worker_ipc_version_rejected`, `mcp_worker_debug_opcode_rejected`, and
    `mcp_worker_fatal`.

### Out of Scope & Boundaries

- **`TD-12` (`PYPOST-1669`) partition:** MCP worker and supervisor files are **outside** the
  HTTP/Git `TD-12` partition; `mcp_worker_start_failed` (`:140`) and
  `mcp_worker_update_tools_failed` (`:298`) are explicitly mandated by Epic AC-3. No HTTP-chain or
  Git-chain files are modified here.
- **No protocol version bump:** do not bump `MSG_V` from `1` or alter `SUPPORTED_MSG_VERSIONS`.
- **No edits to `EID-4` (`PYPOST-1746`) files:** do not touch `pypost/core/mcp_server_impl.py`,
  `pypost/core/mcp_activity_log.py`, or `pypost/core/mcp_observability.py` (owned by `PYPOST-1746`).
- **No edits to `EID-5` (`PYPOST-1745`) files:** do not touch Git/library modules.
- **No `PySide6` / Qt imports:** `mcp_worker_ipc.py` and `mcp_worker_process.py` must remain
  strictly Qt-free to keep spawned worker RSS minimal.
- **No distributed tracing or OTel spans:** OpenTelemetry traces/spans, W3C `traceparent`, and
  external exporters remain explicitly out of scope.
- **Adjacent MCP observability debt:** shared worker logging setup / `START` log level
  (`PYPOST-1660` / `TD-3`), worker metrics IPC forwarding (`PYPOST-1661` / `TD-4`), and bounded-reason
  failure counters (`PYPOST-1662` / `TD-5`) are separate tickets and remain out of scope.

### Functional Requirements

- **FR-1 — Additive `MSG_V = 1` IPC envelope support:** IPC envelope creation supports an optional
  `execution_id` parameter while keeping `MSG_V = 1` and `SUPPORTED_MSG_VERSIONS = frozenset({1})`.
  When `execution_id` is `None`, the `"execution_id"` key is omitted from the resulting envelope.
  An extraction helper returns the non-empty string `execution_id` from an incoming envelope or
  `None` if absent, blank, or non-string.
- **FR-2 — Worker lifecycle minting & storage in supervisor:** the supervisor records the active
  `execution_id` (defaulting to `None` for legacy/direct record construction) on each worker record.
  Initial worker spawn and every restart attempt mint a fresh 16-character lowercase hex
  `execution_id` via `pypost.core.execution_context`, store it on the worker record, log it on
  spawn/restart events, and transmit both `instance_id` and `execution_id` in the `START` envelope.
- **FR-3 — Supervisor control, health-check, and demux propagation:**
  - Runtime update operations (`update_tools`, `update_variables`) resolve an active execution
    context or mint a fresh `execution_id`, transmit it on `UPDATE_TOOLS` / `UPDATE_VARIABLES`, and
    include it in their logs.
  - Worker stop (`stop_worker`) attaches the worker record's `execution_id` to `STOP` and logs it
    on stop lifecycle events.
  - Heartbeat probes attach the worker record's `execution_id` to `HEARTBEAT` (omitting the field
    when `None`).
  - Supervisor IPC ingress correlates `STARTED`, `START_FAILED`, `ACK`, `WORKER_ERROR`, and
    `HEARTBEAT_PONG` logs with the envelope's `execution_id` (falling back to the worker record's
    `execution_id` or `"-"`).
- **FR-4 — Bidirectional activity context propagation:** when the worker emits `ACTIVITY_RECORDED`,
  it attaches the active `execution_id` (omitted when unbound). When the supervisor receives
  `ACTIVITY_RECORDED`, it resolves the envelope's `execution_id` (falling back to the worker
  record's `execution_id` when the envelope omits one) and invokes `on_activity` under optional
  execution context so downstream parent-side activity logging inherits that `execution_id` while
  leaving execution context unbound when neither is present.
- **FR-5 — Supervisor monitor-loop correlation:** monitor-loop transitions and diagnostics append
  `execution_id=<eid>` whenever `record.execution_id` is populated and omit the suffix when
  `record.execution_id` is `None`, preserving legacy monitor characterization behavior with zero
  branching increases in capped functions.
- **FR-6 — Worker session identity & context binding:** upon `START`, the worker session records
  both `instance_id` and `execution_id` from the envelope. Incoming IPC handlers execute under
  optional execution context resolved from the incoming message's `execution_id` or the session's
  stored `execution_id`, leaving execution context unbound when neither is present so replies omit
  `"execution_id"` in legacy/unbound scenarios.
- **FR-7 — Worker server-thread propagation & backward-compatible thread invocation:** the worker
  passes `instance_id` and `execution_id` to the uvicorn server thread when either is present,
  while preserving the legacy 5-argument invocation shape when both are `None` so strict
  5-parameter test hooks remain compatible. The server thread runs startup and serving under
  optional execution context and attaches `execution_id` to `STARTED` and `START_FAILED` envelopes.
- **FR-8 — Mandated worker failure & lifecycle logging (Epic AC-3):**
  - `mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed` (`:298`) always emit
    `instance_id=<id>` and `execution_id=<eid>` (using `"-"` for any unbound value).
  - `mcp_worker_template_service_initialized` (`:399`) and `mcp_worker_variables_updated` (`:315`)
    emit `instance_id=<id>` and `execution_id=<eid>` (using `"-"` for any unbound value).
  - Outgoing worker replies (`ACK`, `WORKER_ERROR`, `HEARTBEAT_PONG`, `EXITED`) include the active
    `execution_id` when bound and omit `"execution_id"` when unbound.
- **FR-9 — Developer documentation:** `doc/dev/logging.md` documents process-mode MCP worker and
  supervisor `execution_id` / `instance_id` propagation, marks the MCP worker start chain as
  implemented, and updates catalog notes for the correlated MCP worker/supervisor events.

### Non-Functional Requirements

- **NFR-1 — Protocol and characterization backward compatibility:** zero breaking changes to
  `MSG_V = 1`, `SUPPORTED_MSG_VERSIONS`, `validate_message_version`, legacy unbound `make_message`
  dicts, `test_mcp_ipc_protocol_version_repro.py`, `test_mcp_monitor_loop_characterization.py`,
  `test_mcp_supervisor_lock_discipline.py`, `test_mcp_process_isolation_repro.py`, or the
  non-log assertions and 5-parameter `uvicorn_hook` contracts of
  `test_mcp_worker_main_characterization.py`.
- **NFR-2 — Strict complexity-cap preservation (zero cap raises):**
  - Every existing entry in `function-complexity-caps.toml` (`26` in `mcp_process_supervisor.py`
    and `17` in `mcp_worker_process.py`) retains its current `(cc, nd)` cap with zero raises.
  - Because `tests/test_mcp_worker_main_complexity.py` and
    `tests/test_mcp_monitor_loop_complexity.py` enforce that every non-baseline function in those
    two modules is registered in `function-complexity-caps.toml` within epic caps (`CC < 15`,
    `ND <= 3`) and that the 6 `PYPOST-1647` kill primitives keep their exact frozen caps, any tiny
    newly introduced helper in those modules must be registered at `cc <= 3, nd <= 2`.
  - `_run_uvicorn` and all other functions in `mcp_worker_process.py` must remain strictly within
    `CC < 15, ND <= 3`.
- **NFR-3 — Headless Qt-free child process:** `pypost/core/mcp_worker_ipc.py` and
  `pypost/core/mcp_worker_process.py` must never import `PySide6` or Qt modules.
- **NFR-4 — Privacy and log safety:** `execution_id` is an opaque random 16-hex token and
  `instance_id` is an opaque server identifier; neither contains variable values, secrets, tokens,
  or headers. Secret-safety assertions (e.g., no `SECRET` values in worker logs) must remain green.
- **NFR-5 — Zero baseline drift on metrics, typing, and ERROR allowlist:**
  - Zero raises to `FILE_CAPS` (`scripts/audit_baseline_metrics.py`) or `mypy-baseline.json`
    (baseline: 175).
  - Zero drift (`+0` ERROR lines) in `tests/expected_log_allowlist.yaml` (baseline: 255, margin: 5);
    new tests that intentionally trigger `ERROR` logs (`mcp_worker_start_failed`,
    `mcp_worker_update_tools_failed`, etc.) must isolate logger propagation during the assertion so
    those records never leak onto the root `--log-file` sink.
- **NFR-6 — Deterministic, bounded tests:** every test in
  `tests/test_mcp_worker_execution_id_propagation.py` declares `@pytest.mark.timeout(30)`, uses
  bounded waits (`do-testing`), and tears down threads/processes/pipes cleanly.
- **NFR-7 — Make-only verification & no tracing creep:** all checks run exclusively via `make`
  targets (`AGENTS.md`); zero OpenTelemetry spans or distributed-tracing dependencies are added.

### Constraints and Assumptions

#### Live Baseline Metrics & Gates

| File / Gate | Live Value | Cap / Baseline | Headroom / Notes |
| --- | --- | --- | --- |
| `pypost/core/mcp_worker_ipc.py` | 133 LOC | Uncapped (`FILE_CAPS`) | 0 functions in `function-complexity-caps.toml` |
| `pypost/core/mcp_process_supervisor.py` | 1,518 LOC | Uncapped (`FILE_CAPS`) | **26** functions pinned in `function-complexity-caps.toml` (6 frozen kill primitives) |
| `pypost/core/mcp_worker_process.py` | 430 LOC | Uncapped (`FILE_CAPS`) | **17** functions pinned in `function-complexity-caps.toml` (all module functions `<15 / <=3`) |
| `pypost/core/execution_context.py` | 102 LOC | Landed (`PYPOST-1742`) | Qt-free; provides `new_execution_id`, `get_execution_id`, `execution_id_or_dash`, `execution_id_suffix`, `execution_context`, `ensure_execution_context`, `optional_execution_context` |
| `mypy-baseline.json` | 175 errors | 175 (zero raises) | Checked via `make typecheck` |
| `tests/expected_log_allowlist.yaml` | 255 baseline | Margin 5 (`+0` drift required) | Isolate forced ERROR logs in new tests |

- **Prerequisite fulfilled:** `PYPOST-1742` (`EID-1`) is already merged and provides the canonical
  Qt-free `execution_context` helpers.
- **Downstream readiness:** once `PYPOST-1744` merges, `PYPOST-1746` (`EID-4`) can bind
  `execution_id` in `MCPServerImpl.call_tool` and verify real `spawn` process-mode correlation
  end-to-end across `ACTIVITY_RECORDED` without modifying `mcp_worker_ipc.py`,
  `mcp_process_supervisor.py`, or `mcp_worker_process.py`.
- **Existing covering test suites that must pass:**
  - Unchanged (100%): `tests/test_mcp_ipc_protocol_version_repro.py`,
    `tests/test_mcp_monitor_loop_characterization.py`,
    `tests/test_mcp_monitor_loop_complexity.py`, `tests/test_mcp_worker_main_complexity.py`,
    `tests/test_mcp_supervisor_lock_discipline.py`, `tests/test_mcp_process_isolation_repro.py`.
  - Targeted update (3 events / 8 lines only): `tests/test_mcp_worker_main_characterization.py`.

### Main Business Entities

| Entity | Description |
| --- | --- |
| MCP Worker Lifecycle Operation | One supervised launch or restart cycle of a process-mode MCP server instance, spanning supervisor spawn/restart, IPC handshake (`START` → `STARTED` / `START_FAILED`), runtime updates, health probes, and shutdown. |
| Execution Identifier (`execution_id`) | Opaque, non-secret 16-character lowercase hex correlation token minted per worker spawn/restart (or runtime update / inbound tool call) and propagated across IPC envelopes, threads, and logs. |
| Worker Instance Identity (`instance_id`) | Stable identifier of the configured MCP server instance, propagated into the child worker at `START` so child failure and lifecycle logs identify which server instance emitted them. |
| IPC Control & Activity Envelope | Versioned (`v=1`) dictionary exchanged over the duplex `multiprocessing.Pipe` between supervisor and worker, carrying optional `execution_id` alongside command/reply/activity payloads. |
| Process Supervisor | Parent-process coordinator (`McpProcessSupervisor`) owning child PIDs, worker records, IPC pipes, restart policy, memory/heartbeat watchdog, and parent activity callback dispatch. |
| Headless MCP Worker Process | Qt-free child process (`mcp_worker_process`) hosting the IPC control loop, server implementation, and uvicorn serving thread. |

### User Scenarios (Use Cases)

1. **Worker spawn and successful startup:** the supervisor spawns a process-mode MCP worker for
   `instance_id="srv-1"`; it mints a 16-hex `execution_id`, logs `mcp_worker_spawned` with that
   ID, and sends `START` carrying both `instance_id` and `execution_id`. The worker records both,
   logs `mcp_worker_template_service_initialized` with both, starts uvicorn, and replies `STARTED`
   with the same `execution_id`; the supervisor logs `mcp_worker_started` with the identical
   `execution_id`.
2. **Automatic worker restart:** a running worker crashes unexpectedly; the supervisor monitor
   logs the crash with the prior generation's `execution_id`, schedules a restart, and when the
   restart executes, mints a **new** distinct 16-hex `execution_id` for the replacement child
   process, correlating `mcp_worker_spawned`, `START`, `STARTED`, and `mcp_worker_restarted`.
3. **Worker startup failure (Epic AC-3):** the worker encounters an unexpected startup exception in
   the server thread; it logs `mcp_worker_start_failed` carrying `instance_id=<id>` and
   `execution_id=<eid>`, and replies `START_FAILED` with `execution_id=<eid>`, which the supervisor
   logs on `mcp_worker_start_failed` with the same `execution_id`.
4. **Runtime tool or variable update and update failure (Epic AC-3):** the supervisor sends
   `UPDATE_TOOLS` or `UPDATE_VARIABLES` with an `execution_id`; the worker executes the handler
   under that execution context, logs `mcp_worker_variables_updated` (or on failure,
   `mcp_worker_update_tools_failed` with both `instance_id=<id>` and `execution_id=<eid>`), and
   returns `ACK` or `WORKER_ERROR` carrying that `execution_id`.
5. **Child activity forwarded to parent supervisor:** while an execution context (for example a
   tool call's `execution_id`) is active in the worker, an activity entry is appended and sent over
   IPC as `ACTIVITY_RECORDED` with that `execution_id`; the supervisor binds optional execution
   context with that `execution_id` around `on_activity`, allowing parent-side consumers to read
   the exact same `execution_id`.
6. **Legacy / unbound IPC messages in characterization tests:** a test sends `START`,
   `UPDATE_TOOLS`, `UPDATE_VARIABLES`, `HEARTBEAT`, or `STOP` without `instance_id` or
   `execution_id`, or constructs `_WorkerRecord` directly without `execution_id`; envelopes omit
   `"execution_id"`, server-thread test hooks receive the 5-argument signature, monitor logs emit
   no trailing `execution_id` suffix, and worker logs emit `instance_id=- execution_id=-`.

## Q&A

- **Q: Why does `MSG_V` stay `1` instead of bumping to `2`?**
  **A:** Adding an optional `"execution_id"` key (omitted when `None`) is strictly backward-compatible
  under `MSG_V = 1`, satisfies Epic AC-3 ("with a protocol version bump if required" — not required
  here), keeps `tests/test_mcp_ipc_protocol_version_repro.py` (which explicitly rejects `v=2`)
  100% unchanged, and avoids version-bump collisions with `PYPOST-1660` (`TD-3`) and `PYPOST-1661`
  (`TD-4`).
- **Q: Why are `mcp_worker_start_failed` and `mcp_worker_update_tools_failed` in scope here when
  `TD-12` (`PYPOST-1669`) owns failure events?**
  **A:** The `TD-12` partition applies strictly to the § 8.2 HTTP-chain and Git-chain files. MCP
  worker files are outside that partition, and Epic AC-3 explicitly mandates `instance_id` and
  `execution_id` on `mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed`
  (`:298`) to resolve audit § 8.4's **Unlinked** rating.
- **Q: Why can `function-complexity-caps.toml` not raise any existing cap, and why must tiny new
  helpers be registered?**
  **A:** `function-complexity-caps.toml` enforces a strict downward-only ratchet across all 26
  supervisor and 17 worker capped functions, and both `test_mcp_worker_main_complexity.py` and
  `test_mcp_monitor_loop_complexity.py` assert that every non-baseline function in those modules is
  registered within its cap (`cc <= 3, nd <= 2` for tiny helpers introduced by `PYPOST-1744`).
- **Q: Why must `tests/test_mcp_worker_main_characterization.py` keep both 5-parameter
  `uvicorn_hook` tests unchanged while updating 3 worker log events (8 lines)?**
  **A:** Updating the 3 log events (`mcp_worker_template_service_initialized`,
  `mcp_worker_variables_updated`, `mcp_worker_update_tools_failed`) reflects the intentional new
  `instance_id=` and `execution_id=` fields on those worker logs (defaulting to `"-"` when
  unbound). Preserving the 5-argument server-thread invocation when both `instance_id` and
  `execution_id` are `None` preserves existing test contracts without changing unrelated harness
  signatures.
- **Q: How do new tests verify forced ERROR logs without breaking `expected_log_allowlist.yaml`?**
  **A:** Neither `mcp_worker_start_failed` nor `mcp_worker_update_tools_failed` on
  `pypost.core.mcp_worker_process` is listed in `tests/expected_log_allowlist.yaml`. New tests that
  force those ERROR logs must capture them via an isolated handler (temporarily disabling
  propagation to the root logger and restoring it in `finally`) so root-logger ERROR drift stays at
  `+0`.
- **Q: Are distributed tracing or OpenTelemetry spans in scope?**
  **A:** No. Tracing, spans, W3C `traceparent`, and external exporters are explicitly out of scope.

## Sources

- Jira `PYPOST-1744` (Debt, High, 5 SP, parent `PYPOST-1663`, Sprint 2134).
- `ai-tasks/PYPOST-1663/decomposition-notes.md` (`EID-3` / `PYPOST-1744` specification, guardrails,
  and Epic AC mapping).
- `ai-tasks/PYPOST-1673/20-architecture.md` (§ 1, § 3 complexity strategy, § 4 IPC envelope, § 6
  `EID-3`).
- Live codebase verified: `pypost/core/execution_context.py`, `pypost/core/mcp_worker_ipc.py`,
  `pypost/core/mcp_process_supervisor.py`, `pypost/core/mcp_worker_process.py`,
  `function-complexity-caps.toml`, `scripts/audit_baseline_metrics.py`, `mypy-baseline.json`,
  `tests/expected_log_allowlist.yaml`, `tests/test_mcp_ipc_protocol_version_repro.py`,
  `tests/test_mcp_worker_main_characterization.py`, `tests/test_mcp_worker_main_complexity.py`,
  `tests/test_mcp_monitor_loop_characterization.py`, `tests/test_mcp_monitor_loop_complexity.py`,
  `tests/test_mcp_supervisor_lock_discipline.py`, and `doc/dev/logging.md`.
