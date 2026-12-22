# PYPOST-1771 — Technical debt analysis

## Scope and trade-offs

No new blockers identified. Lint passed. All 24 edited test modules passed
the fast run. The presenter regression passed in both runs. The [delay
inventory](30-development.md) identifies timing scenarios and non-Qt waits
that remain intentional.

## NON-BLOCKER — pre-existing and intermittent failures

| Command | Passed files | Failed files | Skipped files |
| --- | ---: | ---: | ---: |
| `make test` | 526 | 9 | 8 |
| `make test-cov` | 524 | 11 | 8 |

Coverage reached 88%. All coverage failures match the [prior baseline](../PYPOST-1770/60-tech-debt.md).
The parallel runner failed in coverage collection. Websocket and workspace
import processes exited with -11 after the cases passed. Both passed on
two reruns. These three process-level failures have no failed assertion IDs.

Both shared readiness parameterizations encountered the PYPOST-1753
`/proc` race. They passed in isolation at baseline. The True-False case
failed once in two retries. The prior baseline also records that case.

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
| [PYPOST-1753](https://pypost.atlassian.net/browse/PYPOST-1753) | Test | `tests/test_makefile_shared_readiness.py::test_preparation_failure_terminates_descendants[True-True]` |
| [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) | Coverage | `tests/test_run_parallel_tests.py` |
| [PYPOST-1772](https://pypost.atlassian.net/browse/PYPOST-1772) | Coverage | `tests/test_websocket_client_ui_repro.py` |
| [PYPOST-1774](https://pypost.atlassian.net/browse/PYPOST-1774) | Coverage | `tests/test_workspace_environment_import_repro.py` |
