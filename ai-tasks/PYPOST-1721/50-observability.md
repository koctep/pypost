# PYPOST-1721: Observability Implementation

## Decision

No observability change. PYPOST-1721 is a behaviour-preserving refactor of
`MCPServerRegistry.reconcile_references` (NFR-1). FR-9 requires the three DEBUG logs to stay
verbatim (text, level, args, no `exc_info`) and in place; scope excludes new log events or
metrics (`10-requirements.md` § Out of scope, AC-3). No requirement asks for a new signal, so
this step changes no code.

## Logging Implementation

### Added Logs

None. The new helpers contain only the moved calls. `logger.*` calls in the module: 30 before
(`117eeeb5`) and 30 after; the full sequence of call texts (whitespace normalized) is identical.
No `print(` before or after. Logger name is unchanged: `getLogger(__name__)` (:41) =
`pypost.core.mcp_server_registry`.

### Signals Inventory

Location `pypost/core/mcp_server_registry.py`, new line (old line at `117eeeb5`).

| Site | Level | Args / exc_info | Position (unchanged) | Pinned by |
| ---- | ----- | --------------- | -------------------- | --------- |
| (a) `mcp_registry_reconcile_standalone_bundled_server` `_bundled_unresolved_reference` :783 (:764) | DEBUG | `instance_id`; none | only for env `None`, before env lookup and `list_entries` | CH-3 (exact event, order, `exc_info is None`), CH-8 bundled-wins |
| (b) `mcp_registry_reconcile_standalone_library_server` `_library_unresolved_reference` :805 (:801) | DEBUG | `instance_id`, `library_id`; none | only for env `None`, before any lookup | CH-5 `env-none` cases; `test_standalone_mcp_observability_and_logging` (`test_mcp_standalone_execution_repro.py:454`) |
| (c) `mcp_registry_ordinary_library_collection_unresolved` `_library_unresolved_reference` :821 (:837) | DEBUG | `instance_id`, `library_id`; none | before returning `"library collection"`, so before `stop` | CH-5, CH-6; `test_ordinary_library_lifecycle_observability_and_logging` (`test_mcp_library_lifecycle.py:390`) |
| `mcp_registry_stop_requested` `stop` :327 (:327) | INFO | `instance_id`, `port` | called from `_fail_unresolved_reference` :889 | `fail_events` in CH-2..CH-11 (exact text, order) |
| `mcp_registry_status` `_set_status` :1705 (:1698) | INFO | `instance_id`, `state`, `bool(message)`; none | store → log → metrics → emit, twice per failed row | `fail_events`, CH-9 `R1_EVENTS`, CH-10 |

### funcName / lineno

`funcName` of (a)-(c) changes (`reconcile_references` → `_bundled_` /
`_library_unresolved_reference`)
and their `lineno` changes; `stop` / `_set_status` move only by line. Harmless: no formatter
prints them (`pypost/main.py` and `pyproject.toml` `log_format` use `name`, `levelname`,
`message` only, as checked in PYPOST-1720).

### Log Structure

- Structured logs: yes (`event_name key=value`, `%`-style lazy args)
- Includes context: yes (ids, state, `message_present` flag, port)
- Log levels: DEBUG, INFO (unchanged)

### Sensitive Data

Unchanged (NFR-6): only ids, port, state and a boolean are logged; no environment values,
paths, or status text (`_set_status` logs `bool(message)` only). The method has no `try`, so no
`exc_info` and no broad catch.

## Metrics Implementation (if applicable)

No change. The decomposed code calls no metric API; `_publish_instance_metrics` (:1711, was
:1704) is still reached only via `_set_status` (`set_mcp_server_instance_counts`, two
publications per failed row). Module `_publish_instance_metrics()` / `self._metrics` reference
count: 8 before and after. Pinned by `("metrics", counts)` events in CH-9 / CH-10 / CH-11.

## Monitoring Integration

- [ ] Prometheus metrics (N/A)
- [ ] Grafana dashboards (N/A)
- [ ] Alerting rules (N/A)
- [ ] Log aggregation (N/A: event names and formats unchanged, queries still work)

## Validation Results

- [x] Logs are correctly formatted (exact texts asserted by CH-2..CH-11 and the two tests above)
- [x] Metrics are collected correctly (unchanged publication count / order, CH-9..CH-11)
- [x] Logging works in error scenarios (failure rows, CH-10 raising metrics, CH-11 slots)
- [x] Large data structures are not logged (ids and flags only)
- [x] Metrics are available for monitoring (unchanged)
- [x] `td-log run test --task PYPOST-1721 -- make test PYTEST_ARGS="
  tests/test_mcp_registry_reconcile_characterization.py
  tests/test_mcp_registry_reconcile_complexity.py tests/test_mcp_standalone_execution_repro.py
  tests/test_mcp_library_lifecycle.py"`: 4 / 4 files passed
- [x] `make lint`, `make verify-ai-tasks`: OK

## Notes for Step 8

- `doc/` cites no line number of these logs: `grep mcp_server_registry.py:<n>` finds only
  `doc/dev/testing.md:1304` (`tests/test_mcp_server_registry.py:308`, unrelated). Event-name
  mentions with no line number need no change: `doc/dev/logging.md:348`,
  `doc/dev/mcp_server_registry.md:443-465`, `doc/dev/collection_scoped_variables.md:340-352`
  (prose says `reconcile_references()` "introduces dedicated branches"; now in per-kind helpers,
  optional wording update).
- Stale line cites outside `doc/` (planning records, not edited):
  `ai-tasks/PYPOST-1672/50-observability.md:49,109-113` (`720–888`, `:764`, `:801`, `:837`).
