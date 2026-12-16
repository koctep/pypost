# Roadmap: PYPOST-1744

## Task Metadata

- **Implementation language**: Python (core MCP IPC, process supervisor, headless worker process,
  complexity-cap registry, and pytest suite), plus Markdown (`doc/dev/logging.md`)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1744/10-requirements.md`.
  - Business reason: child `EID-3` of epic `PYPOST-1663` (`TD-6` / `F-P1-007` from observability
    audit `PYPOST-1617`, P1 — High; decomposed in `PYPOST-1673`). Process-mode MCP workers are
    currently the sole **Unlinked** operational chain in audit § 8.4: IPC envelopes carry no
    execution identifier, `START` omits `instance_id`, and child worker failure logs
    (`mcp_worker_start_failed` at `:140`, `mcp_worker_update_tools_failed` at `:298`) emit neither
    `instance_id` nor `execution_id`, preventing operators from correlating parent supervisor
    lifecycle events, child worker diagnostics, and forwarded activity records.
  - Sources read: Jira `PYPOST-1744` (Debt, High, 5 SP, parent `PYPOST-1663`, Sprint 2134),
    `ai-tasks/PYPOST-1663/decomposition-notes.md`, `ai-tasks/PYPOST-1673/20-architecture.md`,
    `pypost/core/execution_context.py`, `pypost/core/mcp_worker_ipc.py`,
    `pypost/core/mcp_process_supervisor.py`, `pypost/core/mcp_worker_process.py`,
    `function-complexity-caps.toml`, `scripts/audit_baseline_metrics.py`, `mypy-baseline.json`,
    `tests/expected_log_allowlist.yaml`, `tests/test_mcp_ipc_protocol_version_repro.py`,
    `tests/test_mcp_worker_main_characterization.py`, `tests/test_mcp_worker_main_complexity.py`,
    `tests/test_mcp_monitor_loop_characterization.py`,
    `tests/test_mcp_monitor_loop_complexity.py`, `tests/test_mcp_supervisor_lock_discipline.py`,
    and `doc/dev/logging.md`.
  - Baseline verified: `pypost/core/execution_context.py` (102 LOC, landed in `PYPOST-1742`) is
    available; `mcp_worker_ipc.py` is 133 LOC (uncapped, 0 capped functions, `MSG_V = 1`),
    `mcp_process_supervisor.py` is 1,518 LOC (uncapped in `FILE_CAPS`, 26 capped functions in
    `function-complexity-caps.toml`), and `mcp_worker_process.py` is 430 LOC (uncapped in
    `FILE_CAPS`, 17 capped functions in `function-complexity-caps.toml`); `mypy-baseline.json`
    error count is 175; `tests/expected_log_allowlist.yaml` baseline is 255 (margin 5); all IPC
    envelopes, worker log sites (8), supervisor log sites, and exact characterization assertions
    (3 updated worker log events / 8 lines in `test_mcp_worker_main_characterization.py`, plus both
    unchanged 5-parameter `uvicorn_hook` tests at `:701` and `:1074`) verified against live code.
  - Scope boundary & dependencies: depends on `PYPOST-1742` (done); unblocks `PYPOST-1746`
    (`EID-4`). MCP worker files are outside the HTTP/Git `TD-12` (`PYPOST-1669`) partition, and
    `mcp_worker_start_failed` (`:140`) / `mcp_worker_update_tools_failed` (`:298`) are explicitly
    mandated by Epic AC-3. Strictly excludes bumping `MSG_V` from `1`, editing `mcp_server_impl.py`
    / `mcp_activity_log.py` / `mcp_observability.py` (owned by `PYPOST-1746`), editing Git-chain
    files (`PYPOST-1745`), importing `PySide6` in worker/IPC modules, and distributed tracing /
    OTel spans.
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1744/20-architecture.md`.
  - IPC envelope (`pypost/core/mcp_worker_ipc.py`): keeps `MSG_V = 1` and `SUPPORTED_MSG_VERSIONS = frozenset({1})`, adds optional `execution_id: str | None = None` to `make_message` (omitted when `None`/blank), and adds `message_execution_id(message) -> str | None`.
  - Supervisor (`pypost/core/mcp_process_supervisor.py`): adds `_WorkerRecord.execution_id: str | None = None`; mints fresh 16-hex `execution_id` in `spawn_worker` and `_spawn_restart_process` (post-`process.start()` so `test_mcp_supervisor_lock_discipline.py` S4 passes unchanged); attaches `instance_id` + `execution_id` on `START` and `execution_id` on `UPDATE_TOOLS`, `UPDATE_VARIABLES`, `HEARTBEAT`, `STOP`; binds `optional_execution_context` around `on_activity` for `ACTIVITY_RECORDED`; appends `execution_id_suffix(record.execution_id)` in capped monitor helpers (`+0 CC / +0 ND`, with `fmt` suffix concatenation on deferred `exit_slot.log` so frozen `_reap_condemned` stays untouched).
  - Worker (`pypost/core/mcp_worker_process.py`): adds 4 tiny helpers registered in `function-complexity-caps.toml` at `cc <= 3, nd <= 1` (`_instance_id_label`, `_WorkerSession._dispatch_with_context`, `_WorkerSession._record_start_identity`, `_WorkerSession._uvicorn_args`) with zero raises to any existing cap; preserves 5-tuple vs 7-tuple `_run_uvicorn` args for both strict 5-param `uvicorn_hook` tests (`:701`, `:1074`); adds `instance_id=%s execution_id=%s` on Epic AC-3 `mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed` (`:298`) plus `mcp_worker_variables_updated` and `mcp_worker_template_service_initialized` (preserving existing field prefixes for `test_pypost_1563_failing_repro.py:511-512`); forwards `execution_id=get_execution_id()` on `ACTIVITY_RECORDED`.
  - Test & verification plan: targeted 3-event / 8-site update in `tests/test_mcp_worker_main_characterization.py`, new `tests/test_mcp_worker_execution_id_propagation.py` (`pytestmark = pytest.mark.timeout(30)`, bounded waits, isolated `propagate = False` ERROR capture for `+0` allowlist drift), and Make-only quality gates (`make check`, `make typecheck`, `make check-baseline-metrics`).
- [x] **STEP 3: Failing Repro Test**
  - Red test: `tests/test_mcp_worker_execution_id_propagation.py` (9 named test functions across 8 scenarios from `20-architecture.md`; module-level `pytestmark = pytest.mark.timeout(30)`, bounded waits `<= 5.0s`, zero Qt imports, zero `time.sleep`, isolated `propagate = False` log capture on `pypost.core.mcp_worker_process` and `pypost.core.mcp_process_supervisor` for `+0` root ERROR drift).
  - Verified red via `make test PYTEST_ARGS="tests/test_mcp_worker_execution_id_propagation.py"` (wrapped with `td-log`): 9/9 collected cleanly and failed with intended behavioral `AssertionError`s in 0.22s:
    1. `test_ipc_make_message_optional_execution_id_and_extractor`: `make_message("START", execution_id=None)` retains `{"execution_id": None}` instead of omitting it.
    2. `test_spawn_worker_mints_and_propagates_execution_id_and_instance_id`: `_WorkerRecord` has no minted 16-hex `execution_id`.
    3. `test_attempt_restart_mints_distinct_execution_id`: `_WorkerRecord` has no minted 16-hex `execution_id` across spawn/restart.
    4. `test_runtime_updates_and_heartbeat_propagate_execution_id`: `UPDATE_TOOLS` IPC envelope omits `execution_id`.
    5. `test_monitor_loop_appends_execution_id_only_when_bound`: monitor log `mcp_worker_restart_counter_reset` omits `execution_id=<eid>` suffix when bound.
    6. `test_forced_mcp_worker_start_failed_logs_instance_id_and_execution_id`: `_run_uvicorn` logs bare `mcp_worker_start_failed` without `instance_id=- execution_id=-`.
    7. `test_forced_mcp_worker_update_tools_failed_logs_instance_id_and_execution_id`: worker logs `mcp_worker_update_tools_failed error=ValueError` without `instance_id=srv-upd execution_id=<eid>`.
    8. `test_activity_recorded_propagates_execution_id_to_supervisor_callback`: `ACTIVITY_RECORDED` envelope carries no `execution_id`.
    9. `test_uvicorn_args_keeps_5_tuple_when_unbound_and_7_tuple_when_bound`: `_WorkerSession._uvicorn_args` is not yet defined.
  - Verified `make lint` exits `0` (`Test lint OK (408 accepted legacy occurrences)`).
- [x] **STEP 4: Development**
  - [x] Implemented additive `MSG_V = 1` optional `execution_id` handling on `make_message` (omitted
    when `None`/blank) and `message_execution_id` extractor in `pypost/core/mcp_worker_ipc.py`.
  - [x] Implemented supervisor `execution_id` lifecycle minting and propagation in
    `pypost/core/mcp_process_supervisor.py`: appended `_WorkerRecord.execution_id: str | None =
    None`; minted 16-hex `execution_id` in `spawn_worker` and in `_spawn_restart_process` `else:`
    (post-`process.start()`, keeping `test_mcp_supervisor_lock_discipline.py` S4 unchanged);
    propagated `instance_id` + `execution_id` on `START` and `execution_id` on `UPDATE_TOOLS`,
    `UPDATE_VARIABLES`, `HEARTBEAT`, and `STOP`; bound `optional_execution_context` around
    `on_activity` for `ACTIVITY_RECORDED` and correlated `_apply_ipc_message` logs; appended
    `execution_id_suffix(record.execution_id)` to monitor helpers (`+0 CC / +0 ND`, 0 new
    functions, `.replace("%", "%%")` on deferred `exit_slot.log` templates leaving frozen
    `_reap_condemned` untouched).
  - [x] Implemented headless worker identity and execution context propagation in
    `pypost/core/mcp_worker_process.py`: added 4 tiny helpers (`_instance_id_label`,
    `_WorkerSession._dispatch_with_context`, `_WorkerSession._record_start_identity`,
    `_WorkerSession._uvicorn_args`) registered in `function-complexity-caps.toml` at `cc <= 3,
    nd <= 1` with zero raises to existing caps; updated `_run_uvicorn` (`4 / 3`, within `CC < 15,
    ND <= 3`) with optional trailing `instance_id` / `execution_id` kwargs and
    `optional_execution_context`; added `instance_id=%s execution_id=%s` on Epic AC-3
    `mcp_worker_start_failed` and `mcp_worker_update_tools_failed` plus
    `mcp_worker_variables_updated` and `mcp_worker_template_service_initialized`; forwarded
    `execution_id=get_execution_id()` on `ACTIVITY_RECORDED` and worker replies.
  - [x] Applied the exact 3-event / 8-site log-string update in
    `tests/test_mcp_worker_main_characterization.py` (leaving both 5-parameter `uvicorn_hook`
    tests, all `conn.sent` assertions, `LOCAL_KWARGS`, and `initial_stop_flag` untouched).
  - [x] Verification (Make-only):
    - Targeted `make test` (12 suites including `test_mcp_worker_execution_id_propagation.py` and
      all MCP characterization, complexity, lock-discipline, isolation, proxy, tool-refresh,
      `PYPOST-1563`, and log-guardrail suites): **12/12 PASSED** (14.65s).
    - Root-logger ERROR drift check (`tests/test_mcp_worker_execution_id_propagation.py` with
      `--log-file=... --log-file-level=WARNING`): **0 ERROR lines** (`+0` drift).
    - `make lint`: exit `0` (`Test lint OK (408 accepted legacy occurrences)`, `flake8`, Markdown
      lint, relative link check OK).
    - `make check-complexity`: exit `0` (`115 entries checked, 0 violations`, 0 cap raises).
    - `make typecheck`: exit `0` (`mypy baseline OK`, 175 known errors).
    - `make check-baseline-metrics`: exit `0`.
    - `make verify-ai-tasks`: exit `0`.
- [x] **STEP 5: Code Cleanup**
  - Artifact: `ai-tasks/PYPOST-1744/40-code-cleanup.md`.
  - Audited all `PYPOST-1744` diffs (`mcp_worker_ipc.py`, `mcp_process_supervisor.py`,
    `mcp_worker_process.py`, `function-complexity-caps.toml`,
    `tests/test_mcp_worker_main_characterization.py`, and
    `tests/test_mcp_worker_execution_id_propagation.py`); confirmed 0 lines > 100 chars, 0 cap
    raises, frozen kill primitives untouched, `test_mcp_worker_main_characterization.py` limited to
    the 8 planned sites, and `doc/dev/logging.md` untouched.
  - Cleaned `tests/test_mcp_worker_execution_id_propagation.py`: normalized stdlib import order
    (`import` before `from ... import`), made `_make_fake_run_uvicorn(calls=None)` optional to
    drop 2 unasserted `uvicorn_calls` lists, and replaced Step-3 `getattr`/`setattr` scaffolding
    with direct typed attribute/method access.
  - Verified Make-only gates: `make lint`, `make check-complexity` (115/0), `make typecheck` (175
    baseline), `make check-baseline-metrics`, `make verify-ai-tasks`, and targeted 12-suite
    `make test` (12/12 PASSED, 16.00s).
- [x] **STEP 6: Observability**
  - Artifact: `ai-tasks/PYPOST-1744/50-observability.md`.
  - Audited all 39 updated log sites across `pypost/core/mcp_process_supervisor.py` (35: 25
    uncapped lifecycle/control/demux/restart + 10 capped monitor-loop [8 immediate + 2 deferred
    `exit_slot.log` templates using `execution_id_suffix` with `.replace("%", "%%")`]) and
    `pypost/core/mcp_worker_process.py` (4, including Epic AC-3 mandated `mcp_worker_start_failed`
    `:160` and `mcp_worker_update_tools_failed` `:379`), plus additive `MSG_V = 1` envelope handling
    in `pypost/core/mcp_worker_ipc.py`.
  - Confirmed 100% lazy `%` formatting, opaque `instance_id` / 16-hex `execution_id` PII/secret
    safety (zero secret variables, tool inputs, or payload dumps leaked), Qt-free worker boundary,
    `tests/expected_log_allowlist.yaml` prefix alignment with `+0` root-logger ERROR drift
    (isolated `propagate = False` capture on all ERROR-triggering tests), and strict scope
    boundaries (no OTel spans, no high-cardinality Prometheus labels, no edits to production code,
    tests, allowlist, `mcp_server_impl.py`, or `doc/dev/logging.md`).
  - Verified Make-only gates: `make verify-ai-tasks` and `make lint` pass.
- [x] **STEP 7: Technical Debt Analysis**
  - Artifact: `ai-tasks/PYPOST-1744/60-tech-debt.md`.
  - Audited full `PYPOST-1744` diff (`mcp_worker_ipc.py`, `mcp_process_supervisor.py`,
    `mcp_worker_process.py`, `function-complexity-caps.toml`,
    `tests/test_mcp_worker_main_characterization.py`, and
    `tests/test_mcp_worker_execution_id_propagation.py`) against `10-requirements.md`,
    `20-architecture.md`, and `do-testing`.
  - Verdict: **0 BLOCKERs (P0/P1)**, **0 new Jira follow-up issues required**; documented 9
    non-blocking items (6 intentional compatibility shortcuts — deferred `exit_slot.log` suffix
    escaping, post-`process.start()` `restart_eid` minting, `execution_id_suffix` on
    capped/characterization supervisor sites, 5-tuple vs 7-tuple `_uvicorn_args`, 4 pinned worker
    log sites, and Step 8 `doc/dev/logging.md` work — plus 1 `_apply_ipc_message` CC observation
    and 2 minor test-coverage edges) and cross-referenced already-tracked `PYPOST-1746` (`EID-4`),
    `PYPOST-1745` (`EID-5`), `PYPOST-1660` (`TD-3`), `PYPOST-1661` (`TD-4`), `PYPOST-1662`
    (`TD-5`), and `PYPOST-1669` (`TD-12`).
  - Verified explicit `pytestmark = pytest.mark.timeout(30)`, bounded internal waits, `+0`
    root-logger ERROR drift, `0` complexity-cap raises, and Make-only gates (`make verify-ai-tasks`
    and `make lint`).
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/logging.md`:
    - Marked **MCP worker start** as `PYPOST-1744 (implemented)` in `### Operation starts` (leaving
      `PYPOST-1745` and `PYPOST-1746` separate) and updated the `## Execution Identifiers`
      overview paragraph.
    - Added `### MCP worker IPC and supervisor chain (PYPOST-1744)` covering additive optional
      `execution_id` on `MSG_V = 1` envelopes (`make_message`, `message_execution_id`), supervisor
      minting in `spawn_worker` and post-`process.start()` `_spawn_restart_process`, IPC
      propagation across `START`, `UPDATE_TOOLS`, `UPDATE_VARIABLES`, `HEARTBEAT`, `STOP`, and
      `ACTIVITY_RECORDED` (`optional_execution_context` around `on_activity`),
      `execution_id_suffix` (plus deferred `exit_slot.log` `.replace("%", "%%")`) in monitor-loop
      helpers, worker `_WorkerSession` / `_uvicorn_args` (5/7-tuple) / `_run_uvicorn`, Epic AC-3
      `mcp_worker_start_failed` & `mcp_worker_update_tools_failed` plus
      `mcp_worker_variables_updated` & `mcp_worker_template_service_initialized`, and the 4 pinned
      unchanged worker log sites.
    - Added `#### MCP process-mode supervisor and worker (PYPOST-1744)` to the `### MCP` Domain
      Event Catalog covering all 28 supervisor event names (35 enriched sites) and 4 worker event
      names without modifying `PYPOST-1746`-owned rows (`mcp_activity_recorded`, `mcp_tool_call_*`).
  - Verified Make-only gates: `make lint` (`Markdown lint OK (17 files checked)`, `Relative link
    check OK (19 files checked)`) and `make verify-ai-tasks` exit `0`.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1744/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1744/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1744/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1744/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1744/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
