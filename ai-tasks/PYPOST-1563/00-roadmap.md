# Roadmap: PYPOST-1563

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] Created `ai-tasks/PYPOST-1563/00-roadmap.md`
  - [x] Created `ai-tasks/PYPOST-1563/10-requirements.md`
- [x] **STEP 2: High-Level Architecture Design**
  - [x] `ai-tasks/PYPOST-1563/20-architecture.md`
- [x] **STEP 3: Failing Repro Test**
  - [x] `tests/test_pypost_1563_failing_repro.py` — 2 failed, 4 passed: `test_worker_main_injects_template_service_into_proxy_impl` and `test_worker_main_injects_template_service_into_local_impl` fail with `assert isinstance(None, TemplateService)` because `mcp_worker_process.worker_main` does not yet instantiate and inject `TemplateService()` on `START`
- [x] **STEP 4: Development**
  - [x] Instantiated worker-local `TemplateService()` in `pypost/core/mcp_worker_process.py` (`worker_main` on `START`) and injected it into `MCPProxyServerImpl` and `MCPServerImpl`, with safe debug logging (`mcp_worker_template_service_initialized`)
  - [x] Verified `tests/test_pypost_1563_failing_repro.py` passes (including added worker isolation and thread/process parity tests) alongside `tests/test_mcp_process_proxy_repro.py`, `tests/test_mcp_proxy_server.py`, and `tests/test_mcp_ipc_protocol_version_repro.py`
  - [x] Verified `make lint`, `make typecheck`, and `make check-baseline-metrics` pass
- [x] **STEP 5: Code Cleanup**
  - [x] `ai-tasks/PYPOST-1563/40-code-cleanup.md`
- [x] **STEP 6: Observability**
  - [x] `ai-tasks/PYPOST-1563/50-observability.md`
- [x] **STEP 7: Technical Debt Analysis**
  - [x] `ai-tasks/PYPOST-1563/60-tech-debt.md`
- [x] **STEP 8: Dev Docs**
  - [x] `doc/dev/mcp_process_isolation.md`
  - [x] `doc/dev/mcp_proxy.md`
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1563/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1563/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1563/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1563/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1563/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
