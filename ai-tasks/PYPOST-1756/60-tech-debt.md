# PYPOST-1756 Technical Debt Analysis

## Shortcuts Taken

No temporary workarounds or deviations from the approved design. The decoder
translates excessive JSON nesting to a recoverable value error. The recovery
handler retains the agreed four exception types. No user documentation changes
are needed because user messages and results are unchanged.

## Code Quality Issues

No new debt identified. The separate classification and rendering walks retain
existing cause categories while respecting context suppression in the trace.
The frame and cause limits implement the ticket contract. The AST ceilings
enforce the repository and module budgets for direct `except Exception`
handlers. This check does not resolve aliases or analyze catch semantics.
The ten remaining transaction boundaries document why recovery is necessary.

## Missing Tests

No known acceptance gaps. Tests cover each changed warning and each narrowed
catch, including rollback during a comparison failure. The new diagnostic and
AST test modules set 10-second and 60-second timeouts respectively.

## Performance Concerns

The formatter walks traceback links on failures only and retains at most 20
locations per rendered exception. It traverses the full frame chain to retain
the most recent locations. The repository AST scan runs only during tests.

## Follow-up Tasks

No new follow-ups. The 13 failures below reproduced at base commit `90b81917`.
Each has existing Jira coverage.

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
