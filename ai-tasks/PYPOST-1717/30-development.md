# Development: PYPOST-1717

Step 4 for [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717): implement the
make-only per-function `CC` / `ND` gate designed in `20-architecture.md` and turn the Step 3 red
repro green. No product function, signature, signal, log event, or IPC message changed.

## Files Changed

| File | Change |
| --- | --- |
| `scripts/check_function_complexity.py` | New gate script (stdlib only): measurement, registry, check, report, CLI |
| `function-complexity-caps.toml` | New registry at the repository root, seeded with 9 measured entries |
| `Makefile` | `check-complexity`, `complexity-report` (dep `$(VENV_MARKER)` only), `.PHONY`, `##` help; `check: lint check-complexity test verify-ai-tasks` |
| `.github/workflows/test.yml` | Job `test`: step `Check function complexity caps` (`make check-complexity`) right after `Run lint` |
| `tests/test_check_function_complexity.py` | Step 4 refinements only (see § Test Edits) |
| `tests/test_makefile_complexity_gate.py` | New Make-level, CI, and docs wiring tests (15 items) |
| `AGENTS.md` | `make check` row names `check-complexity`; rows for both new targets |
| `doc/dev/function_complexity_gate.md` | New developer page: usage, exit codes, counting rules, registry, ratchet, refactoring how-to, FR-5 policy |
| `doc/dev/README.md` | Index entry under Testing and quality |
| `doc/dev/maintainability_audit.md` | § Complexity Hotspots links to the new page |
| `ai-tasks/PYPOST-1717/00-roadmap.md` | STEP 4 `[/]` with sub-items |

## Implementation Notes

- Interfaces follow `20-architecture.md` § Interfaces exactly: `REPO_ROOT`, `REGISTRY_NAME`,
  `SCHEMA_VERSION`, `GateError`, `FunctionMetrics`, `Caps`, `Violation.render`,
  `measure_source`, `measure_file`, `parse_key`, `load_registry`, `check_registry`,
  `format_report`, `run_check`, `run_report`, `main`.
- Enumeration: `_collect` walks the tree with a qualname scope tuple (class adds its name, a
  function adds its name and `<locals>`), yielding metrics in source order, parent first.
- Ownership (D-3): `_owned_nodes` walks a function body and, for nested `def` / `class`
  statements, descends only into decorators, defaults, annotations, bases, and keywords.
  Lambdas are ordinary expressions, so their bodies stay with the enclosing function.
- `CC`: `1 + sum(_cc_weight(node))`; wildcard (D-4) is `MatchAs(pattern=None, name=None)`
  without guard.
- `ND`: `_nesting` / `_statement_depth` walk statement lists only; an `elif` (D-5) is an `If`
  whose single `orelse` `If` has the same `col_offset`, walked at the outer depth.
- Errors: read / decode / syntax / TOML failures become `GateError` (exit 2) at the layer that
  reads the input. Messages use the registry key path, the `MODULE` argument, or the registry
  file name, never absolute paths (NFR-2). D-6: violations are printed only after the whole
  registry is checked, so an error aborts with empty stdout.
- Style: the gate measures itself (`make complexity-report
  MODULE=scripts/check_function_complexity.py`): 37 functions, max `CC 7`, max `ND 3`. Full type
  hints and docstrings. `scripts/` is outside `make lint` / `make typecheck`, so it was checked
  with a scoped temporary Make target (flake8 at 100 columns and `mypy --strict`): clean.

## Measured Seed Values

Measured with `make complexity-report MODULE=<path>` on the live modules (live code equals
`ef032ce3`, verified in Step 1).

| Registry key | LOC | Measured `CC` / `ND` | Audit `CC` / `ND` |
| --- | ---: | ---: | ---: |
| `pypost/core/variable_resolver.py::LibraryVariableResolver.resolve` | 267 | 79 / 5 | 79 / 5 |
| `…::LibraryVariableResolver.resolve.<locals>.is_other_collection_var` | 16 | 9 / 2 | none |
| `…::LibraryVariableResolver.resolve.<locals>._apply_entry` | 17 | 7 / 3 | none |
| `pypost/core/mcp_process_supervisor.py::McpProcessSupervisor._monitor_loop` | 340 | 65 / 10 | 65 / 10 |
| `pypost/core/mcp_worker_process.py::worker_main` | 209 | 45 / 5 | 45 / 5 |
| `pypost/core/mcp_worker_process.py::worker_main.<locals>._send_ipc` | 6 | 2 / 2 | none |
| `pypost/ui/dialogs/mcp_servers_dialog.py::_McpServerEditor.__init__` | 229 | 43 / 4 | 43 / 4 |
| `pypost/core/mcp_server_registry.py::MCPServerRegistry.reconcile_references` | 169 | 40 / 4 | 40 / 4 |
| `pypost/core/qt/websocket_transport.py::QtWebSocketTransport._on_ssl_errors` | 63 | 19 / 6 | 19 / 6 |

- All six targets equal the audit values: **no FR-5 mismatch**, no PYPOST-1648 comment needed.
- Closed-sibling helpers (FR-6): PYPOST-1718..1724 are all To Do (orchestrator, 2026-12-10), so
  none is registered. The registry header records this.

## Test Edits (authorized by `20-architecture.md`)

- `test_fixture_nested_defs_are_measured_separately`: the placeholder `all(m.cc >= 1)` is
  replaced by the exact measured nested values (`is_other_collection_var` 9 / 2, `_apply_entry`
  7 / 3, `_send_ipc` 2 / 2). The qualname-order assertion is unchanged.
- `_gate()`: removes the `sys.modules` entry and re-raises when `exec_module` fails, so a broken
  script cannot leave a half-initialized module behind.
- Added `test_live_registry_is_valid` (§ Test plan, "Live registry (Step 4)"): the checked-in
  registry passes `load_registry` and every key is under `pypost/`. It does not pin the seed
  keys, because children lower, rename, or remove entries.
- No other assertion changed; all 98 reviewed items keep their expectations.

## Test Results

| Command | Result |
| --- | --- |
| `make test PYTEST_ARGS="tests/test_check_function_complexity.py tests/test_makefile_complexity_gate.py"` | 99 passed + 15 passed, 0 failed |
| `make check-complexity` | exit 0, `check-complexity: 9 entries checked, 0 violations` |
| `make lint` | exit 0 (`Test lint OK (408 accepted legacy occurrences)`, flake8, docs, links) |
| `make verify-ai-tasks` | exit 0 |
| Scoped temp Make target (flake8 + `mypy --strict` on the script, flake8 on both tests) | exit 0 |
| `make test` (full fast suite) | 515 files: 496 passed, 12 failed, 7 skipped (see § Full-Suite Comparison) |

`tests/test_makefile_complexity_gate.py` uses `pytestmark = pytest.mark.timeout(60)` and
`_run_make(..., timeout=20)`; it is not marked slow (the architecture does not require it).

## Full-Suite Comparison

Baseline (`ai-tasks/sprint-2133`): 513 files, 495 passed / 11 failed / 7 skipped. This run adds
the two task files (both pass), so 515 files.

- The 11 baseline failing files fail again, with unchanged causes. Two touch Makefile or scripts
  inventory: `test_makefile_install_seed_contract` still fails only on the pre-existing missing
  `pypost/ui/{models,views,workers}/__init__.py` seed paths; `test_solid_audit_baseline` still
  fails only on the `baseline-metrics.md` snapshot drift (pypost LOC). No Makefile-contract test
  (`test_makefile_recipes`, help, prerequisites) fails.
- One extra file: `tests/test_collection_import_async_gaps.py`. All 4 tests pass, then the
  worker process segfaults (exit -11) at interpreter teardown. It depends on timing: with
  `pypost` / `tests` bytecode caches cleared it passes, and on the next (warm-cache) run it
  segfaults again. It also passed twice in a clean `git archive HEAD` export. The task changes
  no code this test loads (no `pypost/` change, no conftest change). It is a pre-existing Qt
  teardown flake to triage under the failing-tests policy, not a task regression.

## Decisions and Deviations

- **Doc page now, not in Step 8:** `doc/dev/function_complexity_gate.md`, the `doc/dev/README.md`
  index entry, and the maintainability-audit link were written in Step 4 at the orchestrator's
  request. Step 8 reviews them instead of creating them.
- **Error labels:** registry errors name the registry file by its base name (for example
  `caps.toml`), which keeps output free of absolute paths (NFR-2).
- **Report widths:** `LOC` is right-aligned in 5 columns, `CC` / `ND` in 4, so every line has
  the same width for values below 100,000 / 10,000.
- **Makefile help:** the `check` help string was shortened to keep the line within 100 columns
  ("Quality gate: lint, complexity caps, full tests").
- `scripts/` remains outside `make lint` / `make typecheck` (architecture finding; tech-debt
  candidate for Step 7).
- **Shared `.venv` incident:** during flake triage a temporary `pip install -e` from a scratch
  export briefly repointed the shared `/home/src/.venv` editable install. It was restored with
  `make install`; the editable finder `MAPPING` now points at `/home/src/pypost` (verified by
  the Step 4 review).
- **Outside make-only:** `mypy --strict` on the gate script ran through a scratch Makefile, not
  a repository target. `scripts/` is not covered by `make typecheck`, so no make target repeats
  that check.
