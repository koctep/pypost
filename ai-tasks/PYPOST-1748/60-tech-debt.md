# PYPOST-1748 — Technical debt analysis

## Shortcuts Taken

No workaround or compatibility adapter was needed. Both constructors now have six
inputs. The presenter and in-repository test callers use the typed groups directly.

## Code Quality Issues

The presenter uses 532 of 535 lines. [PYPOST-1749][1749] already covers the planned
extraction. [PYPOST-1751][1751] will measure import actions before setting its cap.

## Missing Tests

All changed tests have explicit timeouts. Ten focused files passed, including the
constructor limits, ownership, event routing, import success and cancellation.
No new coverage gap was identified.

## Performance Concerns

The presenter creates the groups during setup. Event handlers continue to call the
original callbacks directly. No new per-event work or waits were introduced.

## Follow-up Tasks

The full `make test` run passed 515 files, failed 14 and skipped seven. All failures
are tracked below. Join the file and each nested test identifier with `::` to form
the full node ID. Rerun a file with `make test PYTEST_ARGS=<file>`.

### NON-BLOCKER — pre-existing

These failures also occurred at base commit `dab4d8d6`. The tabs worker exited with
signal 7 during the listed test.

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
- [PYPOST-1554][1554] `tests/test_solid_audit_baseline.py`
  - `TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics`

### NON-BLOCKER — intermittent

These tests passed at the base commit and in two focused reruns without code changes.
The encrypted save process aborted with signal 6. The stamp test encountered a
network error while fetching setuptools.

- [PYPOST-1305][1305] `tests/test_env_presenter.py`
  - `TestEnvPresenter::test_async_load_wait_exits_near_deadline_when_never_complete`
- [PYPOST-1752][1752] `tests/test_env_storage_responsiveness.py`
  - `test_event_loop_stays_responsive_during_encrypted_save`
- [PYPOST-1555][1555] `tests/test_makefile_stamp_test_idempotency.py`
  - `TestVenvTestStampIdempotency::test_venv_test_skips_pip_when_current`
- [PYPOST-1639][1639] `tests/test_mcp_process_stress_10x.py`
  - `test_mcp_process_10x_abrupt_client_disconnect_rst_resilience`

[1474]: https://pypost.atlassian.net/browse/PYPOST-1474
[1305]: https://pypost.atlassian.net/browse/PYPOST-1305
[1752]: https://pypost.atlassian.net/browse/PYPOST-1752
[1566]: https://pypost.atlassian.net/browse/PYPOST-1566
[1567]: https://pypost.atlassian.net/browse/PYPOST-1567
[1555]: https://pypost.atlassian.net/browse/PYPOST-1555
[1553]: https://pypost.atlassian.net/browse/PYPOST-1553
[1475]: https://pypost.atlassian.net/browse/PYPOST-1475
[1639]: https://pypost.atlassian.net/browse/PYPOST-1639
[1636]: https://pypost.atlassian.net/browse/PYPOST-1636
[1554]: https://pypost.atlassian.net/browse/PYPOST-1554
[1749]: https://pypost.atlassian.net/browse/PYPOST-1749
[1751]: https://pypost.atlassian.net/browse/PYPOST-1751
