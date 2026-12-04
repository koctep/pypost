# Roadmap: PYPOST-1565

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] `ai-tasks/PYPOST-1565/00-roadmap.md` — task roadmap initialized with implementation language `Python`
  - [x] `ai-tasks/PYPOST-1565/10-requirements.md` — business goals, user stories, functional/non-functional requirements, scope, and acceptance criteria
- [x] **STEP 2: High-Level Architecture Design**
  - [x] `ai-tasks/PYPOST-1565/20-architecture.md` — system module diagram, interfaces, deterministic multi-status selection, process-mode IPC parity, and Step 3 failing repro design
- [x] **STEP 3: Failing Repro Test**
  - [x] `tests/test_pypost_1565_failing_repro.py` — 13 failed, 1 passed (non-HTTP/JSON-RPC `None` check): direct 401/403/429/502 and grouped `[401, 403]`/`[502, 503]` fail because `McpActivityEntry.http_status` is `None`; reversed groups `[403, 401]`/`[503, 502]` fail deterministic status selection in `classify_proxy_exception`; process-mode `mcp_server_activity()` returns `[]`
- [x] **STEP 4: Development**
  - [x] Iteration 1: Added deterministic multi-status tie-breaking in `pypost/core/mcp_proxy_error_classifier.py` and propagated `classification.http_status` from `_record_proxy_failure()` into `_record_proxy_activity()` and `McpActivityEntry` in `pypost/core/mcp_proxy_server_impl.py`.
  - [x] Iteration 2: Added `McpActivityEntry.to_dict()`/`from_dict()`, `ACTIVITY_RECORDED` IPC helpers in `mcp_worker_ipc.py`, worker-local `McpActivityLog` forwarding in `mcp_worker_process.py`, `on_activity` dispatch in `McpProcessSupervisor`, and `MCPServerRegistry.activity_entries()` used by `McpServerSettingsController.mcp_server_activity()`. All 14 tests in `tests/test_pypost_1565_failing_repro.py` pass.
  - [x] Iteration 3: Added unit tests for deterministic same-category HTTP status tie-breaking and `McpActivityEntry` IPC round-trip sanitization; verified 9 MCP test suites, `make lint`, `make typecheck`, and `make check-baseline-metrics` all pass.
- [x] **STEP 5: Code Cleanup**
  - [x] `ai-tasks/PYPOST-1565/40-code-cleanup.md` — verified formatting, line lengths (<=100 chars), explicit `pytest.mark.timeout` markers, `make lint`, `make typecheck`, `make check-baseline-metrics`, and 9/9 MCP test suites passing
- [x] **STEP 6: Observability**
  - [x] `ai-tasks/PYPOST-1565/50-observability.md` — documented production logging, metrics, `http_status` propagation across thread and process modes, secret-free telemetry, and log guardrail alignment
- [x] **STEP 7: Technical Debt Analysis**
  - [x] `ai-tasks/PYPOST-1565/60-tech-debt.md` — analyzing implemented changes for shortcuts, code quality, missing tests, performance, and follow-up tasks
- [x] **STEP 8: Dev Docs**
  - [x] `doc/dev/mcp_proxy.md` — documented upstream HTTP status propagation (`classify_proxy_exception()` -> `_record_proxy_failure()` -> `McpActivityEntry.http_status` -> `McpActivityDialog`), absent-status semantics (`http_status=None`), deterministic multi-status selection (`_candidate_sort_key()`), and thread/process parity
  - [x] `doc/dev/mcp_process_isolation.md` — documented process-mode activity parity (`McpActivityEntry.to_dict()`/`from_dict()`, `ACTIVITY_RECORDED` IPC via `_send_ipc()` under `send_lock`, `McpProcessSupervisor` `on_activity`, and `MCPServerRegistry.activity_entries()`)
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1565/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1565/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1565/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1565/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1565/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/mcp_proxy.md`
- `doc/dev/mcp_process_isolation.md`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
