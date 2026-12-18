# PYPOST-1757 Technical debt analysis

## Shortcuts Taken

No temporary fixes or deviations from the approved design. A pipe close can
race outside the lock. The narrow TypeError fallback protects the monitor
when the second close sees an empty handle. General monitor isolation remains
under [PYPOST-1735](https://pypost.atlassian.net/browse/PYPOST-1735).

## Code Quality Issues

No new debt identified. The 13 retained boundaries each explain their purpose.
The AST test checks direct broad catches and their comments. The numeric limits
come from the agreed module budgets. Activity logs omit exception payloads.
Restart logs retain standard exception text by design, so callers must avoid
embedding credentials in process or send errors.

## Missing Tests

No known acceptance gaps. The focused tests inject known failures and unexpected
defects without live sockets or timing races. Explicit module timeouts cover
supervisor tests (10 seconds), WebSocket tests (30 seconds) and AST checks
(60 seconds). User behavior and configuration require no guide changes.

## Performance Concerns

The reader formats bounded locations only for unexpected failures. The restart
tracebacks run only on failure. No new waits, threads or locks were introduced.

## Follow-up Tasks

No new follow-ups. Thirteen failures reproduced at `4c40880a`. Two additional
failures match tracked intermittent cases. The conflict matrix passed twice
on retry. The operator stop test failed once more and then passed twice.

- NON-BLOCKER — pre-existing baseline failure [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
  `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples`
- NON-BLOCKER — pre-existing intermittent failure [PYPOST-1318](https://pypost.atlassian.net/browse/PYPOST-1318)
  `tests/test_collection_import_profile.py::test_plan_collection_import_conflict_matrix_profile`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
  `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
  `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
  `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
  `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)
  `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart`
- NON-BLOCKER — pre-existing intermittent failure [PYPOST-1736](https://pypost.atlassian.net/browse/PYPOST-1736)
  `tests/test_mcp_process_autorestart_repro.py::test_operator_stop_and_shutdown_cancel_pending_backoff_immediately`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
  `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
  `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_typed_query_with_no_matches`
- NON-BLOCKER — pre-existing baseline failure [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  `tests/test_tabs_presenter_response_display.py::test_error_discards_pending_chunk_flush`
