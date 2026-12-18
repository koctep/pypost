# PYPOST-1749 — Restore module headroom

## Research

The [six maxima](10-requirements.md) use physical lines. The audit script's
`measure_file(path)` returns both `total_lines` and `cap`. The usual metrics gate
allows a file exactly at its limit. The sprint also requires 10% unused capacity.

Preserve each [mock lookup site][patch], especially the worker and MCP server
`RequestService` bindings and the server's `execute_websocket_probe`. Keep loggers
under their original module names, with unchanged event names, fields and levels.

## Implementation Plan

1. Step 3 will add `tests/test_module_headroom.py` with six timeout-bounded cases.
   For each explicit path and original cap, check the live cap and assert
   `10 * total_lines <= 9 * cap` using `scripts.audit_baseline_metrics.measure_file`.
   Run this offline through `make test` before production edits. Expect all six to fail.
2. Extract each responsibility below and run its behavioral tests. Add focused
   characterization cases for missing coverage. Use explicit timeouts and bounded waits.
3. Recheck all six, run `make lint`, `make typecheck`, `make check-baseline-metrics`
   and compare `make test` against the base. Keep existing caps and typing allowances.

## Architecture

Keep public signatures, import paths and return values. Helpers receive existing
dependencies and state. No new cache, thread, event owner or persistent index is needed.

```text
delete / rename -> shared strategy lookup -> existing strategy
RequestWorker -> injection diagnostics -> existing service and signals
CollectionsPresenter -> shared saved-item insertion -> owned model and view
TemplateService -> strict conversion diagnosis -> current resolver
MCPServerImpl -> structured result formatter -> response sanitizer
WebSocketRegistry -> item resolution -> request lookup then socket index
```

### Boundaries and regression checks

- Dispatch shares default or injected strategy selection and unsupported-type handling.
  Preserve an explicitly empty mapping. Test rename and delete in
  `test_collection_item_strategies.py` and `test_request_manager_delete.py`.
- Extract worker injection diagnostics. Preserve service precedence, stop event,
  signal ordering and context. Run `test_worker.py`, `test_worker_race.py` and
  `test_http_execution_id_propagation.py`.
- Delegate the three saved-item insertion paths to a common helper. Preserve typed
  item factories, missing collection fallback and expansion. Exercise selection,
  refresh and action wiring in `test_collections_presenter.py` and tree action tests.
- Delegate strict conversion failure classification with the same resolver, tokens
  and variables. Keep parsing and cache ownership in the service. Run
  `test_template_service.py`, its caching and strict provenance suites.
- Extract structured tool serialization, retaining the original formatter import
  and masking of bodies, logs and errors. Run `test_mcp_server_impl.py`,
  `test_mcp_validation_observability.py` and `test_mcp_tool_call_execution_id_propagation.py`.
- Extract request-first item resolution with a live index reference. Keep mutations
  and persistence in the registry. Check lookup, rename, delete and indexing with
  `test_websocket_models_and_persistence.py` and registry-specific cases.

## Q&A

**Why keep six separate test cases?** Each failure identifies the exact module that
lost headroom, even when the ordinary cap check still passes.

[patch]: https://docs.python.org/3/library/unittest.mock.html#where-to-patch
