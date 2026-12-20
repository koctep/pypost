# PYPOST-1759 Technical debt analysis

## Shortcuts Taken

No temporary fixes or design deviations. The manager owns action decisions
and the presenter supplies safe diagnostics. The existing four broad catches
remain within [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654).

## Code Quality Issues

No new debt identified. A shared lookup covers the ten completion messages.
Unknown operations remain silent. The AST check detects direct imports and
class references. It does not attempt to resolve dynamic lookups.

## Missing Tests

All 24 sites passed the same characterization checks before and after the
migration. Both replies and default No are covered for each confirmation.
The AST guard now passes. Both new modules have 10-second timeouts. Tests
capture Qt arguments without opening native modal windows. No user guide
change is required because the prompts and behavior are unchanged.

## Performance Concerns

The static message lookup introduces no additional I/O or waiting. Existing
modal interactions remain unchanged.

## Follow-up Tasks

No additional tickets are needed. The first 13 failures reproduced at
`843f4b99`. Three intermittent port collisions passed at base and twice
on unchanged working code. See [cleanup evidence](40-code-cleanup.md).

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
- NON-BLOCKER — intermittent port collision [PYPOST-1552](https://pypost.atlassian.net/browse/PYPOST-1552)
  `tests/test_mcp_process_reconfigure_repro.py::test_process_reconfigure_rejects_candidate_and_restores_service[before-bind-same-endpoint]`
- NON-BLOCKER — intermittent port collision [PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639)
  `tests/test_mcp_process_resource_limits_repro.py::test_hard_memory_limit_escalates_and_terminates_runaway_worker`
- NON-BLOCKER — intermittent port collision [PYPOST-1761](https://pypost.atlassian.net/browse/PYPOST-1761)
  `tests/test_mcp_process_tool_refresh_repro.py::test_process_mode_refresh_collection_contains_exited_worker_and_updates_snapshot`
