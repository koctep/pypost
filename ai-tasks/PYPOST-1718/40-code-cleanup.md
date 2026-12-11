# PYPOST-1718: Code Cleanup Report

## Scope

Files added or changed by this task:

- `pypost/core/variable_resolver.py` (diff vs `024814c4`)
- `function-complexity-caps.toml` (PYPOST-1718 entries only)
- `tests/test_variable_resolver_characterization.py`, `tests/test_variable_resolver_complexity.py`

## Linter Fixes

- `make lint` (test-lint baseline, flake8 on `pypost/`, Markdown lint, relative links): exit 0,
  no new findings before or after cleanup.
- `make typecheck`: exit 0, mypy baseline unchanged (175 known errors, none new).
- No linter tool was invoked outside `make` in this step.

## Code Formatting

- [x] Formatting checked by reading (PEP 8, hanging indents consistent with the module)
- [x] Indentation and alignment verified
- [x] Line length verified: all changed Python lines within 100 columns. Registry TOML headers
  over 100 columns are full `[functions."<path>::<qualname>"]` keys and cannot be wrapped
  (same as PYPOST-1717).

## Code Cleanup

Changes made (no behaviour change, no CC / ND change):

- `pypost/core/variable_resolver.py`:
  - Import order: `from dataclasses import ...` moved before `from pathlib import Path`
    (standard-library imports alphabetical, as in the rest of the module).
  - `_stem_is_own`: `elif` after `return` replaced by plain `if` (no-else-return); the gate
    counts `elif` flat, so the measured value stays 6 / 1.
  - `_LayerAccumulator.apply_mapping`: the sort-key lambda parameter renamed `k` -> `key` so it
    no longer shadows the loop variable `k`; measured value stays 3 / 1.
- `tests/test_variable_resolver_characterization.py`: one-line docstrings on the helpers
  `_var`, `_manifest`, `_collection`, `_overlay`, `_resolve`, `_strict_overlay`,
  `_logged_inputs`, `_records`.
- `tests/test_variable_resolver_complexity.py`: one-line docstring on `_measured`.

Checked, nothing to change:

- Unused imports: 0 (module and both test files). Unused variables or parameters: 0.
- Dead code: none. `_add_stem_variants` is used twice by `_partition_manifest_stems`.
- Commented-out code: none. Debug prints: none.
- Comments that restate code: none; the removed section banners of `resolve` are replaced by the
  layer docstrings of `_apply_defaults` / `_apply_profile_layer` / `_apply_overlay_layer`.
- Helper names: unchanged, so no registry key renamed. Code moved verbatim from `resolve`
  (`is_other_collection_var`, `apply`, `_own_prefixes`, `_validate`, `_raise_if_strict`) was
  kept as moved to keep the Step 4 side-by-side equivalence check valid.
- `function-complexity-caps.toml`: PYPOST-1718 entries consistent (comment, `Target`, measured
  values); no value changed.
- Tests: no assertion, parameter table or id changed or weakened.

## Validation Results

All runs via `td-log run test --task PYPOST-1718 -- make <target>`:

- [x] `make test PYTEST_ARGS="<13 files of 30-development.md>"`: exit 0, 13 / 13 files passed
- [x] `make check-complexity`: exit 0, `24 entries checked, 0 violations`
- [x] `make complexity-report MODULE=pypost/core/variable_resolver.py`: `resolve` 4 / 1,
  `_stem_is_own` 6 / 1, `apply_mapping` 3 / 1 (all equal to the registry)
- [x] `make lint`: exit 0
- [x] `make typecheck`: exit 0
- [x] `make verify-ai-tasks`: exit 0
- [x] All tests have explicit timeout markers (`pytestmark` 30 s in both new files)
- [x] No merge conflicts
- [x] Syntax is valid
- [x] Types are correct (mypy baseline gate)

## Notes

- None for the reviewer beyond the three source edits above; all are behaviour-neutral and keep
  every registered CC / ND value.
