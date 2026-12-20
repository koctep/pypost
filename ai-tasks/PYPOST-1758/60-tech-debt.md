# PYPOST-1758 Technical debt analysis

## Shortcuts Taken

No temporary fixes or departures from the design. Both readers translate
conversion failures only at the parser call. A failed overlay cleanup after
clone deletion can leave a stale projected row. Reloading libraries removes
that row without retrying deletion. The recovery test exercises this path.

## Code Quality Issues

No new debt identified. The shared formatter excludes payload text, while
domain errors retain detail for their callers. Keep raw parser errors out
of logs. The AST ceilings of ten and 14 implement the registry and presenter
budgets. The checks cover direct broad catches and their boundary comments.

## Missing Tests

No known acceptance gaps. Three new test modules use 15-second timeouts.
The AST test retains a 60-second timeout. Coverage includes reader recursion,
unexpected errors, subsequent server checks, retained success signals, worker
failure before mutation, row recovery and safe tracebacks. No user-facing
configuration changes require documentation.

## Performance Concerns

The new location formatting runs on failures only. It adds no new process
starts, polling, file passes or network requests to the successful path.

## Follow-up Tasks

No additional tickets are needed. The first 13 failures reproduced at
`e74cf783`. The two intermittent cases passed at base and twice on unchanged
working code. See [cleanup evidence](40-code-cleanup.md).

- NON-BLOCKER — pre-existing [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
  `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples`
- NON-BLOCKER — pre-existing [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
  `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles`
- NON-BLOCKER — pre-existing [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
  `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip`
- NON-BLOCKER — pre-existing [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
  `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift`
- NON-BLOCKER — pre-existing [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
  `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory`
- NON-BLOCKER — pre-existing [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)
  `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart`
- NON-BLOCKER — pre-existing [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
  `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates`
- NON-BLOCKER — pre-existing [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
  `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery`
- NON-BLOCKER — pre-existing [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match`
- NON-BLOCKER — pre-existing [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response`
- NON-BLOCKER — pre-existing [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter`
- NON-BLOCKER — pre-existing [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_typed_query_with_no_matches`
- NON-BLOCKER — pre-existing [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  `tests/test_tabs_presenter_response_display.py::test_error_discards_pending_chunk_flush`
- NON-BLOCKER — pre-existing intermittent port collision in setup [PYPOST-1552](https://pypost.atlassian.net/browse/PYPOST-1552)
  `tests/test_mcp_process_reconfigure_repro.py::test_process_reconfigure_rejects_candidate_and_restores_service[after-bind-new-endpoint]`
- NON-BLOCKER — intermittent SIGSEGV after all five tests passed [PYPOST-1760](https://pypost.atlassian.net/browse/PYPOST-1760).
  The final completed test was
  `tests/test_collections_import_ui_repro.py::test_wait_import_idle_when_not_busy_returns_immediately_without_log`.
