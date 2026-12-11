# PYPOST-1718: Development (Step 4)

Behaviour-preserving split of `LibraryVariableResolver.resolve` per
`ai-tasks/PYPOST-1718/20-architecture.md`. Base: detached HEAD `024814c4` (re-checked: no newer
commit touches `pypost/core/variable_resolver.py` or `function-complexity-caps.toml`).

## Files Changed

| File | Change |
| --- | --- |
| `pypost/core/variable_resolver.py` | `resolve` is now an orchestrator (3 log calls, result build and `if strict_required:` guard kept in place, verbatim); new private `_CollectionScope` (frozen) and `_LayerAccumulator` dataclasses and module helpers, defined after `LibraryVariableResolver` and before `resolve_effective_variables`; new imports `dataclass`, `field`, `Mapping`, `Tuple`. `__all__`, public signatures and docstrings unchanged. 386 -> 466 lines |
| `function-complexity-caps.toml` | PYPOST-1718 keys only (see § Registry Diff) |

Test files `tests/test_variable_resolver_characterization.py` and
`tests/test_variable_resolver_complexity.py` are not edited.

## Helpers (measured)

`make complexity-report MODULE=pypost/core/variable_resolver.py` before: `resolve` 267 / 79 / 5
(LOC / CC / ND), `resolve.<locals>.is_other_collection_var` 16 / 9 / 2,
`resolve.<locals>._apply_entry` 17 / 7 / 3. After:

| Qualname | LOC | CC | ND |
| --- | --- | --- | --- |
| `LibraryVariableResolver.resolve` | 74 | 4 | 1 |
| `_CollectionScope.is_other_collection_var` | 17 | 9 | 2 |
| `_LayerAccumulator.apply` | 18 | 7 | 3 |
| `_LayerAccumulator.apply_mapping` | 4 | 3 | 1 |
| `_collection_variables` | 5 | 4 | 1 |
| `_own_prefixes` | 16 | 5 | 2 |
| `_stem_is_own` | 11 | 6 | 1 |
| `_add_stem_variants` | 5 | 1 | 0 |
| `_partition_manifest_stems` | 19 | 7 | 2 |
| `_build_scope` | 16 | 2 | 1 |
| `_collect_schemas` | 14 | 6 | 3 |
| `_apply_defaults` | 17 | 8 | 3 |
| `_select_profile` | 9 | 3 | 0 |
| `_apply_profile_layer` | 18 | 11 | 3 |
| `_apply_overlay_layer` | 8 | 4 | 1 |
| `_validate` | 20 | 9 | 3 |
| `_provenance_counts` | 11 | 5 | 0 |
| `_raise_if_strict` | 14 | 3 | 1 |

Unchanged: `resolve_context` 1 / 0, `resolve_effective_variables` 1 / 0,
`resolve_detailed_variables` 15 / 3 (out of scope). No `resolve.<locals>` def remains.

## Registry Diff

In `function-complexity-caps.toml`, each changed entry carries a `PYPOST-1718` comment with
measured values and `# Target: PYPOST-1718.`:

- `LibraryVariableResolver.resolve`: `79 / 5` -> `4 / 1` (seed comment kept).
- Removed `LibraryVariableResolver.resolve.<locals>.is_other_collection_var` and
  `LibraryVariableResolver.resolve.<locals>._apply_entry`.
- Added (renamed closures): `_CollectionScope.is_other_collection_var` 9 / 2,
  `_LayerAccumulator.apply` 7 / 3.
- Added (new helpers): `_LayerAccumulator.apply_mapping` 3 / 1, `_collection_variables` 4 / 1,
  `_own_prefixes` 5 / 2, `_stem_is_own` 6 / 1, `_add_stem_variants` 1 / 0,
  `_partition_manifest_stems` 7 / 2, `_build_scope` 2 / 1, `_collect_schemas` 6 / 3,
  `_apply_defaults` 8 / 3, `_select_profile` 3 / 0, `_apply_profile_layer` 11 / 3,
  `_apply_overlay_layer` 4 / 1, `_validate` 9 / 3, `_provenance_counts` 5 / 0,
  `_raise_if_strict` 3 / 1.
- Sibling entries (PYPOST-1719..1724) untouched.

## Test Results

All through `td-log run test --task PYPOST-1718 -- make test PYTEST_ARGS="<files>"`, 13 files,
13 passed, 0 failed:

- `tests/test_variable_resolver_complexity.py` — 3 items, PASS (was 3 red at Step 3; after the
  code split alone, 2 pass / 1 fail on the registry check, green after the registry update).
- `tests/test_variable_resolver_characterization.py` — 38 items, PASS, file unchanged.
- Existing resolver suites (grep `variable_resolver` / `LibraryVariableResolver` in `tests/`
  plus the 9 covering files of `10-requirements.md`): `test_collection_namespace_resolution.py`,
  `test_collection_scoped_variables_integration.py`, `test_collection_scoped_variables_repro.py`,
  `test_environment_variable_resolver.py`, `test_library_manifest_and_overlay_repro.py`,
  `test_library_manifest_observability.py`, `test_mcp_library_collection_pypost_1280_repro.py`,
  `test_mcp_library_lifecycle.py`, `test_mcp_persistence_diagnostics.py`,
  `test_mcp_standalone_execution_repro.py`, `test_check_function_complexity.py` — all PASS.

## Gate Results

| Target | Result |
| --- | --- |
| `make check-complexity` | exit 0 — 24 entries checked, 0 violations |
| `make typecheck` | exit 0 — mypy baseline OK (175 known errors, no new) |
| `make lint` | exit 0 — flake8, test lint, Markdown lint, link check OK |
| `make verify-ai-tasks` | exit 0 |
| `make check-baseline-metrics` | exit 0 |

The full `make check` runs at commit (orchestrator).

## Deviations From the Architecture

- **New helper `_add_stem_variants(target, stem)` (1 / 0)**: the two identical 3-line
  `add(stem)` / `-` -> `_` / `_` -> `-` blocks of `_partition_manifest_stems` share one helper.
  Same writes in the same order; registered like the other helpers. Measured
  `_partition_manifest_stems` 7 / 2 (est. 6 / 2).
- **Estimate drift (no design change)**: `_collection_variables` 4 / 1 (est. 3 / 1, the
  3-operand `and` counts 2), `_build_scope` 2 / 1 (est. 3 / 1), `_apply_overlay_layer` 4 / 1
  (est. 4 / 2).
- `_build_scope` binds `col_name` / `col_id` to `None` when there is no collection; they are
  read only when `has_collection` is true (as `_stem_is_own` runs only then), so behaviour is
  unchanged. `resolve` binds `variables` / `provenance` to `acc.variables` / `acc.provenance`
  so the log calls and the result build stay textually identical (allowed by the architecture).
