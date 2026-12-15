# PYPOST-1673: Final decomposition and propagation architecture for epic PYPOST-1663

## Research

### Inputs

- Approved requirements: `ai-tasks/PYPOST-1673/10-requirements.md` (`AC-1`..`AC-9`, `FR-1`..`FR-14`,
  `NFR-1`..`NFR-5`, `PYPOST-1663` Epic `AC-1`..`AC-6`, `TD-12` boundary, candidates
  `EID-1`..`EID-5`).
- Source audit: `ai-tasks/PYPOST-1617/30-audit-report.md` (`F-P1-007`, § 8.2 `M-10` classifier,
  § 8.4 correlation matrix, `diagnostics.py`) and `ai-tasks/PYPOST-1617/60-tech-debt.md`
  (`TD-6`, `TD-12`, suggested sequencing).
- Precedent decomposition: `ai-tasks/PYPOST-1672/20-architecture.md` (Sprint 2133 epic
  decomposition of `PYPOST-1648` into `Debt` children with `decomposition-notes.md` and
  orchestrator-driven Step 4 Jira procedure).
- Live codebase inspected read-only at HEAD `31548c5f`:
  - `pypost/core/mcp_worker_ipc.py` (133 LOC, uncapped)
  - `pypost/core/mcp_worker_process.py` (430 LOC, uncapped, **17** functions in
    `function-complexity-caps.toml`)
  - `pypost/core/mcp_process_supervisor.py` (1,518 LOC, uncapped, **26** functions in
    `function-complexity-caps.toml`)
  - `pypost/core/mcp_server_runner.py` (250 LOC), `pypost/core/mcp_server_registry.py`
    (`_on_worker_activity` `:1070-1076`), `pypost/core/mcp_server_impl.py` (403 LOC, `FILE_CAPS`
    `407`, **4 lines headroom**)
  - `pypost/core/mcp_activity_log.py` (191 LOC, uncapped), `pypost/core/mcp_observability.py`
    (115 LOC, uncapped)
  - `pypost/core/request_service.py` (444 LOC, uncapped), `pypost/core/http_client.py` (399 LOC,
    `FILE_CAPS` `418`, **19 lines headroom**), `pypost/core/qt/worker.py` (180 LOC, `FILE_CAPS`
    `180`, **0 lines headroom**)
  - `pypost/core/execute_request_protocol.py` (26 LOC), `pypost/core/http_client_protocol.py`
    (23 LOC), `pypost/core/lifecycle.py` (141 LOC, existing `teardown_correlation_id` convention)
  - `pypost/ui/presenters/tabs_presenter.py` (1,080 LOC, `FILE_CAPS` `1,165`, 85 lines headroom),
    `pypost/ui/presenters/tabs_presenter_worker.py` (236 LOC, uncapped)
  - `pypost/core/library_manager_service.py` (525 LOC, uncapped), `pypost/core/git_service.py`
    (1,224 LOC, uncapped), `pypost/core/qt/library_operation_worker.py` (70 LOC, uncapped)
  - `doc/dev/logging.md` (648 LOC), `scripts/audit_baseline_metrics.py`,
    `function-complexity-caps.toml`
  - Covering test contracts: `tests/test_mcp_ipc_protocol_version_repro.py`,
    `tests/test_mcp_worker_main_characterization.py`,
    `tests/test_mcp_monitor_loop_characterization.py`,
    `tests/test_mcp_process_isolation_repro.py`, `tests/test_execute_request_protocol.py`,
    `tests/test_http_client_protocol.py`, `tests/test_worker.py`, `tests/test_mcp_activity_log.py`,
    `tests/test_mcp_server_impl.py`.

### Runtime Context Propagation Findings (Python `contextvars`, AnyIO/Starlette, and Qt `QThread`)

Web and stdlib research on propagating correlation identifiers across Python async event loops,
thread pools, and Qt threads established three rules that directly shape the PyPost design
([Python `contextvars` docs][py-contextvars],
[Starlette concurrency / AnyIO threadpool][anyio-ctx]):

1. **Asyncio coroutine to worker thread (`starlette.concurrency.run_in_threadpool`):**
   `run_in_threadpool` delegates to `anyio.to_thread.run_sync`, which automatically snapshots the
   caller's `contextvars.Context` via `copy_context()` and runs the sync target inside that copy.
   Binding a `ContextVar` inside `MCPServerImpl.call_tool` therefore propagates **one-way** into
   `self._execute_request_sync` (and `execute_websocket_probe`) on the worker thread, while
   isolating up to `DEFAULT_MAX_CONCURRENT_MCP_CALLS` (`4`) concurrent `call_tool` tasks from one
   another.
2. **Qt `QThread` and `threading.Thread` boundaries:**
   Neither PySide6 `QThread.start()` nor stdlib `threading.Thread.start()` inherits `contextvars`
   from the spawning thread. Crossing from `TabsPresenter` into `RequestWorker.run()`, from
   `RequestWorker` signals back into `TabsPresenterWorkerHandlers`, or from `_WorkerSession` into
   `_run_uvicorn` requires **explicit identifier handoff** (constructor parameter, lambda capture,
   or thread argument) followed by binding `execution_context(eid)` at the target thread entry.
3. **Multiprocessing `spawn` and IPC pipes:**
   Process boundaries share zero memory or `contextvars`. Both directions across the `Pipe`
   (`McpProcessSupervisor` → `_WorkerSession` and `_WorkerSession` / `ACTIVITY_RECORDED` →
   `McpProcessSupervisor`) must carry `execution_id` explicitly on the IPC envelope (and on
   `McpActivityEntry` for forwarded activity records).

[py-contextvars]: https://docs.python.org/3/library/contextvars.html
[anyio-ctx]: https://anyio.readthedocs.io/en/stable/threads.html

### Live Codebase and Test Contract Findings

Inspection of live HEAD `31548c5f` surfaced six constraints that the architecture must respect:

1. **Protocol and test-double stability (`NFR-2`):** `ExecuteRequestProtocol.execute`
   (`pypost/core/execute_request_protocol.py:15-26`) and `HTTPClientProtocol.send_request`
   (`pypost/core/http_client_protocol.py:15-23`) are `@runtime_checkable` protocols mocked with
   `MagicMock(spec=...)` and custom doubles across `test_execute_request_protocol.py`,
   `test_http_client_protocol.py`, `test_worker.py`, and `test_mcp_server_impl.py`. Adding a new
   required or unconditionally passed `execution_id=` keyword argument to `service.execute(...)` or
   `http_client.send_request(...)` would break existing protocol-compliant doubles with `TypeError`.
   Reading the active `ContextVar` inside `RequestService` and `HTTPClient` preserves **100%
   signature compatibility** for both protocols.
2. **Existing ID conventions and `M-10` scanner compatibility:** `pypost/core/lifecycle.py:100`
   uses `uuid4().hex` for `teardown_id`, and `pypost/core/mcp_process_supervisor.py:1230` uses
   `uuid.uuid4().hex[:16]` for heartbeat nonces. The audit's `M-10` identifier regex
   (`ai-tasks/PYPOST-1617/30-audit-report.md:2077`) is `\b([a-z_]*_id|generation|pid)=`. The field
   name `execution_id=` matches this regex cleanly and collides with no existing entity ID.
3. **`test_mcp_ipc_protocol_version_repro.py` version pins:** lines 41–90 explicitly assert
   `1 in SUPPORTED_MSG_VERSIONS`, reject `v=2` (`for unsupported_v in [0, 2, 99, -1]`), assert
   `make_message("START")["v"] == 1`, and verify `make_message("START", v=2)["v"] == 2`. Keeping
   `MSG_V = 1` with an optional additive `"execution_id"` key preserves every assertion in this
   suite unchanged and avoids colliding with `PYPOST-1660` (`START` log level) and `PYPOST-1661`
   (metrics IPC).
4. **Tight complexity caps in `mcp_worker_process.py` (17 functions) and
   `mcp_process_supervisor.py` (26 functions):** every registered function in
   `function-complexity-caps.toml` is pinned to its **exact** post-Sprint-2133 measured `(CC, ND)`.
   Under the `PYPOST-1616` AST rules, adding an `if`, `or`, `and`, conditional expression, or
   `with` statement inside any capped function raises `CC` or `ND` and fails
   `make check-complexity`, whereas a straight-line helper call or extra `%s` log argument adds
   **+0 CC and +0 ND**.
5. **Strict characterization assertions from Sprint 2133 (`PYPOST-1720`, `PYPOST-1723`):**
   - `tests/test_mcp_worker_main_characterization.py` asserts `set(impl.kwargs) == LOCAL_KWARGS`
     (`:398`), `thread.initial_stop_flag == {"stop": False, "server": None}` (`:414`),
     `conn.sent == [make_message(...)]` (`:600`, `:618`, `:632`, `:655`, `:665`, `:680`), and exact
     log strings across **3** updated worker log events / **8** constant & assertion lines:
     `mcp_worker_template_service_initialized` (`TS_LOG` at `:43`, used in `_start_events` `:377`
     by `:394`, `:479`, `:504`; plus `:420`, `:494`), `mcp_worker_variables_updated` (`:549-550`),
     and `mcp_worker_update_tools_failed` (`:633`, `:639`, `:657`). Additionally,
     `test_ch11_stop_after_start_with_server` (`:701`) and
     `test_ch20_one_lock_shared_by_loop_uvicorn_and_activity_log` (`:1074`) register strict
     5-parameter `uvicorn_hook` callables invoked with `*thread.args`; a straight-line helper
     `self._uvicorn_args(impl, host, port)` on `_WorkerSession` (registered in
     `function-complexity-caps.toml` at `cc <= 3, nd <= 1`, adding `+0 CC / +0 ND` to
     `_handle_start`) returns the 5-tuple `(impl, host, port, self.stop_flag, self.send)` when both
     `self.instance_id` and `self.execution_id` are `None` and the 7-tuple `(impl, host, port,
     self.stop_flag, self.send, self.instance_id, self.execution_id)` otherwise, preserving both
     strict 5-parameter `uvicorn_hook` tests 100% unchanged along with `thread.args[0..4]`,
     `initial_stop_flag`, and `LOCAL_KWARGS`. Binding optional IPC/thread IDs via
     `optional_execution_context(eid)` (leaving the `ContextVar` unset rather than minting a random
     ID when `eid is None`) and omitting `"execution_id"` from `make_message(...)` when
     `execution_id is None` preserves all `conn.sent` assertions (`:600`, `:618`, `:632`, `:655`,
     `:665`, `:680`) when tests omit `"execution_id"` on `START` / `UPDATE_*` / `HEARTBEAT` /
     `STOP`. Only those **3** updated worker log events (**8** constant & assertion lines) require
     targeted contract updates in `EID-3`.
   - `tests/test_mcp_monitor_loop_characterization.py` constructs `_WorkerRecord` directly (without
     `spawn_worker`) and asserts exact log lines across 30+ cases plus
     `sent == [{"v": 1, "type": "HEARTBEAT", "nonce": nonce}]` (`:1049`). Keeping
     `_WorkerRecord.execution_id: str | None = None` and formatting a conditional suffix via a
     straight-line helper (`execution_id_suffix(record.execution_id)`) keeps all 30+ monitor
     characterization assertions green while always emitting `execution_id=<eid>` in production.
6. **`worker_main` logging behavior before `PYPOST-1660` (`TD-3`):** `mcp_worker_process.py:151`
   calls `logging.basicConfig(level=logging.WARNING)` without `force=True`. In Python stdlib,
   `logging.basicConfig` is a no-op if the root logger already has handlers. A process-mode
   integration test can therefore spawn a real `multiprocessing` `"spawn"` child through a
   picklable top-level test wrapper that attaches a `logging.FileHandler(tmp_log_path)` at
   `logging.DEBUG` before calling unmodified `worker_main(conn)`. Combined with `ACTIVITY_RECORDED`
   carrying `execution_id` back over IPC to the parent `McpProcessSupervisor` / `McpActivityLog`,
   Epic AC-6 is proven end-to-end in true process mode with **zero dependency on `PYPOST-1660`**
   and **zero test-only logging hooks in production code**.

## Implementation Plan

### This Task (`PYPOST-1673`)

1. **Step 2 (this step):** finalize the execution-ID contract, `FILE_CAPS` and complexity-cap
   strategies, IPC envelope design, process-mode test design, exact 5-child decomposition
   (`EID-1`..`EID-5`), event-level `TD-12` boundary tables, Jira payloads, and Step 4 procedure.
   Verify with `make lint` and `make verify-ai-tasks`.
2. **Step 3:** `N/A — no behavioral change` (see below).
3. **Step 4 (orchestrator):** estimate each child in parallel (`jira-create-issue`), create the 5
   `Debt` issues in DAG order linked to `PYPOST-1663`, add them to Sprint 2134, apply best-effort
   cross-issue links, execute both AC-6 JQL checks, write
   `ai-tasks/PYPOST-1663/decomposition-notes.md`, and record results in `00-roadmap.md`.
4. **Steps 5–8:** code cleanup (markdown verification), observability (N/A rationale — planning
   task only), technical debt (record any residual coordination notes), and dev docs (no `doc/dev/`
   edits in `PYPOST-1673`; `doc/dev/logging.md` is owned by `EID-1`..`EID-5`).

**Mandatory — Failing Repro (next Step 3):** `N/A — no behavioral change`. `PYPOST-1673` modifies
no file under `pypost/` or `tests/` (`AC-9`); it produces planning artifacts and Jira child issues
only. Automated red repro tests belong to Step 3 of each child issue (`EID-1`..`EID-5`), matching
precedent `PYPOST-1672`.

### Key Architectural Decisions

| # | Decision | Rationale |
| --- | --- | --- |
| D-1 | **Canonical field name `execution_id`, 16-char lowercase hex (`uuid.uuid4().hex[:16]`)** | Matches audit `M-10` identifier regex `\b([a-z_]*_id\|generation\|pid)=`, matches existing compact hex convention (`mcp_process_supervisor.py:1230`), opaque/non-secret (`NFR-2`), grep-friendly, and collides with zero existing entity IDs (`request_id`, `instance_id`, `library_id`, `session_id`, `teardown_id`). |
| D-2 | **Hybrid propagation: `contextvars` (`pypost/core/execution_context.py`) + explicit handoff across thread/Qt/IPC boundaries** | Zero signature breaks on `ExecuteRequestProtocol` and `HTTPClientProtocol` (`NFR-2`); automatic isolation across concurrent async `MCPServerImpl.call_tool` tasks and `run_in_threadpool`; explicit handoff where `contextvars` does not cross (`QThread`, Qt signals, `threading.Thread`, `multiprocessing.Pipe`); reusable verbatim by `TD-12` (`PYPOST-1669`). |
| D-3 | **Keep 5-child split (`EID-1`..`EID-5`); reject 4-child merge and 6-child split** | Keeping `EID-1` (2 SP) separate unlocks parallel, zero-file-overlap execution of `EID-2`, `EID-3`, and `EID-5` right after `EID-1` lands. Folding `EID-1` into `EID-2` would bloat `EID-2` toward 8 SP and serialize the sprint. Adding an `EID-6` is unnecessary because `EID-4` is already compact (~3–5 SP) and naturally owns the process-mode MCP tool-call test and final `doc/dev/logging.md` check. |
| D-4 | **Keep `MSG_V = 1` with optional additive `execution_id` envelope key** | Preserves `tests/test_mcp_ipc_protocol_version_repro.py` 100% unchanged, preserves existing `conn.sent` assertions when `execution_id=None`, satisfies Epic AC-3 ("with a protocol version bump if required" — not required for an optional additive key), and avoids version-bump conflict with `PYPOST-1660` (`START` log level) and `PYPOST-1661` (metrics IPC). |
| D-5 | **Zero `FILE_CAPS` raises on `worker.py` (180/180) and `mcp_server_impl.py` (403/407)** | Recover 10–15 lines inside `worker.py` (remove redundant `# Define callback for ...` comments/blank lines and compact multi-line log/error expressions, or extract `_resolve_worker_service` to a helper if needed) and 10–15 lines inside `mcp_server_impl.py` (compact verbose multi-line blocks and delegate call-start/outcome logging to uncapped `mcp_observability.py`). |
| D-6 | **Zero `function-complexity-caps.toml` raises on `mcp_worker_process.py` (17) and `mcp_process_supervisor.py` (26)** | Never add `if`, `and`, `or`, `IfExp`, or `with` inside any capped function. Call straight-line helpers (`execution_id_or_dash`, `execution_id_suffix`, `self._dispatch_with_context`, `self._record_start_identity`, `self._uvicorn_args`, `make_message(..., execution_id=...)`) which add `+0 CC` and `+0 ND`; register any newly extracted helpers in `function-complexity-caps.toml` at `cc <= 14, nd <= 3`. |
| D-7 | **Real `spawn` process-mode MCP test (Epic AC-6) via test-only pre-`worker_main` `FileHandler` wrapper + `ACTIVITY_RECORDED` IPC** | Exploits stdlib `logging.basicConfig` no-op behavior when root already has a handler: runs unmodified `worker_main` in a real `spawn` subprocess against a loopback HTTP stub, proving 4 components (`mcp_server_impl`, `request_service`, `http_client`, and parent `mcp_activity_log` via supervisor IPC) share the same `execution_id` with zero dependency on `PYPOST-1660` (`NFR-1`). |
| D-8 | **All 5 children are `Debt`, `High`, labels `audit`, `observability`, `tech-debt`, parent `PYPOST-1663`, Sprint 2134** | Matches `FR-4`..`FR-8` and `PYPOST-1672` precedent. `EID-1` stays `High` because it is the prerequisite on the critical path of all four `High` chain children. |
| D-9 | **Decomposition notes live in `ai-tasks/PYPOST-1663/decomposition-notes.md` (Step 4); best-effort Jira `Blocks` / `Relates` links via `jira_update_issue`** | Matches `PYPOST-1672` D-7 and D-8 precedent (`ai-tasks/PYPOST-1648/decomposition-notes.md`). `jira-by-pypost` has no dedicated issue-link tool, so links use `jira_update_issue(issue_key, update_payload)` with `update.issuelinks` (`inwardIssue` for *"is blocked by"*, `outwardIssue` for *"blocks"*, and `Relates` for soft links). Descriptions remain the authoritative record; rejected link payloads are recorded without blocking AC-6. |

### Final Child Issue Table (Sprint 2134 Execution Order)

| ID | Summary (exact, Jira) | Type | Priority | Indicative SP | Depends on | Covers Epic AC |
| --- | --- | --- | --- | ---: | --- | --- |
| `EID-1` | `[PYPOST-1663] Add execution_id context helper and document propagation contract` | Debt | High | 2 | — | AC-1 (shared contract), AC-5 (foundation) |
| `EID-2` | `[PYPOST-1663] Propagate execution_id across GUI HTTP send chain (TabsPresenter to HTTPClient)` | Debt | High | 5 | `EID-1` | AC-1 (GUI/HTTP), AC-2 (HTTP `TD-12` boundary), AC-6 (GUI send leg) |
| `EID-3` | `[PYPOST-1663] Propagate execution_id and instance_id across MCP IPC envelope, supervisor, and worker` | Debt | High | 5 | `EID-1` | AC-1 (worker start), AC-3 (IPC + worker failures + zero `Unlinked`) |
| `EID-5` | `[PYPOST-1663] Propagate execution_id across Git library operations and subprocess spawns` | Debt | High | 3 | `EID-1` | AC-1 (library/Git), AC-2 (Git `TD-12` boundary), AC-4 (`git_service.py:207` spawn) |
| `EID-4` | `[PYPOST-1663] Propagate execution_id across MCP tool calls and verify process-mode correlation` | Debt | High | 5 | `EID-1`, `EID-2`, `EID-3` | AC-1 (MCP tool call), AC-5 (final doc reconciliation), AC-6 (process-mode MCP leg) |

**Sizing rationale (`NFR-3`):** indicative total is **20 SP** across 5 children (all `<= 5 SP`, well
below the 8 SP ceiling) versus the 13 SP epic estimate. The +7 SP delta reflects five independent
Top-Down Steps 1–8 cycles, dedicated red/green correlation suites (offscreen Qt GUI, real `spawn`
MCP worker + loopback HTTP stub, and real local Git repository), `FILE_CAPS` preservation on
`worker.py` (0 headroom) and `mcp_server_impl.py` (4 headroom), and `make check-complexity`
verification across 43 capped functions. Final Fibonacci SP are assigned by read-only estimation
subagents in Step 4.

**Complete coverage check (`AC-1` / `FR-1`):**
- All 4 operation starts covered once: GUI send (`EID-2`), MCP worker start (`EID-3`), library
  operation (`EID-5`), MCP tool call (`EID-4`).
- All 10 production modules named in `PYPOST-1663` plus 3 directly coupled helpers and 1 new core
  module are partitioned with **zero file overlap** across `EID-1`..`EID-5`.
- All 6 Epic acceptance criteria (`AC-1`..`AC-6`) are covered with zero gaps and zero double
  ownership.

## Architecture

### Child Dependency and Sequencing Graph

```mermaid
flowchart LR
    E1["EID-1: execution_context + logging doc (2 SP)"]
    E2["EID-2: GUI HTTP chain + GUI test (5 SP)"]
    E3["EID-3: MCP IPC + supervisor + worker (5 SP)"]
    E5["EID-5: Git library + subprocess spawn (3 SP)"]
    E4["EID-4: MCP tool call + process-mode test (5 SP)"]
    T12["PYPOST-1669 TD-12: failure/timeout/cancel events (outside sprint)"]

    E1 ==> E2
    E1 ==> E3
    E1 ==> E5
    E1 ==> E4
    E2 ==> E4
    E3 ==> E4
    E2 -.unblocks.-> T12
    E5 -.unblocks.-> T12
```

### Cross-Component Propagation Flows

```mermaid
sequenceDiagram
    participant GUI as TabsPresenter (Qt main)
    participant QW as RequestWorker (QThread)
    participant RS as RequestService
    participant HC as HTTPClient

    GUI->>GUI: eid = new_execution_id()
    GUI->>GUI: log request_send_initiated execution_id=eid
    GUI->>QW: RequestWorker(..., execution_id=eid)
    QW->>QW: run(): with execution_context(self.execution_id)
    QW->>RS: service.execute(...) [unchanged protocol signature]
    RS->>RS: log retry_policy_resolved / http_attempt execution_id=eid
    RS->>HC: http_client.send_request(...) [unchanged protocol signature]
    HC->>HC: log request_complete execution_id=eid
    QW-->>GUI: Qt signal (lambda captures eid)
    GUI->>GUI: log request_finished execution_id=eid
```

```mermaid
sequenceDiagram
    participant SUP as McpProcessSupervisor (parent)
    participant IPC as Pipe (v=1 envelope)
    participant WRK as _WorkerSession (child process)
    participant MCP as MCPServerImpl (uvicorn async)
    participant RS as RequestService + HTTPClient (threadpool)
    participant ACT as McpActivityLog (child & parent)

    SUP->>SUP: start_eid = new_execution_id()
    SUP->>IPC: START(instance_id, execution_id=start_eid, ...)
    IPC->>WRK: _handle_start -> store instance_id & start_eid
    WRK->>IPC: STARTED(execution_id=start_eid)
    Note over MCP,ACT: Inbound MCP call_tool arrives over HTTP
    MCP->>MCP: with execution_context() as call_eid
    MCP->>RS: run_in_threadpool [anyio copies contextvars]
    RS->>RS: log retry_policy_resolved / http_attempt / request_complete execution_id=call_eid
    MCP->>ACT: McpActivityEntry(..., execution_id=call_eid)
    ACT->>IPC: ACTIVITY_RECORDED(execution_id=call_eid, entry=...)
    IPC->>SUP: _apply_ipc_message -> execution_context(call_eid) -> on_activity
    SUP->>ACT: parent log mcp_activity_recorded execution_id=call_eid
```

### 1. Execution Identifier & Context Propagation Contract (`EID-1`)

**New module:** `pypost/core/execution_context.py` (~60 LOC, stdlib-only: `contextlib`,
`contextvars`, `uuid` — strictly **Qt-free** so `mcp_worker_process.py` can import it without
pulling PySide6 into child RSS).

**Public interface:**

```python
EXECUTION_ID_FIELD = "execution_id"

def new_execution_id() -> str:
    """Return a fresh opaque 16-char lowercase hex execution identifier."""

def get_execution_id() -> str | None:
    """Return the active execution_id for the current context, or None."""

def execution_id_or_dash(execution_id: str | None = None) -> str:
    """Return explicit execution_id, else active context value, else '-'."""

def execution_id_suffix(execution_id: str | None = None) -> str:
    """Return ' execution_id=<id>' when present, else '' (for optional suffixes)."""

@contextlib.contextmanager
def execution_context(execution_id: str | None = None) -> Iterator[str]:
    """Always bind execution_id (minting one if None) and reset on exit."""

@contextlib.contextmanager
def ensure_execution_context(execution_id: str | None = None) -> Iterator[str]:
    """Reuse an active execution_id unless overridden; mint one if absent."""

@contextlib.contextmanager
def optional_execution_context(execution_id: str | None) -> Iterator[str | None]:
    """Enter execution_context(execution_id) only when not None; no-op when None."""
```

**Contract rules (shared by `PYPOST-1663` children and downstream `PYPOST-1669` / `TD-12`):**

- **Format:** 16 lowercase hex chars (`^[0-9a-f]{16}$`, 64-bit random token from
  `uuid.uuid4().hex[:16]`). Opaque, non-secret, zero spaces or user data.
- **Canonical log field:** `execution_id=%s` in standard PyPost `key=value` format. When called
  directly outside any operation start (for example in isolated unit tests),
  `execution_id_or_dash()` yields `"-"` so format placeholders never raise and log structure stays
  uniform.
- **Boundary rules:**
  - **Same thread / nested sync calls:** automatic via `ContextVar` (`ensure_execution_context()`
    preserves the outer ID across facade → service → helper hops).
  - **Asyncio → threadpool (`run_in_threadpool`):** automatic copy via AnyIO.
  - **Qt `QThread` / `threading.Thread`:** explicit constructor/argument handoff +
    `with execution_context(eid):` at thread entry.
  - **Qt signal callbacks:** capture `eid` in the signal connection closure (same pattern as
    `g=generation` in `tabs_presenter.py:868-887`) or store on `tab` / `worker`.
  - **Process / IPC boundary:** explicit `execution_id` field on `mcp_worker_ipc` envelopes and
    `McpActivityEntry`.
- **Reusability by `TD-12` (`PYPOST-1669`):** every HTTP-chain and Git-chain failure, timeout, and
  cancel log site already executes inside an active `execution_context(...)` (or has
  `tab._execution_id` / `worker.execution_id` on GUI error slots). `PYPOST-1669` simply reads
  `execution_id_or_dash()` (or the captured `eid`) without introducing any second propagation
  mechanism.

### 2. `FILE_CAPS` Headroom Strategy (Zero Cap Raises)

| File | Live LOC | Cap | Headroom | Strategy to Stay Strictly Under Cap |
| --- | ---: | ---: | ---: | --- |
| `pypost/core/qt/worker.py` | 180 | 180 | **0** | (1) Remove the 4 redundant `# Define callback for ...` comments + blank lines in `run()` (`:112-127`, saves 8 lines) and compact multi-line `logger.debug` / `ExecutionError` calls within the 100-char line limit (saves 6–8 more lines → ~164 LOC before edits). (2) Add `execution_id: str \| None = None` to `__init__`, `self.execution_id = execution_id or get_execution_id() or new_execution_id()`, `with execution_context(self.execution_id):` in `run()`, and `execution_id=%s` on the 4 in-scope log sites (~+8–10 lines → **~172–176 LOC <= 180**). (3) Fallback if needed: extract `_resolve_worker_service` from `__init__` to an adjacent helper module (`pypost/core/qt/worker_service_factory.py`) rather than raising `FILE_CAPS`. |
| `pypost/core/mcp_server_impl.py` | 403 | 407 | **4** | (1) Bind `with execution_context():` in `call_tool` (`:150-152`, +1 line) — AnyIO `run_in_threadpool` automatically propagates it to `_execute_request_sync`. (2) Put call-start / validation / outcome logging helpers in uncapped `pypost/core/mcp_observability.py` (115 LOC) and `pypost/core/mcp_activity_log.py` (191 LOC). (3) Compact multi-line expressions in `mcp_server_impl.py` (e.g., `hidden_fields` ternary `:208-212` from 5 → 1 line, multi-line `if` `:278-281`, redundant blank lines) to recover 8–12 lines before adding `execution_id=%s` to `:222`, `:285`, `:297`, `:318` → **~396–402 LOC <= 407**. |
| `pypost/core/http_client.py` | 399 | 418 | **19** | 1 import + 4 in-scope log sites (`:162`, `:344`, `:373`, `:383`) = +5–6 net lines → **~405 LOC <= 418**. |
| `pypost/ui/presenters/tabs_presenter.py` | 1,080 | 1,165 | **85** | ~10 net lines around `_handle_send_request_locked` (`:815-891`) → **~1,090 LOC <= 1,165**. |

### 3. `function-complexity-caps.toml` Preservation Strategy (Zero Cap Raises)

Every capped function in `pypost/core/mcp_worker_process.py` (17 entries) and
`pypost/core/mcp_process_supervisor.py` (26 entries) is pinned to its exact measured `(CC, ND)`.
`EID-3` enforces four strict rules:

1. **No branching or `with` statements inside capped functions:** never write `a or b`, `if x:`,
   `x if c else y`, or `with execution_context(...):` inside any function registered in
   `function-complexity-caps.toml`.
2. **Straight-line helper calls (`+0 CC, +0 ND`):**
   - `mcp_worker_process.py`:
     - `_WorkerSession.__init__` (`cc=1, nd=0`): assign `self.instance_id: str | None = None` and
       `self.execution_id: str | None = None` (`+0 CC, +0 ND`).
     - `_WorkerSession._handle` (`cc=3, nd=1`): replace `return handler(message)` with
       `return self._dispatch_with_context(handler, message)` (`+0 CC, +0 ND`).
       `_dispatch_with_context` resolves `eid = message_execution_id(message) or self.execution_id`
       and runs `with optional_execution_context(eid): return handler(message)` so that when
       `START` / `UPDATE_*` / `HEARTBEAT` / `STOP` omit `"execution_id"` (as in
       `tests/test_mcp_worker_main_characterization.py`), no random ID is minted,
       `get_execution_id()` stays `None`, and `make_message(..., execution_id=get_execution_id())`
       omits `"execution_id"`, preserving all `conn.sent` assertions (`:600`, `:618`, `:632`,
       `:655`, `:665`, `:680`). Register `_WorkerSession._dispatch_with_context` in
       `function-complexity-caps.toml` (`cc <= 3, nd <= 2`).
     - `_WorkerSession._handle_start` (`cc=6, nd=1`): call `self._record_start_identity(message)`
       (new helper registered at `cc <= 3, nd <= 1`) and pass `args=self._uvicorn_args(impl, host,
       port)` to `threading.Thread(target=_run_uvicorn, ...)` (`+0 CC, +0 ND`). The straight-line
       helper `_WorkerSession._uvicorn_args(self, impl, host, port)` (registered in
       `function-complexity-caps.toml` at `cc <= 3, nd <= 1`, adding `+0 CC / +0 ND` to
       `_handle_start`) returns the 5-tuple `(impl, host, port, self.stop_flag, self.send)` when
       both `self.instance_id` and `self.execution_id` are `None` and the 7-tuple `(impl, host,
       port, self.stop_flag, self.send, self.instance_id, self.execution_id)` otherwise, preserving
       both strict 5-parameter `uvicorn_hook` tests in
       `tests/test_mcp_worker_main_characterization.py` (`test_ch11_stop_after_start_with_server` at
       `:701` and `test_ch20_one_lock_shared_by_loop_uvicorn_and_activity_log` at `:1074`) 100%
       unchanged.
     - `_WorkerSession._handle_update_tools` (`cc=5, nd=2`), `_handle_update_variables` (`cc=2,
       nd=1`), `_handle_heartbeat` (`cc=1, nd=0`), `_handle_stop` (`cc=4, nd=1`),
       `_reject_version` (`cc=2, nd=1`), and `worker_main` (`cc=4, nd=2`): pass
       `execution_id=get_execution_id()` directly to `make_message(...)` and read
       `self._instance_id_label()` (delegating to module-level
       `_instance_id_label(self.instance_id)`) / `execution_id_or_dash()` in log args
       (`+0 CC, +0 ND`).
     - Module-level `_build_impl(message, store, send)` (`:376-411`, capped at `cc=5, nd=1`) is
       not a method on `_WorkerSession` and cannot call `self._instance_id_label()`; call a
       module-level straight-line helper `_instance_id_label(message.get("instance_id"))` and
       `execution_id_or_dash()` in `mcp_worker_template_service_initialized` log args, plus
       `execution_id=get_execution_id()` in `worker_activity_log`'s `on_append` (`+0 CC, +0 ND`).
     - `_run_uvicorn` (`:70-147`) is **uncapped**; add optional `instance_id: str | None = None,
       execution_id: str | None = None`, bind `optional_execution_context(execution_id)` around
       startup / serve (leaving the `ContextVar` unset when `execution_id is None` so no random ID
       is minted), include `execution_id=execution_id` on `STARTED` / `START_FAILED`, and log
       `mcp_worker_start_failed instance_id=%s execution_id=%s` at `:140` using
       `_instance_id_label(instance_id)` and `execution_id_or_dash(execution_id)`.
   - `mcp_process_supervisor.py`:
     - All start/IPC/stop methods (`spawn_worker`, `update_tools`, `update_variables`,
       `stop_worker`, `_apply_ipc_message`, `_attempt_restart`, `_spawn_restart_process`) are
       **uncapped** and mint/propagate `execution_id` directly.
     - Inside the 26 capped monitor functions (`_monitor_loop`, `_reset_healthy_retry_counter`,
       `_check_unexpected_exit`, `_handle_running_exit`, `_fail_running_exit`,
       `_update_soft_memory_warning`, `_enforce_hard_memory_limit`, `_handle_heartbeat_timeout`,
       `_fail_heartbeat_timeout`, `_send_heartbeat_probe`, etc.):
       - `_send_heartbeat_probe` (`cc=2, nd=1`) passes `execution_id=record.execution_id` to
         `make_message(...)` (`+0 CC, +0 ND`).
       - Monitor log calls append `%s` fed by `execution_id_suffix(record.execution_id)` (`+0 CC,
         +0 ND`, emits `" execution_id=<eid>"` whenever `spawn_worker` populated
         `record.execution_id`, and `""` when legacy monitor characterization tests construct
         `_WorkerRecord` directly without `execution_id`).
3. **Verification:** run `make complexity-report MODULE=pypost/core/mcp_worker_process.py`,
   `make complexity-report MODULE=pypost/core/mcp_process_supervisor.py`, and
   `make check-complexity` inside `make check`.

### 4. MCP IPC Envelope Design (`pypost/core/mcp_worker_ipc.py`)

- **Protocol version:** stays `MSG_V = 1`, `SUPPORTED_MSG_VERSIONS = frozenset({1})`.
- **Envelope builder (`mcp_worker_ipc.py:79-81`):**

```python
def make_message(
    msg_type: MsgType,
    *,
    execution_id: str | None = None,
    **payload: Any,
) -> dict[str, Any]:
    """Build a versioned IPC envelope with optional execution_id."""
    envelope: dict[str, Any] = {"v": MSG_V, "type": msg_type, **payload}
    if execution_id is not None:
        envelope["execution_id"] = execution_id
    return envelope


def message_execution_id(message: dict[str, Any]) -> str | None:
    """Return the non-empty execution_id from an IPC envelope, or None."""
    raw = message.get("execution_id")
    return raw if isinstance(raw, str) and raw else None
```

- **`START` payload addition:** `McpProcessSupervisor.spawn_worker` and `_attempt_restart` include
  `instance_id=instance_id` and `execution_id=exec_id` in `START`.
- **Backward compatibility guarantees:**
  - `make_message("START")` → `{"v": 1, "type": "START"}` (passes
    `test_mcp_ipc_protocol_version_repro.py:84-86`).
  - `make_message("START", v=2)` → `{"v": 2, "type": "START"}` (`**payload` still overrides `v`,
    passing `test_mcp_ipc_protocol_version_repro.py:89-90`).
  - `validate_message_version({"v": 2, "type": "START"})` still raises `McpProtocolVersionError`
    (passing `:79-81`).
  - Any envelope built with `execution_id=None` omits `"execution_id"` (preserving exact-dict
    assertions in `test_mcp_worker_main_characterization.py` and
    `test_mcp_monitor_loop_characterization.py`).
- **§ 8.4 correlation matrix resolution:** with `instance_id` and `execution_id` crossing `START`,
  `STARTED`, `START_FAILED`, `UPDATE_TOOLS`, `UPDATE_VARIABLES`, `HEARTBEAT`, `HEARTBEAT_PONG`,
  `ACK`, `WORKER_ERROR`, `STOP`, `EXITED`, and `ACTIVITY_RECORDED`, plus `instance_id=%s
  execution_id=%s` on `mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed`
  (`:298`), the MCP worker (process mode) row moves from `Unlinked` to **Linked**, leaving **zero
  `Unlinked` components** in § 8.4.

### 5. Process-Mode MCP Correlation Test Architecture (Epic AC-6, Independent of `PYPOST-1660`)

**File:** `tests/test_mcp_tool_call_execution_id_propagation.py` (owned by `EID-4`,
`@pytest.mark.timeout(60)`).

**Design (no `PYPOST-1660` dependency, no production logging hacks, no external network):**

1. **Loopback HTTP stub:** start a local `http.server.ThreadingHTTPServer` bound to `("127.0.0.1",
   0)` returning HTTP `200 OK` JSON `{"ok": true}` on `GET /ping`, shut down cleanly in `finally`.
2. **Real `spawn` worker with test-only child log capture:**
   - Define a picklable top-level helper in the test module:
     ```python
     def _worker_main_capture_logs(conn: Any, log_file: str) -> None:
         handler = logging.FileHandler(log_file, encoding="utf-8")
         handler.setFormatter(logging.Formatter("%(name)s %(levelname)s %(message)s"))
         root = logging.getLogger()
         root.addHandler(handler)
         root.setLevel(logging.DEBUG)
         try:
             worker_main(conn)
         finally:
             handler.flush()
             root.removeHandler(handler)
             handler.close()
     ```
   - Because `mcp_worker_process.py:151` calls `logging.basicConfig(level=logging.WARNING)` without
     `force=True`, Python skips reconfiguring root when `handler` is already attached, so
     **unmodified production `worker_main`** runs in a real `multiprocessing.get_context("spawn")`
     subprocess and writes all worker `DEBUG`+ records to `tmp_path / "worker.log"`.
   - Patch `supervisor._ctx.Process` in the test with a thin wrapper that substitutes
     `target=_worker_main_capture_logs, args=(child_conn, str(worker_log_path))` (or construct a
     `McpProcessSupervisor` with `on_activity` forwarding to a parent `McpActivityLog`).
3. **Execute one real process-mode MCP tool call:**
   - Allocate an ephemeral port with `tests.helpers.port_allocation.reserve_ephemeral_ports(1)`.
   - Spawn the worker via `supervisor.spawn_worker(...)` with one `RequestData(name="ping_tool",
     method="GET", url=f"http://127.0.0.1:{stub_port}/ping", expose_as_mcp=True)`.
   - Wait for `supervisor.state(instance_id) == "running"` and `wait_for_port("127.0.0.1",
     mcp_port, timeout=15.0)`.
   - Invoke the tool over live streamable HTTP via `anyio.run(_mcp_call_tool,
     f"http://127.0.0.1:{mcp_port}/mcp", "ping_tool", {})`.
   - Wait (bounded `wait_until`) until the parent `McpActivityLog` receives the `call_tool` entry
     via `ACTIVITY_RECORDED`, then cleanly `supervisor.shutdown()`.
4. **Assertions (proves >= 4 components, exceeding Epic AC-6's >= 3 minimum):**
   - Extract `call_eid` from the parent `caplog` `pypost.core.mcp_activity_log` record
     (`mcp_activity_recorded ... operation=call_tool ... execution_id=<call_eid>`), assert
     `re.fullmatch(r"[0-9a-f]{16}", call_eid)`.
   - Parse `worker_log_path.read_text()` and assert the **exact same `execution_id=<call_eid>`**
     appears on records from:
     1. `pypost.core.mcp_server_impl` (`mcp_execution_variables_merged` / `mcp_tool_call_started`)
     2. `pypost.core.request_service` (`retry_policy_resolved` / `http_attempt`)
     3. `pypost.core.http_client` (`request_complete`)
     4. `pypost.core.mcp_activity_log` (in **both** child process and parent process via
        `McpProcessSupervisor` `ACTIVITY_RECORDED` IPC!)
   - Additionally assert the worker-start `start_eid` on `pypost.core.mcp_process_supervisor`
     (`mcp_worker_spawned`, `mcp_worker_started`) matches `pypost.core.mcp_worker_process`
     (`mcp_worker_template_service_initialized`) and is **distinct** from `call_eid`.

### 6. Per-Child Detailed Scope, Event Ownership, and `TD-12` Boundary

#### `EID-1` — Execution Identifier Contract & Logging Convention Foundation (Indicative: 2 SP)

- **Owned files:** `pypost/core/execution_context.py` (new), `doc/dev/logging.md` (new
  `Execution Identifiers` section defining `execution_id`, 16-hex format, all four operation starts,
  and boundary propagation rules), `tests/test_execution_context.py` (new).
- **No production runtime callers modified yet** (pure additive foundation so `EID-2`, `EID-3`,
  `EID-5` fan out cleanly).
- **Tests (`tests/test_execution_context.py`, `@pytest.mark.timeout(15)`):**
  - format and uniqueness of `new_execution_id()`;
  - `execution_context` bind, nested override, and `finally` reset (including on exception);
  - `ensure_execution_context` reuse vs fresh mint vs explicit override;
  - `optional_execution_context` bind when provided vs no-op (leaves `ContextVar` unset) when
    `None`;
  - `execution_id_or_dash` and `execution_id_suffix` with/without active context;
  - isolation across concurrent `asyncio.gather` tasks and propagation into
    `starlette.concurrency.run_in_threadpool`;
  - confirmation that `pypost.core.execution_context` does not import `PySide6`.
- **`TD-12` boundary:** N/A (shared mechanism reused verbatim by both `PYPOST-1663` children and
  `PYPOST-1669`).

#### `EID-2` — GUI HTTP Send Chain + GUI Correlation Test (Indicative: 5 SP)

- **Prerequisites:** `EID-1`.
- **Owned files:** `pypost/ui/presenters/tabs_presenter.py`,
  `pypost/ui/presenters/tabs_presenter_worker.py`, `pypost/core/qt/worker.py`,
  `pypost/core/request_service.py`, `pypost/core/http_client.py`, `doc/dev/logging.md` (HTTP
  catalog notes), `tests/test_http_execution_id_propagation.py` (new).
- **Propagation wiring:**
  - `TabsPresenter._handle_send_request_locked` (`tabs_presenter.py:835`): mints
    `eid = new_execution_id()`, logs `request_send_initiated ... execution_id=%s`, passes
    `execution_id=eid` to `RequestWorker(...)`, stores `sender_tab._execution_id = eid`, and
    forwards `eid` into the `request_finished` and `script_output` signal lambdas. On stop
    (`:825`), logs `request_stop_requested ... execution_id=%s` using
    `sender_tab.worker.execution_id`.
  - `RequestWorker` (`core/qt/worker.py`, **must stay <= 180 LOC**): accepts optional
    `execution_id: str | None = None`, sets `self.execution_id = execution_id or get_execution_id()
    or new_execution_id()`, wraps `run()` in `with execution_context(self.execution_id):`, and logs
    `execution_id=%s` on in-scope events. Does **not** alter `ExecuteRequestProtocol.execute`
    arguments.
  - `RequestService` (`request_service.py`) and `HTTPClient` (`http_client.py`, **must stay
    <= 418 LOC**): read `execution_id_or_dash()` from active `ContextVar` on every in-scope log
    site without changing `ExecuteRequestProtocol` or `HTTPClientProtocol` signatures.
- **Exact Event Ownership Table (`TD-6` vs `TD-12` / `PYPOST-1669` `M-10` partition):**

| Module | In-scope (`EID-2` adds `execution_id=%s`) | Excluded (`PYPOST-1669` / `TD-12` owns) |
| --- | --- | --- |
| `tabs_presenter.py` | `request_send_initiated` (`:835`), `request_stop_requested` (`:825`) | `request_send_rejected` (`:819`, pre-mint teardown gate; not an operation start) |
| `tabs_presenter_worker.py` | `request_finished` (`:98`), `script_output` (`:165`), `script_output_ignored` (`:167`), `stale_worker_cleared` (`:231`) | `request_cancelled` (`:132,140`), `request_error` (`:134,147`), `script_error` (`:173`) |
| `core/qt/worker.py` | `worker_stop_requested` (`:97`), `worker_run_started` (`:105`), `worker_run_completed` (`:165`), `RequestWorker unexpected error: %s` (`:173`, retained by `TD-6` per `60-tech-debt.md:163` unless `PYPOST-1659` renames it into an `M-10` token first) | `worker_run_cancelled` (`:156`) |
| `request_service.py` | `retry_policy_resolved` (`:118`), `http_attempt` (`:140`), `retryable_status` (`:188`), `retry_backoff` (`:209`), `history_masking_applied` (`:282`), `history_entry_recorded` (`:292`) | `retryable_error` (`:166`), `retry_cancelled_during_backoff` (`:219`), `retry_loop_invariant_failed` (`:233`), `history_record_failed` (`:328`), `retry_exhausted` (`:339`), `request_execution_failed` (`:391`) |
| `http_client.py` | `%s method=%s url=%r` (`:162`, `dot_path_segment_rejected` / `blank_path_segment_rejected`, retained by `TD-6` per `60-tech-debt.md:163`), `sse_stream_detected` (`:344`), `response_body_truncated` (`:373`), `request_complete` (`:383`) | `yaml_to_json_conversion_failed` (`:200`), `template_integer_conversion_failed` (`:269`), `http_request_aborted_by_cancellation` (`:282,300,318`), `http_request_timed_out` (`:287`), `http_connection_failed` (`:305`), `http_request_failed` (`:323`) |

- **Tests (`tests/test_http_execution_id_propagation.py`, offscreen Qt,
  `@pytest.mark.timeout(30)`):**
  - Drives one real GUI send (`TabsPresenter` → `RequestWorker` (`QThread`) → `RequestService` →
    `HTTPClient` against a loopback `ThreadingHTTPServer` stub) and asserts the **exact same**
    16-hex `execution_id` on `caplog` records from **4 components**: `tabs_presenter`
    (`request_send_initiated`), `core.qt.worker` (`worker_run_started`, `worker_run_completed`),
    `core.request_service` (`retry_policy_resolved`, `http_attempt`), `core.http_client`
    (`request_complete`), and `tabs_presenter_worker` (`request_finished`) — satisfying the **GUI
    leg of Epic AC-6**.
  - Verifies two consecutive GUI sends mint two distinct `execution_id` values.
  - Verifies `request_stop_requested` and `worker_stop_requested` share the in-flight send's
    `execution_id`.
  - Existing protocol and unit suites (`test_tabs_presenter.py`, `test_worker.py`,
    `test_worker_race.py`, `test_execute_request_protocol.py`, `test_http_client_protocol.py`,
    `test_request_service.py`, `test_http_client.py`, `test_retry.py`) pass unchanged.
- **Neighbour coordination:** `PYPOST-1659` (`TD-2`, log levels/names in `http_client.py`,
  `request_service.py`, `worker.py`), `PYPOST-1665` (`TD-8`, HTTP counter ownership in
  `tabs_presenter.py`, `tabs_presenter_worker.py`, `http_client.py`), `PYPOST-1666` (`TD-9`, URL
  redaction), `PYPOST-1669` (`TD-12`, downstream consumer of HTTP `execution_id` propagation).

#### `EID-3` — MCP IPC Envelope & Supervisor ↔ Worker Lifecycle Linking (Indicative: 5 SP)

- **Prerequisites:** `EID-1`.
- **Owned files:** `pypost/core/mcp_worker_ipc.py`, `pypost/core/mcp_process_supervisor.py`,
  `pypost/core/mcp_worker_process.py`, `function-complexity-caps.toml` (only if registering new
  extracted helpers at `cc <= 14, nd <= 3`; **zero cap raises**), `doc/dev/logging.md` (MCP worker
  correlation note), `tests/test_mcp_worker_execution_id_propagation.py` (new), plus targeted
  log-string contract updates in `tests/test_mcp_worker_main_characterization.py` (**3** updated
  worker log events / **8** constant & assertion lines: `TS_LOG` at `:43` used in `_start_events`
  `:377` by `:394`, `:479`, `:504`, plus `:420`, `:494`, `:549-550`, `:633`, `:639`, `:657`; both
  strict 5-parameter `uvicorn_hook` tests — `test_ch11_stop_after_start_with_server` at `:701` and
  `test_ch20_one_lock_shared_by_loop_uvicorn_and_activity_log` at `:1074` — remain 100% unchanged
  via `self._uvicorn_args(impl, host, port)`).
- **Propagation wiring:**
  - `mcp_worker_ipc.py`: keep `MSG_V = 1`; add optional `execution_id: str | None = None` to
    `make_message` (omitted when `None`) and add `message_execution_id(message) -> str | None`.
  - `mcp_process_supervisor.py`:
    - Add `execution_id: str | None = None` field to `_WorkerRecord`.
    - `spawn_worker` (`:324-416`) and `_attempt_restart` / `_spawn_restart_process` (`:1286-1454`)
      mint a fresh `execution_id = new_execution_id()`, store it on `record.execution_id`, log
      `execution_id=%s` on `mcp_worker_spawned` (`:380,1438`) and `mcp_worker_restarted` (`:1384`),
      and pass `instance_id=instance_id, execution_id=record.execution_id` on `START`.
    - `update_tools` (`:418-448`) and `update_variables` (`:450-485`) resolve/mint an
      `execution_id` (`get_execution_id() or new_execution_id()`), send it on the IPC envelope, and
      log it on `mcp_worker_update_tools_sent` (`:437`).
    - `stop_worker` (`:536-625`) attaches `record.execution_id` to `STOP` and logs it on
      `mcp_worker_stop_requested` (`:562`) and `mcp_worker_stop_finished` (`:603`).
    - `_apply_ipc_message` (`:743-861`) reads `msg_eid = message_execution_id(message) or
      record.execution_id`, logs `execution_id=%s` on `STARTED` (`:803`), `START_FAILED` (`:814`),
      `ACK` (`:821`), `WORKER_ERROR` (`:828`), and `HEARTBEAT_PONG` (`:849,856`), and binds
      `optional_execution_context(msg_eid)` around `on_activity(instance_id, entry)` for
      `ACTIVITY_RECORDED`.
    - Capped monitor helpers (26 functions in `function-complexity-caps.toml`): pass
      `execution_id=record.execution_id` in `_send_heartbeat_probe` and append
      `execution_id_suffix(record.execution_id)` to monitor log lines (`+0 CC, +0 ND`; preserves
      all `test_mcp_monitor_loop_characterization.py` exact-string assertions unchanged).
  - `mcp_worker_process.py`:
    - `_WorkerSession` stores `self.instance_id` and `self.execution_id` from `START` via helper
      `_record_start_identity(message)` and dispatches every IPC handler inside
      `_dispatch_with_context(handler, message)`, which resolves
      `eid = message_execution_id(message) or self.execution_id` and binds
      `optional_execution_context(eid)` (`+0 CC, +0 ND` on all 17 capped functions). When `START` /
      `UPDATE_*` / `HEARTBEAT` / `STOP` omit `"execution_id"` (as in
      `tests/test_mcp_worker_main_characterization.py`), no random ID is minted,
      `get_execution_id()` remains `None`, and `make_message(..., execution_id=get_execution_id())`
      omits `"execution_id"`, preserving all `conn.sent` assertions (`:600`, `:618`, `:632`, `:655`,
      `:665`, `:680`).
    - `_handle_start` builds `_run_uvicorn` thread arguments via straight-line helper
      `self._uvicorn_args(impl, host, port)` (registered in `function-complexity-caps.toml` at
      `cc <= 3, nd <= 1`, adding `+0 CC / +0 ND` to `_handle_start`), returning the 5-tuple `(impl,
      host, port, self.stop_flag, self.send)` when both `self.instance_id` and `self.execution_id`
      are `None` and the 7-tuple `(impl, host, port, self.stop_flag, self.send, self.instance_id,
      self.execution_id)` otherwise. `_run_uvicorn` accepts trailing optional
      `instance_id: str | None = None, execution_id: str | None = None`, binds
      `optional_execution_context(execution_id)` around startup / serve (leaving the `ContextVar`
      unset when `execution_id is None`), attaches `execution_id=execution_id` to `STARTED` /
      `START_FAILED`, and logs `mcp_worker_start_failed instance_id=%s execution_id=%s` at `:140`
      (**Epic AC-3**).
    - `_handle_update_tools` logs `mcp_worker_update_tools_failed instance_id=%s execution_id=%s
      error=%s` at `:298` (**Epic AC-3**) and attaches `execution_id=get_execution_id()` to `ACK` /
      `WORKER_ERROR`.
    - `_handle_update_variables` (`:315`) logs `instance_id=%s execution_id=%s` via
      `self._instance_id_label()` and `execution_id_or_dash()`, and module-level `_build_impl`
      (`:399` `mcp_worker_template_service_initialized`) logs `instance_id=%s execution_id=%s` via
      module-level `_instance_id_label(message.get("instance_id"))` and `execution_id_or_dash()`;
      `worker_activity_log`'s `on_append` sends `make_message("ACTIVITY_RECORDED",
      execution_id=get_execution_id(), entry=encode_activity_entry(entry))` so `EID-4` tool-call
      IDs automatically cross IPC back to the parent without `EID-4` editing
      `mcp_worker_process.py`.
- **`TD-12` boundary:** MCP worker files are **outside** the HTTP/Git `TD-12` partition;
  `mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed` (`:298`) are explicitly
  mandated by Epic AC-3.
- **Tests (`tests/test_mcp_worker_execution_id_propagation.py`, `@pytest.mark.timeout(30)`):**
  - Verifies `make_message` optional `execution_id` round-trip and `v=1` preservation.
  - Verifies supervisor `spawn_worker` → worker `START` → `STARTED` shares the same `execution_id`
    on supervisor and worker logs and IPC envelopes.
  - Forces `mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed` (`:298`) and
    asserts both log `instance_id=<id>` and `execution_id=<eid>`.
  - Verifies `ACTIVITY_RECORDED` envelope carries `execution_id` back to supervisor `on_activity`
    under `execution_context`.
  - Existing suites `test_mcp_ipc_protocol_version_repro.py`,
    `test_mcp_monitor_loop_characterization.py`, `test_mcp_monitor_loop_complexity.py`,
    `test_mcp_worker_main_complexity.py`, `test_mcp_supervisor_lock_discipline.py`,
    `test_mcp_process_isolation_repro.py` pass unchanged; `test_mcp_worker_main_characterization.py`
    passes with both strict 5-parameter `uvicorn_hook` tests
    (`test_ch11_stop_after_start_with_server` at `:701` and
    `test_ch20_one_lock_shared_by_loop_uvicorn_and_activity_log` at `:1074`) 100% unchanged via
    `self._uvicorn_args(impl, host, port)`, and only the **3** updated worker log events / **8**
    constant & assertion lines updated (`TS_LOG` at `:43` used in `_start_events` `:377` by `:394`,
    `:479`, `:504`, plus `:420`, `:494`, `:549-550`, `:633`, `:639`, `:657`).
- **Neighbour coordination:** `PYPOST-1660` (`TD-3`, adds `log_level` to `START` and replaces
  `basicConfig(WARNING)` — additive under `MSG_V = 1`; not a blocker), `PYPOST-1661` (`TD-4`,
  adds metrics IPC messages — additive under `MSG_V = 1`), `PYPOST-1662` (`TD-5`, failure counters
  in `mcp_process_supervisor.py`).

#### `EID-5` — Git Library Operation & Subprocess Spawn Chain (Indicative: 3 SP)

- **Prerequisites:** `EID-1`.
- **Owned files:** `pypost/core/library_manager_service.py`, `pypost/core/git_service.py`,
  `doc/dev/logging.md` (Git correlation note), `tests/test_git_execution_id_propagation.py` (new).
- **Propagation wiring:**
  - `LibraryManagerService` (`library_manager_service.py`): public library operation entry points
    (`clone`, `pull`, `commit`, `push`, `switch_branch`, `status`, `inspect`, `check_dirty`,
    `list_branches`, `delete` at `:483`) wrap execution in `with ensure_execution_context() as eid:`
    and emit a `DEBUG` `library_operation_started operation=%s library_id=%s execution_id=%s` log
    record. Nested calls (`status` → `inspect` → `_git_call("status")`, `pull` → `check_dirty` →
    `_run_git`, `delete` → `get_connection` (`library_manager_get_connection_lookup`) →
    `delete_library_at`) automatically inherit the single outer `eid`.
  - `GitLibraryService` (`git_service.py`): public operation methods (`clone`, `fetch`, `pull`,
    `status`, `list_branches`, `checkout`, `commit`, `push`, `check_dirty`, `delete_library`,
    `delete_library_at`, and `*_at` delegates) wrap execution in `with ensure_execution_context():`
    so direct callers without `LibraryManagerService` also mint one `execution_id` per operation.
  - **Subprocess spawn link (Epic AC-4, `git_service.py:207`):** immediately after
    `proc = subprocess.Popen(...)`, log at `DEBUG`:
    `logger.debug("git_subprocess_spawned subcommand=%s pid=%s execution_id=%s", subcommand,
    proc.pid, eid)`. Capture `eid = execution_id_or_dash()` before defining `_on_cancel` so
    `_terminate_process_tree` logs the same `execution_id` even if cancelled from another thread.
- **Exact Event Ownership Table (`TD-6` vs `TD-12` / `PYPOST-1669` `M-10` partition):**

| Module | In-scope (`EID-5` adds `execution_id=%s`) | Excluded (`PYPOST-1669` / `TD-12` owns) |
| --- | --- | --- |
| `library_manager_service.py` | new `library_operation_started` (`DEBUG`), `library_manager_get_connection_lookup` (`:101`), `library_clone_cleanup_skipped` (`:397`) | `library_manager_list_connections_cancelled` (`:89`), `library_manager_get_connection_cancelled` (`:110`), `library_manager_read_manifest_cancelled` (`:134`), `library_clone_cleanup_failed` (`:401`) |
| `git_service.py` | new `git_subprocess_spawned` (`:207`, Epic AC-4), `git_binary_not_found` (`:219`, retained by `TD-6` per `60-tech-debt.md:163`), `git_process_tree_terminated` (`:150,163`), `git_process_tree_kill_escalated` (`:157`), `git_check_dirty_started` (`:345`), `git_check_dirty_skipped_no_repo` (`:348`), `git_dirty_tree_detected` (`:372`), `git_dirty_tree_clean` (`:379`), `git_manifest_discovery_started` (`:384`), `git_manifest_discovered` (`:393`), `git_manifest_not_found` (`:387,399`), `git_clone_started` (`:435`), `git_clone_destination_not_empty` (`:445`), `git_clone_force_clearing_destination` (`:451`), `git_clone_success` (`:502`), `git_fetch_started` (`:539`), `git_fetch_success` (`:563`), `git_pull_started` (`:598`), `git_pull_blocked_dirty_tree` (`:611`), `git_pull_success` (`:649`), `git_status_started` (`:673`), `git_status_completed` (`:748`), `git_list_branches_started` (`:807`), `git_list_branches_completed` (`:849`), `git_checkout_started` (`:882`), `git_checkout_blocked_dirty_tree` (`:895`), `git_checkout_success` (`:936`), `git_commit_started` (`:967`), `git_commit_success` (`:1015`), `git_push_started` (`:1050`), `git_push_success` (`:1085`), `git_library_deleted` (`:1107,1122`), `git_library_delete_skipped_not_found` (`:1109`) | `git_command_cancelled` (`:253`), `git_command_timeout` (`:270`), `git_status_check_failed` (`:357`), `git_clone_cancelled` (`:472`), `git_clone_failed` (`:488`), `git_fetch_failed` (`:550`), `git_pull_failed` (`:636`), `git_list_branches_failed` (`:815`), `git_checkout_failed` (`:922`) |

- **Tests (`tests/test_git_execution_id_propagation.py`, `@pytest.mark.timeout(30)`):**
  - Drives real local Git `clone` and `pull` (including nested `check_dirty` + `git` spawns)
    through `LibraryManagerService` → `GitLibraryService` → `subprocess.Popen` (`:207`) and
    asserts one identical 16-hex `execution_id` across `library_operation_started`,
    `git_clone_started` / `git_pull_started`, `git_check_dirty_started`, every
    `git_subprocess_spawned` record (with integer `pid`), and `git_clone_success` /
    `git_pull_success`.
  - Verifies direct `GitLibraryService` calls mint their own `execution_id`, and two consecutive
    operations mint distinct IDs.
  - Existing Git and library test suites (`test_git_library_service_repro.py`,
    `test_library_manager_protocol_repro.py`, `test_library_presenter_cancel_repro.py`,
    `test_ui_library_manager.py`, `tests/integration/test_git_cancel_process_tree.py`) pass
    unchanged.
- **Neighbour coordination:** `PYPOST-1669` (`TD-12`, downstream consumer of Git `execution_id`
  propagation), `PYPOST-1662` (`TD-5`, Git counters), `PYPOST-1666` (`TD-9`, URL redaction),
  `PYPOST-1654` (distinct: tracebacks & `LibraryOperationWorker` failure logs), `PYPOST-1628`
  (distinct: Git auth/env hardening & error scrubbing).

#### `EID-4` — MCP Tool Call Chain + Process-Mode Correlation Test & Final Docs (Indicative: 5 SP)

- **Prerequisites:** `EID-1`, `EID-2`, `EID-3`.
- **Owned files:** `pypost/core/mcp_server_impl.py` (**must stay <= 407 LOC**),
  `pypost/core/mcp_activity_log.py`, `pypost/core/mcp_observability.py`, `doc/dev/logging.md`
  (final Epic AC-5 completeness check across all four operation starts),
  `tests/test_mcp_tool_call_execution_id_propagation.py` (new).
- **Propagation wiring:**
  - `MCPServerImpl.call_tool` (`mcp_server_impl.py:150-152`): wraps `await
    self._call_tool_inner(name, arguments)` in `with execution_context():`, minting a fresh
    `execution_id` per inbound tool call (isolated per concurrent async task and automatically
    copied by AnyIO into `run_in_threadpool(self._execute_request_sync, ...)`).
  - `MCPServerImpl` logs `execution_id=%s` on `mcp_response_masking_applied` (`:222`),
    `mcp_param_default_applied` (`:285`), `mcp_execution_variables_merged` (`:297`), and
    `MCPServerImpl: creating RequestService for MCP call` (`:318`), plus a `DEBUG`
    `mcp_tool_call_started` emitted via a helper in uncapped `pypost/core/mcp_observability.py`
    (keeping `mcp_server_impl.py` comfortably <= 407 LOC).
  - `mcp_observability.py`: logs `execution_id=%s` on `mcp_argument_validation_failed` (`:93`) and
    passes `execution_id=get_execution_id()` to `McpActivityEntry.new_call_tool(...)`.
  - `McpActivityEntry` (`mcp_activity_log.py`): adds optional field `execution_id: str | None =
    None` (backward-compatible default), defaults from `get_execution_id()` in `new_call_tool`,
    serializes/deserializes in `to_dict()` / `from_dict()`, and logs `execution_id=%s` on
    `mcp_activity_recorded` (`:164`) using `execution_id_or_dash(entry.execution_id)`.
  - Downstream `RequestService` and `HTTPClient` (already instrumented by `EID-2`) and
    `ACTIVITY_RECORDED` IPC forwarding (already wired by `EID-3`) automatically carry the same
    `execution_id` across both thread mode and process mode!
- **`TD-12` boundary:** MCP files are outside the HTTP/Git `TD-12` partition; downstream
  `RequestService`/`HTTPClient` failure events remain excluded for `PYPOST-1669` as in `EID-2`.
- **Tests (`tests/test_mcp_tool_call_execution_id_propagation.py`, `@pytest.mark.timeout(60)`):**
  - Thread-mode test: `MCPServerImpl.call_tool` → `RequestService` → `HTTPClient` (loopback HTTP
    stub) → `McpActivityLog` asserts the exact same 16-hex `execution_id` across all 4 components,
    and verifies concurrent tool calls receive distinct, non-bleeding IDs.
  - Process-mode test (**Epic AC-6 process-mode MCP leg**, per § 5 above): real `spawn` worker via
    `McpProcessSupervisor` + loopback HTTP stub + test-only pre-`worker_main` `FileHandler` asserts
    the exact same `execution_id` across `mcp_server_impl`, `request_service`, `http_client`, and
    parent `mcp_activity_log` (via `ACTIVITY_RECORDED` IPC), plus distinct worker-start correlation
    between supervisor and worker.
  - Existing MCP suites (`test_mcp_server_impl.py`, `test_mcp_activity_log.py`,
    `test_mcp_validation_observability.py`, `test_mcp_environment_override_policy.py`,
    `test_mcp_hidden_response_fields_masking.py`, `test_mcp_process_isolation_repro.py`) pass
    unchanged.
- **Docs (`doc/dev/logging.md`, Epic AC-5 final verification):** verify `doc/dev/logging.md`
  documents `execution_id`, all four operation starts (GUI send, MCP tool call, library operation,
  MCP worker start), the IPC envelope field, and updated catalog rows for all four chains.
- **Neighbour coordination:** `PYPOST-1659` (`TD-2`, legacy `MCPServerImpl:` log name),
  `PYPOST-1661` (`TD-4`, metrics forwarding), `PYPOST-1664` (`TD-7`, rate limiter & per-call
  summary replacing `mcp_param_default_applied`), `PYPOST-1668` (`TD-11`, catalog alignment after
  `PYPOST-1663`).

### 7. Child Issue Content (Jira Descriptions & Links)

Every created child uses ADF level-3 headings matching `PYPOST-1663` and `PYPOST-1672` precedent:
**Origin & Context**, **Problem & Scope**, **Affected files**, **TD-12 Boundary & Scope
Exclusions**, **Quality-Gate Constraints**, **Acceptance Criteria**, **Dependencies &
Coordination**.

#### Common Origin & Context Block (All 5 Children)

> Child of `PYPOST-1663` (`TD-6` from `PYPOST-1617`, finding `F-P1-007`, P1 — High). Decomposition
> and propagation architecture defined in `PYPOST-1673` (`ai-tasks/PYPOST-1673/20-architecture.md`,
> summary notes in `ai-tasks/PYPOST-1663/decomposition-notes.md`). Tracing/OTel spans remain
> explicitly out of scope.

#### Common Quality-Gate Block (All 5 Children)

- All checks run exclusively through `make` targets (`AGENTS.md`): `make check` (`lint`,
  `check-complexity`, `test`, `verify-ai-tasks`), `make typecheck`, and
  `make check-baseline-metrics`.
- Zero raises to `FILE_CAPS`, `function-complexity-caps.toml`, or `mypy-baseline.json` totals;
  zero new test failures; every new/modified test declares `@pytest.mark.timeout(...)` and uses
  bounded waits (`do-testing`).

#### Cross-Issue Links (Step 4, Best Effort per D-9)

| From | Link Type | Target |
| --- | --- | --- |
| `EID-2`, `EID-3`, `EID-5` | is blocked by (`Blocks`) | `EID-1` |
| `EID-4` | is blocked by (`Blocks`) | `EID-1`, `EID-2`, `EID-3` |
| `EID-1`, `EID-2`, `EID-5` | blocks (`Blocks`) | `PYPOST-1669` (`TD-12`) |
| `EID-2` | relates to (`Relates`) | `PYPOST-1659`, `PYPOST-1665`, `PYPOST-1666` |
| `EID-3` | relates to (`Relates`) | `PYPOST-1660`, `PYPOST-1661`, `PYPOST-1662` |
| `EID-4` | relates to (`Relates`) | `PYPOST-1659`, `PYPOST-1661`, `PYPOST-1664`, `PYPOST-1668` |
| `EID-5` | relates to (`Relates`) | `PYPOST-1662`, `PYPOST-1666`, `PYPOST-1654`, `PYPOST-1628` |

### 8. Step 4 Jira Execution Procedure (Orchestrator)

Follow the `jira-create-issue` skill flow. All Jira writes happen in Step 4 only, executed by the
orchestrator. The MCP hardstop in `AGENTS.md` applies: if Jira MCP is down or fails authentication,
stop and report immediately without bypassing.

1. **Estimate (parallel read-only subagents):** launch 5 estimation subagents in parallel in
   execution order (`EID-1`, `EID-2`, `EID-3`, `EID-5`, `EID-4`), passing each child's exact
   summary, composed description, type `Debt`, priority `High`, labels
   `["audit", "observability", "tech-debt"]`, parent `PYPOST-1663`, repo `/home/src`, and
   references to `10-requirements.md`, this file, and the child's owned modules. Accept only
   Fibonacci `1, 2, 3, 5, 8`. Any `8` requires written rationale copied into the child description
   (`AC-2`); any `13` requires re-splitting before creating any issue.
2. **Create in DAG order (`EID-1` → `EID-2` → `EID-3` → `EID-5` → `EID-4`):**
   - Call `jira_create_issue` sequentially (never batch) passing serialized JSON `issue_payload`
     with `fields`:
     - `project.key = "PYPOST"`
     - `issuetype.name = "Debt"`
     - exact `summary` from § Final Child Issue Table
     - ADF `description` per § 7 with real Jira keys substituted for every prerequisite placeholder
       (DAG order eliminates all forward references!)
     - `priority.name = "High"`
     - `labels = ["audit", "observability", "tech-debt"]`
     - `parent.key = "PYPOST-1663"`
     - `customfield_10016 = <SP>`
   - Log an estimation worklog via `jira_add_worklog(issue_key=<key>, worklog_payload=...)`
     (`role: estimation`, including `timeSpent` / `timeSpentSeconds`) on each newly created key
     when `tokens_used > 0`.
3. **Verify every create immediately** via `jira_get_issue(issue_key=<key>)`: confirm
   `parent.key == "PYPOST-1663"`, `customfield_10016 == <SP>`, `issuetype.name == "Debt"`,
   `priority.name == "High"`, and labels `["audit", "observability", "tech-debt"]`. If `parent` is
   missing, call `jira_link_issue_parent(issue_key=<key>,
   parent_payload='{"fields":{"parent":{"key":"PYPOST-1663"}}}')` once and re-verify; if still
   failing, hardstop without recording unverified keys.
4. **Add to active Sprint 2134:** call `jira_add_issues_to_sprint(sprint_id=2134,
   issues_payload='{"issues":[<keys in execution order: EID-1, EID-2, EID-3, EID-5, EID-4>]}')`.
   Verify via `jira_get_issue` that `customfield_10020` on every key contains sprint id `2134`.
5. **Apply cross-issue links (best effort):** `jira-by-pypost` has no dedicated issue-link tool, so
   apply the `Blocks` and `Relates` rows in § 7 via `jira_update_issue(issue_key=<from_key>,
   update_payload=...)` using serialized JSON `update.issuelinks`:
   - *"is blocked by"* (`EID-2`, `EID-3`, `EID-5` → `EID-1`; `EID-4` → `EID-1`, `EID-2`, `EID-3`):
     ```json
     {"update": {"issuelinks": [{"add": {
       "type": {"name": "Blocks"},
       "inwardIssue": {"key": "<blocker>"}}}]}}
     ```
   - *"blocks"* (`EID-1`, `EID-2`, `EID-5` → `PYPOST-1669`):
     ```json
     {"update": {"issuelinks": [{"add": {
       "type": {"name": "Blocks"},
       "outwardIssue": {"key": "<blocked>"}}}]}}
     ```
   - *"relates to"* (soft neighbour rows in § 7):
     ```json
     {"update": {"issuelinks": [{"add": {
       "type": {"name": "Relates"},
       "outwardIssue": {"key": "<related>"}}}]}}
     ```
   Verify via `jira_get_issue(issue_key=...)` that each link shows the expected direction
   (`inwardIssue.key` / `outwardIssue.key`) and type (`Blocks` / `Relates`). On any link rejection,
   record the error in `00-roadmap.md` and do not retry alternative payloads; descriptions remain
   authoritative.
6. **Execute AC-6 JQL verification queries** via `jira_search_issues_jql(search_payload=...)`
   (serialized JSON `{"jql": "...", "fields": ["summary", "parent", "customfield_10016",
   "customfield_10020"]}`) and record verbatim counts and keys in
   `ai-tasks/PYPOST-1673/00-roadmap.md`:
   - `project = PYPOST AND parent = PYPOST-1663 AND key != PYPOST-1673 AND sprint = 2134` → must
     return **exactly the 5 created keys**.
   - `project = PYPOST AND parent = PYPOST-1663 AND key != PYPOST-1673 AND (sprint != 2134 OR
     sprint is EMPTY OR cf[10016] is EMPTY)` → must return **0 issues**.
7. **Write decomposition notes & update roadmap:** create
   `ai-tasks/PYPOST-1663/decomposition-notes.md` (mirroring
   `ai-tasks/PYPOST-1648/decomposition-notes.md`: epic overview, slicing strategy, child table with
   real keys/SP/dependencies, per-child scope and `TD-12` boundary, neighbour coordination matrix,
   and execution order) and update `ai-tasks/PYPOST-1673/00-roadmap.md` Step 4 sub-items.
8. **Run repository gates:** `make lint` and `make verify-ai-tasks` (`make check` at commit).

## Q&A

**Q: Why use `contextvars` inside `RequestService` and `HTTPClient` instead of adding an
`execution_id` parameter to `ExecuteRequestProtocol.execute` and
`HTTPClientProtocol.send_request`?**
A: Both protocols are `@runtime_checkable` contracts mocked with `MagicMock(spec=...)` and custom
doubles across the test suite (`test_execute_request_protocol.py`, `test_http_client_protocol.py`,
`test_worker.py`, `test_mcp_server_impl.py`). Passing a new keyword argument unconditionally from
`RequestWorker` or `MCPServerImpl` would break protocol-compliant doubles that do not accept it
(`NFR-2`). Binding `execution_context(eid)` at each thread/async entry point and reading
`execution_id_or_dash()` inside `RequestService` and `HTTPClient` keeps both protocol signatures
100% unchanged while guaranteeing end-to-end propagation for both GUI and MCP callers — and
downstream `PYPOST-1669` (`TD-12`) reuses the exact same `ContextVar` read.

**Q: Why not bump `MSG_V` from `1` to `2` in `pypost/core/mcp_worker_ipc.py`?**
A: `tests/test_mcp_ipc_protocol_version_repro.py` explicitly asserts `1 in SUPPORTED_MSG_VERSIONS`,
`make_message("START")["v"] == 1`, and rejects `v=2`. Because both supervisor and worker run from
the same installation and IPC payloads are dicts read via `.get(...)`, adding an optional
`"execution_id"` key (and optional `"instance_id"` on `START`) is fully backward-compatible under
`MSG_V = 1`. It also avoids a version-bump collision when `PYPOST-1660` (`TD-3`) adds `log_level`
to `START` and `PYPOST-1661` (`TD-4`) adds metrics IPC messages.

**Q: How can `EID-4` prove process-mode MCP correlation (Epic AC-6) in Sprint 2134 while
`PYPOST-1660` (`TD-3`) is outside the sprint and `mcp_worker_process.py:151` still uses
`logging.basicConfig(level=logging.WARNING)`?**
A: In Python stdlib, `logging.basicConfig` without `force=True` is a no-op when the root logger
already has a handler. The `EID-4` integration test wraps the `spawn` target in a picklable
test-only function that attaches a `FileHandler(tmp_path / "worker.log")` at `DEBUG` and then calls
unmodified production `worker_main(conn)`. Driving a real MCP tool call against a loopback HTTP
stub captures records from `mcp_server_impl`, `request_service`, `http_client`, and
`mcp_activity_log` in the spawned child alongside the forwarded `ACTIVITY_RECORDED` log in the
parent process — proving 4 components share the exact same `execution_id` with zero production
logging hacks and zero dependency on `PYPOST-1660`.

**Q: Why keep `EID-1` as its own 2 SP child instead of folding it into `EID-2`?**
A: `EID-2`, `EID-3`, and `EID-5` touch completely disjoint production files. Making `EID-1` a tiny
2 SP prerequisite unlocks parallel or arbitrary-order execution of all three operational chains
immediately after `EID-1` lands, keeps every child `<= 5 SP`, and isolates rollback per chain.

**Q: Why does `EID-3` update `mcp_worker_start_failed` and `mcp_worker_update_tools_failed` when
`TD-12` (`PYPOST-1669`) owns failure events?**
A: The `TD-12` (`PYPOST-1669`) partition applies strictly to the § 8.2 **HTTP-chain and Git-chain**
files (`ai-tasks/PYPOST-1617/60-tech-debt.md:163`). `mcp_worker_process.py` is in the MCP chain,
and `PYPOST-1663` Epic AC-3 explicitly mandates adding `instance_id` and `execution_id` to
`mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed` (`:298`) so § 8.4 reports
zero `Unlinked` components.
