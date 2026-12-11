# PYPOST-1720: Decompose `worker_main` into per-message IPC dispatch handlers

## Goals

Epic [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) (audit PYPOST-1616 finding
`F-P1-003`, P1 — High) requires every product function to stay below `CC 15` and at `ND <= 3`.
`worker_main` (`pypost/core/mcp_worker_process.py:149`, span 149–357, 209 LOC, `CC 45`, `ND 5`)
is hotspot row 3 (`DCF-3`). It is the control loop of the process-mode MCP worker: it receives
the supervisor's IPC commands (start serving, update tools and variables, heartbeat, stop, test
debug opcodes) and answers them. One 209-line body with seven message branches makes the worker
protocol hard to review and to extend (PYPOST-1661 must add a message type here).

Business value: maintainers can change or add one IPC message without reading the whole loop,
while the supervisor, MCP clients, and operators see exactly the same replies, served tools, and
logs. This is a behaviour-preserving refactor only.

**Implementation language**: Python.

## User Stories

- As a **maintainer**, I want one small handler per IPC message type, so that I can change or
  add a message (PYPOST-1661) in isolation.
- As a **reviewer**, I want `make check-complexity` to prove the limits, so that I do not have
  to count branches by hand.
- As the **process supervisor** (and the user running a process-mode MCP server), I want the
  same replies, timing contract, and logs as before, so that the refactor is invisible.

## Definition of Done

AC-n map 1:1 to the Jira acceptance criteria.

- **AC-1 — Complexity limits proven.** `worker_main` and every helper extracted from it
  (closures and methods included) measure `CC < 15` and `ND <= 3` with
  `make check-complexity`. In `function-complexity-caps.toml` the `worker_main` cap is lowered
  to its new measured value and every extracted helper is registered; the
  `worker_main.<locals>._send_ipc` key is renamed or removed if that closure moves or
  disappears. The helper list from
  `make complexity-report MODULE=pypost/core/mcp_worker_process.py` is recorded in the
  roadmap. PYPOST-1717 is merged, so the "unverifiable — no make target" fallback (FR-11) does
  not apply.
- **AC-2 — Behaviour pinned before and after.** Characterization tests (fake connection, no
  real subprocess) cover per-message IPC replies and the start / stop / exit handshake:
  `START` starts the serving thread once; `UPDATE_*` → `ACK`; `HEARTBEAT` → `HEARTBEAT_PONG`
  with nonce; `STOP` → `EXITED` + loop exit + `close`; version rejection before and after
  `START`; `UPDATE_TOOLS` failure → `WORKER_ERROR`; `DEBUG_*` gated vs allowed; EOF → exit.
  They are added before the refactor, pass on the original code, and pass unchanged after it.
  The 2 covering files (`test_mcp_ipc_protocol_version_repro.py`,
  `test_pypost_1563_failing_repro.py`) and the callers `spawn_worker` / `_attempt_restart`
  (through the supervisor suites) pass unchanged.
- **AC-3 — No visible change.** Public signatures, signals, log event names, and IPC messages
  of `mcp_worker_process` are unchanged.
- **AC-4 — Quality gates.** `make lint`, `make typecheck`, and `make check-baseline-metrics`
  exit 0; `make test` has no new failures; mypy-baseline totals and `FILE_CAPS` values do not
  increase.
- **AC-5 — Test hygiene.** New or changed tests use `@pytest.mark.timeout` and bounded waits
  (`do-testing`).
- **AC-6 — Ordering recorded.** The roadmap records that PYPOST-1717 (DCF-7, soft) was met and
  the coordination with PYPOST-1660 (logging setup) and PYPOST-1661 (metrics over IPC), both
  To Do and not blockers.

## Task Description

### Problem

`worker_main` holds five pieces of local mutable state (`store`, `impl`, `hang_mode`,
`stop_flag`, `serve_thread`) plus a send lock, a `_send_ipc` closure, a poll / receive loop,
a version gate with two outcomes, an `if/elif` chain over 7 message types (the `START` branch
alone builds the snapshot store, proxy settings, template service, activity log, server
implementation, and serving thread), and an outer `try / except / finally`.

### Scope

- `pypost/core/mcp_worker_process.py`: split `worker_main` into private helpers (see Step 2;
  reference plan in `ai-tasks/PYPOST-1672/20-architecture.md` § DCF-3).
- New `tests/test_mcp_worker_main_characterization.py` (Jira "Affected files").
- `function-complexity-caps.toml`: `worker_main` cap lowered, helpers registered, the
  `_send_ipc` key updated, each change with a ticket / measured value / reason comment
  (`doc/dev/function_complexity_gate.md` § Refactoring a Registered Function).

### Out of Scope

- Any behaviour change, bug fix, or new feature. A bug found during the refactor becomes a
  separate Jira issue.
- Replacing `logging.basicConfig` (PYPOST-1660), metrics over IPC (PYPOST-1661), adding
  `exc_info` to the `mcp_worker_update_tools_failed` ERROR (PYPOST-1654 `TD-9`, audit lists it
  at old `:280`), narrowing broad catches (PYPOST-1655 `TD-10` lists no site in this module;
  Jira says it may adjust catches later).
- `_run_uvicorn`, `_SnapshotStore`, `_debug_ipc_allowed`, `mcp_worker_ipc.py`, the supervisor.
- The frozen gate fixture `tests/fixtures/complexity/mcp_worker_process_worker_main.py.txt`
  and `tests/test_check_function_complexity.py` (they pin the gate, not this module).
- Other DCF children and their registry entries; new log events or metrics.

### Functional Requirements

- **FR-1 — Helpers.** Session state, sending, receiving, the version gate, dispatch, and one
  handler per message type live in private helpers / a private class in the same module, placed
  after `worker_main`. `worker_main` keeps its name, signature `(conn: Any) -> None`, docstring,
  return / raise contract, and stays a picklable module-level spawn target. The module stays
  Qt-free.
- **FR-2 — Limits.** `worker_main` and every new helper measure `CC < 15` and `ND <= 3` with
  `make check-complexity`. Branches in lambdas count toward the enclosing function.
- **FR-3 — Registry update.** Lower the `worker_main` cap to its measured value; register each
  helper at its measured value (`cc <= 14`, `nd <= 3`); rename or remove the `_send_ipc` key if
  it moves. Caps are never raised; only this child's keys are touched.
- **FR-4 — Setup and sending.** `logging.basicConfig(level=logging.WARNING)` stays the first
  statement. Every reply goes through one sender that holds one `threading.Lock` per worker
  (shared with the serving thread and the activity-log callback), calls `conn.send(payload)`,
  and swallows only `BrokenPipeError`, `OSError`, `EOFError`; any other exception from `send`
  propagates.
- **FR-5 — Loop and receive (in this order per iteration).**
  - Hang mode: `time.sleep(3600)` and loop again; no further `poll` / `recv` ever happens.
  - `conn.poll(0.2)` false → loop again. Otherwise `message = conn.recv()`.
  - `EOFError`, `OSError`, or `BrokenPipeError` from `poll` or `recv` → leave the loop normally
    (no reply, no log). Any other exception goes to the fatal path (FR-9).
  - A non-`dict` message is skipped silently (no version check, no reply, no log).
- **FR-6 — Version gate.** `validate_message_version(message)` runs before type dispatch on
  every dict. On `McpProtocolVersionError`, log the WARNING of FR-10, then: if no snapshot store
  exists yet (no `START` accepted), send `START_FAILED` with
  `message=f"Incompatible IPC protocol version: {exc}"` and leave the loop; otherwise send
  `WORKER_ERROR` with the same message text and continue.
- **FR-7 — Dispatch.** Type is `message_type(message)`. Unknown types (including missing type
  `""`, and reply types such as `ACK`) are ignored silently: no reply, no log.
  - `START`: ignored if a store exists (no reply, no second thread). Else, in order: store from
    `dict(variables or {})`, `set(hidden_keys or [])`, `set(overridable_keys or [])`; tools
    `decode_tools(list(tools or []))`; `host = str(host or "127.0.0.1")`,
    `port = int(port or 0)`; `MCPProxyServerImpl` iff `server_type == "proxy"`, else
    `MCPServerImpl`; proxy only: `upstream_url=str(upstream_url or "")`,
    `upstream_transport=message.get("upstream_transport", "streamable_http")` (no `or`),
    `headers=dict(headers or {})`, `timeout=float(message.get("timeout", 30.0))`; a new
    `TemplateService()`; a new `McpActivityLog` whose `on_append` sends `ACTIVITY_RECORDED`
    with `entry=encode_activity_entry(entry)`; the DEBUG log of FR-10; the implementation built
    with `name=str(name or "pypost-mcp-worker")`, suppliers returning fresh copies
    (`dict` / `set` / `set`) of the **current** snapshot at call time, the template service,
    the activity log, and the proxy settings; `register_tools(tools)` only for
    `MCPServerImpl`; one daemon `threading.Thread(target=_run_uvicorn,
    args=(impl, host, port, stop_flag, sender))` started. No reply from the loop itself
    (`STARTED` / `START_FAILED` come from `_run_uvicorn`). An exception in any of these steps
    goes to the fatal path.
  - `UPDATE_TOOLS`: ignored if no implementation exists. Else `decode_tools`, `register_tools`
    only for `MCPServerImpl` (proxy: decode only), then `ACK` with
    `correlating="UPDATE_TOOLS"`. Any `Exception` in that block (including one from the `ACK`
    send that the sender does not swallow): ERROR log of FR-10 with
    `type(exc).__name__`, then `WORKER_ERROR` with
    `message=f"update_tools failed: {err_name}"`; the loop continues.
  - `UPDATE_VARIABLES`: ignored if no store. Else `store.update(dict(...), set(...), set(...))`
    (same `or` defaults as `START`), the DEBUG log of FR-10, then `ACK` with
    `correlating="UPDATE_VARIABLES"`. Exceptions go to the fatal path.
  - `HEARTBEAT`: always (also before `START`) `HEARTBEAT_PONG` with
    `nonce=message.get("nonce")` (`None` when absent).
  - `STOP`: set `stop_flag["stop"] = True`; if `stop_flag["server"]` is not `None`, set its
    `should_exit = True`; if a serving thread exists, `join(timeout=1.5)`; send `EXITED`; leave
    the loop. Works before `START` too (`EXITED`, no join). The `if hang_mode` guard is
    unreachable today (hang mode never receives); STOP is never processed in hang mode.
  - `DEBUG_ABORT` / `DEBUG_HANG`: when `PYPOST_MCP_ALLOW_DEBUG_IPC` is not exactly `"1"`
    (read at each message), log the WARNING of FR-10 and continue. Allowed: `DEBUG_ABORT` calls
    `os._exit(1)` (no reply, no `close`); `DEBUG_HANG` enters hang mode (no reply; the serving
    thread keeps running).
- **FR-8 — Normal exit.** Leaving the loop (EOF, version rejection before `START`, `STOP`)
  returns `None`; `conn.close()` runs once in `finally` and any `Exception` from it is
  swallowed.
- **FR-9 — Fatal path.** Any other `Exception` escaping the loop: `logger.exception`
  `mcp_worker_fatal`, then `WORKER_ERROR` with `message="fatal worker error"` (any `Exception`
  from that send swallowed), then the original exception is re-raised; `conn.close()` still
  runs. `BaseException` subclasses (for example `KeyboardInterrupt`) skip the log and reply but
  still close.
- **FR-10 — Log call sites preserved verbatim** (format strings, levels, argument order; one
  call site each; logger `pypost.core.mcp_worker_process`):
  - `:186` WARNING `"mcp_worker_ipc_version_rejected received_v=%s supported=%s error=%s"`
    with `getattr(exc, "received_v", None)`, `getattr(exc, "supported_versions", None)`, `exc`.
  - `:247` DEBUG `"mcp_worker_template_service_initialized server_type=%s"` with `"proxy"` or
    `"local"`, after the activity log is created and before the implementation is built.
  - `:282` ERROR `"mcp_worker_update_tools_failed error=%s"` with the exception class name only
    (no `exc_info`), before the `WORKER_ERROR` reply.
  - `:301` DEBUG `"mcp_worker_variables_updated variable_count=%d hidden_count=%d"` with the
    sizes after the update, before the `ACK`.
  - `:330` / `:339` WARNING `"mcp_worker_debug_opcode_rejected opcode=DEBUG_ABORT"` /
    `"mcp_worker_debug_opcode_rejected opcode=DEBUG_HANG"` (literal strings, no arguments).
  - `:347` `logger.exception("mcp_worker_fatal")` on the outermost handler.
  - `:151` `logging.basicConfig(level=logging.WARNING)` stays first (PYPOST-1660 rebases).
- **FR-11 — Fallback.** If `make check-complexity` were unavailable, AC-1 would be recorded as
  "unverifiable — no make target" with the changed functions listed. Not expected: PYPOST-1717
  is merged.
- **FR-12 — Equivalence evidence.** The characterization tests (AC-2 plus the gaps in
  § Existing Test Coverage) pass on the original code before any production edit and pass
  unchanged after it, together with the covering files.

### Non-Functional Requirements

- **NFR-1 — No behaviour change**: same replies (type, payload keys and values) in the same
  order and count, same collaborator calls in the same order, same logs, same exceptions.
- **NFR-2 — Make-only**: all checks run through `make` targets (`AGENTS.md`).
- **NFR-3 — No regressions in gates**: mypy-baseline totals and `FILE_CAPS` do not increase;
  module LOC growth stays within its file cap.
- **NFR-4 — Process isolation**: the module stays Qt-free and `worker_main` stays picklable
  for the `spawn` context; per-worker state stays per call (no module-level mutable state).
- **NFR-5 — Thread safety**: the serving thread and the activity-log callback keep sharing the
  one send lock; no new lock and no send outside it.
- **NFR-6 — Security**: logs keep carrying only counts, class names, and version fields;
  variable values and headers are never logged (pinned by
  `test_worker_debug_logs_are_secret_free`).

### Main Entities (business view)

- **Supervisor**: the parent process that sends commands and watches replies and heartbeats.
- **IPC command**: a versioned message (`START`, `UPDATE_TOOLS`, `UPDATE_VARIABLES`,
  `HEARTBEAT`, `STOP`, `DEBUG_ABORT`, `DEBUG_HANG`).
- **IPC reply**: `ACK` (with `correlating`), `HEARTBEAT_PONG` (with `nonce`), `EXITED`,
  `WORKER_ERROR` / `START_FAILED` (with `message`), `ACTIVITY_RECORDED` (with `entry`).
- **Variable snapshot**: variables, hidden keys, overridable keys owned by the worker.
- **Server implementation**: local MCP server or proxy to an upstream MCP server.

### Use Cases

1. The supervisor starts a local server: the worker builds it, starts serving, and the serving
   thread reports `STARTED`.
2. Variables change in the UI: the worker replaces its snapshot, replies `ACK`, and the next
   tool call resolves templates with the new values.
3. The supervisor sends a heartbeat: the worker answers with the same nonce.
4. A message with an unsupported protocol version arrives before start: the worker replies
   `START_FAILED` and exits; after start: `WORKER_ERROR` and keeps serving.
5. A test enables debug IPC and sends `DEBUG_HANG`: the worker stops answering, so the
   supervisor's watchdog kills it.

### Existing Test Coverage

- In-process, `MagicMock` connection (`test_mcp_ipc_protocol_version_repro.py:293`, `:314`):
  version rejection before `START` (`START_FAILED`, one send, log fields) and after `START`
  (`WORKER_ERROR`, then EOF exit).
- In-process, thread + real `Pipe`, `_run_uvicorn` patched (`test_pypost_1563_failing_repro.py`
  `_run_worker_start_and_capture` at `:89`, used by 4 tests; and `:447`): `START` builds the
  proxy / local implementation with a worker-local `TemplateService`; `STOP` → `EXITED`;
  `UPDATE_VARIABLES` → `ACK` and the two DEBUG logs without secrets.
- Real subprocess (`test_mcp_ipc_protocol_version_repro.py:94`, `:146`): `START_FAILED` and exit;
  `WORKER_ERROR` then `HEARTBEAT_PONG` with nonce.
- Indirect, through supervisor-spawned processes: `test_mcp_process_isolation_repro.py`,
  `test_mcp_ipc_heartbeat_watchdog_repro.py`, `test_mcp_process_tool_refresh_repro.py`,
  `test_mcp_process_autorestart_repro.py`, `test_mcp_process_resource_limits_repro.py`,
  `test_mcp_process_stress_10x.py` (all in `make test`; no `slow` marker).
- Gate only: `tests/test_check_function_complexity.py` measures a frozen copy.
- **Gaps** (characterization covers them first, in-process): `UPDATE_TOOLS` `ACK`, local
  `register_tools` vs proxy decode-only, failure → ERROR log + `WORKER_ERROR`, ignored before
  `START`; `UPDATE_VARIABLES` ignored before `START` and late-bound suppliers; `HEARTBEAT`
  before `START` and without nonce; duplicate `START` (one thread, no reply); `STOP` before
  `START`, `should_exit` set, `join(timeout=1.5)`; unknown type, missing type, non-dict
  (silent); `DEBUG_*` gated (WARNING, continue) vs allowed (`os._exit(1)` patched; hang mode
  stops receiving); `OSError` / `BrokenPipeError` from `poll` and `recv`, and EOF from `poll`
  → return (EOF from `recv` is already reached by `test_mcp_ipc_protocol_version_repro.py:314`);
  `close()` on every exit and swallowed `close` errors; fatal path (log, `WORKER_ERROR`,
  re-raise, `close`); send errors swallowed vs propagated; `ACTIVITY_RECORDED` from the
  activity-log callback; START defaults (`host`, `port`, `name`, proxy settings).
- **Testability without a subprocess**: call `worker_main` directly in the test thread with a
  fake connection (scripted `poll` / `recv` ending in `EOFError`, recorded `send`, counted
  `close`); patch `_run_uvicorn` or `threading.Thread`, the implementation classes, and
  `os._exit` (raise a sentinel); bound hang mode by patching `time.sleep` to raise. Every test
  ends deterministically, so no real process, port, or uvicorn is needed.

### Risks

- **Late binding of suppliers**: suppliers must read the snapshot at call time; capturing
  `store.variables` at `START` breaks `UPDATE_VARIABLES` (pinned by the 1563 suite).
- **Version-gate condition**: "before `START`" means "no store"; switching to "no impl" or
  "no thread" changes outcomes only on failure paths but must stay as is.
- **Send-lock sharing**: a handler or the serving thread using a different sender or lock would
  allow interleaved pickles on the pipe.
- **Exit semantics**: `os._exit` skips `finally`; hang mode never reads; `STOP` joins before
  replying. A dispatch table that returns `STOP` must not alter these paths.
- **Broad catches (PYPOST-1654 overlap)**: `except Exception` in `UPDATE_TOOLS`,
  the outer fatal handler, its inner send guard, and the `close` guard stay broad with the same
  `try` extents; the `UPDATE_TOOLS` ERROR stays without `exc_info` (TD-9 owns that change).
  The new line of the `mcp_worker_update_tools_failed` ERROR is recorded for PYPOST-1654.
- **Concurrent edits**: PYPOST-1660 and PYPOST-1661 (To Do) edit this function; whichever lands
  second rebases. The supervisor (`spawn_worker`, `_attempt_restart`) is untouched here, but
  PYPOST-1723 (characterization of `_monitor_loop`) relies on worker replies (`HEARTBEAT_PONG`,
  `EXITED`, `DEBUG_HANG`); keeping NFR-1 keeps those suites green. `git log` shows the last
  module change at `ab9f7ee4` (PYPOST-1565); re-check before Step 4.
- **Test flakiness**: tests must not rely on wall-clock polling of a real pipe where a fake
  connection suffices; the existing subprocess suites keep their own timeouts.

## Q&A

- **Q:** Why refactor without a behaviour change? **A:** Epic PYPOST-1648 targets
  maintainability debt (`F-P1-003`); behaviour fixes are separate issues (Jira NFR-1).
- **Q:** Is PYPOST-1717 available? **A:** Yes, merged at `024814c4`;
  `make complexity-report` at `3632f8e5` reproduces 209 / 45 / 5 and `_send_ipc` 6 / 2 / 2.
- **Q:** Must characterization tests come first? **A:** Yes (Jira AC-2, FR-10 of PYPOST-1672):
  most branches in § Existing Test Coverage gaps are unpinned in-process today. They run
  without a real subprocess (see Testability).
- **Q:** Are Jira comments relevant? **A:** The issue has no comments (checked 2026-12-11).
