# PYPOST-1746: Architecture for MCP Tool-Call `execution_id` Propagation and Process-Mode Correlation

## Research

### Inputs Reviewed

- **Task requirements & roadmap**: `ai-tasks/PYPOST-1746/10-requirements.md` (`AC-1`..`AC-4`,
  `FR-1`..`FR-8`, `NFR-1`..`NFR-5`, Verified Live Event Inventory) and
  `ai-tasks/PYPOST-1746/00-roadmap.md`.
- **Epic decomposition & architecture baseline**: `ai-tasks/PYPOST-1663/decomposition-notes.md`
  and `ai-tasks/PYPOST-1673/20-architecture.md` (Decisions `D-1`, `D-2`, `D-5`, `D-7`, § 1, § 2,
  § 5, § 6 `EID-4`).
- **Live production modules inspected**:
  - `pypost/core/execution_context.py` (102 LOC, Qt-free stdlib helper landed in `PYPOST-1742`).
  - `pypost/core/mcp_server_impl.py` (403 LOC against `FILE_CAPS` 407 LOC — **4 lines headroom**,
    0 complexity-capped functions, 0 mypy baseline errors, 5 existing `logger.*` calls: 4 in-scope
    tool-call sites + 1 init-only site).
  - `pypost/core/mcp_observability.py` (115 LOC, uncapped, 0 complexity-capped functions, 0 mypy
    baseline errors, 1 existing `logger.warning` site `mcp_argument_validation_failed`).
  - `pypost/core/mcp_activity_log.py` (191 LOC, uncapped, 0 complexity-capped functions, 0 mypy
    baseline errors, 2 existing `logger.info` sites: `mcp_activity_recorded` in-scope +
    `mcp_activity_cleared` unchanged).
  - `pypost/core/mcp_worker_process.py` (528 LOC, `PYPOST-1744` landed: `_run_uvicorn` binds
    `optional_execution_context(execution_id)` on the serving thread; `_build_impl` attaches
    `execution_id=get_execution_id()` on `ACTIVITY_RECORDED` in `worker_activity_log`'s `on_append`;
    `worker_main:179` calls `logging.basicConfig(level=logging.WARNING)` without `force=True`).
  - `pypost/core/mcp_process_supervisor.py` (1,605 LOC, `PYPOST-1744` landed: `spawn_worker:374`
    mints `worker_eid`, launches `self._ctx.Process(target=worker_main, args=(child_conn,), ...)`,
    and `_apply_ipc_message:804-837` decodes `ACTIVITY_RECORDED`, resolves
    `activity_eid = msg_eid or record_eid`, and wraps `on_activity(instance_id, entry)` in
    `with optional_execution_context(activity_eid):`).
  - `pypost/core/mcp_worker_ipc.py` (153 LOC, `encode_activity_entry` / `decode_activity_entry`
    delegate directly to `McpActivityEntry.to_dict()` / `McpActivityEntry.from_dict()`).
  - `pypost/core/mcp_server_registry.py` (`_on_worker_activity:1070-1076`),
    `pypost/core/websocket_mcp_tools.py` (`execute_websocket_probe:288-296`), and
    `pypost/core/mcp_proxy_server_impl.py`.
  - `doc/dev/logging.md` (1,117 LOC; checked against Epic AC-5 completeness).
  - `.flake8` (`max-line-length = 100`, `extend-select = T201`) and
    `scripts/audit_baseline_metrics.py` (`FILE_CAPS` checks `total_lines = len(text.splitlines())`).
- **Covering test suites inspected for 100% backward compatibility**:
  - `tests/test_mcp_server_impl.py` (950 LOC), `tests/test_mcp_activity_log.py` (152 LOC),
    `tests/test_mcp_validation_observability.py` (254 LOC),
    `tests/test_mcp_hidden_response_fields_masking.py` (555 LOC),
    `tests/test_mcp_worker_main_characterization.py` (1,142 LOC),
    `tests/test_mcp_worker_execution_id_propagation.py` (1,222 LOC),
    `tests/test_mcp_process_isolation_repro.py` (474 LOC),
    `tests/test_mcp_process_proxy_repro.py` (179 LOC),
    `tests/test_mcp_server_integration.py` (`_mcp_call_tool` helper), and
    `tests/test_http_execution_id_propagation.py` (loopback HTTP stub and `_IsolatedLogCaptureHandler`
    conventions).

### External & Stdlib Runtime Findings

1. **Starlette `run_in_threadpool` / AnyIO `to_thread.run_sync` one-way `contextvars` copy**
   ([Python `contextvars` docs](https://docs.python.org/3/library/contextvars.html),
   [AnyIO threads docs](https://anyio.readthedocs.io/en/stable/threads.html)):
   - `starlette.concurrency.run_in_threadpool` delegates to `anyio.to_thread.run_sync`, which
     snapshots the caller's `contextvars.Context` via `copy_context()` and runs the synchronous
     target inside that snapshot on the worker thread.
   - Propagation is **one-way** (async task → worker thread): `RequestService` and `HTTPClient`
     (and `execute_websocket_probe`) read the invoking tool call's active `execution_id`
     transparently with **zero signature changes** to `ExecuteRequestProtocol` or
     `HTTPClientProtocol`, while concurrent `asyncio` tasks remain isolated from one another and
     mutations in a worker thread never leak back to the event loop.
2. **Process-mode outer worker context requires `execution_context()`, not `ensure_execution_context()`**:
   - In spawned process mode (`pypost/core/mcp_worker_process.py:95`), `_run_uvicorn` wraps
     `loop.run_until_complete(server_instance.serve())` inside
     `with optional_execution_context(start_eid):`.
   - Consequently, inbound ASGI HTTP tool calls enter `MCPServerImpl.call_tool` with the
     worker-startup identifier `start_eid` already active in `_current_execution_id`.
   - Using `with execution_context():` (no argument) inside `call_tool` **unconditionally mints**
     a fresh 16-hex `call_eid` (`call_eid != start_eid`), binds it for the duration of the tool
     call, and restores the outer `start_eid` (or `None` in thread mode) in `finally` upon normal
     return, validation error, exception, or `asyncio.CancelledError`.
3. **Python stdlib `logging.basicConfig` no-op guard enables zero-hook process-mode log capture**
   ([Python `logging.basicConfig` docs](https://docs.python.org/3/library/logging.html#logging.basicConfig)):
   - `logging.basicConfig()` does nothing if the root logger already has handlers configured unless
     `force=True` is passed.
   - `pypost/core/mcp_worker_process.py:179` calls `logging.basicConfig(level=logging.WARNING)`
     without `force=True`, and `uvicorn.Config(..., log_config=None, log_level="warning")`
     (`:103-104`) leaves root handlers intact while capping only the `uvicorn` logger.
   - A picklable test-only wrapper `_worker_main_capture_logs(conn, log_file)` can therefore attach
     a `logging.FileHandler` at `logging.DEBUG` before calling **unmodified** `worker_main(conn)`,
     proving real `spawn` process-mode correlation across all four components with **zero
     production test hooks** and **zero dependency on `PYPOST-1660`**.

### Backward-Compatibility Audit Against Existing Test Suites

Repo-wide search across `tests/` confirmed zero breaking assertions:

- **`tests/test_mcp_activity_log.py`**: checks field access on `payload` (`payload["http_status"]`,
  `payload["detail"]`) and `rebuilt` attributes — **no** exact dict equality on `to_dict()`.
- **`tests/test_mcp_worker_main_characterization.py:1119`**: asserts
  `conn.sent == [..., make_message("ACTIVITY_RECORDED", entry=encode_activity_entry(entry)), ...]`
  using `encode_activity_entry(entry)` dynamically, so adding `"execution_id": self.execution_id`
  to `to_dict()` matches both sides identically (`None` for `new_list_tools(3)`).
- **`tests/test_mcp_validation_observability.py:106,156,195`**: captures `pypost.core.mcp_observability`
  at `logging.WARNING` (`assert len(messages) == 1`) and asserts substrings (`"stage=preflight"`,
  `"param=count"`, etc.). Adding `DEBUG` `mcp_tool_call_started` is invisible at `WARNING`, and
  appending `execution_id=%s` to `mcp_argument_validation_failed` preserves every substring check.
- **`tests/test_mcp_server_impl.py:577-631`** and
  **`tests/test_mcp_hidden_response_fields_masking.py:512-555`**: use substring checks (`in`) on
  `captured.output`; appending `execution_id=%s` and adding `DEBUG mcp_tool_call_started` are
  100% compatible.
- **`MCPProxyServerImpl`** and **`websocket_mcp_tools.py`**: construct `McpActivityEntry(...)` or
  `McpActivityEntry.new_call_tool(...)` without passing `execution_id`. Defaulting
  `execution_id: str | None = None` keeps `MCPProxyServerImpl` unchanged while `new_call_tool()`
  automatically captures active `get_execution_id()` for WebSocket MCP tool calls too.

---

## Implementation Plan

### Sequencing

1. **Step 2 (this step):** finalize architecture, exact `FILE_CAPS` LOC budget for
   `mcp_server_impl.py`, `McpActivityEntry` contract, failing-repro test design, and Step 8
   `doc/dev/logging.md` Epic AC-5 completeness checklist. Verify with `make verify-ai-tasks` and
   `make lint`.
2. **Step 3 (Failing Repro):** create `tests/test_mcp_tool_call_execution_id_propagation.py` with
   all 7 correlation/serialization scenarios (plus Qt-free AST check) before any production edits;
   verify the new tests fail red against current `HEAD` while existing MCP suites remain green.
3. **Step 4 (Development):** implement changes strictly in the 3 owned production modules:
   - `pypost/core/mcp_activity_log.py`: add optional `execution_id: str | None = None` to
     `McpActivityEntry`, serialize/deserialize in `to_dict()` / `from_dict()`, capture active
     context in `new_call_tool()`, and append `execution_id=%s` on `mcp_activity_recorded`.
   - `pypost/core/mcp_observability.py`: add `log_mcp_tool_call_started(...)` (`DEBUG`), append
     `execution_id=%s` on `mcp_argument_validation_failed`, and pass
     `execution_id=get_execution_id()` in `record_mcp_call_outcome(...)`.
   - `pypost/core/mcp_server_impl.py`: wrap admission and dispatch in `with execution_context():`,
     call `log_mcp_tool_call_started(...)`, append `execution_id=%s` to the 4 in-scope tool-call
     log sites, and apply the planned PEP 8 compactions so total LOC finishes at **~389 LOC <= 407**
     (18 lines headroom, zero cap raises).
   Run `make check`, `make typecheck`, and `make check-baseline-metrics` until green.
4. **Steps 5–7 (Cleanup, Observability, Tech Debt):** verify formatting, complexity, baseline
   metrics, zero root-logger `ERROR` drift (`tests/expected_log_allowlist.yaml`), and record
   observability/tech-debt artifacts (`40-code-cleanup.md`, `50-observability.md`,
   `60-tech-debt.md`).
5. **Step 8 (Dev Docs — Final Epic AC-5 Reconciliation):** update and audit `doc/dev/logging.md`
   per the Step 8 checklist below so all four operation starts, IPC/activity fields, and Domain
   Event Catalog rows are complete with zero stale `PYPOST-1746` placeholders.

### Mandatory — Failing Repro (next Step 3)

- **File**: `tests/test_mcp_tool_call_execution_id_propagation.py` (new, module-level
  `pytestmark = pytest.mark.timeout(60)`).
- **Zero external dependencies**: uses local loopback `http.server.ThreadingHTTPServer` bound to
  `("127.0.0.1", 0)`, ephemeral TCP ports via `tests.helpers.port_allocation.EphemeralPortReserve`,
  bounded waits (`threading.Event.wait(timeout=5.0)`, `threading.Barrier(2, timeout=5.0)`,
  `wait_for_port(..., timeout=15.0)`), and clean teardown in `finally`.
- **Root-logger `ERROR` hygiene (`NFR-4`)**: none of the 7 scenarios emit production `ERROR` logs
  to the root logger (validation failures log at `WARNING`). If any future assertion triggers an
  `ERROR` log, it must use `_capture_isolated_logs(..., level=logging.ERROR)` (`propagate = False`)
  mirroring `tests/test_mcp_worker_execution_id_propagation.py:65-97`, guaranteeing `+0` drift on
  `tests/expected_log_allowlist.yaml` (baseline `255`, margin `5`).
- **Seven required test scenarios (plus Qt-free AST check) — all assert desired behavior and fail
  red prior to Step 4**:
  1. `test_thread_mode_mcp_tool_call_propagates_execution_id_across_chain`:
     - Drives a real `MCPServerImpl.call_tool` → `RequestService` → `HTTPClient` (loopback `/ok`
       JSON response with a `hidden_response_fields` selector and an omitted `McpToolParam` default)
       → `McpActivityLog`.
     - Asserts one identical 16-hex `execution_id` across all 4+ components:
       - `pypost.core.mcp_observability` (`mcp_tool_call_started`)
       - `pypost.core.mcp_server_impl` (`mcp_param_default_applied`,
         `mcp_execution_variables_merged`, `MCPServerImpl: creating RequestService for MCP call`,
         `mcp_response_masking_applied`)
       - `pypost.core.request_service` (`retry_policy_resolved`, `http_attempt`)
       - `pypost.core.http_client` (`request_complete`)
       - `pypost.core.mcp_activity_log` (`mcp_activity_recorded`)
     - Asserts `activity_log.get_entries()[0].execution_id == call_eid` and `get_execution_id() is None`
       after return.
     - Re-runs inside `with execution_context("aaaaaaaaaaaaaaaa"):` and asserts `call_tool` mints
       a fresh `call_eid_2 != "aaaaaaaaaaaaaaaa"` and restores `"aaaaaaaaaaaaaaaa"` on exit.
     - *Expected Step 3 red*: missing `mcp_tool_call_started`, missing `execution_id=` on
       `mcp_server_impl` / `mcp_activity_log`, `execution_id=-` on `request_service` / `http_client`,
       and `AttributeError` on `entry.execution_id`.
  2. `test_concurrent_mcp_tool_calls_keep_isolated_execution_ids`:
     - Loopback `/barrier_a` and `/barrier_b` endpoints synchronize on
       `threading.Barrier(2, timeout=5.0)` so two concurrent `call_tool` invocations overlap
       deterministically across the threadpool.
     - Runs `asyncio.gather(impl.call_tool("tool_a", {}), impl.call_tool("tool_b", {}))`.
     - Asserts two distinct 16-hex IDs (`eid_a != eid_b`), zero cross-call bleeding across
       `mcp_tool_call_started`, `retry_policy_resolved`, `http_attempt`, `mcp_activity_recorded`,
       and both `McpActivityEntry` records, and `get_execution_id() is None` after `gather`.
     - *Expected Step 3 red*: missing `mcp_tool_call_started` / `entry.execution_id` and
       `execution_id=-` on HTTP logs.
  3. `test_validation_failure_correlates_start_warning_and_activity_entry`:
     - Triggers both preflight (`McpToolParam(type="integer", required=True)` with raw
       `"sensitive-val"`) and execution-boundary (legacy invalid default) `McpArgumentValidationError`
       failures.
     - Asserts `mcp_tool_call_started` (`DEBUG`), `mcp_argument_validation_failed` (`WARNING`), and
       `mcp_activity_recorded` (`outcome=validation_error`) all share one identical 16-hex
       `execution_id`, matching `entry.execution_id`, with zero secret leakage and clean context
       reset (`get_execution_id() is None`) after exception unwind.
     - Also verifies direct unbound calls (`log_mcp_tool_call_started`,
       `record_mcp_validation_failure`, `McpActivityLog.append`, `_create_request_service`,
       `_build_execution_variables`) emit `execution_id=-` cleanly without raising.
     - *Expected Step 3 red*: `ImportError` on `log_mcp_tool_call_started`, missing
       `execution_id=` on `mcp_argument_validation_failed` and `mcp_activity_recorded`.
  4. `test_mcp_activity_entry_execution_id_serialization_and_defaults`:
     - Verifies `McpActivityEntry(..., execution_id=...)` default `None`, JSON-safe `to_dict()`
       containing `"execution_id"`, `from_dict()` restoring stripped non-blank `execution_id`,
       backward-compatible `from_dict()` yielding `None` for missing key, `None`, `""`, `"   "`,
       `123`, `True`, and `["abc"]`.
     - Verifies `new_call_tool` inherits active `execution_context(eid)` when omitted or whitespace,
       honors explicit `execution_id` kwarg override, and sets `None` when unbound.
     - Verifies `McpActivityLog.append()` logs `entry.execution_id` first, else active context,
       else `"-"` when both unbound.
     - Also asserts via AST inspection that `mcp_server_impl.py`, `mcp_observability.py`, and
       `mcp_activity_log.py` do not import `PySide6` (`NFR-2`).
     - *Expected Step 3 red*: `TypeError` on `execution_id=` kwarg and missing `"execution_id"` in
       `to_dict()`.
  5. `test_process_mode_spawn_worker_correlates_tool_call_and_worker_start` (Epic AC-6 MCP leg):
     - Starts a loopback `ThreadingHTTPServer` stub serving `GET /ping` → `200 {"ok": true}`.
     - Reserves 1 ephemeral MCP port via `EphemeralPortReserve(1)` (released before `spawn_worker`,
       verified rebound in `finally`).
     - Instantiates `McpProcessSupervisor(on_activity=..., heartbeat_policy=McpHeartbeatPolicy(enabled=False))`
       and wraps `supervisor._ctx` with `_LogCapturingSpawnContext(supervisor._ctx, worker_log_path)`
       whose `Process(...)` substitutes the picklable module-level target
       `_worker_main_capture_logs(child_conn, str(worker_log_path))` (attaching a `DEBUG`
       `FileHandler` before calling unmodified `worker_main(child_conn)`).
     - Spawns real `"spawn"` worker `"proc-eid-1"` with `RequestData(name="ping_tool",
       method="GET", url=f"http://127.0.0.1:{stub_port}/ping", expose_as_mcp=True)`, waits for
       `wait_for_port("127.0.0.1", mcp_port, timeout=15.0)`, drives a live MCP HTTP tool call via
       `anyio.run(_mcp_call_tool, f"http://127.0.0.1:{mcp_port}/mcp", "ping_tool", {})`, waits on
       bounded `activity_received.wait(timeout=5.0)`, and stops the worker cleanly
       (`supervisor.stop_worker("proc-eid-1", timeout=5.0)`) before reading `worker_log_path`.
     - Asserts:
       - **Worker-start correlation**: parent `pypost.core.mcp_process_supervisor`
         (`mcp_worker_spawned`, `mcp_worker_started`) and child `worker.log`
         (`pypost.core.mcp_worker_process` `mcp_worker_template_service_initialized`) share one
         identical 16-hex `worker_eid`.
       - **Tool-call correlation**: parent `on_activity` callback observes `get_execution_id() ==
         tool_eid` and decoded `entry.execution_id == tool_eid` (`tool_eid != worker_eid`), parent
         `caplog` (`pypost.core.mcp_activity_log`) logs `mcp_activity_recorded ...
         operation=call_tool ... execution_id=<tool_eid>`, and child `worker.log` contains the
         exact same `execution_id=<tool_eid>` across all 4 components:
         1. `pypost.core.mcp_observability` (`mcp_tool_call_started`) and
            `pypost.core.mcp_server_impl` (`mcp_execution_variables_merged`,
            `MCPServerImpl: creating RequestService for MCP call`)
         2. `pypost.core.request_service` (`retry_policy_resolved`, `http_attempt`)
         3. `pypost.core.http_client` (`request_complete`)
         4. `pypost.core.mcp_activity_log` (`mcp_activity_recorded`)
     - *Expected Step 3 red*: child `worker.log` shows `execution_id=<worker_eid>` (from outer
       `_run_uvicorn` context!) on `request_service` / `http_client` instead of a distinct
       `tool_eid`, misses `mcp_tool_call_started` and `mcp_server_impl` / `mcp_activity_log`
       `execution_id=`, and `entry.execution_id` raises `AttributeError`.
  6. `test_queued_cancellation_restores_caller_context`:
     - Hold the only permit. Use a bounded event to observe the waiter reaching acquisition.
       Assert exactly one start with a fresh ID before cancelling. Catch cancellation in the
       same task and verify its original context is restored. Release the permit in cleanup.
     - *Expected Step 3 red* — no start while queued.
  7. `test_unknown_tool_has_safe_start_and_restores_context`:
     - Call an unregistered name with a sensitive argument in a bound outer context. Verify
       the existing `ValueError`, one fresh ID, placeholder name, transport and method, the
       argument count, no raw name or value in the log, and restoration of the outer ID.
     - *Expected Step 3 red* — no start before rejection.
- **Sequencing rule**: research (done) → write red test in Step 3 and confirm red → implement
  Step 4 changes until green.

---

## Architecture

### System Module & Dependency Diagram

```mermaid
flowchart LR
    EC["pypost/core/execution_context.py (Qt-free ContextVar)"]
    OBS["pypost/core/mcp_observability.py (uncapped)"]
    ACT["pypost/core/mcp_activity_log.py (uncapped)"]
    SRV["pypost/core/mcp_server_impl.py (FILE_CAPS <= 407 LOC)"]
    RS["pypost/core/request_service.py (unchanged protocol)"]
    HC["pypost/core/http_client.py (unchanged protocol)"]
    WS["pypost/core/websocket_mcp_tools.py (unchanged)"]
    IPC["pypost/core/mcp_worker_ipc.py (MSG_V=1, unchanged)"]
    WRK["pypost/core/mcp_worker_process.py (unchanged)"]
    SUP["pypost/core/mcp_process_supervisor.py (unchanged)"]

    SRV --> EC
    SRV --> OBS
    SRV --> ACT
    SRV -- "run_in_threadpool (AnyIO copy_context)" --> RS
    SRV -- "run_in_threadpool (AnyIO copy_context)" --> WS
    RS --> HC
    RS --> EC
    HC --> EC
    OBS --> EC
    OBS --> ACT
    ACT --> EC
    WS --> ACT
    WRK --> SRV
    WRK --> ACT
    WRK --> IPC
    IPC --> ACT
    SUP --> IPC
    SUP --> EC
```

### End-to-End Propagation Sequence (Thread Mode and Spawned Process Mode)

```mermaid
sequenceDiagram
    participant SUP as McpProcessSupervisor (parent)
    participant IPC as Pipe (MSG_V=1)
    participant WRK as _WorkerSession / _run_uvicorn (child)
    participant MCP as MCPServerImpl + mcp_observability
    participant POOL as Threadpool (RequestService + HTTPClient)
    participant ACT as McpActivityLog (child & parent)

    Note over SUP,WRK: Worker-start chain (PYPOST-1744)
    SUP->>SUP: worker_eid = new_execution_id()
    SUP->>IPC: START(instance_id, execution_id=worker_eid)
    IPC->>WRK: _handle_start -> optional_execution_context(worker_eid)
    WRK->>IPC: STARTED(execution_id=worker_eid)

    Note over MCP,ACT: Inbound MCP tool call (PYPOST-1746)
    MCP->>MCP: call_tool: with execution_context() -> mints tool_eid != worker_eid
    MCP->>MCP: DEBUG mcp_tool_call_started ... execution_id=tool_eid
    MCP->>MCP: Await semaphore, check membership and resolve specs
    MCP->>POOL: run_in_threadpool [AnyIO copy_context -> tool_eid]
    POOL->>POOL: mcp_param_default_applied / mcp_execution_variables_merged / creating RequestService execution_id=tool_eid
    POOL->>POOL: retry_policy_resolved / http_attempt / request_complete execution_id=tool_eid
    POOL-->>MCP: ExecutionResult
    MCP->>MCP: (if masked) mcp_response_masking_applied ... execution_id=tool_eid
    MCP->>ACT: new_call_tool(..., execution_id=tool_eid) -> append(entry)
    ACT->>ACT: child INFO mcp_activity_recorded ... execution_id=tool_eid
    ACT->>IPC: on_append -> ACTIVITY_RECORDED(execution_id=tool_eid, entry=to_dict())
    IPC->>SUP: _apply_ipc_message -> optional_execution_context(tool_eid) -> on_activity
    SUP->>ACT: parent INFO mcp_activity_recorded ... execution_id=tool_eid
    MCP->>MCP: finally: reset ContextVar back to outer worker_eid (or None)
```

### Module Responsibilities & Interfaces

#### 1. `pypost/core/mcp_server_impl.py` (`<= 407` LOC, Qt-free)

- **Operation-start lifecycle in `MCPServerImpl.call_tool`**:
  ```python
  async def call_tool(self, name: str, arguments: dict) -> List[Any]:
      with execution_context():
          log_mcp_tool_call_started(name, self.tools_map.get(name), len(arguments or {}))
          async with self._call_tool_semaphore:
              return await self._call_tool_inner(name, arguments)
  ```
  - Always mints a fresh 16-hex `execution_id` per inbound tool call, intentionally overriding any
    outer process-mode worker-start `worker_eid` inherited from `_run_uvicorn`.
  - `execution_context()` guarantees deterministic `ContextVar.reset(token)` in `finally` on normal
    return, `ValueError`, `McpArgumentValidationError`, unhandled `Exception`, or
    `asyncio.CancelledError`.
  - Concurrent `call_tool` coroutines run in separate `asyncio.Task` contexts (up to
    `DEFAULT_MAX_CONCURRENT_MCP_CALLS = 4`), so sibling calls receive distinct IDs with zero
    bleeding.
  - `await run_in_threadpool(self._execute_request_sync, ...)` and
    `await run_in_threadpool(execute_websocket_probe, ...)` copy the active `ContextVar` snapshot
    one-way into the worker thread, propagating `execution_id` transparently to `RequestService`,
    `HTTPClient`, and `execute_websocket_probe` without altering `ExecuteRequestProtocol` or
    `HTTPClientProtocol`.
- **Call-start emission in `call_tool`**:
  - Use a non-raising map lookup for metadata. Log once before waiting for a permit.
    The inner dispatcher still checks membership and resolves specs after admission.
    The helper uses placeholders for unknown names and never includes raw argument values.
- **Four enriched in-scope log sites** (all lazy `%` formatting, `execution_id=%s` fed by
  `execution_id_or_dash()`, existing event names / levels / redaction preserved):
  1. `mcp_response_masking_applied method=%s tool=%s selector_count=%d execution_id=%s` (`DEBUG`)
  2. `mcp_param_default_applied method=%s param=%s default_applied=true default_type=%s execution_id=%s` (`INFO`)
  3. `mcp_execution_variables_merged env_var_count=%d hidden_key_count=%d mcp_arg_count=%d defaults_applied_count=%d execution_id=%s` (`DEBUG`)
  4. `MCPServerImpl: creating RequestService for MCP call execution_id=%s` (`DEBUG`; legacy prefix
     preserved for `PYPOST-1659`)
- **Unchanged log site**: `MCPServerImpl: using injected TemplateService id=%d` (`:127`, server
  construction only, not a tool call).

##### Exact Line-by-Line LOC Budget for `pypost/core/mcp_server_impl.py`

Current measured LOC: **403** / `FILE_CAPS` cap: **407** (all lines `<= 100` chars per `.flake8`):

| Location (current lines) | Edit | Before | After | Delta | Max Line Len |
| --- | --- | ---: | ---: | ---: | ---: |
| Imports (`:16-34`) | Add `from pypost.core.execution_context import execution_context, execution_id_or_dash` | 0 | 1 | `+1` | 82 |
| Imports (`:30-34`) | Add `log_mcp_tool_call_started,` to `mcp_observability` import | 0 | 1 | `+1` | 30 |
| `call_tool` (`:150-152`) | Wrap semaphore and dispatch in `with execution_context():` | 3 | 4 | `+1` | 65 |
| `call_tool` | Log before waiting for a permit | 0 | 1 | `+1` | 88 |
| `validate_environment_overrides` (`:197-199`) | Compact 3-line call onto 1 line | 3 | 1 | `-2` | 94 |
| `hidden_fields` ternary (`:208-212`) | Compact 5-line conditional expression onto 1 line | 5 | 1 | `-4` | 98 |
| `mcp_response_masking_applied` (`:222-227`) | Append `execution_id=%s`, pack args on 1 line | 6 | 4 | `-2` | 99 |
| Supplier setters (`:251-264`) | Compact 3 multi-line `def set_*_supplier(...)` headers to 1 line each | 12 | 6 | `-6` | 93 |
| `mcp_param_default_applied` (`:285-291`) | Append `execution_id=%s`, pack args on 1 line | 7 | 5 | `-2` | 97 |
| `mcp_execution_variables_merged` (`:297-304`) | Append `execution_id=%s`, pack fmt & args cleanly | 8 | 6 | `-2` | 82 |
| `_create_request_service` (`:318-322`) | Append `execution_id=%s` (`+3`) and compact `return RequestService(...)` (`-3`) | 5 | 5 | `0` | 93 |
| **Total** | **Net delta across `pypost/core/mcp_server_impl.py`** | **403** | **389** | **`-14`** | **`<= 99`** |

Result: **389 LOC <= 407 LOC** (**18 lines of headroom**, zero `FILE_CAPS` raise, zero semantic
change, zero flake8 line-length issues).

#### 2. `pypost/core/mcp_observability.py` (uncapped, Qt-free)

- Import `RequestData` and `WebSocketConnection` from the same model modules as the dispatcher.
- **Imports**: `from pypost.core.execution_context import execution_id_or_dash, get_execution_id`.
- **New public helper `log_mcp_tool_call_started`**:
  ```python
  def log_mcp_tool_call_started(
      tool_name: str,
      item: RequestData | WebSocketConnection | None,
      mcp_arg_count: int,
  ) -> None:
      """Emit a DEBUG call-start log carrying safe scalar metadata and execution_id."""
      if item is None:
          tool_name, transport, method = "-", "-", "-"
      elif isinstance(item, WebSocketConnection):
          transport, method = "websocket", "WEBSOCKET"
      else:
          transport, method = "http", item.method
      logger.debug(
          "mcp_tool_call_started tool=%s transport=%s method=%s mcp_arg_count=%d execution_id=%s",
          tool_name,
          transport,
          method,
          mcp_arg_count,
          execution_id_or_dash(),
      )
  ```
  Logs safe scalar metadata only — never raw argument values, environment variables, or secrets.
- **Updated `record_mcp_call_outcome`**: passes `execution_id=get_execution_id()` to
  `McpActivityEntry.new_call_tool(...)`, covering `"success"`, `"error"`, and `"validation_error"`
  outcomes.
- **Updated `record_mcp_validation_failure`**: appends `execution_id=%s` fed by
  `execution_id_or_dash()` to `WARNING mcp_argument_validation_failed`, preserving all existing
  fields, log level, and redaction guarantees.

#### 3. `pypost/core/mcp_activity_log.py` (uncapped, Qt-free)

- **Imports**: `from pypost.core.execution_context import execution_id_or_dash, get_execution_id`.
- **`McpActivityEntry` dataclass (`frozen=True`)**:
  - Add trailing optional field `execution_id: str | None = None`.
  - Default `None` keeps every direct constructor call (`MCPProxyServerImpl`, `new_list_tools`,
    UI tests, characterization tests) 100% backward-compatible.
- **`to_dict(self) -> dict[str, Any]`**:
  - Emits `"execution_id": self.execution_id` (JSON-safe `str | None`).
  - Automatically carried through `mcp_worker_ipc.encode_activity_entry(entry)`.
- **`from_dict(cls, data: Mapping[str, Any]) -> McpActivityEntry`**:
  - Parses optional `"execution_id"` defensively:
    ```python
    raw_execution_id = data.get("execution_id")
    execution_id = (
        raw_execution_id.strip() or None
        if isinstance(raw_execution_id, str)
        else None
    )
    ```
  - Missing keys, `None`, blank strings, and non-string values (`int`, `bool`, `list`, `dict`)
    deserialize cleanly to `execution_id=None`.
  - Automatically decoded through `mcp_worker_ipc.decode_activity_entry(payload)`.
- **`new_call_tool(...)`**:
  - Adds optional keyword-only parameter `execution_id: str | None = None`.
  - Resolves explicit non-blank string first, else active context (`get_execution_id()`), else
    `None`:
    ```python
    raw_eid = execution_id.strip() if isinstance(execution_id, str) else None
    resolved_eid = raw_eid or get_execution_id()
    ```
  - Callers omitting `execution_id` (including `websocket_mcp_tools.execute_websocket_probe`)
    automatically inherit the active tool call's `execution_id` without any code changes.
- **`McpActivityLog.append(self, entry: McpActivityEntry) -> None`**:
  - Appends `execution_id=%s` to `INFO mcp_activity_recorded`, fed by
    `execution_id_or_dash(entry.execution_id)`:
    - Resolves `entry.execution_id` first (stripped if non-blank), then active `ContextVar`
      (`get_execution_id()`), then `"-"` when both are unbound.
  - Invokes `self._on_append(entry)` while still inside the caller's active `execution_context()`.
    In process mode, `mcp_worker_process._build_impl` sends
    `make_message("ACTIVITY_RECORDED", execution_id=get_execution_id(), entry=encode_activity_entry(entry))`,
    placing `call_eid` on both the IPC envelope and the serialized `entry` dict.
- **Unchanged log site**: `mcp_activity_cleared` (`:191`, UI ring-buffer clear, not a tool call).

#### 4. Process-Mode `ACTIVITY_RECORDED` & Test Harness Wiring

No edits to `pypost/core/mcp_worker_process.py`, `pypost/core/mcp_process_supervisor.py`, or
`pypost/core/mcp_worker_ipc.py` are needed — `PYPOST-1744` already wired both ends:

1. Child worker (`_build_impl:485-493`): `on_append` forwards `execution_id=get_execution_id()`
   and `entry=encode_activity_entry(entry)` over the `Pipe`.
2. Parent supervisor (`_apply_ipc_message:804-837`): extracts `msg_eid = message_execution_id(message)`,
   prefers `activity_eid = msg_eid or record_eid` (so `tool_eid` beats `worker_eid`), decodes
   `entry = decode_activity_entry(raw_entry)` (now carrying `entry.execution_id == tool_eid`), and
   invokes `on_activity(instance_id, entry)` inside `with optional_execution_context(activity_eid):`.
3. Test-only spawn log capture (`tests/test_mcp_tool_call_execution_id_propagation.py`):
   - Top-level picklable function `_worker_main_capture_logs(conn: Any, log_file: str) -> None`
     attaches a `logging.FileHandler(log_file, encoding="utf-8")` formatted as
     `"%(name)s %(levelname)s %(message)s"` to the root logger at `logging.DEBUG` and delegates to
     unmodified `worker_main(conn)` inside `try ... finally` (flushing, removing, and closing the
     handler before process exit).
   - Thin proxy `_LogCapturingSpawnContext(real_ctx, log_file)` assigned to `supervisor._ctx`
     delegates `Pipe(...)` directly and wraps `Process(target=..., args=..., ...)` to launch
     `target=_worker_main_capture_logs, args=(args[0], str(log_file))`.
   - After driving a live HTTP MCP tool call via `anyio.run(_mcp_call_tool, ...)` and waiting on a
     bounded `threading.Event` for the parent `on_activity` callback, `supervisor.stop_worker(...)`
     joins the child process so `worker.log` is completely flushed before assertions parse it.

### Architectural Patterns & Justification

- **Ambient Context Propagation (`contextvars`) with Operation-Start Override**: matches PyPost's
  established `PYPOST-1742`–`PYPOST-1745` pattern (`D-2`), keeps `ExecuteRequestProtocol` and
  `HTTPClientProtocol` signatures 100% stable, isolates concurrent async tool calls automatically,
  and cleanly separates per-call `tool_eid` from outer process-mode `worker_eid` via
  `execution_context()`.
- **Observability Delegation Pattern**: keeping `log_mcp_tool_call_started` in uncapped
  `mcp_observability.py` preserves cohesion with `record_mcp_call_outcome` and
  `record_mcp_validation_failure` while keeping `mcp_server_impl.py` 18 lines below its 407 LOC
  `FILE_CAPS` ceiling.
- **Additive Backward-Compatible Serialization**: adding `execution_id: str | None = None` as the
  final dataclass field with defensive `from_dict()` parsing preserves every existing caller, IPC
  message shape (`MSG_V = 1`), and characterization test unchanged.

### Complete Event Inventory Verification (7 In-Scope, 2 Unchanged)

| # | Module | Event | Level | Scope | Format Contract |
| --- | --- | --- | --- | --- | --- |
| 1 | `mcp_observability.py` | `mcp_tool_call_started` | DEBUG | **New (in-scope)** | `mcp_tool_call_started tool=%s transport=%s method=%s mcp_arg_count=%d execution_id=%s` |
| 2 | `mcp_server_impl.py` | `mcp_response_masking_applied` | DEBUG | **In-scope** | Append `execution_id=%s` (`execution_id_or_dash()`) |
| 3 | `mcp_server_impl.py` | `mcp_param_default_applied` | INFO | **In-scope** | Append `execution_id=%s` (`execution_id_or_dash()`) |
| 4 | `mcp_server_impl.py` | `mcp_execution_variables_merged` | DEBUG | **In-scope** | Append `execution_id=%s` (`execution_id_or_dash()`) |
| 5 | `mcp_server_impl.py` | `MCPServerImpl: creating RequestService for MCP call` | DEBUG | **In-scope** | Append `execution_id=%s` (keep legacy prefix for `PYPOST-1659`) |
| 6 | `mcp_observability.py` | `mcp_argument_validation_failed` | WARNING | **In-scope** | Append `execution_id=%s` (`execution_id_or_dash()`) |
| 7 | `mcp_activity_log.py` | `mcp_activity_recorded` | INFO | **In-scope** | Append `execution_id=%s` (`execution_id_or_dash(entry.execution_id)`) |
| — | `mcp_server_impl.py` | `MCPServerImpl: using injected TemplateService id=%d` | DEBUG | Unchanged | Server construction time, not a tool call |
| — | `mcp_activity_log.py` | `mcp_activity_cleared` | INFO | Unchanged | UI/operator ring-buffer clear, not a tool call |

### Step 8 Final Epic AC-5 Completeness Checklist (`doc/dev/logging.md`)

Step 8 must update and verify every item below in `doc/dev/logging.md`:

1. **Top-level INFO example (`doc/dev/logging.md:52`)**: update the `mcp_activity_recorded` example
   line to include trailing `execution_id=a1b2c3d4e5f60718` so the canonical example matches live
   output.
2. **`## Execution Identifiers` intro (`:69-74`)**: update the summary paragraph to state all four
   operational chains (`PYPOST-1743`, `PYPOST-1744`, `PYPOST-1745`, `PYPOST-1746`) are implemented
   and remove the stale `"land separately in PYPOST-1746"` sentence.
3. **`### Operation starts` table (`:145-150`)**: mark **MCP tool call** as
   `` `PYPOST-1746` (implemented) `` so all four operation starts show `(implemented)`.
4. **Cross-reference in `### MCP worker IPC and supervisor chain (PYPOST-1744)` (`:285-288`)**:
   update the downstream `PYPOST-1746` note from future tense ("belong to") to a link to the new
   `### MCP tool-call chain (PYPOST-1746)` subsection.
5. **New subsection `### MCP tool-call chain (PYPOST-1746)`** (inserted after
   `### Git library operations and subprocess spawns (PYPOST-1745)`):
   - Document per-call minting in `MCPServerImpl.call_tool` (`with execution_context():`),
     overriding outer process-mode `worker_eid` and resetting in `finally`.
   - Document AnyIO `run_in_threadpool` one-way `contextvars` propagation into `RequestService`,
     `HTTPClient` (zero protocol signature changes), and `execute_websocket_probe`.
   - Document `McpActivityEntry.execution_id: str | None = None`, `to_dict()` / `from_dict()`
     backward compatibility, `new_call_tool()` context inheritance, `mcp_activity_recorded`
     resolution order (`entry.execution_id` → active context → `"-"`), and process-mode
     `ACTIVITY_RECORDED` IPC forwarding.
   - List all 7 in-scope events, the 2 intentionally unchanged non-tool-call events, secret-safety
     rules (counts/types/tool names only), and the downstream `TD-12` (`PYPOST-1669`) boundary on
     HTTP failure events.
6. **Domain Event Catalog `### MCP` (`:640`, `:793-794`)**:
   - Update `mcp_activity_recorded` row (`:640`) key fields to include `execution_id`.
   - Add `#### MCP tool-call dispatch and observability (PYPOST-1746)` table listing all 6
     `mcp_server_impl` and `mcp_observability` tool-call events (`mcp_tool_call_started`,
     `mcp_response_masking_applied`, `mcp_param_default_applied`,
     `mcp_execution_variables_merged`, `MCPServerImpl: creating RequestService for MCP call`,
     `mcp_argument_validation_failed`) with levels, key fields, and module names.
   - Update line `:793-794` ("remain owned by `PYPOST-1746`") to reference the new MCP tool-call
     catalog subsection.
7. **Final Epic AC-5 audit sweep**: verify zero remaining stale pending/future references to
   `PYPOST-1746` anywhere in `doc/dev/logging.md`, and verify all four chains (`GUI HTTP send`,
   `MCP worker start`, `Library / Git operation`, `MCP tool call`), `MSG_V = 1` IPC envelope field,
   `McpActivityEntry.execution_id`, and catalog tables are complete and internally consistent.

### Make-Only Verification Strategy

Per `AGENTS.md`, all verification executes exclusively through `make` targets (never raw `pytest`,
`flake8`, `mypy`, or `pip`):

| Command | Gate Purpose |
| --- | --- |
| `make verify-ai-tasks` | Verify `ai-tasks/PYPOST-1746/` artifact structure and integrity |
| `make lint` | Verify `flake8` (100-char line limit, `T201` no-`print`) and Markdown/doc linting |
| `make check` | Combined quality gate: `lint`, `check-complexity`, `test`, and `verify-ai-tasks` |
| `make typecheck` | Verify `mypy` against `mypy-baseline.json` (`175` baseline, `+0` new errors) |
| `make check-baseline-metrics` | Verify `FILE_CAPS` (`mcp_server_impl.py <= 407` LOC, `+0` cap raises) |

---

## Q&A

**Q: Why must `MCPServerImpl.call_tool` use `execution_context()` instead of
`ensure_execution_context()`?**
A: In process mode, `_run_uvicorn` (`pypost/core/mcp_worker_process.py:95`) runs the uvicorn event
loop inside `with optional_execution_context(worker_eid):`. If `call_tool` used
`ensure_execution_context()`, every inbound tool call would inherit and reuse `worker_eid` instead
of minting a distinct per-call identifier. Calling `with execution_context():` unconditionally
mints a fresh 16-hex `tool_eid` (`tool_eid != worker_eid`) for every inbound tool call and
deterministically restores the outer `worker_eid` (or `None` in thread mode) in `finally`.

**Q: Does adding `"execution_id"` to `McpActivityEntry.to_dict()` break any existing tests or
process-mode IPC consumers?**
A: No. `tests/test_mcp_activity_log.py` inspects individual dict keys rather than asserting exact
key sets, and `tests/test_mcp_worker_main_characterization.py:1119` compares against
`encode_activity_entry(entry)` dynamically. `from_dict()` safely defaults missing, `None`, blank,
or non-string `"execution_id"` values to `None`, preserving backward compatibility with legacy
serialized entries and `MSG_V = 1` IPC.

**Q: Why emit the start event before acquiring the semaphore?**

A queued call can be cancelled before dispatch. Early binding and logging preserve its ID and
restore the caller context on cancellation. Unknown tools emit a start with placeholders before
the dispatcher raises its existing error. No argument contents or untrusted names are logged.

**Q: How does the process-mode correlation test avoid depending on `PYPOST-1660` or adding test
hooks to production code?**
A: `worker_main` (`pypost/core/mcp_worker_process.py:179`) calls `logging.basicConfig(level=logging.WARNING)`
without `force=True`, which is a stdlib no-op when the root logger already has a handler. The test
spawns a real `multiprocessing` `"spawn"` child via a picklable module-level wrapper
`_worker_main_capture_logs(conn, log_file)` that attaches a `DEBUG` `FileHandler` before calling
unmodified `worker_main(conn)`.
