# Failing Repro: PYPOST-1717

Step 3 red repro for [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717): a make-only
gate for per-function `CC` / `ND`. The plan comes from `20-architecture.md`
§ "Mandatory — Failing Repro (next Step 3)" and § Test plan. No production code, script,
registry, Makefile, CI, or `AGENTS.md` change was made in this step.

## Files

- `tests/test_check_function_complexity.py`: the red test module (98 collected items).
- `tests/fixtures/complexity/*.py.txt`: six frozen spans copied verbatim from `ef032ce3`
  (`git show ef032ce3:<path> | sed -n '<a>,<b>p'`), with a three-line provenance comment and,
  for methods, a bare class shell line (D-9).
- `tests/fixtures/complexity/README.md`: provenance (source path, revision, line span, audit
  LOC / CC / ND).

Each span starts at the audit `def` line and ends at `def + LOC - 1`. None of the six targets has
decorators. The next source line after each span is a blank line or a dedented statement, so
each span reproduces the audit LOC (267 / 340 / 209 / 229 / 169 / 63).

## Repro Command

```bash
td-log run test --task PYPOST-1717 -- \
  make test PYTEST_ARGS="tests/test_check_function_complexity.py"
```

## Observed Red Output (summary)

```text
collecting ... collected 98 items
...
E   Failed: scripts/check_function_complexity.py missing (PYPOST-1717 red)
...
============================== 98 failed in 0.66s ==============================
Total Files: 1 | Passed: 0 | Failed: 1 | Skipped: 0
make: *** [Makefile:165: test] Error 1
```

- 98 FAILED, 0 passed, 0 ERROR, 0 collection errors.
- All 98 failure lines (`E   ...`) are the same message:
  `Failed: scripts/check_function_complexity.py missing (PYPOST-1717 red)`.
- `make test` exits 2 (GNU make reports the recipe failure).

## Why It Fails for the Right Reason

- The module imports nothing from `scripts/` at the top level, so collection succeeds.
- Each test body calls the `_gate()` helper first (D-10). `_gate()` is a plain function under
  `functools.cache`, not a fixture, so a missing script is a test FAILED, not a setup ERROR.
  `functools.cache` does not cache the raised `pytest.fail`, so every test fails on its own
  with the same message.
- Once the script exists, `_gate()` loads it with `importlib.util.spec_from_file_location`,
  registers it in `sys.modules` (dataclasses need it), and caches the module. The tests then
  exercise the real assertions below.
- No network, Qt, venv extras, or live `pypost/` code is used. The calibration tests read only
  the frozen fixtures; the exit-contract tests use `tmp_path` registries and sources.

## Test → Requirement Mapping

| Test (items) | Asserts | Covers |
| --- | --- | --- |
| `test_calibration_reproduces_audit_values` (6) | `measure_file(fixture)` target `(LOC, CC, ND)` = `267/79/5`, `340/65/10`, `209/45/5`, `229/43/4`, `169/40/4`, `63/19/6` | AC-1, FR-1, FR-7 |
| `test_fixture_nested_defs_are_measured_separately` (2) | exact qualname list in source order incl. `resolve.<locals>.is_other_collection_var`, `resolve.<locals>._apply_entry`, `worker_main.<locals>._send_ipc`; each `cc >= 1` | AC-1, FR-1, FR-2 |
| `test_counting_rule` (39) | exact `(CC, ND)` per rule: each `CC` node, loop `else`, `try` handlers / `except*`, `BoolOp` n-1, four comprehension kinds, `match` wildcard vs guarded vs capture, `elif` flat vs `else: if`, each `ND` construct nested twice, nested def / class isolation, decorators and defaults to the evaluating scope, lambda body to the enclosing def without `ND` | FR-2, D-3, D-4, D-5 |
| `test_lambda_yields_no_function_entry` (1) | a lambda produces no measured unit | FR-1, FR-2 |
| `test_qualnames_lineno_and_loc_follow_source_order` (1) | `A.B.m`, `A.B.m.<locals>.inner`, decorated `A.n` (`lineno` = `def` line), `top`; LOC | FR-1 |
| `test_measure_source_raises_syntax_error`, `test_measure_file_wraps_input_errors` (3) | `SyntaxError`; `GateError` naming the file | FR-3 |
| `test_parse_key_*` (13) | valid split; 12 malformed keys raise `GateError` | FR-3 |
| `test_violation_render_formats` (1) | the three fixed violation lines | FR-3 |
| `test_load_registry_returns_caps` (1) | `dict[str, Caps]` | FR-3 |
| `test_check_within_caps_exits_0_with_summary_only` (2) | exit 0, stdout only the summary, registry and source bytes unchanged | FR-3, NFR-4 |
| `test_check_single_violation_exits_1` (4) | exit 1 and exact stdout for `CC` exceeded, `ND` exceeded, missing qualname, missing file | FR-3, AC-1 |
| `test_check_reports_every_violation_in_key_order` (1) | all violations, sorted keys, `CC` before `ND`, count | FR-3 |
| `test_check_output_is_deterministic` (1) | two runs give identical output | NFR-2 |
| `test_check_duplicate_qualname_exits_2_before_violations` (2) | property pair and conditional def: exit 2, stdout empty although an earlier key violates (D-6), stderr names the key and both line numbers | FR-3 |
| `test_check_malformed_input_exits_2` (13) | malformed key, unparseable file, bad / missing `schema`, extra key / field, missing field, `bool`, negative `nd`, zero `cc`, empty `functions`, TOML duplicate key, TOML syntax: exit 2, `check-complexity: error:` naming file or key | FR-3 |
| `test_check_missing_registry_file_exits_2` (1) | exit 2 naming the registry | FR-3 |
| `test_report_and_registry_options_are_mutually_exclusive` (1) | argparse `SystemExit(2)` | FR-3, FR-4 |
| `test_script_process_exit_status` (2) | `subprocess.run(..., timeout=20)` process exit 0 and 1, from `cwd=tmp_path` | FR-3, AC-5, NFR-2 |
| `test_report_rows_in_source_order_without_registry` (1) | header and rows in source order incl. nested; equal-width lines; an invalid default registry is ignored | FR-4 |
| `test_report_bad_module_exits_2` (3) | empty `MODULE` (`MODULE is required`), nonexistent path, unparseable file: exit 2, `complexity-report: error:` | FR-4 |

AC-5: `pytestmark = pytest.mark.timeout(30)`; the only subprocess wait is bounded by
`timeout=20`. AC-2: no existing test changed.

## Output Contract Pinned by the Tests

- Violation lines: `<key>: CC <m> exceeds cap <c>`, `<key>: ND <m> exceeds cap <c>`,
  `<key>: not found`.
- Summary: `check-complexity: <n> entries checked, <m> violations` (fixed wording, no plural
  handling, as in the architecture example). `<m>` counts violation lines.
- Errors go to stderr, prefixed `check-complexity: error:` or `complexity-report: error:`; on
  exit 2, stdout is empty.

## What Turns It Green (Step 4)

1. Add `scripts/check_function_complexity.py` with the interfaces in `20-architecture.md`
   § Interfaces (`GateError`, `FunctionMetrics`, `Caps`, `Violation.render`, `measure_source`,
   `measure_file`, `parse_key`, `load_registry`, `check_registry`, `format_report`, `main`,
   `REGISTRY_NAME`) and the measurement rules in § Measurement rules.
2. If a calibration value differs from the audit value, apply FR-5. Do not re-tune the rules;
   assert the measured value with the audit value in a comment.
3. Append the exact nested-helper `(CC, ND)` values and the live-registry schema test, as
   § Seed values policy requires.
