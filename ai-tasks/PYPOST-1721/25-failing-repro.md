# PYPOST-1721: Step 3 — Failing Repro

Base: detached HEAD `117eeeb5`. No production code (`pypost/`) or
`function-complexity-caps.toml` edits.

## Files

- `tests/test_mcp_registry_reconcile_characterization.py` — CH-1..CH-11 (71 items), green on
  `117eeeb5`; must pass unchanged after Step 4 (FR-12).
- `tests/test_mcp_registry_reconcile_complexity.py` — red AC-1 gate (5 items, 3 red).

Both: module `pytestmark = pytest.mark.timeout(30)`; no server, port, thread, wait or qapp.
Harness (per `20-architecture.md` § Test plan and Step 2 review additions):

- Thread-mode `MCPServerRegistry` with recording `collection_lookup` / `environment_lookup`
  (`coll-ok` / `env-ok` known), `FakeBuiltinView.list_entries()` (one curated path),
  `FakeLibraryService.get_connection` (connected / `None`; no `resolve_path`), service variants
  `None`, no attribute, non-callable `5`; `FakeMetrics` (optionally raises at the `failed`
  publication); per-instance `_ordinary_library_collection_resolves` recorder (real resolver
  in CH-6); wrapped `stop` calling the real bound method; direct `status_changed` slot; a
  handler on `pypost.core.mcp_server_registry` (DEBUG via `caplog.set_level`, logger-scoped).
- One ordered `events` list; every case asserts the **exact** list (calls, DEBUG / INFO logs,
  `stop`, metrics payloads, `stopped` / `failed` signals with the status text). Rows seeded via
  `upsert` with distinct ports (the port check is registry-internal, no OS probe); workspace
  `None` / `""` ids via `model_copy(update=...)`. No ERROR log path is exercised.
- Complexity: gate script loaded in-process; frozen 72-name baseline; asserts target
  `CC < 15` / `ND <= 3` measured and capped, every new qualname registered and within the epic
  caps and its cap, at least one new qualname, `_missing_reference` exists. No registry-key
  exclusivity assertion (FR-11 stays a review check).

## Commands and results

- `td-log run test --task PYPOST-1721 -- make test
  PYTEST_ARGS="tests/test_mcp_registry_reconcile_characterization.py"` → passed (71 items;
  run 4 times, stable).
- `td-log run test --task PYPOST-1721 -- make test
  PYTEST_ARGS="tests/test_mcp_registry_reconcile_complexity.py"` → `3 failed, 2 passed`.
- `make complexity-report MODULE=pypost/core/mcp_server_registry.py` → 72 qualnames;
  `reconcile_references` 169 / 40 / 4.
- `make lint` → OK; `make verify-ai-tasks` → OK.

Red output (intended reason only):

```text
test_target_measures_within_epic_caps:
  MCPServerRegistry.reconcile_references: CC 40 (need < 15), ND 4 (need <= 3)
test_registry_lowers_target_cap: MCPServerRegistry.reconcile_references: registry cap still 40 / 4
test_registry_registers_extracted_helpers_within_caps: registry not updated for PYPOST-1721:
  no helper extracted from MCPServerRegistry.reconcile_references (measures (40, 4))
```

Green in the red file: `test_baseline_is_frozen_at_72_names`,
`test_existing_missing_reference_helper_kept`.

## Mutations caught (reasoned, not applied)

- **CH-1**: `changed` starts `True` / set for kept rows; kept row calls `stop` or `_set_status`
- **CH-2**: Proxy `not env` → `env is None` (`""` looked up and failed); lookup used although ids
  given; ids ignored; wrong label or status text
- **CH-3**: `list_entries` hoisted before the loop (order vs log (a) / env lookup) or skipped when
  env invalid; precedence `environment` over `built-in collection`; log (a) for `""` or after
  `list_entries`; optional env rule replaced by the required one
- **CH-4**: `getattr` / `callable` guard dropped (`AttributeError` / `TypeError`); `get_connection`
  before the env lookup; resolver called when library invalid; precedence `environment` over
  `library`
- **CH-5**: Log (c) after `stop` or for the `environment` label; precedence swap `library
  collection` / `environment`; library `""` env looked up (`is None` gate) or log (b) for `""`; log
  (b) after the lookup
- **CH-6**: First connection record reused (one `get_connection` call) or resolver bypassed
- **CH-7**: Short circuit between collection and environment; `""` env treated as absent (`not id`);
  `None` still looked up; id sets swapped / merged; lookup order reversed; precedence swap
- **CH-8**: Dispatch order changed (bundled / library before proxy; library before bundled;
  workspace before library)
- **CH-9**: Rows reordered (sorted ids differ from insertion); `status(failed)` before `stop`;
  `_set_status` twice or skipped; return reset; wrong metrics sequence
- **CH-10**: Any `try` / swallow around a row (row 3 events or no exception); `failed` set before
  `stop`; status emitted when metrics raise (order store → log → metrics → emit)
- **CH-11**: Loop over a snapshot (no `RuntimeError`; replaced row seen with the old port); status
  text built from a re-read row instead of the loop row

Not pinned (unchanged by this refactor): raising `status_changed` slot (PySide6 swallows slot
exceptions, see Step 2 review additions).

## Process note

The Step 3 executor once ran flake8 directly (`.venv/bin/python -m flake8`, read-only line-length
check) instead of through `make lint`. No files changed; `make lint` was then run and passed.
Recorded as a make-only deviation.
