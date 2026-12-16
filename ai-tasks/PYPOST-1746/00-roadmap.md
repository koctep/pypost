# Roadmap: PYPOST-1746

## Task Metadata

- **Implementation language**: Python (core MCP server implementation, MCP observability, MCP
  activity log, and pytest suite), plus Markdown (`doc/dev/logging.md`)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1746/10-requirements.md`.
  - Business reason: child `EID-4` of epic `PYPOST-1663` (`TD-6` / `F-P1-007` from observability
    audit `PYPOST-1617`, P1 — High; decomposed in `PYPOST-1673`). Audit § 8.4 rated the **MCP
    (thread mode) tool call** operational chain as **Partial** because `MCPServerImpl` mints no
    execution identifier per inbound tool invocation, preventing correlation across
    `MCPServerImpl`, `RequestService`, `HTTPClient`, and `McpActivityLog` (both in-process and
    across the process-mode `ACTIVITY_RECORDED` IPC boundary). Closing `PYPOST-1746` also delivers
    the process-mode MCP end-to-end correlation proof (Epic AC-6, independent of `PYPOST-1660`) and
    completes the final Epic AC-5 audit of `doc/dev/logging.md` across all four operation starts.
  - Sources read: Jira `PYPOST-1746` (Debt, High, 5 SP, parent `PYPOST-1663`, Sprint 2134),
    `ai-tasks/PYPOST-1663/decomposition-notes.md`, `ai-tasks/PYPOST-1673/20-architecture.md`,
    `pypost/core/execution_context.py`, `pypost/core/mcp_server_impl.py`,
    `pypost/core/mcp_observability.py`, `pypost/core/mcp_activity_log.py`,
    `pypost/core/mcp_worker_process.py`, `pypost/core/mcp_server_registry.py`,
    `pypost/core/mcp_proxy_server_impl.py`, `pypost/core/websocket_mcp_tools.py`,
    `doc/dev/logging.md`, `scripts/audit_baseline_metrics.py`, `function-complexity-caps.toml`,
    `mypy-baseline.json`, `tests/expected_log_allowlist.yaml`, and existing MCP test suites
    (`tests/test_mcp_activity_log.py`, `tests/test_mcp_server_impl.py`,
    `tests/test_mcp_validation_observability.py`, `tests/test_mcp_hidden_response_fields_masking.py`,
    `tests/test_mcp_worker_main_characterization.py`,
    `tests/test_mcp_worker_execution_id_propagation.py`,
    `tests/test_mcp_process_isolation_repro.py`).
  - Baseline verified: `pypost/core/execution_context.py` (102 LOC, landed in `PYPOST-1742`),
    downstream `RequestService`/`HTTPClient` context reads (`PYPOST-1743`), and process-mode
    `ACTIVITY_RECORDED` IPC forwarding + supervisor binding (`PYPOST-1744`) are in place;
    `pypost/core/mcp_server_impl.py` is 403 LOC against `FILE_CAPS` 407 LOC (4 lines headroom,
    0 capped functions, 0 mypy baseline errors, 5 existing logger calls = 4 in-scope + 1 init-only
    out-of-scope); `pypost/core/mcp_observability.py` is 115 LOC (uncapped, 0 capped functions,
    0 mypy baseline errors, 1 existing in-scope logger call + new `DEBUG mcp_tool_call_started`);
    `pypost/core/mcp_activity_log.py` is 191 LOC (uncapped, 0 capped functions, 0 mypy baseline
    errors, 2 existing logger calls = 1 in-scope `mcp_activity_recorded` + 1 out-of-scope
    `mcp_activity_cleared`); `mypy-baseline.json` error count is 175; `tests/expected_log_allowlist.yaml`
    baseline is 255 (margin 5); all existing MCP test assertions verified compatible with optional
    `McpActivityEntry.execution_id` and trailing `execution_id=%s`.
  - Scope boundary & dependencies: depends on `PYPOST-1742`, `PYPOST-1743`, and `PYPOST-1744`
    (all landed); independent of `PYPOST-1660` (outside Sprint 2134). MCP files are outside the
    HTTP/Git `TD-12` partition; downstream `RequestService` and `HTTPClient` failure/timeout/cancel
    events remain excluded for `PYPOST-1669`. Excludes `MCPProxyServerImpl` log enrichment, legacy
    `MCPServerImpl:` log-prefix renaming (`PYPOST-1659`), metrics forwarding (`PYPOST-1661`),
    rate-limiter/call-summary refactors (`PYPOST-1664`), bulk catalog cleanup (`PYPOST-1668`), and
    distributed tracing / OTel spans.
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1746/20-architecture.md`.
  - Designed `MCPServerImpl.call_tool` per-call context and start log before waiting for a permit
    (minting a fresh 16-hex `tool_eid`, restoring outer `worker_eid` in `finally`,
    and propagating one-way across AnyIO `run_in_threadpool` into `RequestService`, `HTTPClient`,
    and `execute_websocket_probe` with zero protocol signature changes).
  - Planned exact line-by-line LOC compaction budget for `pypost/core/mcp_server_impl.py`
    (403 → 389 LOC, 18 lines headroom under `FILE_CAPS` 407 LOC, zero cap raises, all lines
    `<= 100` chars) and delegated `DEBUG mcp_tool_call_started` to uncapped
    `pypost/core/mcp_observability.py`.
  - Specified backward-compatible `McpActivityEntry.execution_id: str | None = None` (`to_dict()`,
    defensive `from_dict()`, `new_call_tool()` context inheritance, and `mcp_activity_recorded`
    via `execution_id_or_dash(entry.execution_id)`), verified compatible with all existing MCP
    test suites (`tests/test_mcp_activity_log.py`, `tests/test_mcp_worker_main_characterization.py`,
    `tests/test_mcp_validation_observability.py`, `tests/test_mcp_server_impl.py`,
    `tests/test_mcp_hidden_response_fields_masking.py`).
  - Specified Step 3 failing-repro suite `tests/test_mcp_tool_call_execution_id_propagation.py`
    (7 scenarios: queued cancellation, unknown tool,
    thread-mode 4+ component correlation, concurrent `asyncio.gather` barrier
    isolation, validation-failure correlation & unbound fallback, `McpActivityEntry` round-trip &
    Qt-free check, and real `spawn` process-mode Epic AC-6 correlation via picklable pre-`worker_main`
    `FileHandler` wrapper independent of `PYPOST-1660`), plus Step 8 `doc/dev/logging.md` final
    Epic AC-5 completeness checklist.
- [x] **STEP 3: Failing Repro Test**
  - Added `tests/test_mcp_tool_call_execution_id_propagation.py` with bounded loopback HTTP,
    concurrent calls, validation failures, unbound helpers, activity serialization, real worker
    IPC, queued cancellation, unknown tools and a Qt import guard.
  - Focused `make test` reproduced nine failures. Seven calls lacked the start event, the
    unbound service log omitted `execution_id=-`, and the activity entry lacked its ID field.
    The Qt guard and five existing MCP test modules passed. Both live HTTP paths returned 200.
- [x] **STEP 4: Development**
  - [x] Added context-aware activity serialization, validation and start logging. Both existing
    activity and validation suites passed with `make test`.
  - [x] Bound a fresh ID before semaphore acquisition and enriched four server events.
    Kept the supplier methods intact because the server already fit the cap (399 of 407 lines).
    All six focused MCP modules passed, including the regression tests and spawned worker.
    `make lint` and `make typecheck` passed with the existing baselines.
- [x] **STEP 5: Code Cleanup**
  - Recorded the review in `ai-tasks/PYPOST-1746/40-code-cleanup.md`. Lint, type checking,
    complexity and baseline metrics passed. No source edits or baseline changes were needed.
    The full suite reported failures pending separate triage.
- [x] **STEP 6: Observability**
  - Recorded the seven correlated events, IPC fallback, worker logging limits and focused
    test evidence in `ai-tasks/PYPOST-1746/50-observability.md`. Existing metric dimensions
    stay unchanged to avoid a time series per call.
- [x] **STEP 7: Technical Debt Analysis**
  - Recorded the design trade-offs, timeout coverage and known test issues in
    `ai-tasks/PYPOST-1746/60-tech-debt.md`. No new MCP blocker was found. The packaging
    failure reproduced at baseline and the double-response E2E passed on rerun.
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/logging.md` and reconciled all four operation starts, the seven MCP events,
    activity serialization and the version 1 IPC handoff. Documented worker log visibility and
    how to trace one call through HTTP, validation and the parent activity log.
  - Reviewed the catalog and cross-references against the implementation. No pending
    PYPOST-1746 references remain. `make lint-docs check-docs-links` passed for user docs.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1746/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1746/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1746/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1746/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1746/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/logging.md`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
