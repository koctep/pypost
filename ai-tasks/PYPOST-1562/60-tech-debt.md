# PYPOST-1562: Technical Debt Analysis

## Shortcuts Taken

1. **Second pass for OS secret collection in `MCPProxyServerImpl._connect_upstream`**:
   - In [pypost/core/mcp_proxy_server_impl.py](file:///home/src/pypost/core/mcp_proxy_server_impl.py#L116-L127), `_dispatch_proxy_operation` calls `self._resolve_headers()` and then `_connect_upstream(resolved_headers)` calls `collect_proxy_env_secrets(self.headers, env_vars, template_service=self._template_service)` using a second `self._variable_supplier()` call.
   - This avoids changing the public signature of `resolve_proxy_headers(...) -> dict[str, str]`, but re-lexes/re-validates `self.headers` and re-reads `env_vars` instead of returning collected secrets from a single resolution pass.
2. **Derived-secret transforms not redacted in non-standard headers**:
   - `collect_proxy_env_secrets` in [pypost/core/mcp_proxy_headers.py](file:///home/src/pypost/core/mcp_proxy_headers.py#L204-L225) collects raw `os.environ` values referenced by `env(...)`. Standard sensitive headers (`Authorization`, `X-API-Key`, etc.) are masked unconditionally by `sanitize_proxy_headers`, but if a user puts `{{ base64(env('VVT_TOKEN')) }}` in a non-standard header name (e.g. `X-Custom-Header`), the base64-encoded form is not in `extra_secrets`.

## Code Quality Issues

1. **Cross-module coupling to private symbols in `FunctionExpressionResolver`**:
   - [pypost/core/mcp_proxy_headers.py](file:///home/src/pypost/core/mcp_proxy_headers.py#L10-L13) imports private `_is_non_empty_quoted_literal` and accesses `FunctionExpressionResolver._SAFE_PATH_RE` (line 101) and `FunctionExpressionResolver._FUNCTION_SIGNATURE_RE` (line 134).
   - Exposing a public expression-dependency inspection helper on `FunctionExpressionResolver` (or `template_expression_parser`) would eliminate coupling to private attributes and regexes.
2. **Thread-unsafe lazy singleton initialization for `_DEFAULT_TEMPLATE_SERVICE`**:
   - `_get_default_template_service()` in [pypost/core/mcp_proxy_headers.py](file:///home/src/pypost/core/mcp_proxy_headers.py#L33-L37) uses a bare `global _DEFAULT_TEMPLATE_SERVICE` check without a lock. While `TemplateService()` is stateless/idempotent so concurrent initialization is benign, using `functools.lru_cache(maxsize=1)` or a lock would be cleaner.
3. **Retained Step 3 filename for regression tests**:
   - The new regression tests live in [tests/test_pypost_1562_failing_repro.py](file:///home/src/tests/test_pypost_1562_failing_repro.py). Merging or renaming into a permanent feature test module (e.g. `tests/test_mcp_proxy_headers.py`) would improve discoverability, though all tests have explicit `pytestmark = pytest.mark.timeout(30)` markers.

## Missing Tests

1. **End-to-end `_connect_upstream` sanitization test with `extra_secrets`**:
   - [tests/test_pypost_1562_failing_repro.py](file:///home/src/tests/test_pypost_1562_failing_repro.py#L181-L220) tests `sanitize_proxy_headers(..., extra_secrets=[canary])` directly and mocks `_connect_upstream` on failure, but does not exercise `MCPProxyServerImpl._connect_upstream` end-to-end with a non-standard header containing `{{ env('VVT_TOKEN') }}`.
2. **Direct unit tests for `collect_proxy_env_secrets` and `MAX_VARIABLE_RESOLUTION_DEPTH`**:
   - No dedicated unit test exercises `collect_proxy_env_secrets` directly (e.g. mixed valid/unresolved headers, nested/indirect `env()`), nor the `MAX_VARIABLE_RESOLUTION_DEPTH` guard in `_validate_expression_dependencies`.
3. **All-test-markers check**:
   - Both [tests/test_pypost_1562_failing_repro.py](file:///home/src/tests/test_pypost_1562_failing_repro.py#L20) and [tests/test_function_expression_resolver.py](file:///home/src/tests/test_function_expression_resolver.py#L11) have `pytestmark = pytest.mark.timeout(30)`. No missing timeout markers found.

## Performance Concerns

- **Redundant template lexing and validation on every proxy operation**:
  - Each `_dispatch_proxy_operation` call lexes and validates `self.headers` twice (`_resolve_headers` and `collect_proxy_env_secrets`), and `env(PYPOST_VAR)` renders the inner argument once during validation and again during full header rendering. For typical proxy header counts (1–10 headers) this overhead is negligible (<1 ms), so it is low priority.

## Follow-up Tasks

- **Non-blocking**: Extract a public expression-dependency inspection helper on `FunctionExpressionResolver` (or `template_expression_parser`) so `pypost/core/mcp_proxy_headers.py` does not import `_is_non_empty_quoted_literal`, `_SAFE_PATH_RE`, or `_FUNCTION_SIGNATURE_RE`.
  - Jira: [PYPOST-1574](https://pypost.atlassian.net/browse/PYPOST-1574)
- **Non-blocking**: Consolidate header resolution and OS secret collection into a single pass (e.g. an internal helper returning `(resolved_headers, extra_secrets)`) so `MCPProxyServerImpl._connect_upstream` does not re-lex `self.headers` or re-call `_variable_supplier()`.
  - Jira: [PYPOST-1575](https://pypost.atlassian.net/browse/PYPOST-1575)
- **Non-blocking**: Add unit tests for `collect_proxy_env_secrets`, `MAX_VARIABLE_RESOLUTION_DEPTH` enforcement in `resolve_proxy_headers`, and `_connect_upstream` `extra_secrets` wiring.
  - Jira: [PYPOST-1576](https://pypost.atlassian.net/browse/PYPOST-1576)
- **Pre-existing full-suite test failures observed during Phase F (`NON-BLOCKER — pre-existing`, unchanged from base commit `e01b7479`)**:
  - `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples`, `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory` — Jira: [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
  - `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates`, `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery` — Jira: [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
  - `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` — Jira: [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)
  - `tests/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics` — Jira: [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554)
  - `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles`, `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip` — Jira: [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
  - `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift` — Jira: [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
