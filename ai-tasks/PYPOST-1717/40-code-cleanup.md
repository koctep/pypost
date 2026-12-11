# PYPOST-1717: Code Cleanup Report

## Scope

Files added or changed by this task:

- `scripts/check_function_complexity.py`, `function-complexity-caps.toml`
- `tests/test_check_function_complexity.py`, `tests/test_makefile_complexity_gate.py`
- `tests/fixtures/complexity/README.md` (the `*.py.txt` fixtures are verbatim frozen `ef032ce3`
  copies and were not touched)
- `Makefile`, `.github/workflows/test.yml`, `AGENTS.md`, `doc/dev/README.md`,
  `doc/dev/maintainability_audit.md`, `doc/dev/function_complexity_gate.md`

## Linter Fixes

- `make lint` (test-lint baseline, flake8 on `pypost/`, Markdown lint, relative links): exit 0,
  no new findings.
- `scripts/` is outside the `make lint` flake8 scope and `make typecheck`. The gate script was
  reviewed by reading instead: every line within 100 columns; imports in standard-library order
  (`__future__`, plain `import`, then `from` imports, alphabetical); every import used; full type
  hints; `print` calls carry `# noqa: T201` with the reason.
- No linter tool was invoked outside `make` in this step.

## Code Formatting

- [x] Formatting checked by reading (PEP 8, hanging indents consistent with the repository)
- [x] Indentation and alignment verified
- [x] Line length verified: Python files and Makefile lines within 100 columns; Markdown lines
  within 100 columns outside tables. Two registry lines in `function-complexity-caps.toml`
  exceed 100 columns (112, 101): they are TOML table headers that must spell the full key
  (`[functions."<path>::<qualname>"]`) and cannot be wrapped.

## Code Cleanup

Changes made (documentation only, no behaviour change):

- `scripts/check_function_complexity.py`: one-line docstrings added to `_print_error` and
  `_build_parser` (Step 4 review nits). Every function of the script now has a docstring.
- `tests/test_check_function_complexity.py`: one-line docstrings on the helpers `_measure`,
  `_entry`, `_workspace`, `_check`; a short comment explains the bare `_gate()` call in
  `test_script_process_exit_status` (red guard while the script is missing).
- `tests/test_makefile_complexity_gate.py`: one-line docstrings on the helpers `_registry`,
  `_phony_targets`, `_step_index`, `_table_row`.
- `ai-tasks/PYPOST-1717/30-development.md` § Decisions and Deviations: recorded the shared
  `.venv` editable-install incident (restored with `make install`, `MAPPING` points at
  `/home/src/pypost`) and that `mypy --strict` ran through a scratch Makefile outside make-only,
  with `scripts/` not covered by `make typecheck`.

Checked, nothing to remove:

- Unused imports: 0. Unused variables or parameters: 0. Dead code: none; `measure_file` is
  public API used by the calibration tests, and the `str(exc)` branch of `_failure_reason`
  covers `UnicodeDecodeError`.
- Commented-out code: none. Debug prints: none (all `print` calls are CLI output).
- Comments that restate code: none found; section comments name the FR / D rule they cover.
- Tests: no assertion changed or weakened; parameter tables and ids unchanged.

## Validation Results

All runs via `td-log run test --task PYPOST-1717 -- make <target>`:

- [x] `make test PYTEST_ARGS="tests/test_check_function_complexity.py
  tests/test_makefile_complexity_gate.py"`: exit 0, 2 / 2 files passed
- [x] `make check-complexity`: exit 0, `9 entries checked, 0 violations`
- [x] `make complexity-report MODULE=scripts/check_function_complexity.py`: exit 0; 37 functions,
  max `CC 7` (`_parse_entry`), max `ND 3` (`_qualname_problem`)
- [x] `make lint`: exit 0 (`Test lint OK (408 accepted legacy occurrences)`, Markdown lint OK,
  relative link check OK)
- [x] `make verify-ai-tasks`: exit 0
- [x] All tests have explicit timeout markers (`pytestmark` 30 s and 60 s)
- [x] No merge conflicts
- [x] Syntax is valid (both test files import and run the script)
- [ ] Types: not re-checked; `scripts/` is outside `make typecheck` (see Notes)

## Notes

- Type checking of the script is not covered by any make target; the Step 4 `mypy --strict` run
  used a scratch Makefile (recorded in `30-development.md`). This and the missing flake8 scope
  for `scripts/` are tech-debt candidates for Step 7.
