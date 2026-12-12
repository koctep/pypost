# PYPOST-1721: Development (Step 4)

Base: detached HEAD `117eeeb5`. No commits on `pypost/core/mcp_server_registry.py` or
`function-complexity-caps.toml` after the base (re-checked with `git log`).

## Changes

- `pypost/core/mcp_server_registry.py`: `reconcile_references` keeps its signature, docstring,
  live loop over `self._configurations.items()`, `changed`, and return; each row asks
  `_unresolved_reference` for a missing label and, when one is returned, calls
  `_fail_unresolved_reference` and sets `changed = True`. Nine private helpers follow the target
  in the architecture order, before `refresh_environment`:
  - `_unresolved_reference` — kind dispatch (proxy → bundled → library → workspace).
  - `_proxy_unresolved_reference`, `_bundled_unresolved_reference`,
    `_library_unresolved_reference`, `_workspace_unresolved_reference` — per-kind checks that
    return `"environment"`, `"built-in collection"`, `"library"`, `"library collection"`,
    `"collection"`, or `None`.
  - `_optional_environment_resolves` (FR-4), static `_required_reference_resolves` (FR-8,
    used twice), `_library_connection_resolves` (service / `getattr` / callable /
    `get_connection`), `_fail_unresolved_reference` (`stop`, then one `failed` status).
- The three DEBUG logs keep byte-identical format strings and arguments. Call order and count
  are unchanged (env check before library calls, one `list_entries()` per bundled row, both
  workspace lookups, the second `get_connection` inside the unchanged
  `_ordinary_library_collection_resolves`). No `try`, lock, import, log event, or metric added.
- `_missing_reference` untouched: every diff hunk lies in old lines 734-889; the helper is at
  old line 1230.
- PYPOST-1622 `getattr(self.library_service, "get_connection", None)` from
  `reconcile_references` moved to line **877** (`_library_connection_resolves`). The two other
  occurrences of the same line (`_ordinary_library_collection_resolves` `:1206`, and `:1386`) are
  unchanged.
- `function-complexity-caps.toml`: `reconcile_references` lowered `40 / 4 -> 3 / 2`; nine helper
  keys added directly after it at their measured values with the planned comments and
  `# Target: PYPOST-1721.`. No other key changed; no cap raised.

## Measured complexity

`make complexity-report MODULE=pypost/core/mcp_server_registry.py` (before: target
169 / 40 / 4).

| Qualname | LOC | CC | ND | Cap (cc / nd) |
| --- | --- | --- | --- | --- |
| `MCPServerRegistry.reconcile_references` | 22 | 3 | 2 | 3 / 2 |
| `MCPServerRegistry._unresolved_reference` | 21 | 4 | 1 | 4 / 1 |
| `MCPServerRegistry._proxy_unresolved_reference` | 9 | 2 | 1 | 2 / 1 |
| `MCPServerRegistry._bundled_unresolved_reference` | 21 | 5 | 1 | 5 / 1 |
| `MCPServerRegistry._library_unresolved_reference` | 32 | 8 | 1 | 8 / 1 |
| `MCPServerRegistry._workspace_unresolved_reference` | 16 | 4 | 1 | 4 / 1 |
| `MCPServerRegistry._optional_environment_resolves` | 12 | 3 | 1 | 3 / 1 |
| `MCPServerRegistry._required_reference_resolves` | 11 | 3 | 1 | 3 / 1 |
| `MCPServerRegistry._library_connection_resolves` | 8 | 3 | 1 | 3 / 1 |
| `MCPServerRegistry._fail_unresolved_reference` | 14 | 1 | 0 | 1 / 0 |
| `MCPServerRegistry._missing_reference` (unchanged, unregistered) | 13 | 6 | 1 | — |

All measured values equal the Step 2 estimates.

## Gate results

- `td-log run test --task PYPOST-1721 -- make test PYTEST_ARGS="<10 files>"` → 10 / 10 files
  passed: `test_mcp_registry_reconcile_characterization.py` (71 items, file unchanged),
  `test_mcp_registry_reconcile_complexity.py` (now green), and every existing file that
  references `reconcile_references`: `test_check_function_complexity.py`,
  `test_env_mcp_signals_decoupled.py`, `test_mcp_controls_presenter.py`,
  `test_mcp_builtin_lifecycle.py`, `test_mcp_library_lifecycle.py`,
  `test_mcp_proxy_server.py`, `test_mcp_server_registry.py`,
  `test_mcp_standalone_execution_repro.py`.
- `make check-complexity` → 56 entries checked, 0 violations.
- `make lint` → OK. `make typecheck` → mypy baseline OK (175 known errors, no new).
- `make check-baseline-metrics` → OK.
- `make verify-ai-tasks` → OK.
