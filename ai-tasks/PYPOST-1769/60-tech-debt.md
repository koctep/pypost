# PYPOST-1769 — Technical debt analysis

## Scope and trade-offs

No new blockers identified. Dry runs verify stamp recipe selection. Real
installation and bare environment checks remain separate. The CPU comparison
is a single paired observation. Repeat under comparable cache conditions
before interpreting future changes. All 16 cases retain timeout markers.

## NON-BLOCKER — pre-existing and intermittent failures

| Command | Passed files | Failed files | Skipped files |
| --- | ---: | ---: | ---: |
| `make test` | 530 | 10 | 8 |
| `make test-cov` | 526 | 14 | 8 |

Coverage reached 88%. Baseline failures reproduced through narrowed Make
runs at `9106aee6`. Intermittent cases passed at baseline and on two reruns.
The shared readiness timeout is a different symptom in the PYPOST-1753 case.
The tabs process aborted during the listed test. Two failures were process
level only. The coverage collector failed after the parallel runner tests,
and the websocket process crashed after all 19 cases passed (PYPOST-1772).

| Tracking issue | Evidence | Test node or process |
| --- | --- | --- |
| [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474) | Baseline | `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples` |
| [PYPOST-1338](https://pypost.atlassian.net/browse/PYPOST-1338) | Intermittent | `tests/test_collection_import_profile.py::test_plan_collection_import_large_dataset_performance` |
| [PYPOST-1318](https://pypost.atlassian.net/browse/PYPOST-1318) | Intermittent | `tests/test_collection_import_profile.py::test_plan_collection_import_conflict_matrix_profile` |
| [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566) | Baseline | `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles` |
| [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566) | Baseline | `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip` |
| [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567) | Baseline | `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift` |
| [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474) | Baseline | `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory` |
| [PYPOST-1736](https://pypost.atlassian.net/browse/PYPOST-1736) | Intermittent | `tests/test_mcp_process_autorestart_repro.py::test_operator_stop_and_shutdown_cancel_pending_backoff_immediately` |
| [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553) | Baseline | `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` |
| [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475) | Baseline | `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates` |
| [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475) | Baseline | `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | Baseline | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | Baseline | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | Baseline | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | Baseline | `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_typed_query_with_no_matches` |
| [PYPOST-1305](https://pypost.atlassian.net/browse/PYPOST-1305) | Intermittent | `tests/test_env_presenter.py::TestEnvPresenter::test_async_load_wait_exits_near_deadline_when_never_complete` |
| [PYPOST-1640](https://pypost.atlassian.net/browse/PYPOST-1640) | Baseline | `tests/test_lint_pytestmark_e402.py::test_no_e402_findings_in_tests_dir` |
| [PYPOST-1753](https://pypost.atlassian.net/browse/PYPOST-1753) | Baseline | `tests/test_makefile_shared_readiness.py::test_preparation_failure_terminates_descendants[True-False]` |
| [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) | Baseline | `tests/test_tabs_presenter_response_display.py::test_error_discards_pending_chunk_flush` |
| [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) | Baseline | `tests/test_run_parallel_tests.py` |
| [PYPOST-1772](https://pypost.atlassian.net/browse/PYPOST-1772) | Intermittent | `tests/test_websocket_client_ui_repro.py` |
