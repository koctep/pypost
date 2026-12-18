# PYPOST-1749 — Technical debt analysis

## Shortcuts Taken

All six modules meet the 10% reserve without cap increases. The dispatch review
restored the original formatting and moved strategy lookup into the strategy module.
No temporary workaround remains.

## Code Quality Issues

The live headroom check covers each file independently. The generated snapshot
also refreshed five previously stale counts. Snapshot verification now passes.
No separate cleanup is required.

## Missing Tests

All changed tests have explicit timeouts. Sixteen focused files passed. After
the dispatch revision, five focused files passed again, covering strategies,
request deletion, WebSocket persistence, headroom and the regenerated snapshot.

## Performance Concerns

The helpers reuse the existing indexes, cached template compiler and execution
contexts. The size test runs outside production. No new performance issue was found.

## Follow-up Tasks

The full `make test` run passed 520 files, failed ten and skipped seven. Join the
file and each test below with `::` for the node ID. Run a file with
`make test PYTEST_ARGS=<file>`.

### NON-BLOCKER — pre-existing

Nine files reproduced at base commit `9975068c` with the same failures as the
[previous task](../PYPOST-1748/60-tech-debt.md).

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
- [PYPOST-1636][1636] `tests/test_tabs_presenter_response_display.py`
  - `test_error_discards_pending_chunk_flush`

### NON-BLOCKER — intermittent

The readiness test passed on the base commit and in two focused reruns without changes.

- [PYPOST-1753][1753] `tests/test_makefile_shared_readiness.py`
  - `test_preparation_failure_terminates_descendants[True-False]`

[1474]: https://pypost.atlassian.net/browse/PYPOST-1474
[1566]: https://pypost.atlassian.net/browse/PYPOST-1566
[1567]: https://pypost.atlassian.net/browse/PYPOST-1567
[1553]: https://pypost.atlassian.net/browse/PYPOST-1553
[1475]: https://pypost.atlassian.net/browse/PYPOST-1475
[1636]: https://pypost.atlassian.net/browse/PYPOST-1636
[1753]: https://pypost.atlassian.net/browse/PYPOST-1753
