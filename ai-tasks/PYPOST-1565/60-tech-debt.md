# PYPOST-1565: Technical Debt Analysis

## Shortcuts Taken

- **Numeric minimum tie-breaker within a category (`pypost/core/mcp_proxy_error_classifier.py`)**: `_candidate_sort_key()` resolves multiple `http_status` values in the same `ProxyErrorCategory` by choosing the lowest numeric status code (e.g., `401` over `403`, `400` over `404`/`429`, `500` over `502`/`503`). This is deterministic and order-independent as required, though it assumes lower numeric codes within a category are always preferable to a custom status-specific precedence table.
- **No shortcuts on timeout markers or architecture**: All 4 modified/added test files (`tests/test_pypost_1565_failing_repro.py`, `tests/test_mcp_proxy_error_classifier.py`, `tests/test_mcp_activity_log.py`, `tests/test_mcp_server_controller.py`) declare explicit module-level `pytestmark = pytest.mark.timeout(...)` markers, and status extraction reuses `classify_proxy_exception()` without duplicating classification logic.

## Code Quality Issues

- **Stale `_process_activity_logs` entries after instance removal (`pypost/core/mcp_server_registry.py`)**: `_on_worker_activity()` lazily creates `McpActivityLog` instances in `self._process_activity_logs[instance_id]`, but registry removal/cleanup paths do not prune `_process_activity_logs` when an endpoint is deleted. Each `McpActivityLog` is bounded by its ring buffer, so growth per instance is capped, but deleted instances remain in the dict for the lifetime of the registry.
- **Strict parsing in `McpActivityEntry.from_dict()` (`pypost/core/mcp_activity_log.py`)**: `from_dict()` calls `datetime.fromisoformat(raw_ts)`, `int(...)`, and `float(...)` without guarding against malformed non-numeric or invalid ISO timestamp strings. `McpProcessSupervisor._handle_worker_message()` catches `Exception` around `decode_activity_entry()`, so the supervisor is protected, but direct callers of `from_dict()` on untrusted payloads can raise `ValueError`.

## Missing Tests

- **Supervisor `ACTIVITY_RECORDED` error-handling branches (`pypost/core/mcp_process_supervisor.py`)**: There are no unit tests covering malformed (non-dict) `entry` payloads, `decode_activity_entry()` failure logging (`mcp_worker_activity_decode_failed`), or `on_activity` callback exception handling (`mcp_worker_activity_callback_failed`).
- **Local `MCPServerImpl` process-mode activity forwarding**: `test_pypost_1565_failing_repro.py` verifies process-mode activity propagation end-to-end for `MCPProxyServerImpl`; `MCPServerImpl` (non-proxy) wiring in `mcp_worker_process.py` is not separately exercised in process mode.

## Performance Concerns

- **Duplicate `INFO` logging and synchronous pipe serialization in process mode**: Each `McpActivityEntry` recorded in a worker process logs `mcp_activity_recorded` in the worker's `McpActivityLog.append()`, serializes via `to_dict()` over the IPC pipe under `send_lock`, and logs `mcp_activity_recorded` again when appended to the registry's `McpActivityLog` in the main process. Under normal MCP request rates this is negligible, though high-frequency local server traffic will emit two `INFO` log entries per operation.

## Follow-up Tasks

- **Prune `_process_activity_logs` on instance deletion (`pypost/core/mcp_server_registry.py`)**: Remove `instance_id` from `self._process_activity_logs` (under `self._activity_lock`) when a server configuration is deleted from the registry.
  - Jira: [PYPOST-1582](https://pypost.atlassian.net/browse/PYPOST-1582)
- **Add unit tests for supervisor `ACTIVITY_RECORDED` error branches (`tests/test_mcp_process_supervisor.py` / `tests/test_mcp_activity_log.py`)**: Cover non-dict payloads, `decode_activity_entry` failures, and `on_activity` callback exceptions.
  - Jira: [PYPOST-1583](https://pypost.atlassian.net/browse/PYPOST-1583)

## Pre-Existing Full-Suite Test Failures (Non-Blocker)

Observed during full `make test` (`503` files: `487` passed, `7` skipped, `8` pre-existing failures; the `tests/test_pypost_1563_failing_repro.py` signature regression was fixed and re-verified green):

- `tests/test_bundled_examples_packaging.py` & `tests/test_makefile_install_seed_contract.py` (`NON-BLOCKER — pre-existing`): [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
- `tests/test_pypost_1077_verification_artifacts.py` & `tests/test_pypost_1287_failing_repro.py` (`NON-BLOCKER — pre-existing`): [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
- `tests/test_mcp_process_autorestart_repro.py` (`NON-BLOCKER — pre-existing`): [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)
- `tests/test_solid_audit_baseline.py` (`NON-BLOCKER — pre-existing`): [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554)
- `tests/test_hidden_fields_syntax_validation_repro.py` (`NON-BLOCKER — pre-existing`): [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
- `tests/test_lockfile_verification.py` (`NON-BLOCKER — pre-existing`): [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
