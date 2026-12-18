# PYPOST-1751: Register five mid-size module limits

## Research

Everything needed is in the repository, so no external sources were used.

- `FILE_CAPS` in `scripts/audit_baseline_metrics.py` is the only registry of module limits.
  None of the five modules is in it.
- A module's size is `len(text.splitlines())`, computed by `count_file_lines`. The five sizes
  measured this way match the [requirements table](10-requirements.md).
- The published snapshot matches the current sizes of all modules it lists, so regenerating
  it should change nothing except the new rows.

## Implementation Plan

1. **Failing repro (Step 3).** Add one parametrized function to
   `tests/test_solid_audit_baseline.py`, outside the `unittest.TestCase` class because
   parametrize does not work there. For each of the five paths it asserts that
   `_baseline.FILE_CAPS.get(path)` equals the pinned limit: 1012, 943, 874, 828 or 808.
   Give it an explicit `@pytest.mark.timeout(10)`. Before the change all five cases must
   fail by assertion (`None` is not the limit), not by `KeyError`. It needs no network or GUI.
2. **Measure again (Step 4).** If a size has changed, compute the limit with integers,
   `(lines * 110 + 99) // 100`, and update the pinned number in the test.
3. **Register.** Add five entries with comments to `FILE_CAPS`. Existing lines stay as they are.
4. **Regenerate.** Run `make baseline-metrics`. Until then the snapshot test fails. The diff
   must be exactly five added rows.
5. **Document (Step 8).** Add a dated PYPOST-1751 entry to the history in
   `doc/dev/solid_audit.md`.

## Architecture

No new module, class, function or abstraction is needed. The registry already drives the
measurement, the check and the snapshot, so this is a data change.

```text
FILE_CAPS -> measure_all() -> check_caps()      -> make check-baseline-metrics, tests
                           -> format_markdown() -> make baseline-metrics -> snapshot
                                                -> snapshot equality test
```

| File | Change |
| --- | --- |
| `scripts/audit_baseline_metrics.py` | Five new `FILE_CAPS` entries with comments |
| `tests/test_solid_audit_baseline.py` | One parametrized test of the five limits |
| `ai-tasks/PYPOST-376/baseline-metrics.md` | Five generated rows |
| `doc/dev/solid_audit.md` | One history entry |

Each entry has its own comment with both issues and the measured size:

```python
    # PYPOST-1652/PYPOST-1751: first limit; measured 920 + 10%, rounded up.
    "pypost/ui/widgets/library_manager_panel.py": 1012,
```

Do not add the modules to:

- `AUDIT_ERA_LOC`: they have no audit-era size, and the snapshot shows a dash instead.
- `tests/test_module_headroom.py`: it requires 10% of the limit to be free. A limit of size
  plus 10% leaves only about 9.1%, so these modules would fail.

### Checks

- Focused: `make test` with `PYTEST_ARGS` naming `tests/test_solid_audit_baseline.py`,
  `tests/test_module_headroom.py`, `tests/test_audit_scripts_cli.py` and
  `tests/test_pypost_1258_failing_repro.py`.
- Static: `make lint typecheck check-complexity check-baseline-metrics verify-ai-tasks`.
- Full `make test` once on the final tree, compared with the base results.

### Risks

- **Rounding.** `math.ceil(920 * 1.10)` gives 1013 because of floating-point error; the rule
  gives 1012. Use the integer formula, and do not write the `ceil` formula in comments.
- **Unrelated snapshot drift.** If regenerating changes any other row, stop and report it
  instead of including it in this change.
- **Snapshot upkeep.** Any later edit that changes the line count of these five modules also needs
  `make baseline-metrics`, because the snapshot equality test now covers them.
- **Limits pinned in the test.** A later deliberate limit change must also update the test.
  This is intended. Deriving the expected limit from the current size would fail on every
  edit of those modules.

## Q&A

**Why one comment per entry instead of one for the group?** The requirements ask for both
issue names beside each limit, and each comment records its own measured size.
