# PYPOST-1744: Technical Debt Analysis

Honest post-implementation evaluation of the `PYPOST-1744` (`EID-3`, child of epic `PYPOST-1663`)
changes across `pypost/core/mcp_worker_ipc.py`, `pypost/core/mcp_process_supervisor.py`,
`pypost/core/mcp_worker_process.py`, `function-complexity-caps.toml`,
`tests/test_mcp_worker_main_characterization.py`, and
`tests/test_mcp_worker_execution_id_propagation.py` against
`ai-tasks/PYPOST-1744/10-requirements.md`, `ai-tasks/PYPOST-1744/20-architecture.md`, and
`do-testing` rules.

**Summary Verdict:**

- **BLOCKER items (P0 / P1):** `0`
- **NON-BLOCKER items (intentional architectural trade-offs, minor observations, and Step 8
  in-task work):** `9` (6 shortcuts, 1 code-quality observation, 2 test-coverage edges)
- **New Jira follow-up issues required:** `0` (all adjacent MCP observability work, downstream
  tool-call correlation, sibling Git-chain correlation, and HTTP/Git failure enrichment are
  already tracked in existing Jira issues)

## Shortcuts Taken

No temporary hacks, crutches, or unapproved architectural deviations were introduced across the
three production modules, complexity-cap registry, or tests. The following intentional design
compromises and scope-boundary choices are documented for transparency:

1. **`NON-BLOCKER` — Deferred `exit_slot.log` suffix concatenation instead of updating frozen
   `_reap_condemned` (`pypost/core/mcp_process_supervisor.py:181-197`, `:1235-1247`, `:1276-1286`):**
   - `_handle_heartbeat_timeout` (`:1235-1247`) and `_fail_heartbeat_timeout` (`:1276-1286`)
     concatenate `+ execution_id_suffix(record.execution_id).replace("%", "%%")` onto the deferred
     `fmt` string rather than adding a `%s` format argument.
   - *Rationale:* Explicitly specified in `20-architecture.md`. Frozen `PYPOST-1647` kill
     primitive `_reap_condemned` (`:181-197`, pinned at `cc=3, nd=2` by
     `tests/test_mcp_monitor_loop_complexity.py`) executes
     `logger.log(level, fmt, *args, slot.value)` (`:191`), which always binds `slot.value`
     (`exitcode`) to the final `%s` placeholder. Escaping `%` via `.replace("%", "%%")` and
     appending to `fmt` leaves `_reap_condemned` untouched, preserves `exitcode=%s` formatting,
     adds `+0 CC / +0 ND` to both capped helpers, and emits no suffix when `record.execution_id`
     is `None`.
   - *Follow-up needed:* None.
2. **`NON-BLOCKER` — Minting `restart_eid` after `process.start()` succeeds
   (`pypost/core/mcp_process_supervisor.py:1392`, `:1508-1531`):**
   - `_spawn_restart_process` mints `restart_eid = new_execution_id()` and writes
     `record.execution_id = restart_eid` inside the `else:` branch (`:1520-1521`) after
     `process.start()` succeeds, rather than before `process.start()`. If `process.start()`
     raises, `mcp_worker_restart_process_start_failed` (`:1511-1517`) logs the prior generation's
     `record.execution_id` via `execution_id_suffix(record.execution_id)` (omitted when `None`).
   - *Rationale:* Explicitly designed in `20-architecture.md` to preserve
     `tests/test_mcp_supervisor_lock_discipline.py:337-354` (`test_s4`, exact equality assertion at
     `:352` on `"mcp_worker_restart_process_start_failed instance_id=w1 error=spawn boom"` with a
     directly constructed `_WorkerRecord` where `execution_id=None`) 100% unchanged, while every
     successful restart mints a distinct 16-hex `execution_id` and production spawn failures still
     correlate to the prior generation.
   - *Minor note:* `_attempt_restart` reads `restart_eid = record.execution_id` at `:1392`
     immediately after `_spawn_restart_process` releases `self._lock`. Because `_queue_due_restart`
     clears `next_retry_deadline = None` under `_lock`, only one restart thread mutates
     `record.execution_id` at a time, so this read is race-free in practice.
   - *Follow-up needed:* None.
3. **`NON-BLOCKER` — Mixed `execution_id=%s` (`-` fallback) vs `execution_id_suffix` (omitted when
   `None`) across supervisor log sites (`pypost/core/mcp_process_supervisor.py`):**
   - Spawn, runtime update, IPC demux, and restart-complete log sites (`:391`, `:456`, `:465`,
     `:507`, `:819`, `:831`, `:847`, `:859`, `:868`, `:877`, `:900`, `:909`, `:1413`, `:1463`,
     `:1522`) always emit `execution_id=<eid|->`, whereas capped monitor-loop (`:961`, `:1001`,
     `:1029`, `:1065`, `:1076`, `:1143`, `:1173`, `:1217`, `:1235`, `:1276`), stop/shutdown
     (`:579`, `:591`, `:607`, `:621`, `:635`, `:667`), and restart-failure (`:1368`, `:1511`,
     `:1559`, `:1574`) sites use `execution_id_suffix(...)` so no suffix is emitted when
     `record.execution_id is None`.
   - *Rationale:* Preserves all 30+ exact-string assertions in
     `tests/test_mcp_monitor_loop_characterization.py` and `test_s4` in
     `tests/test_mcp_supervisor_lock_discipline.py` unchanged with `+0 CC / +0 ND`. Every real
     worker launched via `spawn_worker` or restarted via `_spawn_restart_process` always has a
     minted 16-hex `record.execution_id`, so production logs uniformly emit `execution_id=<16-hex>`.
   - *Follow-up needed:* None.
4. **`NON-BLOCKER` — Conditional 5-tuple vs 7-tuple `_WorkerSession._uvicorn_args`
   (`pypost/core/mcp_worker_process.py:291-308`):**
   - `_uvicorn_args` returns the legacy 5-tuple `(impl, host, port, self.stop_flag, self.send)`
     when both `self.instance_id is None` and `self.execution_id is None`, and a 7-tuple otherwise.
   - *Rationale:* Keeps both strict 5-parameter `uvicorn_hook` characterization tests in
     `tests/test_mcp_worker_main_characterization.py` (`test_ch11_stop_after_start_with_server` at
     `:723` and `test_ch20_one_lock_shared_by_loop_uvicorn_and_activity_log` at `:1096`) 100%
     unchanged (`AC-4`). In production, `START` always includes both `instance_id` and
     `execution_id`, so `_run_uvicorn` always receives the 7-tuple.
   - *Follow-up needed:* None.
5. **`NON-BLOCKER` — Four pinned worker log sites intentionally left without `instance_id` /
   `execution_id` (`pypost/core/mcp_worker_process.py:184`, `:315`, `:440`, `:450`):**
   - `mcp_worker_fatal` (`:184`), `mcp_worker_ipc_version_rejected` (`:315`, pre-trust), and both
     `mcp_worker_debug_opcode_rejected` sites (`:440`, `:450`) remain exact unchanged messages as
     pinned by `tests/test_mcp_worker_main_characterization.py` (CH-12, CH-14, CH-18, CH-20,
     CH-22). Meanwhile, outgoing `START_FAILED` / `WORKER_ERROR` IPC envelopes from `_reject_version`
     (`:323-336`) and `worker_main` (`:187-192`) still carry `execution_id=session.execution_id`
     when bound.
   - *Follow-up needed:* None (explicitly agreed in `10-requirements.md` § Verified IPC Envelope &
     Log Event Inventory).
6. **`NON-BLOCKER` — `doc/dev/logging.md` update deferred to Step 8 (`AC-5` / `FR-9`):**
   - Per `td-roadmap` and `20-architecture.md`, `doc/dev/logging.md` is owned by Step 8
     (`td-70-dev-docs`), which runs immediately after Step 7 and completes `AC-5` before
     `PYPOST-1744` is committed and closed.
   - *Follow-up needed:* None (completed within `PYPOST-1744` Step 8).

## Code Quality Issues

No P0/P1 defects, linter errors, type regressions, complexity-cap violations, or `FILE_CAPS`
breaches were introduced:

- **Complexity-cap discipline (`make check-complexity` — `115` entries checked, `0` violations,
  `0` cap raises):**
  - `pypost/core/mcp_worker_ipc.py` (`153` LOC, uncapped, `0` capped entries): `make_message`
    (`:80-92`, `13 LOC / CC 3 / ND 2`), `message_execution_id` (`:95-101`, `7 LOC / CC 3 / ND 1`).
  - `pypost/core/mcp_process_supervisor.py` (`1,605` LOC, uncapped in `FILE_CAPS`, `26` capped
    entries): **all 26 capped functions** (including all 6 frozen `PYPOST-1647` kill primitives
    `_escalate_kill`, `_CondemnedProcesses.*`, `_reap_condemned`) incurred **`+0 CC / +0 ND`**
    and `0` new functions were added.
  - `pypost/core/mcp_worker_process.py` (`528` LOC, uncapped in `FILE_CAPS`, `17` existing capped
    entries + `4` new entries in `function-complexity-caps.toml:403-425`): all 17 existing capped
    functions stayed at **`+0 CC / +0 ND`**; `_run_uvicorn` (`:83-174`, `BASELINE`) moved from
    `CC 4 / ND 2` to `CC 4 / ND 3` (strictly within `CC < 15, ND <= 3`); and the 4 tiny new
    helpers match their tight caps (`_instance_id_label` `3 / 1`,
    `_WorkerSession._dispatch_with_context` `2 / 1`, `_WorkerSession._record_start_identity`
    `3 / 1`, `_WorkerSession._uvicorn_args` `3 / 1`).
- **Pre-existing high-CC uncapped supervisor method (`NON-BLOCKER` observation):**
  - `McpProcessSupervisor._apply_ipc_message` (`pypost/core/mcp_process_supervisor.py:777-916`,
    uncapped) grew modestly from `119 LOC / CC 22 / ND 3` on `HEAD` to `140 LOC / CC 25 / ND 3`
    (`+3 CC, +0 ND` from `record_eid` / `activity_eid` / `resolved_eid` fallback expressions).
    `update_tools` (`:432-471`) and `update_variables` (`:473-512`) each rose `+1 CC` (`7 -> 8`,
    `ND 2`), while `spawn_worker`, `stop_worker`, `_attempt_restart`, `_spawn_restart_process`,
    and `_handle_restart_failure` had `+0 CC / +0 ND`. Refactoring `_apply_ipc_message` into
    per-message-type handlers was deliberately avoided to stay strictly within `PYPOST-1744` scope
    and keep `test_mcp_monitor_loop_complexity.py`'s frozen baseline list untouched.
- **Child worker log-level floor (pre-existing, tracked in `PYPOST-1660` / `TD-3`):**
  - `worker_main` (`pypost/core/mcp_worker_process.py:179`) still configures
    `logging.basicConfig(level=logging.WARNING)`. Both Epic AC-3 `ERROR` failure logs
    (`mcp_worker_start_failed` at `:160`, `mcp_worker_update_tools_failed` at `:379`) emit above
    that threshold, whereas `DEBUG` worker logs (`mcp_worker_variables_updated` at `:399`,
    `mcp_worker_template_service_initialized` at `:494`) only surface once child log-level
    configuration and forwarding land in `PYPOST-1660` (`TD-3`).
- **Typing, linting, formatting, and boundaries:**
  - `make typecheck`: `mypy-baseline.json` unchanged at `175` known errors (`+0`).
  - `make lint`: `0` flake8 errors, `0` lines > 100 chars, test-lint baseline unchanged at `408`.
  - **Hardcoded values:** None introduced in production code (`EXECUTION_ID_FIELD`, generation,
    and formatting helpers remain centralized in `pypost/core/execution_context.py`).
  - **Qt-free boundary:** Verified zero `PySide6` imports in `mcp_worker_ipc.py` and
    `mcp_worker_process.py` (enforced via AST check at
    `tests/test_mcp_worker_execution_id_propagation.py:406-418`, `:460-461`).
  - **Protocol compatibility:** `MSG_V = 1` (`:10`) and `SUPPORTED_MSG_VERSIONS = frozenset({1})`
    (`:11`) remain unchanged.

## Missing Tests

### Timeout, Bounded-Wait, and `caplog` Guardrail Compliance (`do-testing`)

- **Explicit timeout markers: PASS (`0 BLOCKERs`).**
  - `tests/test_mcp_worker_execution_id_propagation.py:54` declares module-level
    `pytestmark = pytest.mark.timeout(30)` covering all 9 tests (within the 10–30 s pure-unit
    tier).
  - `tests/test_mcp_worker_main_characterization.py:31` retains module-level
    `pytestmark = pytest.mark.timeout(30)`.
- **Bounded internal waits: PASS.** Every wait/join in
  `tests/test_mcp_worker_execution_id_propagation.py` uses an explicit bound (`WAIT_TIMEOUT_S =
  5.0` at `:59`) with zero `time.sleep` calls:
  - `_InProcessPipe.poll`: `self._cond.wait(timeout=remaining)` (`:139`)
  - `_InProcessWorkerProcess.join`: `self._thread.join(timeout=bounded)` (`:233`)
  - `_InProcessContext.cleanup` and restart test join: `proc.join(timeout=WAIT_TIMEOUT_S)`
    (`:280`, `:585`)
  - `_make_fake_run_uvicorn`: `server._exit_event.wait(timeout=WAIT_TIMEOUT_S)` (`:324`)
  - `_stop_monitor_thread_and_rearm`: `sup._monitor_thread.join(timeout=WAIT_TIMEOUT_S)` (`:332`)
  - `_wait_applied_count`: `applied_cond.wait(timeout=remaining)` (`:671`)
- **Error-path logging & allowlist guardrail: PASS.** Every test in
  `tests/test_mcp_worker_execution_id_propagation.py` that exercises worker or supervisor `ERROR`
  paths — including forced `mcp_worker_start_failed` (`:987`, `:1008`), forced
  `mcp_worker_update_tools_failed` (`:1079`), and monitor-loop `ERROR` paths (`:855`, `:915`) —
  captures records via `_capture_isolated_logs` (`:78-97`, temporarily setting `propagate = False`
  and restoring `propagate`, `level`, and handlers in `finally`). Verified at **0 root-logger
  ERROR lines** (`+0` drift against `tests/expected_log_allowlist.yaml:16-17`, `baseline: 255`,
  `margin: 5`).

### Coverage Assessment

All 8 architecture scenarios (9 test functions) in
`tests/test_mcp_worker_execution_id_propagation.py`, the targeted 8-site update in
`tests/test_mcp_worker_main_characterization.py`, and all unchanged MCP characterization,
complexity, lock-discipline, isolation, proxy, tool-refresh, `PYPOST-1563`, and log-guardrail
suites pass cleanly (12/12 suites). Two minor, non-blocking coverage edges are noted:

1. **`NON-BLOCKER` — Secondary supervisor error-path logs & `startup_with_notify` / `OSError`
   worker branch:**
   - `tests/test_mcp_worker_execution_id_propagation.py` directly asserts `execution_id` on
     `mcp_worker_spawned`, `mcp_worker_started`, `mcp_worker_stop_requested`,
     `mcp_worker_stop_finished`, `mcp_worker_restarted`, `mcp_worker_update_tools_sent`,
     `mcp_worker_ipc_ack`, `mcp_worker_heartbeat_pong`, all 8 monitor-loop immediate/deferred
     scenarios, `mcp_worker_template_service_initialized`, `mcp_worker_variables_updated`, both
     Epic AC-3 worker failure logs (`mcp_worker_start_failed` via `create_app()` exception and
     `mcp_worker_update_tools_failed`), and `ACTIVITY_RECORDED` → `on_activity`.
   - Secondary error branches (`mcp_worker_update_tools_send_failed` `:465`,
     `mcp_worker_update_variables_send_failed` `:507`, `mcp_worker_terminate` `:607`,
     `mcp_worker_kill` `:621`, `mcp_worker_restart_cancelled` `:579` / `:667`,
     `mcp_worker_activity_decode_failed` `:819`, `mcp_worker_activity_callback_failed` `:831`,
     supervisor-side `mcp_worker_start_failed` `:859`, `mcp_worker_ipc_error` `:877`,
     `mcp_worker_heartbeat_pong_mismatch` `:909`, `mcp_worker_restart_admission_rejected` `:1368`,
     `mcp_worker_restart_start_send_failed` `:1413`, bound-ID
     `mcp_worker_restart_process_start_failed` `:1511`, and the worker `OSError` /
     `startup_with_notify` `START_FAILED` branch at `mcp_worker_process.py:114-158`) rely on the
     exact same `make_message(..., execution_id=...)` / `execution_id_or_dash` /
     `execution_id_suffix` primitives verified elsewhere rather than dedicated assertions per site.
   - *Follow-up needed:* None (adequate coverage for `AC-1`–`AC-5`).
2. **`NON-BLOCKER` — Real `multiprocessing` `"spawn"` end-to-end tool-call correlation:**
   - `tests/test_mcp_worker_execution_id_propagation.py` uses in-process daemon threads and
     `_InProcessPipe` for fast, deterministic, socket-free assertions, while
     `tests/test_mcp_process_isolation_repro.py` and `tests/test_mcp_process_proxy_repro.py`
     verify live `spawn` subprocess startup/proxy behavior without regressions. End-to-end real
     `spawn` process-mode tool-call correlation (`MCPServerImpl.call_tool` → `ACTIVITY_RECORDED` →
     parent `on_activity`) is owned by downstream `PYPOST-1746` (`EID-4`).
   - *Follow-up needed:* Already tracked in `PYPOST-1746` (`EID-4`).

## Performance Concerns

None.

- **Per-operation overhead:** one `uuid.uuid4().hex[:16]` mint per worker spawn/restart (or
  unbound runtime update), one optional 16-char `"execution_id"` string entry in IPC dict
  envelopes (omitted when unbound), and O(1) CPython `ContextVar.set()` / `reset()` pairs in
  `_dispatch_with_context`, `_run_uvicorn`, and `_apply_ipc_message`'s `ACTIVITY_RECORDED` branch
  — negligible relative to process spawn, pipe serialization, and HTTP/MCP serving.
- **Formatting & memory safety:** 100% lazy `%` formatting across all 39 enriched log sites,
  zero new threads/locks/caches, and only one optional 16-char `str` stored on `_WorkerRecord`
  and `_WorkerSession`.
- **Child process RSS:** zero new third-party or Qt imports added to `mcp_worker_ipc.py` or
  `mcp_worker_process.py`.

## Acceptance Criteria Assessment (`10-requirements.md`)

| Criterion | Status at Step 7 | Classification | Notes |
| --- | --- | --- | --- |
| **AC-1** — `MSG_V = 1` contract preserved with optional `execution_id` and extractor | **MET** | `N/A` (satisfied) | `MSG_V = 1` and `SUPPORTED_MSG_VERSIONS = frozenset({1})` unchanged; `make_message` omits `None`/blank `execution_id`; `message_execution_id` handles valid/blank/non-string; `test_mcp_ipc_protocol_version_repro.py` passes unchanged. |
| **AC-2** — End-to-end supervisor ↔ worker lifecycle, monitor, and `ACTIVITY_RECORDED` correlation | **MET** | `N/A` (satisfied) | Verified across spawn, distinct restart `execution_id`, `START`/`STARTED`/`UPDATE_TOOLS`/`UPDATE_VARIABLES`/`HEARTBEAT`/`STOP`/`EXITED`/`ACK`/`HEARTBEAT_PONG`, immediate + deferred monitor logs, and bidirectional `ACTIVITY_RECORDED` → `on_activity`. |
| **AC-3** — Epic AC-3 worker failure logs (`mcp_worker_start_failed`, `mcp_worker_update_tools_failed`) + lifecycle logs carry `instance_id` & `execution_id` | **MET** | `N/A` (satisfied) | Verified at `mcp_worker_process.py:160`, `:379`, `:399`, `:494` with automated forced-failure tests and `+0` root-logger ERROR drift (`tests/expected_log_allowlist.yaml` untouched). |
| **AC-4** — Characterization, complexity, lock-discipline, and isolation suites green with 0 cap raises | **MET** | `N/A` (satisfied) | All 6 unchanged suites pass 100% unchanged; `test_mcp_worker_main_characterization.py` updated at exactly 3 events / 8 sites with both 5-param `uvicorn_hook` tests (`:723`, `:1096`) untouched; `make check-complexity` passes (`115` entries, `0` violations, `0` cap raises). |
| **AC-5** — Dedicated correlation test suite and `doc/dev/logging.md` documentation | **TEST MET / DOC PENDING STEP 8** | `NON-BLOCKER` (in-task) | `tests/test_mcp_worker_execution_id_propagation.py` (9 tests, `timeout(30)`, bounded waits) passes; `doc/dev/logging.md` update executes in Step 8 (`td-70-dev-docs`) before commit/close. |
| **AC-6** — Make-only quality gates pass with zero baseline/cap/allowlist raises | **MET (targeted; full `make check` after Step 8)** | `NON-BLOCKER` (in-task) | `make lint`, `make check-complexity` (115/0), `make typecheck` (175 baseline), `make check-baseline-metrics`, `make verify-ai-tasks`, and 12/12 MCP & guardrail suites pass; full `make check` runs after Step 8 docs edit. |

## Follow-up Tasks

**New Jira issues needed: `0`.** No P0/P1 blockers or unticketed P2/P3 debt were introduced by
`PYPOST-1744`.

All downstream, sibling, and adjacent observability items surfaced during this analysis are already
tracked in existing Jira issues (do not duplicate):

- **`PYPOST-1746` (`EID-4`)** (`NON-BLOCKER — already tracked`): sibling Epic `PYPOST-1663` child
  propagating `execution_id` across MCP tool calls and activity log (`MCPServerImpl.call_tool` →
  `RequestService` → `HTTPClient` → `McpActivityLog` / `mcp_observability`), plus real `spawn`
  process-mode tool-call correlation end-to-end. Directly reuses the `ACTIVITY_RECORDED` worker
  forwarding (`mcp_worker_process.py:486-492`) and supervisor `optional_execution_context` binding
  (`mcp_process_supervisor.py:828-829`) landed in `PYPOST-1744` without requiring further edits to
  IPC, supervisor, or worker modules.
- **`PYPOST-1745` (`EID-5`)** (`NON-BLOCKER — already tracked`): sibling Epic `PYPOST-1663` child
  propagating `execution_id` across Git library operations and subprocess spawns
  (`LibraryManagerService` → `GitLibraryService` → `git`).
- **`PYPOST-1660` (`TD-3`)** (`NON-BLOCKER — already tracked`): shared child-worker logging setup,
  log-level propagation from `START`, and worker log forwarding to parent logs (replaces the
  pre-existing `logging.basicConfig(level=logging.WARNING)` at `mcp_worker_process.py:179` so
  worker `DEBUG` logs such as `mcp_worker_template_service_initialized` and
  `mcp_worker_variables_updated` surface in live spawned children).
- **`PYPOST-1661` (`TD-4`)** (`NON-BLOCKER — already tracked`): process-mode MCP worker metrics
  IPC forwarding (separate from `execution_id` correlation; `execution_id` must remain excluded
  from Prometheus metric labels to avoid cardinality explosion).
- **`PYPOST-1662` (`TD-5`)** (`NON-BLOCKER — already tracked`): bounded-reason failure counters
  for MCP worker and supervisor failures.
- **`PYPOST-1669` (`TD-12`)** (`NON-BLOCKER — already tracked`): HTTP-chain and Git-chain `M-10`
  failure, timeout, and cancel event enrichment (partitioned strictly outside `PYPOST-1744`'s MCP
  worker/supervisor scope; Epic AC-3 worker failure logs were completed here).
