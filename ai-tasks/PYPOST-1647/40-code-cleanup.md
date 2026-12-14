# PYPOST-1647: Code Cleanup Report

Scope: the files changed by this task (`git diff --stat` at base `87f3c970`), the new
`pypost/core/mcp_instance_operations.py` and the three Step 3 test files. No behaviour change, no
assertion change, no cap raised.

## Linter Fixes

- `make lint` (flake8, test-lint baseline, Markdown, relative links) was already clean after
  Step 4. It is still clean after the edits below. No linter fix was needed.

## Code Formatting

- [x] Automatic code formatting: not applied (the project has no formatter target); manual
  review only
- [x] Indentation and alignment: no change needed
- [x] Line length: every edited line is ≤ 100 characters (flake8 passes)

## Code Cleanup

- Removed unused imports: 0 (flake8 reports none).
- Removed unused variables: 0.
- Removed commented-out code: none found.
- Removed debug prints: none found (`print(` / `breakpoint` / `pdb` grep is empty in the
  changed files).
- Dead code and leftover helpers:
  - `env_presenter_lifecycle.execute_save` always returned `True`. Its callers ignored the
    value, or passed it on after the plan was admitted. It now returns `None`.
    `save_environments` returns `True` itself after `execute_save`. Same results, same raise
    path.
  - Removed the `validation_logger` alias in `env_presenter_lifecycle.py`. Step 4 made it the
    same object as `presenter_logger`. Its one call (`validate_variable`) uses
    `presenter_logger`, so the logger name is unchanged.
  - `mcp_process_supervisor._set_event` now comes before `_WorkerRecord`. The field uses
    `default_factory=_set_event` and no longer needs the forward-reference lambda.
- Docstrings added or corrected (rules stated where the code relies on them):
  - Gate: `_Owner` (thread, depth, deferred), `_apply` (runs with the lock released; one
    error spares the rest). A comment explains why the gate logs on the registry logger
    (deviation 6).
  - Registry: `_forget_instance` (state dropped under L2; the caller owns the instance).
  - Gateway: `_detach_finished_worker` (under L4: take the worker, set `_finishing`,
    snapshot the flags), `_wait_finished_worker` (no lock, FR-E4) and
    `_start_pending_operation` (under L4: clear `_finishing`, claim once).
  - Lifecycle: `execute_save` (encrypted path dispatches only; a sync failure emits `failed`
    and re-raises), `_emit_dispositions` and `_select_loaded` (called with no lock),
    `apply_loaded_environments`.
  - Supervisor: `_set_event`. The lock-order and `_read_reaped` rules were already accurate
    and were re-checked against the code: never on the monitor thread between `add` and
    `__exit__`, never under L2. So were the `_CondemnedProcesses` rule (enter before the
    lock) and the gate rules (gate, then L2; drain at depth 1).
  - Tests: the module docstrings now name S6 (supervisor) and R14 (registry), which the
    Step 4 fix loop added.
- Naming and type hints: consistent. Every new function is annotated, and L1-L4 and FR ids
  match `20-architecture.md`.

## Complexity

- No registered function changed its measured value. `make check-complexity`: 92 entries, 0
  violations. No cap was raised or added.
- Changed unregistered functions after the edits (`make complexity-report`, LOC / CC / ND):
  `_set_event` 5 / 1 / 0, `execute_save` 20 / 3 / 1, `save_environments` 12 / 2 / 1,
  `apply_loaded_environments` 3 / 1 / 0.

## Validation Results

- [x] All tests passed. Run after the edits:
  - the 3 Step 3 files;
  - `test_mcp_monitor_loop_characterization.py`, `test_mcp_server_registry.py` and
    `test_verify_test_log_guardrails.py`;
  - `test_env_presenter.py`, `test_environment_storage_gateway.py`,
    `test_mcp_builtin_paired_env.py`, `test_storage_gateway_h3_stress.py`,
    `test_env_presenter_mcp_controller_seam.py`, the heartbeat watchdog file and the
    reconfigure repro.

  All are green. The only failure is the known FT-6
  `test_mcp_process_autorestart_repro.py:896` (`Address already in use`, PYPOST-1553), a
  baseline failure.
- [x] All tests have explicit timeout markers (module `pytestmark = pytest.mark.timeout(30)` in
  all 3 files)
- [x] No merge conflicts
- [x] Syntax is valid (`make lint`)
- [x] Types are correct: `make typecheck` reports 175 known errors, none new

## Notes

- Step 6 later added the gate DEBUG logs and a gate unit test; see `50-observability.md`.
