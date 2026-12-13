# PYPOST-1723: Development (Step 4)

## Scope

Test-only task: no production change. Step 4 runs and records the gates.

| AC | Result |
| --- | --- |
| AC-1 Complexity N/A | `function-complexity-caps.toml` untouched; `_monitor_loop` still 340 / 65 / 10 |
| AC-2 Characterization suite | `tests/test_mcp_monitor_loop_characterization.py` green (CH-01..CH-44, 60 items) |
| AC-3 No production change | `git diff -- pypost/ function-complexity-caps.toml` is empty |
| AC-4 Quality gates | `make lint`, `make typecheck`, `make check-baseline-metrics` exit 0 |
| AC-5 Test hygiene | `pytestmark = pytest.mark.timeout(30)`; bounded waits only (Step 3) |
| AC-6 Ordering | Recorded in `00-roadmap.md` STEP 1 (no prerequisite; lands before PYPOST-1647) |

## Changes

- Source (`pypost/`): none.
- Registry (`function-complexity-caps.toml`): none.
- Tests: none beyond Step 3 deliverables (the Step 5 cleanup is in `40-code-cleanup.md`).

## Gates (detached HEAD `c7327154`)

| Command | Result |
| --- | --- |
| `td-log run test --task PYPOST-1723 -- make test PYTEST_ARGS="tests/test_mcp_monitor_loop_characterization.py"` | 1 / 1 files passed, about 1.5 s |
| `make check-complexity` | 73 entries checked, 0 violations |
| `make complexity-report MODULE=pypost/core/mcp_process_supervisor.py` | `McpProcessSupervisor._monitor_loop` 340 / 65 / 10 (unchanged) |
| `make typecheck` | mypy baseline OK (175 known errors; no new error) |
| `make lint` | exit 0 (test lint baseline OK, flake8 `pypost/` clean, Markdown OK) |
| `make check-baseline-metrics` | exit 0 |
| `git diff -- pypost/ function-complexity-caps.toml` | empty |

## Notes

- The 9 covering files, the 20-run stability check, and the mutation matrix were run in
  Step 3 (`25-failing-repro.md`). Nothing in `pypost/` changed since, so they were not re-run.
- The full `make test` run was not repeated here. The only shared-state change is the
  allowlist (6 rules, `baseline_error_count` 231), measured in Step 3.
- Commit-gate fix (orchestrator): the first `make check` failed
  `tests/test_verify_test_log_guardrails.py::test_load_allowlist_reads_baseline_and_rules`,
  which pins `baseline_error_count == 195`. The pin moved to `231` in step with the allowlist
  (same convention as commit `b9ab2766`, PYPOST-1564: 165 → 195). Re-run green.
