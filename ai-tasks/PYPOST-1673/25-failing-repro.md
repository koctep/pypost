# PYPOST-1673: Step 3 — Failing Repro

Base HEAD: `31548c5f`. No file under `pypost/`, `tests/`, `doc/`, or repository gate configs was
modified, and no Jira write was executed.

## Verdict: `N/A — no behavioral change`

`PYPOST-1673` is a pure decomposition and planning task that creates five child `Debt` issues
(`EID-1`..`EID-5`) under epic `PYPOST-1663` and places them into active **Sprint 2134 ("Execution
ID Propagation")**.

- **Zero runtime or test changes (`AC-9`):** per `ai-tasks/PYPOST-1673/10-requirements.md` (§ Out
  of Scope, `AC-9`) and `ai-tasks/PYPOST-1673/20-architecture.md` (§ Implementation Plan —
  Mandatory Failing Repro), `PYPOST-1673` produces planning artifacts and Jira child issues only;
  no file under `pypost/` or `tests/` is modified.
- **No red-to-green transition in this task:** because no production defect is fixed and no runtime
  behavior changes in `PYPOST-1673`, no automated test can fail on `31548c5f` and turn green after
  Step 4 of `PYPOST-1673`.
- **Precedent:** matches `ai-tasks/PYPOST-1672/00-roadmap.md` Step 3 (`N/A — no behavioral change`
  for Sprint 2133 epic decomposition).
- **Where red tests live:** automated red repro tests and characterization updates belong to Step 3
  of each child issue (`EID-1`..`EID-5`), summarized below from
  `ai-tasks/PYPOST-1673/20-architecture.md` (§ 5 and § 6).

## Planned Red and Characterization Tests Owned by Child Issues (`EID-1`..`EID-5`)

Listed in Sprint 2134 execution order (`20-architecture.md` § Final Child Issue Table):

| Child | Depends on | Planned New Red Test Suite | Timeout | Covers Epic AC |
| --- | --- | --- | --- | --- |
| `EID-1` | — | `tests/test_execution_context.py` | 15 s | AC-1 (shared contract) |
| `EID-2` | `EID-1` | `tests/test_http_execution_id_propagation.py` | 30 s | AC-1 (GUI/HTTP), AC-2, AC-6 (GUI leg) |
| `EID-3` | `EID-1` | `tests/test_mcp_worker_execution_id_propagation.py` | 30 s | AC-1 (worker start), AC-3 (IPC + § 8.4) |
| `EID-5` | `EID-1` | `tests/test_git_execution_id_propagation.py` | 30 s | AC-1 (library/Git), AC-2, AC-4 (spawn) |
| `EID-4` | `EID-1`, `EID-2`, `EID-3` | `tests/test_mcp_tool_call_execution_id_propagation.py` | 60 s | AC-1 (MCP tool call), AC-6 (process-mode MCP leg) |

### `EID-1` — Execution Identifier Contract & Logging Convention Foundation

- **New red suite:** `tests/test_execution_context.py` (`@pytest.mark.timeout(15)`).
- **Red assertions (before `EID-1` Step 4):**
  - `new_execution_id()` yields unique 16-char lowercase hex tokens (`^[0-9a-f]{16}$`).
  - `execution_context` binds, supports nested overrides, and resets in `finally` (including on
    exception).
  - `ensure_execution_context` reuses an active ID, mints one when absent, and honours explicit
    overrides.
  - `optional_execution_context` binds when an ID is provided and acts as a no-op (leaving the
    `ContextVar` unset) when `None`.
  - `execution_id_or_dash` and `execution_id_suffix` format correctly with and without an active
    context.
  - Concurrent `asyncio.gather` tasks remain isolated, and `starlette.concurrency.run_in_threadpool`
    propagates the bound ID into worker threads.
  - `pypost.core.execution_context` imports without pulling `PySide6` (Qt-free contract for
    `mcp_worker_process.py`).
- **Existing suites preserved unchanged:** N/A (additive core module only).

### `EID-2` — GUI HTTP Send Chain (`TabsPresenter` to `HTTPClient`)

- **New red suite:** `tests/test_http_execution_id_propagation.py` (offscreen Qt,
  `@pytest.mark.timeout(30)`).
- **Red assertions (before `EID-2` Step 4 — GUI leg of Epic AC-6):**
  - Drives one real GUI send (`TabsPresenter` → `RequestWorker` (`QThread`) → `RequestService` →
    `HTTPClient` against a loopback `ThreadingHTTPServer` stub) and asserts the exact same 16-hex
    `execution_id` on `caplog` records from `tabs_presenter` (`request_send_initiated`),
    `core.qt.worker` (`worker_run_started`, `worker_run_completed`), `core.request_service`
    (`retry_policy_resolved`, `http_attempt`), `core.http_client` (`request_complete`), and
    `tabs_presenter_worker` (`request_finished`) — proving >= 4 components (exceeding Epic AC-6's
    >= 3 minimum).
  - Asserts two consecutive GUI sends mint two distinct `execution_id` values.
  - Asserts `request_stop_requested` and `worker_stop_requested` share the in-flight send's
    `execution_id`.
  - Respects the `TD-12` (`PYPOST-1669`) `M-10` partition (`20-architecture.md` § 6 `EID-2` table):
    HTTP-chain failure, timeout, and cancel events remain excluded.
- **Existing covering suites preserved unchanged:** `tests/test_tabs_presenter.py`,
  `tests/test_worker.py`, `tests/test_worker_race.py`, `tests/test_execute_request_protocol.py`,
  `tests/test_http_client_protocol.py`, `tests/test_request_service.py`,
  `tests/test_http_client.py`, `tests/test_retry.py` (`ExecuteRequestProtocol` and
  `HTTPClientProtocol` signatures remain unchanged).

### `EID-3` — MCP IPC Envelope, Supervisor, and Worker Lifecycle

- **New red suite:** `tests/test_mcp_worker_execution_id_propagation.py`
  (`@pytest.mark.timeout(30)`).
- **Red assertions (before `EID-3` Step 4 — Epic AC-3 and § 8.4 zero `Unlinked`):**
  - Asserts `make_message` optional `execution_id` round-trip and `message_execution_id` extraction
    under `MSG_V = 1` (omitting `"execution_id"` when `None`).
  - Asserts supervisor `spawn_worker` → worker `START` → `STARTED` shares the same `execution_id`
    across supervisor logs, worker logs, and IPC envelopes.
  - Forces `mcp_worker_start_failed` (`mcp_worker_process.py:140`) and
    `mcp_worker_update_tools_failed` (`mcp_worker_process.py:298`) and asserts both emit
    `instance_id=<id>` and `execution_id=<eid>`.
  - Asserts `ACTIVITY_RECORDED` carries `execution_id` back to supervisor `on_activity` under
    `execution_context`.
- **Existing covering and characterization suites:**
  - **Preserved unchanged:** `tests/test_mcp_ipc_protocol_version_repro.py` (`MSG_V = 1` pins),
    `tests/test_mcp_monitor_loop_characterization.py` (30+ exact-string assertions preserved via
    `execution_id_suffix(record.execution_id)` and `_WorkerRecord.execution_id: str | None = None`),
    `tests/test_mcp_monitor_loop_complexity.py`, `tests/test_mcp_worker_main_complexity.py`,
    `tests/test_mcp_supervisor_lock_discipline.py`, `tests/test_mcp_process_isolation_repro.py`.
  - **Targeted characterization updates in `tests/test_mcp_worker_main_characterization.py`:**
    only the **3** updated worker log events / **8** constant & assertion lines (`TS_LOG` at `:43`
    used in `_start_events` `:377` by `:394`, `:479`, `:504`, plus `:420`, `:494`, `:549-550`,
    `:633`, `:639`, `:657`); all `conn.sent` assertions (`:600`, `:618`, `:632`, `:655`, `:665`,
    `:680`) and both strict 5-parameter `uvicorn_hook` tests
    (`test_ch11_stop_after_start_with_server` at `:701` and
    `test_ch20_one_lock_shared_by_loop_uvicorn_and_activity_log` at `:1074`) stay 100% unchanged via
    `optional_execution_context` and `self._uvicorn_args(impl, host, port)`.

### `EID-5` — Git Library Operations and Subprocess Spawns

- **New red suite:** `tests/test_git_execution_id_propagation.py` (`@pytest.mark.timeout(30)`).
- **Red assertions (before `EID-5` Step 4 — Epic AC-4 and Git chain of Epic AC-1):**
  - Drives real local Git `clone` and `pull` (including nested `check_dirty` + `git` spawns)
    through `LibraryManagerService` → `GitLibraryService` → `subprocess.Popen`
    (`git_service.py:207`) and asserts one identical 16-hex `execution_id` across
    `library_operation_started`, `git_clone_started` / `git_pull_started`,
    `git_check_dirty_started`, every `git_subprocess_spawned` record (with integer `pid`), and
    `git_clone_success` / `git_pull_success`.
  - Asserts direct `GitLibraryService` calls mint their own `execution_id`, and two consecutive
    operations mint distinct IDs.
  - Respects the `TD-12` (`PYPOST-1669`) `M-10` partition (`20-architecture.md` § 6 `EID-5` table):
    Git-chain failure, timeout, and cancel events remain excluded.
- **Existing covering suites preserved unchanged:** `tests/test_git_library_service_repro.py`,
  `tests/test_library_manager_protocol_repro.py`, `tests/test_library_presenter_cancel_repro.py`,
  `tests/test_ui_library_manager.py`, `tests/integration/test_git_cancel_process_tree.py`.

### `EID-4` — MCP Tool Calls and Process-Mode Correlation Verification

- **New red suite:** `tests/test_mcp_tool_call_execution_id_propagation.py`
  (`@pytest.mark.timeout(60)`).
- **Red assertions (before `EID-4` Step 4 — process-mode MCP leg of Epic AC-6):**
  - **Thread mode:** `MCPServerImpl.call_tool` → `RequestService` → `HTTPClient` (loopback HTTP
    stub) → `McpActivityLog` asserts the exact same 16-hex `execution_id` across all 4 components
    and verifies concurrent tool calls receive distinct, non-bleeding IDs.
  - **Process mode (independent of `PYPOST-1660` per `20-architecture.md` § 5):** spawns a real
    `multiprocessing` `"spawn"` worker via `McpProcessSupervisor` + loopback
    `ThreadingHTTPServer` stub + picklable test-only pre-`worker_main` `FileHandler` wrapper, and
    asserts the exact same 16-hex `call_eid` across 4 components (`pypost.core.mcp_server_impl`,
    `pypost.core.request_service`, `pypost.core.http_client`, and `pypost.core.mcp_activity_log` in
    both child and parent processes via `ACTIVITY_RECORDED` IPC), plus distinct worker-start
    correlation (`start_eid` on `mcp_process_supervisor` and `mcp_worker_process` != `call_eid`).
- **Existing covering suites preserved unchanged:** `tests/test_mcp_server_impl.py`,
  `tests/test_mcp_activity_log.py`, `tests/test_mcp_validation_observability.py`,
  `tests/test_mcp_environment_override_policy.py`,
  `tests/test_mcp_hidden_response_fields_masking.py`, `tests/test_mcp_process_isolation_repro.py`.

## Verification

- Working-tree check: only `ai-tasks/PYPOST-1673/00-roadmap.md` and
  `ai-tasks/PYPOST-1673/25-failing-repro.md` touched in Step 3 (`git diff --stat` empty; zero
  changes under `pypost/` or `tests/`).
- Gates executed via `make`:
  - `make lint` — exit 0
  - `make verify-ai-tasks` — exit 0
