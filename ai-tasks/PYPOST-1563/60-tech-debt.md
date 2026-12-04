# PYPOST-1563: Technical Debt Analysis

## Shortcuts Taken

No temporary workarounds or "crutches" were introduced in `pypost/core/mcp_worker_process.py`. The worker process instantiates a worker-local `TemplateService()` on `START` and injects it into both `MCPProxyServerImpl` and `MCPServerImpl`, matching the thread-mode `MCPServerManager` pattern in `pypost/core/qt/mcp_server.py`.

## Code Quality Issues

1. **Test file naming (`tests/test_pypost_1563_failing_repro.py`)**:
   - The regression suite added for PYPOST-1563 lives in `tests/test_pypost_1563_failing_repro.py`, which was created in Step 3 as the failing repro and expanded in Steps 4 and 6 to cover full parity, worker isolation, IPC hygiene, and secret-free debug logging. Over time, `*_failing_repro.py` naming can obscure that it is a permanent process-mode parity test suite (alongside `tests/test_mcp_process_proxy_repro.py`).
2. **Pre-existing `worker_main` length (`pypost/core/mcp_worker_process.py`)**:
   - `worker_main` remains a single ~212-line loop handling IPC polling, protocol version validation, and all opcode branches (`START`, `UPDATE_TOOLS`, `UPDATE_VARIABLES`, `HEARTBEAT`, `STOP`, `DEBUG_ABORT`, `DEBUG_HANG`). PYPOST-1563 added only 11 lines (`TemplateService()` instantiation/injection and two `logger.debug` calls), so no new complexity was introduced, but extracting opcode handlers into small helpers would improve readability in the future.
3. **Timeout markers check (`do-testing`)**:
   - `tests/test_pypost_1563_failing_repro.py` declares module-level `pytestmark = pytest.mark.timeout(60)` (no missing timeout marker blocker).

## Missing Tests

1. **Process-mode proxy with `sse` upstream transport**:
   - `tests/test_pypost_1563_failing_repro.py` exercises `upstream_transport="streamable_http"` end-to-end against `LiveMCPServer`, but does not include a spawned-worker wire test for `upstream_transport="sse"` with `env()` / nested template headers.
2. **Process-mode local server (`MCPServerImpl`) end-to-end `env()` tool execution**:
   - `test_worker_main_injects_template_service_into_local_impl` verifies that `worker_main` injects a `TemplateService` instance into `MCPServerImpl`, but there is no spawned-worker wire test executing a local MCP tool that resolves `env()` / nested templates.

## Performance Concerns

- **Per-worker `TemplateService()` initialization**: Each spawned worker process creates one `TemplateService()` (and its Jinja2 `Environment` + `@lru_cache` compile cache) once on `START`. This is negligible relative to process spawn and Uvicorn startup, and keeps template compile caches isolated per process.
- No new per-request allocations or IPC overhead were introduced: `TemplateService` and `os.environ` stay strictly inside the child process.

## Follow-up Tasks

- **Optional / Non-blocking**: Add a spawned-worker wire test in `tests/test_mcp_process_proxy_repro.py` (or `tests/test_pypost_1563_failing_repro.py`) covering `upstream_transport="sse"` with templated `env()` headers and local `MCPServerImpl` `env()` tool execution.
  - Jira: [PYPOST-1577](https://pypost.atlassian.net/browse/PYPOST-1577)
- **Pre-existing / flaky full-suite test failures observed during Phase F (`NON-BLOCKER — pre-existing`)**:
  - `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples`, `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory` — Jira: [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
  - `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates`, `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery` — Jira: [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
  - `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` — Jira: [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)
  - `tests/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics` — Jira: [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554)
  - `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles`, `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip` — Jira: [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
  - `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift` — Jira: [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
  - `tests/test_mcp_ipc_protocol_version_repro.py::test_worker_runtime_command_rejection_on_mismatched_version` (flaky parallel port race, passed on isolated re-run) — Jira: [PYPOST-1578](https://pypost.atlassian.net/browse/PYPOST-1578)
- **Step 8 (in current task scope)**: Update `doc/dev/mcp_process_isolation.md` and `doc/dev/mcp_proxy.md` to document worker-local `TemplateService` instantiation in `mcp_worker_process.worker_main` and process-mode parity.
