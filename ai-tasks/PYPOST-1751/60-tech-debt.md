# PYPOST-1751 — Technical debt analysis

No BLOCKER was found. The findings come from reading the diff and the files named below, and from
one full run of the test suite.

## Shortcuts Taken

None. The change matches `20-architecture.md`: five entries in `FILE_CAPS`, five generated snapshot
rows and one parametrized test. Existing limits and the five modules are unchanged.

The limits are fixed numbers in both the registry and the test. This is a design decision, as is
regenerating the snapshot after these modules change size; see Risks in
[the architecture](20-architecture.md).

## Code Quality Issues

- `make lint` does not run flake8 on `scripts/`, and `make typecheck` covers neither changed Python
  file. The ten new lines in `scripts/audit_baseline_metrics.py` were checked only by reading and a
  line-length scan.
- The hand-written summary table in `doc/dev/solid_audit.md` is out of date. This predates the task.

## Missing Tests

None for this change. The new test pins all five limits and has an explicit 10-second timeout.
Existing tests check that every registered module is within its limit and that the snapshot is
current.

No test compares the summary table in `doc/dev/solid_audit.md` with the snapshot, so it can become
outdated unnoticed.

## Performance Concerns

None expected. The script and its tests read and parse five more source files. The extra time was
not measured.

## Follow-up Tasks

### Test runs

| Run of `make test` | Files | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: |
| Comparison: last full run of PYPOST-1750 | 539 | 522 | 10 | 7 |
| This task | 539 | 523 | 9 | 7 |

The code of the comparison run was then committed as the base of this task. No file or test fails
now that passed there. `tests/test_mcp_process_isolation_repro.py` failed there because of a port
collision ([PYPOST-1639][1639]) and passes now. `tests/test_solid_audit_baseline.py` and
`tests/test_module_headroom.py` pass.

### NON-BLOCKER — pre-existing

These nine files also failed in the comparison run, with the same tests. Join each file and test
with `::` for the node ID.

- [PYPOST-1474][1474] `tests/test_bundled_examples_packaging.py`
  - `test_explicit_packages_cover_application_tree_and_examples`
- [PYPOST-1474][1474] `tests/test_makefile_install_seed_contract.py`
  - `test_committed_seed_covers_independent_source_inventory`
- [PYPOST-1566][1566] `tests/test_hidden_fields_syntax_validation_repro.py`
  - `test_model_setData_invalid_then_valid_updates_roles`
  - `test_table_set_data_exposes_invalid_background_and_tooltip`
- [PYPOST-1567][1567] `tests/test_lockfile_verification.py`
  - `test_repro_check_lock_dev_detects_no_drift`
- [PYPOST-1553][1553] `tests/test_mcp_process_autorestart_repro.py`
  - `test_initial_start_failure_does_not_trigger_auto_restart`
- [PYPOST-1475][1475] `tests/test_pypost_1077_verification_artifacts.py`
  - `test_dialog_audit_report_has_full_discovery_and_coherent_aggregates`
- [PYPOST-1475][1475] `tests/test_pypost_1287_failing_repro.py`
  - `test_live_report_inventory_loc_matches_discovery`
- [PYPOST-1636][1636] `tests/test_response_search_flow_integration.py`
  - `TestResponseSearchFlowIntegration::test_enter_key_finds_next_match`
  - `TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response`
  - `TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter`
  - `TestResponseSearchFlowIntegration::test_typed_query_with_no_matches`
- [PYPOST-1636][1636] `tests/test_tabs_presenter_response_display.py`, a native crash (bus error,
  exit code -7)
  - `test_error_discards_pending_chunk_flush`

### NON-BLOCKER — other debt

- [PYPOST-1702](https://pypost.atlassian.net/browse/PYPOST-1702): outdated summary table in
  `doc/dev/solid_audit.md`, lines 62-63. No new issue is needed: the documentation audit recorded
  it as `F-P3-004` and assigned it to this issue as `TD-9` in
  [its debt file](../PYPOST-1619/60-tech-debt.md).

  | Metric | Shown | Current | Cap, shown and current |
  | --- | ---: | ---: | ---: |
  | `main_window.py` file LOC | 445 | 462 | 477 |
  | `MainWindow` class LOC | 398 | 414 | 426 |

  Fix: copy 462 and 414 from `ai-tasks/PYPOST-376/baseline-metrics.md` into the Baseline column.
- [PYPOST-1725](https://pypost.atlassian.net/browse/PYPOST-1725): bring `scripts/` into `make lint`
  and `make typecheck`.
- [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554): refresh the generated snapshot.
  The failure it describes, in `test_markdown_snapshot_matches_current_metrics`, no longer occurs:
  the test passes in both full runs above. The issue stays open because closing it is outside this
  task's scope.

### Accepted, no issue needed

Other modules of 500 to 999 lines still have no limit. The requirements exclude them, and
[the maintainability audit](../PYPOST-1616/60-tech-debt.md) selected only these five. Larger modules
without a limit belong to [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626), which also
covers two modules of this size: `metrics_registry.py` and `metrics_otel.py`.

[1474]: https://pypost.atlassian.net/browse/PYPOST-1474
[1475]: https://pypost.atlassian.net/browse/PYPOST-1475
[1553]: https://pypost.atlassian.net/browse/PYPOST-1553
[1566]: https://pypost.atlassian.net/browse/PYPOST-1566
[1567]: https://pypost.atlassian.net/browse/PYPOST-1567
[1636]: https://pypost.atlassian.net/browse/PYPOST-1636
[1639]: https://pypost.atlassian.net/browse/PYPOST-1639
