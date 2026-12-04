# PYPOST-1564: Technical Debt Analysis

## Shortcuts Taken

1. **Top-level-only failure mapping in `MCPProxyServerImpl._map_proxy_failure`** (`pypost/core/mcp_proxy_server_impl.py`):
   - `_map_proxy_failure` only inspects the outermost exception (`isinstance(exc, ...)`), rather than unwrapping `ExceptionGroup`s as `classify_proxy_exception` does. This was kept intentionally to preserve existing caller exception types (`ExceptionGroup` vs. `TimeoutError` / `httpx.ConnectError`) and `McpActivityEntry.detail` contracts. As a result, a `TimeoutError` or `httpx.ConnectError` wrapped in an `ExceptionGroup` logs `mcp_proxy_<operation>_error` instead of `mcp_proxy_<operation>_timeout` / `mcp_proxy_<operation>_connect_error`.
   - `TimeoutError(f"Upstream MCP server timed out: {exc}")` and `httpx.ConnectError(f"Connection failed to upstream MCP server: {exc}")` still interpolate `str(exc)` into the re-raised exception (pre-existing behavior preserved for compatibility), whereas `MCPProxyServerImpl` logs and `ProxyFailureClassification` never include raw exception text.
2. **Mocked `_connect_upstream` in new tests** (`tests/test_pypost_1564_failing_repro.py`, `tests/test_mcp_proxy_error_classifier.py`):
   - Transport-level `ExceptionGroup`s from `anyio` `TaskGroup` are simulated via `ExceptionGroup(...)` with patched `_connect_upstream` / mock `ClientSession` rather than exercising a real `streamable_http_client` or `sse_client` over an in-process ASGI/`httpx.MockTransport` server.
3. **Repeated `_variable_supplier()` calls across dispatch lifecycle** (`pypost/core/mcp_proxy_server_impl.py`):
   - `_dispatch_proxy_operation` calls `_resolve_headers()` (which calls `self._variable_supplier()`), `_connect_upstream()` calls `self._variable_supplier()` again for header sanitization, and `_record_proxy_activity()` calls it a third time on `call_tool` success.

## Code Quality Issues

1. **`ProxyFailureClassification.truncated` is not emitted in `logger.error`** (`pypost/core/mcp_proxy_error_classifier.py`, `pypost/core/mcp_proxy_server_impl.py`):
   - `classify_proxy_exception` computes `truncated: bool` when cause traversal hits `MAX_CAUSE_DEPTH` (5) or `MAX_CAUSE_COUNT` (8), but `_record_proxy_failure` and `format_proxy_causes` do not log `truncated` or append a truncation marker, so operators reading logs cannot tell when causes were truncated.
2. **Asymmetric traversal in `is_cancellation_exception` vs. `classify_proxy_exception`** (`pypost/core/mcp_proxy_error_classifier.py`):
   - `is_cancellation_exception` only walks `BaseExceptionGroup.exceptions`, whereas `classify_proxy_exception` also walks `__cause__` and `__context__`. A `CancelledError` chained via `__cause__` on a wrapper exception is not treated as a cancellation by `is_cancellation_exception`.
3. **Minor null-value formatting inconsistency in structured logs** (`pypost/core/mcp_proxy_server_impl.py`, `pypost/core/mcp_proxy_error_classifier.py`):
   - `_record_proxy_failure` formats unset `http_status` and `mcp_code` as `None`, while `format_proxy_causes` returns lowercase `"none"` when `causes` is empty.

## Missing Tests

All new test files (`tests/test_pypost_1564_failing_repro.py` and `tests/test_mcp_proxy_error_classifier.py`) include explicit `pytestmark = pytest.mark.timeout(60)` markers (no timeout-marker blocker).

1. **In-process transport integration test**:
   - No test exercises real `streamable_http_client` or `sse_client` `anyio.create_task_group()` exception wrapping against a local ASGI / `httpx.MockTransport` returning HTTP 401/403/5xx.
2. **`get_prompt` and `read_resource` failure classification tests**:
   - While all 6 proxy operations share `_dispatch_proxy_operation`, the new failure-classification tests directly invoke `list_tools`, `list_prompts`, `list_resources`, and `call_tool`; `get_prompt` and `read_resource` are not directly exercised in `tests/test_pypost_1564_failing_repro.py`.
3. **Log-level assertion for `truncated` cause chains**:
   - `tests/test_mcp_proxy_error_classifier.py` verifies `classification.truncated is True` on the dataclass, but no test verifies truncation visibility in `MCPProxyServerImpl` log output (pending exposure of `truncated` in logs).

## Performance Concerns

- None of significance. `classify_proxy_exception` bounds traversal to `MAX_CAUSE_DEPTH = 5` and `MAX_CAUSE_COUNT = 8` with an `id(exc)` cycle guard, keeping classification O(1) bounded even on deep or cyclic exception graphs.
- Redundant `self._variable_supplier()` / `collect_proxy_env_secrets` calls in `_connect_upstream` add negligible overhead for typical small variable dictionaries.

## Follow-up Tasks

1. **Emit `truncated` indicator in `MCPProxyServerImpl._record_proxy_failure` / `format_proxy_causes`** so operators can see in logs when nested cause chains were capped at `MAX_CAUSE_DEPTH` or `MAX_CAUSE_COUNT` (and add a corresponding log assertion test).
   - Jira: [PYPOST-1579](https://pypost.atlassian.net/browse/PYPOST-1579)
2. **Add an in-process ASGI / `httpx.MockTransport` integration test** verifying real `streamable_http_client` and `sse_client` `TaskGroup` `ExceptionGroup` wrapping on upstream HTTP 401/403/5xx responses.
   - Jira: [PYPOST-1580](https://pypost.atlassian.net/browse/PYPOST-1580)
3. **Standardize `None` vs. `none` formatting** in `format_proxy_causes` / `_record_proxy_failure` if downstream log parsers expect uniform null values.
   - Jira: [PYPOST-1581](https://pypost.atlassian.net/browse/PYPOST-1581)
4. **Pre-existing full-suite test failures observed during Phase F (`NON-BLOCKER — pre-existing`, unchanged from base commit `e01b7479`)**:
   - `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples`, `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory` — Jira: [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
   - `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates`, `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery` — Jira: [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
   - `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` — Jira: [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)
   - `tests/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics` — Jira: [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554)
   - `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles`, `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip` — Jira: [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
   - `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift` — Jira: [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
