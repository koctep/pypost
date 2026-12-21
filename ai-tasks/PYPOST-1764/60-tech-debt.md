# PYPOST-1764 — Authorization audit debt

## Scope and code quality

The audit exercises the production thread runner on loopback. A recording
tracker observes metric calls before export. Fixed canaries and deadlines
are test inputs. All cases inherit a 60-second timeout. No production
workaround or new dependency was introduced.

## Coverage limits

TLS negotiation against a plaintext listener covers a network failure.
Certificate validation and recovery after certificate renewal remain untested.
PYPOST-1577 covers spawned SSE headers and PYPOST-1580 covers mocked TaskGroup
exceptions. Neither scenario is part of this wire probe.

## Performance concerns

The disconnect case waits up to six seconds for an error. This bounds the
test window while leaving the production request duration unknown.

## Follow-up tasks

- **Medium — interrupted response**. NON-BLOCKER for this audit.
  `test_authorization_and_recovery[disconnect]` records a truncated JSON
  response during initialization. HTTPX reports a protocol error, yet
  the client receives no error within six seconds with a one-second upstream
  timeout. The next request succeeds. Ensure the interrupted request ends
  with a bounded, sanitized error and remove the strict expected failure.
  See the [reproduction command](50-observability.md).
  Jira: [PYPOST-1768](https://pypost.atlassian.net/browse/PYPOST-1768)

### Fast suite triage

`make check WORKERS=5` reported 529 passing files, 11 failing and 8 skipped.
Nine failing files reproduced in focused Make runs at base `1fdafba6`.
The process stress test timed out waiting for a worker and passed on both
the working tree and the baseline in focused reruns. Existing tickets cover
these findings. The history panel passed all four assertions but crashed
at teardown with the new module at the top level. Two focused reruns
passed after moving it under `tests/integration/`. The cause remains uncertain.

- `tests/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples`
  NON-BLOCKER — pre-existing. [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
- `tests/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles`
  NON-BLOCKER — pre-existing. [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
- `tests/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip`
  NON-BLOCKER — pre-existing. [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
- `tests/test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift`
  NON-BLOCKER — pre-existing. [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
- `tests/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory`
  NON-BLOCKER — pre-existing. [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474)
- `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart`
  NON-BLOCKER — pre-existing. [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553)
- `tests/test_mcp_process_stress_10x.py::test_mcp_process_10x_concurrent_teardown_and_socket_reclamation`
  NON-BLOCKER — flaky. [PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639)
- `tests/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates`
  NON-BLOCKER — pre-existing. [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
- `tests/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery`
  NON-BLOCKER — pre-existing. [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475)
- `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match`
  NON-BLOCKER — pre-existing. [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
- `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response`
  NON-BLOCKER — pre-existing. [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
- `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter`
  NON-BLOCKER — pre-existing. [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
- `tests/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_typed_query_with_no_matches`
  NON-BLOCKER — pre-existing. [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
- `tests/test_tabs_presenter_response_display.py::test_error_discards_pending_chunk_flush`
  NON-BLOCKER — pre-existing. [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
