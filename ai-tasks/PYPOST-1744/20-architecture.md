# PYPOST-1744: Propagate `execution_id` and `instance_id` across MCP IPC envelope, supervisor, and worker

## Research

### Inputs & Prior Decisions

- Approved requirements: `ai-tasks/PYPOST-1744/10-requirements.md` (`AC-1`–`AC-6`, `FR-1`–`FR-9`,
  `NFR-1`–`NFR-7`, live baseline metrics, and verified log/test inventories).
- Parent epic decomposition & architecture: `ai-tasks/PYPOST-1663/decomposition-notes.md` (`EID-3`
  / `PYPOST-1744` specification and guardrails) and `ai-tasks/PYPOST-1673/20-architecture.md` (§ 1
  execution-context contract, § 3 complexity-cap preservation, § 4 IPC envelope, § 6 `EID-3`).
- Shared foundation landed in `PYPOST-1742`: `pypost/core/execution_context.py` (102 LOC, stdlib-only
  and Qt-free; exports `EXECUTION_ID_FIELD`, `new_execution_id`, `get_execution_id`,
  `execution_id_or_dash`, `execution_id_suffix`, `execution_context`, `ensure_execution_context`,
  and `optional_execution_context`).
- Language and documentation standards applied: `lsr-python` (PEP 8, 100-char line limit per
  `.flake8`, PEP 484 annotations, `contextlib`, pytest timeouts) and `lsr-markdown`.

### Python `contextvars` Across Processes, Threads, and Asyncio Loops

Verification against Python standard library `contextvars` and `asyncio` semantics
([Python `contextvars` docs](https://docs.python.org/3/library/contextvars.html),
[Python `asyncio` tasks docs](https://docs.python.org/3/library/asyncio-task.html)):

1. **Process boundary (`multiprocessing` `"spawn"` + `Pipe`):** child processes share neither memory
   nor `contextvars`. Both `execution_id` and `instance_id` must cross the duplex pipe explicitly
   inside the versioned IPC envelope (`pypost/core/mcp_worker_ipc.py`).
2. **Thread boundary (`threading.Thread`):** raw OS threads created with `threading.Thread(target=...)`
   start with an empty `contextvars.Context` and never inherit the spawning thread's active
   `ContextVar`. Passing `instance_id` and `execution_id` explicitly into `_run_uvicorn` and binding
   `optional_execution_context(execution_id)` at thread entry bridges the worker IPC loop → uvicorn
   serving thread boundary cleanly.
3. **Asyncio event loop inside `_run_uvicorn`:** tasks created on `loop` inherit a snapshot of the
   active `ContextVar` when `loop.run_until_complete(server_instance.serve())` executes inside
   `with optional_execution_context(execution_id):`, while downstream per-call contexts
   (`PYPOST-1746` `MCPServerImpl.call_tool` calling `with execution_context():`) override and reset
   the `ContextVar` per task without mutating the outer worker context.

### Live Codebase & Test Contract Findings

Live inspection and `make complexity-report` measurements across the three target modules and all
covering test suites surfaced five critical constraints that directly shape this design:

1. **Complexity-cap registry & automated helper checks:**
   - `pypost/core/mcp_worker_ipc.py` (133 LOC): 0 capped functions (`make_message` 1/0,
     `validate_message_version` 6/1).
   - `pypost/core/mcp_process_supervisor.py` (1,518 LOC): **26** functions pinned in
     `function-complexity-caps.toml`, including **6** frozen `PYPOST-1647` kill primitives
     (`_escalate_kill`, `_CondemnedProcesses.__init__`/`__enter__`/`add`/`__exit__`,
     `_reap_condemned`). `tests/test_mcp_monitor_loop_complexity.py:113-146` checks that every
     function outside its frozen 35-name `BASELINE` is registered in `function-complexity-caps.toml`
     within epic caps (`CC < 15, ND <= 3`) and that the 6 kill primitives keep their exact frozen
     caps. Adding **zero** new functions to `mcp_process_supervisor.py` and using straight-line
     `execution_id_suffix(...)` / `make_message(..., execution_id=...)` inside capped monitor
     functions yields **`+0 CC / +0 ND`** across all 26 functions and zero supervisor changes in
     `function-complexity-caps.toml`.
   - `pypost/core/mcp_worker_process.py` (430 LOC): **17** functions pinned in
     `function-complexity-caps.toml`, plus `BASELINE` functions including `_run_uvicorn` (measured
     `4 / 2`) and `_run_uvicorn.<locals>.startup_with_notify` (measured `3 / 1`).
     `tests/test_mcp_worker_main_complexity.py:74-117` enforces `CC < 15, ND <= 3` for **every**
     function in the module and requires every non-`BASELINE` helper to be registered in
     `function-complexity-caps.toml` within its cap. Wrapping `_run_uvicorn`'s `try...finally` in
     `with optional_execution_context(execution_id):` moves `_run_uvicorn` from `4 / 2` to `4 / 3`
     (strictly `CC < 15, ND <= 3`), while all 17 existing capped functions stay at `+0 CC / +0 ND`
     and only **4** tiny new helpers enter `function-complexity-caps.toml` at `cc <= 3, nd <= 1`.
2. **Deferred `exit_slot.log` argument-order contract (`_reap_condemned`):**
   - `pypost/core/mcp_process_supervisor.py:180-182` (`_reap_condemned`, frozen kill primitive at
     `cc=3, nd=2`) formats deferred monitor logs via `logger.log(level, fmt, *args, slot.value)`,
     always supplying `slot.value` (the process `exitcode`) as the **last** `%` placeholder.
   - In `_handle_heartbeat_timeout` (`:1172-1183`) and `_fail_heartbeat_timeout` (`:1212-1221`),
     adding an extra trailing `%s` placeholder to `fmt` and appending `execution_id_suffix(...)` to
     `args` would misalign `slot.value` into the wrong placeholder. Instead, concatenating
     `execution_id_suffix(record.execution_id).replace("%", "%%")` directly onto the `fmt` template
     keeps `exitcode=%s` as the final format placeholder, leaves `_reap_condemned` 100% untouched,
     adds `+0 CC / +0 ND`, and emits no suffix when `record.execution_id is None`.
3. **Lock-discipline exact log assertion (`test_mcp_supervisor_lock_discipline.py:350-354`):**
   - `test_s4_restart_start_failure_runs_reader_stop_and_callbacks_after_release` builds a
     `_WorkerRecord` directly (`execution_id=None`), triggers `McpProcessSupervisor._attempt_restart`
     with a failing `Process.start()`, and asserts exact equality:
     `r.getMessage() == "mcp_worker_restart_process_start_failed instance_id=w1 error=spawn boom"`.
   - Minting the replacement `restart_eid = new_execution_id()` inside `_spawn_restart_process` in
     the `else:` branch (immediately after `process.start()` succeeds) and formatting
     `mcp_worker_restart_process_start_failed` with `execution_id_suffix(record.execution_id)`
     preserves `test_s4` 100% unchanged while still correlating production restart spawn failures
     with the prior generation's `execution_id` and minting a fresh distinct `execution_id` for
     every restarted worker process.
4. **Substring prefix pins across existing MCP tests (`test_pypost_1563_failing_repro.py:511-512`,
   `test_mcp_process_tool_refresh_repro.py:242-243`, `test_mcp_process_proxy_repro.py:94-95`):**
   - `tests/test_pypost_1563_failing_repro.py:511-512` asserts contiguous substrings:
     `"mcp_worker_template_service_initialized server_type=proxy"` and
     `"mcp_worker_variables_updated variable_count=1 hidden_count=1"`.
   - `tests/test_mcp_process_tool_refresh_repro.py:242-243` asserts
     `"mcp_worker_update_tools_sent instance_id=proc-live-srv tool_count=2"`.
   - `tests/test_mcp_process_proxy_repro.py:94-95` asserts
     `"mcp_worker_spawned instance_id=proxy-wire "` and
     `"mcp_worker_started instance_id=proxy-wire "`.
   - Appending `instance_id=%s execution_id=%s` (worker logs) and `execution_id=%s` (supervisor
     logs) **after** existing fields preserves every one of these suites 100% unchanged. (For
     `mcp_worker_start_failed` and `mcp_worker_update_tools_failed`, Epic AC-3 and
     `10-requirements.md` mandate `instance_id=%s execution_id=%s` ahead of `error=%s`, and no
     external test pins their old format.)
   - In `tests/test_mcp_worker_main_characterization.py`, keeping `server_type=%s` first on
     `mcp_worker_template_service_initialized` means `TS_LOG` (`:43`,
     `"log:DEBUG:mcp_worker_template_service_initialized server_type="`) remains the exact prefix
     and `_start_events` at `:377` updates to `f"{TS_LOG}{kind} instance_id=- execution_id=-"` —
     preserving the exact 3-event / 8-assertion-site footprint with zero changes to
     `test_pypost_1563_failing_repro.py`.
5. **Isolated ERROR capture for `tests/expected_log_allowlist.yaml` (`+0` drift):**
   - Neither `mcp_worker_start_failed` nor `mcp_worker_update_tools_failed` on
     `pypost.core.mcp_worker_process` is allowlisted in `tests/expected_log_allowlist.yaml`
     (baseline `255`, margin `5`), and unallowlisted or unbudgeted ERROR records on
     `pypost.core.mcp_process_supervisor` would likewise increase the total root `--log-file`
     ERROR count.
   - Isolated log capture — mirroring `_capture_isolated_logs(logger_name, level=...)` from
     `tests/test_http_execution_id_propagation.py:205-226` (temporarily attaching a local handler
     with `target_logger.propagate = False` and restoring in `finally`) — must be used not only
     for `pypost.core.mcp_worker_process` (`mcp_worker_start_failed`,
     `mcp_worker_update_tools_failed`), but also for `pypost.core.mcp_process_supervisor` in any
     test that triggers ERROR-level monitor or IPC demux logs (`mcp_worker_unexpected_exit`,
     `mcp_worker_memory_exceeded`, `mcp_worker_heartbeat_timeout`, `mcp_worker_restart_exhausted`,
     `mcp_worker_start_failed`, `mcp_worker_ipc_error`) so total root `--log-file` ERROR count
     drift stays strictly `+0`.

## Implementation Plan

Sequencing follows the Top-Down workflow (`research → red test → fix until green → cleanup →
observability → tech debt → dev docs`):

1. **Step 3 — Failing Repro (`tests/test_mcp_worker_execution_id_propagation.py`):** write the
   comprehensive red test suite covering IPC envelopes, supervisor spawn/restart/control/monitor
   propagation, worker failure logs (`mcp_worker_start_failed`, `mcp_worker_update_tools_failed`),
   `ACTIVITY_RECORDED` parent-context propagation, and 5-tuple vs 7-tuple `_uvicorn_args` without
   editing production code. Confirm it fails red against live HEAD.
2. **Step 4 — Production Implementation & Characterization Sync:**
   - Update `pypost/core/mcp_worker_ipc.py` (`make_message`, `message_execution_id`).
   - Update `pypost/core/mcp_process_supervisor.py` (`_WorkerRecord.execution_id`, minting in
     `spawn_worker` and `_spawn_restart_process`, envelope propagation on `START` / `UPDATE_TOOLS` /
     `UPDATE_VARIABLES` / `HEARTBEAT` / `STOP`, `_apply_ipc_message` context binding and logging,
     and `+0 CC / +0 ND` `execution_id_suffix` on capped monitor helpers).
   - Update `pypost/core/mcp_worker_process.py` (`_instance_id_label`, `_WorkerSession` identity,
     `_dispatch_with_context`, `_uvicorn_args`, `_run_uvicorn`, Epic AC-3 failure logs, lifecycle
     logs, and `ACTIVITY_RECORDED` `execution_id` forwarding).
   - Register the 4 tiny new worker helpers in `function-complexity-caps.toml` (`cc <= 3, nd <= 1`;
     zero raises to existing caps).
   - Apply the targeted 3-event / 8-site log-string update in
     `tests/test_mcp_worker_main_characterization.py`.
   - Run Make-only verification until all new and existing suites are green.
3. **Steps 5–8:** code cleanup (`40-code-cleanup.md`), observability review (`50-observability.md`),
   technical debt analysis (`60-tech-debt.md`), and developer documentation update in
   `doc/dev/logging.md` (marking MCP worker start implemented and updating MCP supervisor/worker
   catalog rows).

**Mandatory — Failing Repro (next Step 3):**

- **File:** `tests/test_mcp_worker_execution_id_propagation.py` (new file; `pytestmark =
  pytest.mark.timeout(30)`; bounded waits `<= 5.0s` on all `Event.wait` / `Thread.join` /
  `conn.poll` calls; clean teardown in `finally`).
- **How failure is forced without live external dependencies or subprocess flakiness:**
  - Pure in-process `Pipe` / `FakeConn` / fake `multiprocessing` context running `worker_main` on a
    bounded daemon `threading.Thread` (with patched `_run_uvicorn` where appropriate) allows direct
    assertion on both parent supervisor and child worker logs and IPC dicts in milliseconds.
  - Direct invocation of `_run_uvicorn` with a stub `impl` whose `create_app()` raises
    `RuntimeError("boom")` deterministically forces `mcp_worker_start_failed` (`:140`).
  - Direct invocation of `worker_main` with a fake `MCPServerImpl` whose `register_tools` raises
    `ValueError("bad tool")` deterministically forces `mcp_worker_update_tools_failed` (`:298`).
  - Any test triggering ERROR-level worker or supervisor logs wraps the target logger in
    `_capture_isolated_logs(..., level=...)` (`propagate = False`, restored in `finally`) so total
    root `--log-file` ERROR count drift stays strictly `+0`.
- **What the red suite asserts (9 named test functions across 8 scenarios, all red before Step 4):**
  1. `test_ipc_make_message_optional_execution_id_and_extractor`: `MSG_V == 1`,
     `SUPPORTED_MSG_VERSIONS == frozenset({1})`, `make_message` omits `"execution_id"` when
     `None`/blank, preserves explicit `v=2`, attaches trimmed non-empty `execution_id`,
     `message_execution_id` handles valid/blank/missing/non-string inputs, and neither
     `mcp_worker_ipc` nor `mcp_worker_process` imports `PySide6`.
  2. `test_spawn_worker_mints_and_propagates_execution_id_and_instance_id`: `spawn_worker` mints a
     16-hex `record.execution_id`, sends `START` with `instance_id` and `execution_id`, logs
     `mcp_worker_spawned` / `mcp_worker_template_service_initialized` / `mcp_worker_started` /
     `mcp_worker_stop_requested` / `mcp_worker_stop_finished` with the identical `execution_id`, and
     receives `STARTED` and sends `STOP` carrying that `execution_id`.
  3. `test_attempt_restart_mints_distinct_execution_id`: `_attempt_restart` mints a fresh 16-hex
     `eid_2 != eid_1`, updates `record.execution_id`, transmits `instance_id` + `eid_2` on `START`,
     and correlates `mcp_worker_spawned`, `mcp_worker_started`, and `mcp_worker_restarted` with
     `eid_2`.
  4. `test_runtime_updates_and_heartbeat_propagate_execution_id`: `update_tools` (both inheriting an
     active `execution_context` and minting fresh when unbound), `update_variables`, and
     `_send_heartbeat_probe` attach `execution_id` to IPC envelopes and replies (`ACK`,
     `HEARTBEAT_PONG`) and correlate supervisor + worker logs (`mcp_worker_update_tools_sent`,
     `mcp_worker_variables_updated`, `mcp_worker_ipc_ack`, `mcp_worker_heartbeat_pong`).
  5. `test_monitor_loop_appends_execution_id_only_when_bound` (isolated supervisor log capture at
     INFO+): monitor-loop immediate logs
     (`mcp_worker_restart_counter_reset`, `mcp_worker_unexpected_exit`,
     `mcp_worker_restart_scheduled`, `mcp_worker_memory_warning`, `mcp_worker_memory_exceeded`,
     `mcp_worker_heartbeat_timeout`) and deferred `exit_slot.log` lines (`mcp_worker_restart_scheduled`
     and `mcp_worker_restart_exhausted` on heartbeat timeout) append `execution_id=<eid>` when
     `record.execution_id` is set and emit no suffix when `None` (with `exitcode` still rendered
     accurately on deferred lines).
  6. `test_forced_mcp_worker_start_failed_logs_instance_id_and_execution_id` (isolated ERROR
     capture): `_run_uvicorn` non-`OSError` startup failure emits
     `mcp_worker_start_failed instance_id=<id> execution_id=<eid>` (and `instance_id=-
     execution_id=-` when unbound) and sends `START_FAILED` carrying `execution_id` when bound
     (omitted when unbound).
  7. `test_forced_mcp_worker_update_tools_failed_logs_instance_id_and_execution_id` (isolated ERROR
     capture): worker `UPDATE_TOOLS` failure emits
     `mcp_worker_update_tools_failed instance_id=<id> execution_id=<update_eid> error=ValueError`
     and replies `WORKER_ERROR` with `execution_id == update_eid`.
  8. `test_activity_recorded_propagates_execution_id_to_supervisor_callback` and
     `test_uvicorn_args_keeps_5_tuple_when_unbound_and_7_tuple_when_bound`: worker
     `worker_activity_log.append(entry)` under `execution_context(call_eid)` emits
     `ACTIVITY_RECORDED` with `execution_id=call_eid`; supervisor `_apply_ipc_message` binds
     `optional_execution_context` around `on_activity` (falling back to `record.execution_id` if
     envelope omits one, and leaving unbound when both are `None`) and resets on exit;
     `_WorkerSession._uvicorn_args` returns a 5-tuple when both identity fields are `None` and a
     7-tuple otherwise.

## Architecture

### System Module & Dependency Diagram

```mermaid
flowchart LR
    EC["pypost/core/execution_context.py\n(Qt-free ContextVar & format helpers)"]
    IPC["pypost/core/mcp_worker_ipc.py\n(MSG_V=1 envelope + message_execution_id)"]
    SUP["pypost/core/mcp_process_supervisor.py\n(McpProcessSupervisor + _WorkerRecord)"]
    WRK["pypost/core/mcp_worker_process.py\n(_WorkerSession + _run_uvicorn + _build_impl)"]
    CAPS["function-complexity-caps.toml\n(+4 tiny worker helpers, 0 cap raises)"]

    IPC --> EC
    SUP --> EC
    SUP --> IPC
    SUP --> WRK
    WRK --> EC
    WRK --> IPC
    CAPS -.verifies.-> SUP
    CAPS -.verifies.-> WRK
```

Dependencies remain strictly acyclic and **100% Qt-free** (`PySide6` is never imported by
`execution_context.py`, `mcp_worker_ipc.py`, `mcp_worker_process.py`, or
`mcp_process_supervisor.py`).

### Cross-Process Lifecycle & Activity Sequence

```mermaid
sequenceDiagram
    participant SUP as McpProcessSupervisor (parent)
    participant PIPE as Duplex Pipe (MSG_V=1)
    participant SESS as _WorkerSession (child main thread)
    participant UVI as _run_uvicorn (child serve thread)
    participant ACT as worker_activity_log / on_activity

    SUP->>SUP: eid = new_execution_id(); record.execution_id = eid
    SUP->>SUP: log mcp_worker_spawned ... execution_id=eid
    SUP->>PIPE: START(instance_id=iid, execution_id=eid, ...)
    PIPE->>SESS: _handle -> _dispatch_with_context(eid)
    SESS->>SESS: _record_start_identity(msg) -> self.instance_id, self.execution_id
    SESS->>SESS: _build_impl -> log mcp_worker_template_service_initialized server_type=... instance_id=iid execution_id=eid
    SESS->>UVI: Thread(_run_uvicorn, args=_uvicorn_args -> 7-tuple)
    UVI->>UVI: with optional_execution_context(eid)
    alt startup succeeds
        UVI->>PIPE: STARTED(execution_id=eid, pid, host, port)
        PIPE->>SUP: _apply_ipc_message -> log mcp_worker_started ... execution_id=eid
    else startup raises non-OSError
        UVI->>UVI: log mcp_worker_start_failed instance_id=iid execution_id=eid
        UVI->>PIPE: START_FAILED(execution_id=eid, message)
        PIPE->>SUP: _apply_ipc_message -> log mcp_worker_start_failed ... execution_id=eid
    end

    Note over ACT,SUP: Bidirectional activity propagation (unblocks PYPOST-1746)
    ACT->>PIPE: ACTIVITY_RECORDED(execution_id=get_execution_id(), entry)
    PIPE->>SUP: _apply_ipc_message -> with optional_execution_context(msg_eid or record.execution_id)
    SUP->>ACT: on_activity(instance_id, entry)
```

### Architectural Patterns & Justification

- **Additive Backward-Compatible Envelope Extension (`MSG_V = 1`):** keeping `MSG_V = 1` and
  omitting `"execution_id"` when `None`/blank avoids protocol breakage, preserves
  `test_mcp_ipc_protocol_version_repro.py` and legacy `conn.sent` exact-dict assertions, and
  eliminates version-bump conflicts with `PYPOST-1660` (`TD-3`) and `PYPOST-1661` (`TD-4`).
- **Explicit Boundary Handoff + Scoped `optional_execution_context`:** explicit IPC fields and
  thread arguments cross process/thread boundaries where `contextvars` does not propagate;
  `optional_execution_context` binds non-blank identifiers with `finally` reset while remaining a
  strict no-op on `None` so unbound characterization tests never mint surprise random tokens.
- **Straight-Line Helper Delegation for Complexity-Cap Stability:** delegating branching/context
  blocks out of capped functions into single-responsibility helpers (`cc <= 3, nd <= 1`) and using
  `execution_id_suffix(...)` / `execution_id_or_dash(...)` inside capped log calls guarantees
  `+0 CC / +0 ND` across all 43 existing capped functions.
- **Conditional 5-Tuple / 7-Tuple Thread Args (`_uvicorn_args`):** preserves strict 5-parameter
  `uvicorn_hook` test contracts (`:701`, `:1074`) when neither `instance_id` nor `execution_id` is
  present while passing both into `_run_uvicorn` whenever either is set.

### Module-by-Module Interface & Behavior Specification

#### 1. `pypost/core/mcp_worker_ipc.py` (uncapped, 0 capped functions)

- Constants unchanged: `MSG_V = 1`, `SUPPORTED_MSG_VERSIONS = frozenset({MSG_V})`.
- Updated `make_message` and new `message_execution_id`:

```python
from pypost.core.execution_context import EXECUTION_ID_FIELD


def make_message(
    msg_type: MsgType,
    *,
    execution_id: str | None = None,
    **payload: Any,
) -> dict[str, Any]:
    """Build a versioned IPC envelope with an optional execution_id."""
    envelope: dict[str, Any] = {"v": MSG_V, "type": msg_type, **payload}
    if execution_id is not None:
        normalized = execution_id.strip()
        if normalized:
            envelope[EXECUTION_ID_FIELD] = normalized
    return envelope


def message_execution_id(message: dict[str, Any]) -> str | None:
    """Return the non-empty string execution_id from an IPC envelope, or None."""
    raw = message.get(EXECUTION_ID_FIELD)
    if not isinstance(raw, str):
        return None
    stripped = raw.strip()
    return stripped or None
```

- Guarantees:
  - `make_message("START")` → `{"v": 1, "type": "START"}` (key omitted).
  - `make_message("START", v=2)` → `{"v": 2, "type": "START"}` (`**payload` still overrides `"v"`).
  - `make_message("START", execution_id=None)` / `execution_id="  "` → omits `"execution_id"`.
  - `make_message("START", execution_id="0123456789abcdef")` → includes `"execution_id"`.

#### 2. `pypost/core/mcp_process_supervisor.py` (26 capped functions; 0 new functions)

- **`_WorkerRecord` (`:86-111`):** append optional field `execution_id: str | None = None` after
  `reaped` so positional constructor calls `_WorkerRecord(iid, process, conn, ...)` in
  `test_mcp_monitor_loop_characterization.py:384` and `test_mcp_supervisor_lock_discipline.py:194`
  remain 100% compatible and default to `None`.
- **`spawn_worker` (`:324-416`, uncapped):**
  - After `_check_admission` succeeds, mint `exec_id = new_execution_id()`, store on
    `_WorkerRecord(..., execution_id=exec_id)`.
  - Log `mcp_worker_spawned instance_id=%s pid=%s host=%s port=%d tool_count=%d execution_id=%s`.
  - Send `make_message("START", execution_id=exec_id, instance_id=instance_id, ...)`.
- **`_spawn_restart_process` (`:1406-1454`, uncapped) & `_attempt_restart` (`:1286-1405`, uncapped):**
  - On `McpAdmissionError` (`:1297`), log `mcp_worker_restart_admission_rejected instance_id=%s
    reason=%s%s` with `execution_id_suffix(record.execution_id)`.
  - On `process.start()` failure (`:1431`), log `mcp_worker_restart_process_start_failed
    instance_id=%s error=%s%s` with `execution_id_suffix(record.execution_id)` **before** overwriting
    `record.execution_id` (preserves `test_mcp_supervisor_lock_discipline.py:352` exact string when
    `record.execution_id is None`, while correlating production restart spawn failures with the prior
    generation's `execution_id`).
  - In the `else:` branch of `_spawn_restart_process` (after `process.start()` succeeds, under
    `self._lock`), mint `restart_eid = new_execution_id()`, assign `record.execution_id =
    restart_eid`, and log `mcp_worker_spawned ... execution_id=%s`.
  - In `_attempt_restart`, send `make_message("START", execution_id=restart_eid,
    instance_id=instance_id, ...)` (reading `restart_eid = record.execution_id`), log
    `mcp_worker_restart_start_send_failed ... execution_id=%s` (`:1337`) on send failure, and log
    `mcp_worker_restarted ... execution_id=%s` (`:1384`) on success.
  - In `_handle_restart_failure` (`:1474`, `:1488`), append `%s` fed by
    `execution_id_suffix(record.execution_id)` to `mcp_worker_restart_scheduled` and
    `mcp_worker_restart_exhausted`.
- **Control & stop methods (uncapped):**
  - `update_tools` (`:418-448`): resolve `exec_id = get_execution_id() or new_execution_id()`, send
    `make_message("UPDATE_TOOLS", execution_id=exec_id, tools=encode_tools(tools))`, log
    `mcp_worker_update_tools_sent instance_id=%s tool_count=%d execution_id=%s` and
    `mcp_worker_update_tools_send_failed instance_id=%s execution_id=%s`.
  - `update_variables` (`:450-485`): resolve `exec_id = get_execution_id() or new_execution_id()`,
    send `make_message("UPDATE_VARIABLES", execution_id=exec_id, ...)`, log
    `mcp_worker_update_variables_send_failed instance_id=%s execution_id=%s`.
  - `stop_worker` (`:536-625`) & `shutdown` (`:627-653`): capture `exec_id = record.execution_id`
    under `self._lock`; send `make_message("STOP", execution_id=exec_id)`; append `%s` with
    `execution_id_suffix(exec_id)` on `mcp_worker_restart_cancelled`, `mcp_worker_stop_requested`,
    `mcp_worker_terminate`, `mcp_worker_kill`, and `mcp_worker_stop_finished`.
- **Incoming IPC demux (`_apply_ipc_message`, `:743-861`, uncapped):**
  - Leave `mcp_supervisor_ipc_version_rejected` (`:749`) unchanged (pre-trust rejection).
  - Extract `msg_eid = message_execution_id(message)` after version validation.
  - For `ACTIVITY_RECORDED` (`:769-794`): read `record_eid` under `self._lock`, resolve
    `activity_eid = msg_eid or record_eid`, log `execution_id=%s` via
    `execution_id_or_dash(activity_eid)` on `mcp_worker_activity_decode_failed` (`:781`) and
    `mcp_worker_activity_callback_failed` (`:790`), and invoke `on_activity(instance_id, entry)`
    outside `self._lock` inside `with optional_execution_context(activity_eid):`.
  - For `STARTED`, `START_FAILED`, `ACK`, `WORKER_ERROR`, `HEARTBEAT_PONG` (`:795-861`): resolve
    `resolved_eid = msg_eid or record.execution_id` and append `execution_id=%s` via
    `execution_id_or_dash(resolved_eid)` on `mcp_worker_started`, `mcp_worker_start_failed`,
    `mcp_worker_ipc_ack`, `mcp_worker_ipc_error`, `mcp_worker_heartbeat_pong`, and
    `mcp_worker_heartbeat_pong_mismatch`.
- **26 capped monitor functions (`+0 CC / +0 ND`, 0 new functions):**
  - Immediate log sites append `%s` fed by `execution_id_suffix(record.execution_id)`:
    `_reset_healthy_retry_counter` (`:906`), `_check_unexpected_exit` (`:945`),
    `_handle_running_exit` (`:972`), `_fail_running_exit` (`:1007`, `:1017`),
    `_update_soft_memory_warning` (`:1083`), `_enforce_hard_memory_limit` (`:1112`), and
    `_handle_heartbeat_timeout` (`:1155`).
  - Deferred `exit_slot.log` templates in `_handle_heartbeat_timeout` (`:1172`) and
    `_fail_heartbeat_timeout` (`:1212`) concatenate
    `+ execution_id_suffix(record.execution_id).replace("%", "%%")` onto the `fmt` string so
    `_reap_condemned` (`:182`) remains untouched and `slot.value` still fills `exitcode=%s`.
  - `_send_heartbeat_probe` (`:1235`, `cc=2, nd=1`): pass `execution_id=record.execution_id` to
    `make_message("HEARTBEAT", execution_id=record.execution_id, nonce=nonce)` (`+0 CC / +0 ND`;
    omits `"execution_id"` when `None`, preserving `test_mcp_monitor_loop_characterization.py:1049`).
  - `_notify_restarting`, `_notify_unexpected`, and all 6 frozen `PYPOST-1647` kill primitives
    remain **100% untouched**.

#### 3. `pypost/core/mcp_worker_process.py` (17 existing capped functions + 4 tiny new helpers)

- **New module-level helper (`cc=3, nd=1`):**

```python
def _instance_id_label(instance_id: Any) -> str:
    """Return a non-blank string instance_id, or '-' when unbound."""
    if not isinstance(instance_id, str):
        return "-"
    return instance_id.strip() or "-"
```

- **Updated `_run_uvicorn` (`:70-147`, `BASELINE`, `4/2 → 4/3`, within `CC < 15, ND <= 3`):**
  - Add optional trailing parameters `instance_id: str | None = None, execution_id: str | None = None`.
  - Wrap the `try ... except ... finally` body in `with optional_execution_context(execution_id):`.
  - Pass `execution_id=execution_id` to every `make_message("STARTED", ...)` and
    `make_message("START_FAILED", ...)` inside `startup_with_notify` and `_run_uvicorn`.
  - Update `:140` (Epic AC-3):
    ```python
    logger.exception(
        "mcp_worker_start_failed instance_id=%s execution_id=%s",
        _instance_id_label(instance_id),
        execution_id_or_dash(execution_id),
    )
    ```
- **Updated `_WorkerSession` (`:169-363`):**
  - `__init__` (`1/0`, `+0/+0`): add `self.instance_id: str | None = None` and
    `self.execution_id: str | None = None`.
  - `_handle` (`3/1`, `+0/+0`): replace `return handler(message)` with
    `return self._dispatch_with_context(handler, message)`.
  - New `_dispatch_with_context` (`2/1`):
    ```python
    def _dispatch_with_context(
        self,
        handler: Callable[[dict[str, Any]], bool],
        message: dict[str, Any],
    ) -> bool:
        """Dispatch an IPC handler under optional message or session execution context."""
        eid = message_execution_id(message) or self.execution_id
        with optional_execution_context(eid):
            return handler(message)
    ```
  - New `_record_start_identity` (`3/1`):
    ```python
    def _record_start_identity(self, message: dict[str, Any]) -> None:
        """Record optional instance_id and execution_id from START."""
        raw_instance_id = message.get("instance_id")
        if isinstance(raw_instance_id, str) and raw_instance_id.strip():
            self.instance_id = raw_instance_id.strip()
        self.execution_id = message_execution_id(message)
    ```
  - New `_uvicorn_args` (`3/1`):
    ```python
    def _uvicorn_args(
        self,
        impl: MCPServerImpl | MCPProxyServerImpl,
        host: str,
        port: int,
    ) -> tuple[Any, ...]:
        """Build _run_uvicorn thread args; keep legacy 5-tuple when identity is unbound."""
        if self.instance_id is None and self.execution_id is None:
            return (impl, host, port, self.stop_flag, self.send)
        return (
            impl,
            host,
            port,
            self.stop_flag,
            self.send,
            self.instance_id,
            self.execution_id,
        )
    ```
  - `_handle_start` (`6/1`, `+0/+0`): call `self._record_start_identity(message)` immediately after
    the duplicate-start guard, and pass `args=self._uvicorn_args(impl, host, port)` to
    `threading.Thread(...)`.
  - `_handle_update_tools` (`5/2`, `+0/+0`):
    - Pass `execution_id=get_execution_id()` to `ACK` and `WORKER_ERROR`.
    - Log (Epic AC-3):
      `"mcp_worker_update_tools_failed instance_id=%s execution_id=%s error=%s"` with
      `_instance_id_label(self.instance_id)`, `execution_id_or_dash()`, `err_name`.
  - `_handle_update_variables` (`2/1`, `+0/+0`):
    - Log `"mcp_worker_variables_updated variable_count=%d hidden_count=%d instance_id=%s execution_id=%s"`
      with `len(store.variables)`, `len(store.hidden_keys)`, `_instance_id_label(self.instance_id)`,
      `execution_id_or_dash()`.
    - Pass `execution_id=get_execution_id()` to `ACK`.
  - `_handle_heartbeat` (`1/0`, `+0/+0`): pass `execution_id=get_execution_id()` to
    `HEARTBEAT_PONG`.
  - `_handle_stop` (`4/1`, `+0/+0`): pass `execution_id=get_execution_id()` to `EXITED`.
  - `_reject_version` (`2/1`, `+0/+0`) & `worker_main` (`4/2`, `+0/+0`): keep exact log messages
    (`mcp_worker_ipc_version_rejected`, `mcp_worker_fatal`) unchanged; pass
    `execution_id=self.execution_id` / `execution_id=session.execution_id` to `START_FAILED` /
    `WORKER_ERROR` (omitted when `None`, preserving CH-12 / CH-18 / CH-20).
  - `_handle_debug_abort` (`2/1`) and `_handle_debug_hang` (`2/1`): untouched.
- **Updated `_build_impl` (`:376-411`, `5/1`, `+0/+0`):**
  - Forward `execution_id=get_execution_id()` inside `worker_activity_log`'s `on_append`
    `make_message("ACTIVITY_RECORDED", execution_id=get_execution_id(), entry=...)` (omits key when
    unbound, preserving CH-20 `:1094`).
  - Log `"mcp_worker_template_service_initialized server_type=%s instance_id=%s execution_id=%s"`
    with `"proxy" if implementation is MCPProxyServerImpl else "local"`,
    `_instance_id_label(message.get("instance_id"))`, and `execution_id_or_dash()`.

### `function-complexity-caps.toml` Registration Plan

- **Zero raises** to any existing cap across all 26 supervisor and 17 worker entries.
- **Zero new entries** required for `pypost/core/mcp_process_supervisor.py` (all 6 `PYPOST-1647`
  kill primitives and all 20 monitor helpers keep exact existing caps).
- **Exactly 4 new entries** for `pypost/core/mcp_worker_process.py`, all at `cc <= 3, nd <= 1`
  (satisfying `cc <= 3, nd <= 2` and `test_mcp_worker_main_complexity.py` unchanged):

| Registry Key | `cc` | `nd` | Measured | Purpose |
| --- | ---: | ---: | --- | --- |
| `pypost/core/mcp_worker_process.py::_instance_id_label` | 3 | 1 | `3 / 1` | Format non-blank `instance_id` or `"-"` |
| `pypost/core/mcp_worker_process.py::_WorkerSession._dispatch_with_context` | 2 | 1 | `2 / 1` | Wrap IPC handler dispatch in `optional_execution_context` |
| `pypost/core/mcp_worker_process.py::_WorkerSession._record_start_identity` | 3 | 1 | `3 / 1` | Capture `instance_id` and `execution_id` from `START` |
| `pypost/core/mcp_worker_process.py::_WorkerSession._uvicorn_args` | 3 | 1 | `3 / 1` | Return 5-tuple when unbound, 7-tuple when bound |

### Targeted Update Plan for `tests/test_mcp_worker_main_characterization.py`

Exactly **3 worker log events / 8 assertion sites** updated (zero other tests, assertions, or
fixtures modified):

| Event | Site | Current | Updated (unbound `instance_id=- execution_id=-`) |
| --- | --- | --- | --- |
| `mcp_worker_template_service_initialized` | `:377` (`_start_events`, using unchanged `TS_LOG` at `:43`) | `TS_LOG + kind` | `f"{TS_LOG}{kind} instance_id=- execution_id=-"` |
| `mcp_worker_template_service_initialized` | `:420` (CH-1) | `"...server_type=local"` | `"...server_type=local instance_id=- execution_id=-"` |
| `mcp_worker_template_service_initialized` | `:494` (CH-3) | `"...server_type=proxy"` | `"...server_type=proxy instance_id=- execution_id=-"` |
| `mcp_worker_variables_updated` | `:549` (CH-5 `log_1`) | `"...variable_count=2 hidden_count=1"` | `"...variable_count=2 hidden_count=1 instance_id=- execution_id=-"` |
| `mcp_worker_variables_updated` | `:550` (CH-5 `log_2`) | `"...variable_count=0 hidden_count=0"` | `"...variable_count=0 hidden_count=0 instance_id=- execution_id=-"` |
| `mcp_worker_update_tools_failed` | `:633` (CH-8 `log`) | `"...update_tools_failed error=ValueError"` | `"...update_tools_failed instance_id=- execution_id=- error=ValueError"` |
| `mcp_worker_update_tools_failed` | `:639` (CH-8 `getMessage`) | `"...update_tools_failed error=ValueError"` | `"...update_tools_failed instance_id=- execution_id=- error=ValueError"` |
| `mcp_worker_update_tools_failed` | `:657` (CH-9 `errors`) | `"...update_tools_failed error=RuntimeError"` | `"...update_tools_failed instance_id=- execution_id=- error=RuntimeError"` |

(Long literals wrap across two lines with implicit concatenation to satisfy `.flake8`
`max-line-length = 100`.)

**Verified 100% unchanged in `tests/test_mcp_worker_main_characterization.py`:**
- Both strict 5-parameter `uvicorn_hook` tests (`test_ch11_stop_after_start_with_server` at `:701`
  and `test_ch20_one_lock_shared_by_loop_uvicorn_and_activity_log` at `:1074`).
- All `conn.sent` assertions (`:417`–`:1092`), `LOCAL_KWARGS` (`:398`), `initial_stop_flag`
  (`:414`), and exact log assertions for `mcp_worker_ipc_version_rejected`,
  `mcp_worker_debug_opcode_rejected`, and `mcp_worker_fatal`.

### Make-Only Verification Plan

All checks run exclusively via `make` targets (`AGENTS.md`):

| Gate | Command | Pass Criterion |
| --- | --- | --- |
| Complexity measurement | `make complexity-report MODULE=pypost/core/mcp_worker_process.py` & `make complexity-report MODULE=pypost/core/mcp_process_supervisor.py` | Zero raises; `_run_uvicorn` `<= 4/3`; 4 new worker helpers `<= 3/1` |
| Complexity gate | `make check-complexity` | Exit `0`, 0 violations |
| Combined quality gate | `make check` (`lint`, `check-complexity`, `test`, `verify-ai-tasks`) | Exit `0`; all MCP suites + new correlation suite green; `+0` ERROR allowlist drift |
| Type checking | `make typecheck` | Exit `0`; `mypy-baseline.json` unchanged at `175` |
| Baseline metrics | `make check-baseline-metrics` | Exit `0`; zero `FILE_CAPS` raises |

## Q&A

- **Q: Why does `mcp_worker_template_service_initialized` place `server_type=%s` before
  `instance_id=%s execution_id=%s`, updating `_start_events` at `:377` rather than `TS_LOG` at
  `:43`?**
  **A:** Live test inspection revealed `tests/test_pypost_1563_failing_repro.py:511-512` asserts
  the contiguous substrings `"mcp_worker_template_service_initialized server_type=proxy"` and
  `"mcp_worker_variables_updated variable_count=1 hidden_count=1"`. Appending `instance_id=%s
  execution_id=%s` after existing fields keeps `test_pypost_1563_failing_repro.py` 100% unchanged,
  leaves `TS_LOG` (`:43`) as the exact prefix, and updates `_start_events` at `:377` — keeping the
  exact 3-event / 8-site update footprint in `tests/test_mcp_worker_main_characterization.py`.
- **Q: Why is `restart_eid` minted in the `else:` branch of `_spawn_restart_process` rather than at
  the top of `_attempt_restart`?**
  **A:** `tests/test_mcp_supervisor_lock_discipline.py:350-354` (`test_s4`) invokes
  `_attempt_restart` on a directly constructed `_WorkerRecord` (`execution_id=None`) with a failing
  `Process.start()` and asserts exact equality on
  `"mcp_worker_restart_process_start_failed instance_id=w1 error=spawn boom"`. Minting
  `restart_eid` after `process.start()` succeeds and using `execution_id_suffix(record.execution_id)`
  on `mcp_worker_restart_process_start_failed` keeps `test_s4` 100% unchanged while minting a fresh
  distinct 16-hex `execution_id` for every restarted worker process and correlating production
  restart spawn failures with the prior generation's `execution_id`.
- **Q: How do deferred heartbeat-timeout logs (`exit_slot.log`) carry `execution_id` without
  modifying frozen `_reap_condemned`?**
  **A:** `_reap_condemned` (`:182`) runs `logger.log(level, fmt, *args, slot.value)`, always binding
  `slot.value` to the last `%` placeholder (`exitcode=%s`). Concatenating
  `execution_id_suffix(record.execution_id).replace("%", "%%")` onto `fmt` appends
  `" execution_id=<eid>"` (or `""` when `None`) without shifting `slot.value` or touching
  `_reap_condemned` (`cc=3, nd=2`).
- **Q: Why are zero new helpers added to `mcp_process_supervisor.py`, and only 4 to
  `mcp_worker_process.py`?**
  **A:** Every uncapped supervisor method handles context binding directly and every capped monitor
  method needs only straight-line `execution_id_suffix(...)` / `make_message(..., execution_id=...)`
  calls (`+0 CC / +0 ND`), so `test_mcp_monitor_loop_complexity.py` needs zero new registry keys.
  In `mcp_worker_process.py`, the 4 tiny helpers (`_instance_id_label`, `_dispatch_with_context`,
  `_record_start_identity`, `_uvicorn_args`) isolate branching and `with` blocks out of the 17
  capped functions at `cc <= 3, nd <= 1`, keeping `test_mcp_worker_main_complexity.py` green with
  zero cap raises.
