# PYPOST-1770 — Technical debt analysis

## Scope

No new blockers identified. The [migration map](30-development.md) preserves
historical traceability as individual test IDs change. Targeted tests and lint
passed. Each migrated case retains explicit timeout coverage.

## NON-BLOCKER — pre-existing and intermittent failures

Both `make test` and `make test-cov` reported 523 passed, 12 failed and 8
skipped files each. Coverage reached 88%. The failing sets differ across runs.
See the [PYPOST-1769 baseline](../PYPOST-1769/60-tech-debt.md) at `05b72fa1`
for prior evidence, including shared readiness and websocket failures.

The three additional intermittent failures (PYPOST-1639, PYPOST-1773 and
PYPOST-1774) passed at baseline and on two unchanged reruns. Tabs exited
with code -7 during the listed test. The parallel runner failed in coverage
collection. Websocket and workspace import processes exited with code -11
after passing their cases. Process-level failures have no failed assertion ID.

| Jira | Failing run | Test node or process |
| --- | --- | --- |
| [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474) | Both | `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples` |
| [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566) | Both | `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles` |
| [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566) | Both | `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip` |
| [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567) | Both | `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift` |
| [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474) | Both | `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory` |
| [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553) | Both | `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` |
| [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475) | Both | `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates` |
| [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475) | Both | `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | Both | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | Both | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | Both | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | Both | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_typed_query_with_no_matches` |
| [PYPOST-1753](https://pypost.atlassian.net/browse/PYPOST-1753) | Test | `tests/test_makefile_shared_readiness.py::test_preparation_failure_terminates_descendants[True-False]` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | Both | `tests/test_tabs_presenter_response_display.py::test_error_discards_pending_chunk_flush` |
| [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) | Coverage | `tests/test_run_parallel_tests.py` |
| [PYPOST-1772](https://pypost.atlassian.net/browse/PYPOST-1772) | Coverage | `tests/test_websocket_client_ui_repro.py` |
| [PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639) | Test | `tests/test_mcp_process_isolation_repro.py::test_process_mode_variable_isolation_under_concurrent_load` |
| [PYPOST-1773](https://pypost.atlassian.net/browse/PYPOST-1773) | Test | `tests/test_pypost_1306_failing_repro.py::test_starved_worker_timeout_reproduces_premature_pid_failure` |
| [PYPOST-1774](https://pypost.atlassian.net/browse/PYPOST-1774) | Coverage | `tests/test_workspace_environment_import_repro.py` |
