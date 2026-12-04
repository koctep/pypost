# Roadmap: PYPOST-1562

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] `ai-tasks/PYPOST-1562/00-roadmap.md` — task roadmap created, implementation language set to Python
  - [x] `ai-tasks/PYPOST-1562/10-requirements.md` — business requirements, user stories, scope, and acceptance criteria documented
- [x] **STEP 2: High-Level Architecture Design**
  - [x] `ai-tasks/PYPOST-1562/20-architecture.md` — high-level architecture, interfaces, and Step 3 failing-repro design
- [x] **STEP 3: Failing Repro Test**
  - [x] `tests/test_pypost_1562_failing_repro.py` — 15 failed, 8 passed (red as expected: direct/indirect `env()` expressions treated as literal variable names or unrendered, missing/empty OS vars not surfaced by `VVT_TOKEN`, unclosed `{{ env('VVT_TOKEN')` not rejected)
- [x] **STEP 4: Development**
  - [x] Extended `FunctionExpressionResolver` (`pypost/core/function_expression_resolver.py`) to allow non-empty single/double-quoted string literals specifically for `env(...)`, and updated `tests/test_function_expression_resolver.py`.
  - [x] Upgraded `resolve_proxy_headers` and `sanitize_proxy_headers` (`pypost/core/mcp_proxy_headers.py`) with fail-closed lexing, allow-list validation, direct/indirect `env(...)` OS env non-empty checks, `collect_proxy_env_secrets`, and `extra_secrets` redaction; wired `extra_secrets` in `MCPProxyServerImpl._connect_upstream` (`pypost/core/mcp_proxy_server_impl.py`).
  - [x] Added regression tests in `tests/test_pypost_1562_failing_repro.py` and updated `doc/dev/mcp_proxy.md` for `env()` syntax and fail-closed semantics.
- [x] **STEP 5: Code Cleanup**
  - [x] `ai-tasks/PYPOST-1562/40-code-cleanup.md` — code cleanup report
- [x] **STEP 6: Observability**
  - [x] `ai-tasks/PYPOST-1562/50-observability.md` — observability analysis and verification
- [x] **STEP 7: Technical Debt Analysis**
  - [x] `ai-tasks/PYPOST-1562/60-tech-debt.md` — technical debt analysis
- [x] **STEP 8: Dev Docs**
  - [x] `doc/dev/mcp_proxy.md` — finalized `env()` syntax, indirect references, fail-closed semantics, and `collect_proxy_env_secrets` / `extra_secrets` sanitization
  - [x] `doc/dev/template_expression_functions.md` — noted quoted `env()` literal support and MCP proxy fail-closed cross-reference
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1562/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1562/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1562/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1562/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1562/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
