# Roadmap: PYPOST-1564

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] `ai-tasks/PYPOST-1564/10-requirements.md` — business requirements, user stories, scope boundaries, and acceptance criteria
- [x] **STEP 2: High-Level Architecture Design**
  - [x] `ai-tasks/PYPOST-1564/20-architecture.md` — high-level architectural design and failing-repro plan
- [x] **STEP 3: Failing Repro Test**
  - [x] `tests/test_pypost_1564_failing_repro.py` — red repros for upstream proxy exception classification, stage disambiguation, bounded causes, canary sanitization, and cancellation semantics (22 failed, 1 passed on `make test PYTEST_ARGS="tests/test_pypost_1564_failing_repro.py -q"`: `mcp_proxy_<operation>_error` lacks `category=`, `http_status=`, `mcp_code=`, `stage=`, and `causes=`)
- [x] **STEP 4: Development**
  - [x] Implemented `pypost/core/mcp_proxy_error_classifier.py` with `ProxyErrorCategory`, `ProxyCauseSummary`, `ProxyFailureClassification`, `is_cancellation_exception`, `classify_proxy_exception` (bounded at `MAX_CAUSE_DEPTH=5` and `MAX_CAUSE_COUNT=8` with cycle guard, zero raw exception text/URL/header exposure), and `format_proxy_causes`.
  - [x] Integrated failure classification and `initialize` vs. `call` lifecycle stage tracking into `pypost/core/mcp_proxy_server_impl.py`, preserving `asyncio.CancelledError` (and cancellation-only `BaseExceptionGroup`) propagation, caller exceptions, `MetricsTrackerProtocol` calls, and `McpActivityEntry` contracts; verified `tests/test_pypost_1564_failing_repro.py` passes.
  - [x] Added `tests/test_mcp_proxy_error_classifier.py` covering HTTP 4xx, `OSError`, priority ranking in mixed `ExceptionGroup`s, cycles/bounds, cancellation groups, metrics preservation, and concurrent thread/process execution; verified proxy tests, `make lint`, `make typecheck`, and `make check-baseline-metrics` pass.
- [x] **STEP 5: Code Cleanup**
  - [x] `ai-tasks/PYPOST-1564/40-code-cleanup.md` — code cleanup, formatting, lint, typecheck, and test validation report
- [x] **STEP 6: Observability**
  - [x] `ai-tasks/PYPOST-1564/50-observability.md` — production logging, metrics, and allowlist evaluation
- [x] **STEP 7: Technical Debt Analysis**
  - [x] `ai-tasks/PYPOST-1564/60-tech-debt.md` — technical debt analysis and follow-up items
- [x] **STEP 8: Dev Docs**
  - [x] `doc/dev/mcp_proxy.md` — documented upstream proxy exception classification (`pypost/core/mcp_proxy_error_classifier.py`), `ProxyErrorCategory` values, `stage=initialize` vs `stage=call`, bounded `causes` traversal (`MAX_CAUSE_DEPTH=5`, `MAX_CAUSE_COUNT=8`), cancellation preservation, secret-free logging guarantees, and operator diagnosis flow
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1564/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1564/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1564/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1564/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1564/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/mcp_proxy.md`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
